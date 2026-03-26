from typing import Optional, AsyncGenerator, Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from loguru import logger

from app.graph.state import RAGState
from app.graph.nodes.query_analyze import query_analyze_node
from app.graph.nodes.retriever import retriever_node
from app.graph.nodes.scorer import scorer_node
from app.graph.nodes.generator import generator_node


def build_rag_graph():
    """构建简化的线性RAG工作流图。

    流程: query_analyze → retriever → scorer → generator → END
    """
    workflow = StateGraph(RAGState)

    workflow.add_node("query_analyze", query_analyze_node)
    workflow.add_node("retriever", retriever_node)
    workflow.add_node("scorer", scorer_node)
    workflow.add_node("generator", generator_node)

    workflow.set_entry_point("query_analyze")

    workflow.add_edge("query_analyze", "retriever")
    workflow.add_edge("retriever", "scorer")
    workflow.add_edge("scorer", "generator")
    workflow.add_edge("generator", END)

    memory = MemorySaver()
    app = workflow.compile(checkpointer=memory)

    return app


class RAGGraph:
    def __init__(self):
        self.app = build_rag_graph()
        logger.info("RAG工作流图构建完成")
    
    async def run(
        self,
        question: str,
        chat_history: Optional[list] = None,
        thread_id: Optional[str] = None,
        user_id: Optional[int] = None,
        user_department: Optional[str] = None,
        user_permission_level: Optional[str] = None,
        is_admin: bool = False
    ) -> Dict[str, Any]:
        initial_state = {
            "question": question,
            "rewritten_question": "",
            "documents": [],
            "graded_documents": [],
            "all_documents": [],
            "generation": "",
            "chat_history": chat_history or [],
            "retrieval_count": 0,
            "is_relevant": False,
            "retrieval_timings": {},
            "error": "",
            "user_id": user_id,
            "user_department": user_department,
            "user_permission_level": user_permission_level,
            "is_admin": is_admin,
        }

        config = {}
        if thread_id:
            config = {"configurable": {"thread_id": thread_id}}

        result = await self.app.ainvoke(initial_state, config=config)

        return result
    
    async def stream(
        self,
        question: str,
        chat_history: Optional[list] = None,
        thread_id: Optional[str] = None,
        user_id: Optional[int] = None,
        user_department: Optional[str] = None,
        user_permission_level: Optional[str] = None,
        is_admin: bool = False
    ) -> AsyncGenerator[Dict[str, Any], None]:
        initial_state = {
            "question": question,
            "rewritten_question": "",
            "documents": [],
            "graded_documents": [],
            "all_documents": [],
            "generation": "",
            "chat_history": chat_history or [],
            "retrieval_count": 0,
            "is_relevant": False,
            "retrieval_timings": {},
            "error": "",
            "user_id": user_id,
            "user_department": user_department,
            "user_permission_level": user_permission_level,
            "is_admin": is_admin,
        }

        config = {}
        if thread_id:
            config = {"configurable": {"thread_id": thread_id}}

        async for event in self.app.astream(initial_state, config=config):
            yield event
    
    def get_graph_image(self) -> str:
        try:
            from IPython.display import Image
            return Image(self.app.get_graph().draw_mermaid_png())
        except Exception as e:
            logger.warning(f"无法生成图形: {e}")
            return ""


_graph: Optional[RAGGraph] = None


def get_rag_graph() -> RAGGraph:
    global _graph
    if _graph is None:
        _graph = RAGGraph()
    return _graph
