"""
API路由模块

导出所有API路由模块。
"""
from app.api.routes import health, documents, chat, retrieval, auth, users

__all__ = [
    "health",
    "documents",
    "chat",
    "retrieval",
    "auth",
    "users",
]
