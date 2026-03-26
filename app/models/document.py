from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class Document(BaseModel):
    id: str
    filename: str
    file_path: str
    file_size: int
    content_type: Optional[str] = None
    status: DocumentStatus = DocumentStatus.PENDING
    chunk_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    class Config:
        from_attributes = True


class DocumentChunk(BaseModel):
    id: str
    document_id: str
    content: str
    chunk_index: int
    parent_id: Optional[str] = None
    is_parent: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        from_attributes = True


class Conversation(BaseModel):
    id: str
    messages: list = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    class Config:
        from_attributes = True
