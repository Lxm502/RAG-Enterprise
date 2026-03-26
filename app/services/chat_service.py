from typing import List, Dict, Any, Optional, AsyncGenerator
import uuid
import time
from loguru import logger

from app.config import settings
from app.graph.rag_graph import get_rag_graph
from app.retrieval.pipeline import get_pipeline
from app.core.llm import get_llm
from app.utils.log_queue import get_log_queue
from app.graph.nodes.generator import (
    _get_top_documents,
    _build_context,
    _build_prompts,
    _generate_answer_stream
)


class ChatService:
    def __init__(self):
        self.rag_graph = get_rag_graph()
        self.pipeline = get_pipeline()
        self.llm = get_llm()
        self.conversations: Dict[str, List[Dict[str, str]]] = {}
        self.log_queue = get_log_queue()
    
    async def _log_query(
        self,
        user_id: Optional[int],
        query_text: str,
        query_type: str,
        retrieved_docs_count: int,
        reranked_docs_count: int,
        final_docs_count: int,
        retrieval_time_ms: Optional[int],
        rerank_time_ms: Optional[int],
        total_time_ms: Optional[int],
        error_message: Optional[str] = None,
        session_id: Optional[str] = None,
    ):
        try:
            await self.log_queue.put({
                "user_id": user_id,
                "query_text": query_text,
                "query_type": query_type,
                "retrieved_docs_count": retrieved_docs_count,
                "reranked_docs_count": reranked_docs_count,
                "final_docs_count": final_docs_count,
                "retrieval_time_ms": retrieval_time_ms,
                "rerank_time_ms": rerank_time_ms,
                "total_time_ms": total_time_ms,
                "error_message": error_message,
                "session_id": session_id,
            })
        except Exception as e:
            logger.error(f"记录查询日志失败: {e}")
    
    async def chat(
        self,
        question: str,
        conversation_id: Optional[str] = None,
        chat_history: Optional[List[Dict[str, str]]] = None,
        top_k: int = 5,
        score_threshold: float = 0.5,
        user_id: Optional[int] = None,
        user_department: Optional[str] = None,
        user_permission_level: Optional[str] = None,
        is_admin: bool = False
    ) -> Dict[str, Any]:
        start_time = time.time()
        
        conversation_id = conversation_id or str(uuid.uuid4())
        
        if chat_history is None:
            chat_history = self.conversations.get(conversation_id, [])
        
        error_message = None
        try:
            result = await self.rag_graph.run(
                question=question,
                chat_history=chat_history,
                thread_id=conversation_id,
                user_id=user_id,
                user_department=user_department,
                user_permission_level=user_permission_level,
                is_admin=is_admin
            )
            
            logger.info(f"💬 RAG图执行完成，结果键: {list(result.keys())}")
            logger.info(f"💬 generation字段内容长度: {len(result.get('generation', ''))}")
            logger.info(f"💬 generation字段前100字符: {result.get('generation', '')[:100]}")
            
            answer = result.get("generation", "")
            documents = result.get("all_documents", result.get("graded_documents", result.get("documents", [])))
            timings = result.get("retrieval_timings", {})
            
            sources = []
            for doc in documents[:top_k]:
                sources.append({
                    "content": doc.get("content", "")[:500],
                    "source": doc.get("source", "未知"),
                    "score": doc.get("final_score", doc.get("rerank_score", 0)),
                    "page": doc.get("metadata", {}).get("page")
                })
            
            self._update_conversation(conversation_id, question, answer)
            
            total_time = (time.time() - start_time) * 1000
            
            await self._log_query(
                user_id=user_id,
                query_text=question,
                query_type="rag",
                retrieved_docs_count=len(documents),
                reranked_docs_count=len(documents),
                final_docs_count=len(sources),
                retrieval_time_ms=int(timings.get("total_ms", 0)),
                rerank_time_ms=int(timings.get("rerank_ms", 0)),
                total_time_ms=int(total_time),
                session_id=conversation_id,
            )
            
            return {
                "answer": answer,
                "sources": sources,
                "conversation_id": conversation_id,
                "retrieval_time_ms": timings.get("total_ms", 0),
                "total_time_ms": total_time
            }
        except Exception as e:
            error_message = str(e)
            total_time = (time.time() - start_time) * 1000
            
            await self._log_query(
                user_id=user_id,
                query_text=question,
                query_type="rag",
                retrieved_docs_count=0,
                reranked_docs_count=0,
                final_docs_count=0,
                retrieval_time_ms=0,
                rerank_time_ms=0,
                total_time_ms=int(total_time),
                error_message=error_message,
                session_id=conversation_id,
            )
            raise
    
    async def chat_stream(
        self,
        question: str,
        conversation_id: Optional[str] = None,
        chat_history: Optional[List[Dict[str, str]]] = None,
        top_k: int = 5,
        user_id: Optional[int] = None,
        user_department: Optional[str] = None,
        user_permission_level: Optional[str] = None,
        is_admin: bool = False
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        真正的流式对话
        
        先完成检索，然后流式生成回答
        
        Args:
            question: 用户问题
            conversation_id: 会话ID
            chat_history: 对话历史
            top_k: 返回文档数量
            user_id: 用户ID
            user_department: 用户部门
            user_permission_level: 用户权限级别
            is_admin: 是否管理员
            
        Yields:
            流式响应块
        """
        start_time = time.time()
        conversation_id = conversation_id or str(uuid.uuid4())
        
        if chat_history is None:
            chat_history = self.conversations.get(conversation_id, [])
        
        logger.info(f"🌊 流式对话开始: question={question[:50]}...")
        
        error_message = None
        full_answer = ""
        
        try:
            result = await self.rag_graph.run(
                question=question,
                chat_history=chat_history,
                thread_id=conversation_id,
                user_id=user_id,
                user_department=user_department,
                user_permission_level=user_permission_level,
                is_admin=is_admin
            )
            
            documents = result.get("all_documents", result.get("graded_documents", result.get("documents", [])))
            timings = result.get("retrieval_timings", {})
            
            sources = []
            for doc in documents[:top_k]:
                sources.append({
                    "content": doc.get("content", "")[:500],
                    "source": doc.get("source", "未知"),
                    "score": doc.get("final_score", doc.get("rerank_score", 0)),
                    "page": doc.get("metadata", {}).get("page")
                })
            
            yield {
                "type": "sources",
                "sources": sources,
                "conversation_id": conversation_id
            }
            
            top_docs = _get_top_documents(result, top_k)
            
            if not top_docs:
                yield {
                    "type": "content",
                    "content": "抱歉，我没有找到相关的信息来回答您的问题。"
                }
                full_answer = "抱歉，我没有找到相关的信息来回答您的问题。"
            else:
                context, doc_sources = _build_context(top_docs)
                system_prompt, user_prompt = _build_prompts(question, context, doc_sources)
                
                async for chunk in _generate_answer_stream(self.llm, system_prompt, user_prompt):
                    full_answer += chunk
                    yield {
                        "type": "content",
                        "content": chunk
                    }
            
            self._update_conversation(conversation_id, question, full_answer)
            
            total_time = (time.time() - start_time) * 1000
            
            await self._log_query(
                user_id=user_id,
                query_text=question,
                query_type="rag_stream",
                retrieved_docs_count=len(documents),
                reranked_docs_count=len(documents),
                final_docs_count=len(sources),
                retrieval_time_ms=int(timings.get("total_ms", 0)),
                rerank_time_ms=int(timings.get("rerank_ms", 0)),
                total_time_ms=int(total_time),
                session_id=conversation_id,
            )
            
            yield {
                "type": "done",
                "conversation_id": conversation_id
            }
        except Exception as e:
            error_message = str(e)
            total_time = (time.time() - start_time) * 1000
            
            await self._log_query(
                user_id=user_id,
                query_text=question,
                query_type="rag_stream",
                retrieved_docs_count=0,
                reranked_docs_count=0,
                final_docs_count=0,
                retrieval_time_ms=0,
                rerank_time_ms=0,
                total_time_ms=int(total_time),
                error_message=error_message,
                session_id=conversation_id,
            )
            raise
    
    def _update_conversation(
        self,
        conversation_id: str,
        question: str,
        answer: str
    ):
        if conversation_id not in self.conversations:
            self.conversations[conversation_id] = []
        
        self.conversations[conversation_id].extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ])
        
        MAX_MESSAGES = 20
        MAX_TOTAL_CHARS = 100000
        
        while len(self.conversations[conversation_id]) > MAX_MESSAGES:
            self.conversations[conversation_id].pop(0)
        
        total_chars = sum(
            len(msg.get("content", "")) 
            for msg in self.conversations[conversation_id]
        )
        while total_chars > MAX_TOTAL_CHARS and len(self.conversations[conversation_id]) > 2:
            removed = self.conversations[conversation_id].pop(0)
            total_chars -= len(removed.get("content", ""))
    
    def get_conversation(self, conversation_id: str) -> List[Dict[str, str]]:
        return self.conversations.get(conversation_id, [])
    
    def clear_conversation(self, conversation_id: str):
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]


_chat_service: Optional[ChatService] = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service
