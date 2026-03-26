from typing import List, Dict, Any, Tuple, Optional
import uuid
import re
from loguru import logger

from app.config import settings


class HierarchicalTextSplitter:
    def __init__(
        self,
        child_chunk_size: int = 200,
        child_chunk_overlap: int = 50,
        parent_chunk_size: int = 1000,
        parent_chunk_overlap: int = 200,
        separators: Optional[List[str]] = None
    ):
        self.child_chunk_size = child_chunk_size
        self.child_chunk_overlap = child_chunk_overlap
        self.parent_chunk_size = parent_chunk_size
        self.parent_chunk_overlap = parent_chunk_overlap
        self.separators = separators or ["\n\n", "\n", "。", "！", "？", "；", ".", "!", "?", ";", " "]
    
    def _split_text(self, text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
        if len(text) <= chunk_size:
            return [text] if text.strip() else []
        
        chunks = []
        start = 0
        max_iterations = len(text) // max(1, chunk_size - chunk_overlap) + 10
        iterations = 0
        
        while start < len(text):
            iterations += 1
            if iterations > max_iterations:
                logger.warning(f"文本切分达到最大迭代次数 {max_iterations}，强制结束")
                break
            
            end = start + chunk_size
            
            if end < len(text):
                found_sep = False
                for sep in self.separators:
                    last_sep = text.rfind(sep, start, end)
                    if last_sep > start:
                        end = last_sep + len(sep)
                        found_sep = True
                        break
                
                if not found_sep:
                    end = start + chunk_size
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            new_start = end - chunk_overlap
            if new_start <= start:
                new_start = end
            
            if new_start >= len(text):
                break
            
            start = new_start
        
        return chunks
    
    def split_text_hierarchical(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        parent_chunks = self._split_text(
            text,
            self.parent_chunk_size,
            self.parent_chunk_overlap
        )
        
        parent_docs = []
        child_docs = []
        
        for parent_idx, parent_content in enumerate(parent_chunks):
            parent_id = str(uuid.uuid4())
            
            parent_doc = {
                "id": parent_id,
                "content": parent_content,
                "is_parent": True,
                "parent_index": parent_idx,
                "metadata": metadata or {}
            }
            parent_docs.append(parent_doc)
            
            child_chunks = self._split_text(
                parent_content,
                self.child_chunk_size,
                self.child_chunk_overlap
            )
            
            for child_idx, child_content in enumerate(child_chunks):
                child_doc = {
                    "id": str(uuid.uuid4()),
                    "content": child_content,
                    "is_parent": False,
                    "parent_id": parent_id,
                    "parent_content": parent_content,
                    "parent_index": parent_idx,
                    "child_index": child_idx,
                    "metadata": metadata or {}
                }
                child_docs.append(child_doc)
        
        return parent_docs, child_docs
    
    def split_documents(
        self,
        documents: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        all_parent_docs = []
        all_child_docs = []
        
        for doc in documents:
            text = doc.get("content", "")
            metadata = doc.get("metadata", {})
            metadata["source"] = doc.get("source", "")
            metadata["document_id"] = doc.get("document_id", "")
            
            parent_docs, child_docs = self.split_text_hierarchical(text, metadata)
            
            all_parent_docs.extend(parent_docs)
            all_child_docs.extend(child_docs)
        
        logger.info(
            f"层级切分完成: {len(documents)} 文档 -> "
            f"{len(all_parent_docs)} 父块, {len(all_child_docs)} 子块"
        )
        
        return all_parent_docs, all_child_docs


def get_hierarchical_splitter() -> HierarchicalTextSplitter:
    return HierarchicalTextSplitter(
        child_chunk_size=settings.CHILD_CHUNK_SIZE,
        child_chunk_overlap=settings.CHILD_CHUNK_OVERLAP,
        parent_chunk_size=settings.PARENT_CHUNK_SIZE,
        parent_chunk_overlap=settings.PARENT_CHUNK_OVERLAP
    )
