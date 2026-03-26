"""
日志清理脚本

用于定期清理过期的查询日志，默认保留15天。
"""
import asyncio
import logging
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base, QueryLog
from app.config import settings

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def cleanup_old_logs(days: int = 15):
    """清理过期日志
    
    Args:
        days: 保留天数
    """
    logger.info(f"开始清理 {days} 天前的查询日志")
    
    try:
        # 创建数据库引擎
        engine = create_async_engine(
            settings.DATABASE_URL,
            echo=False
        )
        
        # 创建会话工厂
        AsyncSessionLocal = sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        
        async with AsyncSessionLocal() as session:
            from datetime import timedelta
            
            # 计算截止日期
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            # 删除过期日志
            delete_query = QueryLog.__table__.delete().where(QueryLog.created_at < cutoff_date)
            result = await session.execute(delete_query)
            await session.commit()
            
            deleted_count = result.rowcount
            logger.info(f"清理完成，删除了 {deleted_count} 条过期日志")
            
            return deleted_count
    
    except Exception as e:
        logger.error(f"清理日志时出错: {e}")
        raise
    finally:
        if 'engine' in locals():
            await engine.dispose()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="清理过期查询日志")
    parser.add_argument(
        "--days",
        type=int,
        default=15,
        help="保留天数，默认15天"
    )
    
    args = parser.parse_args()
    
    try:
        deleted_count = asyncio.run(cleanup_old_logs(args.days))
        print(f"清理完成，删除了 {deleted_count} 条过期日志")
    except Exception as e:
        print(f"清理失败: {e}")
        exit(1)
