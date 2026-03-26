from typing import List, Dict, Any, Optional, Tuple
import re
from collections import defaultdict
from loguru import logger
import jieba
from rank_bm25 import BM25Okapi

from app.config import settings


class BM25Index:
    def __init__(self):
        self.documents: List[Dict[str, Any]] = []
        self.bm25: Optional[BM25Okapi] = None
        self.tokenized_corpus: List[List[str]] = []
        logger.info("初始化BM25索引")
    
    def _tokenize(self, text: str) -> List[str]:
        tokens = jieba.lcut(text.lower())
        tokens = [t for t in tokens if len(t.strip()) > 0 and not t.isspace()]
        return tokens
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        for doc in documents:
            self.documents.append(doc)
            tokens = self._tokenize(doc.get("content", ""))
            self.tokenized_corpus.append(tokens)
        
        if self.tokenized_corpus:
            self.bm25 = BM25Okapi(self.tokenized_corpus)
        logger.info(f"添加 {len(documents)} 个文档到BM25索引")
    
    def search(
        self, 
        query: str, 
        top_k: int = 10
    ) -> List[Tuple[Dict[str, Any], float]]:
        if not self.bm25 or not self.documents:
            return []
        
        query_tokens = self._tokenize(query)
        scores = self.bm25.get_scores(query_tokens)
        
        scored_docs = list(zip(self.documents, scores))
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        return scored_docs[:top_k]
    
    def get_scores(self, query: str) -> List[float]:
        if not self.bm25:
            return []
        query_tokens = self._tokenize(query)
        return self.bm25.get_scores(query_tokens)
    
    def clear(self):
        self.documents = []
        self.tokenized_corpus = []
        self.bm25 = None
    
    def __len__(self) -> int:
        return len(self.documents)


class KeywordSearcher:
    def __init__(self):
        self.index = BM25Index()
    
    def index_documents(self, documents: List[Dict[str, Any]]):
        self.index.add_documents(documents)
    
    def rebuild_from_vectorstore(self, vectorstore) -> int:
        """从向量数据库重建关键词索引"""
        try:
            from loguru import logger
            
            logger.info("开始从向量数据库重建关键词索引...")
            
            results = vectorstore.client.scroll(
                collection_name=vectorstore.collection_name,
                limit=10000
            )
            
            documents = []
            for point in results[0]:
                payload = point.payload or {}
                doc = {
                    "id": str(point.id),
                    "content": payload.get("content", ""),
                    "bm25_score": 0,
                    "source": payload.get("source", ""),
                    "metadata": payload.get("metadata", {})
                }
                documents.append(doc)
            
            if documents:
                self.index.add_documents(documents)
                logger.info(f"✅ 关键词索引重建完成，共索引 {len(documents)} 个文档块")
                return len(documents)
            else:
                logger.warning("⚠️ 向量数据库中没有找到文档")
                return 0
        except Exception as e:
            from loguru import logger
            logger.error(f"❌ 重建关键词索引失败: {e}")
            return 0
    
    def search(
        self, 
        query: str, 
        top_k: int = 10,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        results = self.index.search(query, top_k)
        
        formatted_results = []
        for doc, score in results:
            if score >= min_score:
                formatted_results.append({
                    "id": doc.get("id"),
                    "content": doc.get("content"),
                    "bm25_score": float(score),
                    "source": doc.get("source"),
                    "metadata": doc.get("metadata", {})
                })
        
        return formatted_results
    
    def clear_index(self):
        self.index.clear()


_keyword_searcher: Optional[KeywordSearcher] = None


def get_keyword_searcher() -> KeywordSearcher:
    global _keyword_searcher
    if _keyword_searcher is None:
        _keyword_searcher = KeywordSearcher()
    return _keyword_searcher
