from typing import TypedDict, List, Dict, Any, Annotated, Optional
import operator


class RAGState(TypedDict):
    """RAG工作流状态定义"""
    question: str
    rewritten_question: str
    documents: List[Dict[str, Any]]
    graded_documents: List[Dict[str, Any]]
    all_documents: List[Dict]
    generation: str
    chat_history: List[Dict[str, str]]
    retrieval_count: int
    is_relevant: bool
    retrieval_timings: Dict[str, float]
    error: str
    user_id: Optional[int]
    user_department: Optional[str]
    user_permission_level: Optional[str]
    is_admin: bool
