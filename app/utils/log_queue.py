"""日志写入队列

使用异步队列处理日志写入，避免阻塞主请求线程。
"""
import asyncio
from typing import Dict, Any, Optional
import logging

from app.database import db_manager
from app.database.models import QueryLog

logger = logging.getLogger(__name__)


class LogQueue:
    """日志写入队列"""
    
    def __init__(self):
        self.queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()
        self.is_running = False
        self.task: Optional[asyncio.Task] = None
    
    async def start(self):
        """启动日志处理任务"""
        if self.is_running:
            return
        
        self.is_running = True
        self.task = asyncio.create_task(self._process_queue())
        logger.info("日志队列处理器已启动")
    
    async def stop(self):
        """停止日志处理任务"""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info("日志队列处理器已停止")
    
    async def _process_queue(self):
        """处理队列中的日志"""
        while self.is_running:
            try:
                try:
                    log_data = await asyncio.wait_for(self.queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                
                async with db_manager.get_session() as db_session:
                    log = QueryLog(**log_data)
                    db_session.add(log)
                
                self.queue.task_done()
            except Exception as e:
                logger.error(f"处理日志时出错: {e}")
    
    async def put(self, log_data: Dict[str, Any]):
        """将日志数据放入队列
        
        Args:
            log_data: 日志数据字典
        """
        await self.queue.put(log_data)
    
    def qsize(self) -> int:
        """获取队列大小
        
        Returns:
            队列中的日志数量
        """
        return self.queue.qsize()


log_queue = LogQueue()


def get_log_queue() -> LogQueue:
    """获取日志队列实例
    
    Returns:
        日志队列实例
    """
    return log_queue
