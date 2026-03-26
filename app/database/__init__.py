"""
数据库连接模块

提供异步数据库连接池管理，支持：
- 异步SQLite连接
- 连接池管理
- 会话管理
- 数据库初始化
"""
import os
from pathlib import Path
from typing import AsyncGenerator, Optional
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncEngine,
    create_async_engine,
    async_sessionmaker
)
from sqlalchemy import event
from loguru import logger

from app.database.models import Base, User, Conversation, QueryLog, Document, Permission, Analytics


class DatabaseManager:
    """数据库管理器 - 单例模式"""
    
    _instance: Optional["DatabaseManager"] = None
    _engine: Optional[AsyncEngine] = None
    _session_factory: Optional[async_sessionmaker[AsyncSession]] = None
    
    def __new__(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self) -> None:
        """初始化数据库管理器"""
        if self._engine is not None:
            return
            
        # 数据库配置
        self.db_path = self._get_db_path()
        
        # 确保数据库目录存在
        self._ensure_db_directory()
        
        # 创建异步引擎（SQLite不支持连接池参数）
        db_url = f"sqlite+aiosqlite:///{self.db_path}"
        self._engine = create_async_engine(
            db_url,
            echo=False,  # 生产环境关闭SQL日志
        )
        
        # 创建会话工厂
        self._session_factory = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        
        # 配置SQLite优化
        self._configure_sqlite()
        
        logger.info(f"数据库管理器初始化完成: {self.db_path}")
    
    def _get_db_path(self) -> str:
        """获取数据库文件路径"""
        # 从环境变量或使用默认路径
        db_path = os.getenv("DATABASE_URL", "data/rag_system.db")
        # 如果是相对路径，转换为绝对路径
        if not os.path.isabs(db_path):
            project_root = Path(__file__).parent.parent.parent
            db_path = str(project_root / db_path)
        return db_path
    
    def _ensure_db_directory(self) -> None:
        """确保数据库目录存在"""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"数据库目录: {db_dir}")
    
    def _configure_sqlite(self) -> None:
        """配置SQLite优化选项"""
        @event.listens_for(self._engine.sync_engine, "connect")
        def set_sqlite_pragma(dbapi_conn, connection_record):
            """设置SQLite性能优化参数"""
            cursor = dbapi_conn.cursor()
            # 启用WAL模式，提高并发性能
            cursor.execute("PRAGMA journal_mode=WAL")
            # 设置缓存大小（单位：页，每页约4KB）
            cursor.execute("PRAGMA cache_size=-64000")  # 64MB缓存
            # 同步模式设置为NORMAL，平衡性能和安全
            cursor.execute("PRAGMA synchronous=NORMAL")
            # 临时文件存储在内存中
            cursor.execute("PRAGMA temp_store=MEMORY")
            # 启用外键约束
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
            logger.debug("SQLite PRAGMA配置完成")
    
    @property
    def engine(self) -> AsyncEngine:
        """获取数据库引擎"""
        if self._engine is None:
            raise RuntimeError("数据库引擎未初始化")
        return self._engine
    
    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        """获取会话工厂"""
        if self._session_factory is None:
            raise RuntimeError("会话工厂未初始化")
        return self._session_factory
    
    async def create_tables(self) -> None:
        """创建所有数据表"""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("数据库表创建完成")
    
    async def drop_tables(self) -> None:
        """删除所有数据表（谨慎使用）"""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        logger.warning("数据库表已删除")
    
    async def close(self) -> None:
        """关闭数据库连接池"""
        if self._engine:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None
            logger.info("数据库连接池已关闭")
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        获取数据库会话的上下文管理器
        
        使用示例:
            async with db_manager.get_session() as session:
                result = await session.execute(select(User))
                users = result.scalars().all()
        """
        session = self._session_factory()
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.exception("数据库会话错误")
            raise
        finally:
            await session.close()
    
    async def get_db_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        FastAPI依赖注入使用的生成器
        
        使用示例:
            @app.get("/users")
            async def get_users(db: AsyncSession = Depends(get_db)):
                ...
        """
        async with self.get_session() as session:
            yield session


# 全局数据库管理器实例
db_manager = DatabaseManager()


# 便捷函数
async def init_database() -> None:
    """初始化数据库（创建表）"""
    await db_manager.create_tables()


async def close_database() -> None:
    """关闭数据库连接"""
    await db_manager.close()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI依赖注入函数"""
    async for session in db_manager.get_db_session():
        yield session


# 导出
__all__ = [
    "DatabaseManager",
    "db_manager",
    "init_database",
    "close_database",
    "get_db",
    "Base",
    "User",
    "Conversation",
    "QueryLog",
    "Document",
    "Permission",
    "Analytics",
]
