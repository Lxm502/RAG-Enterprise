"""
SQLite数据库初始化脚本

功能：
1. 创建数据库文件和所有表
2. 创建默认管理员账户
3. 初始化基础权限数据
4. 验证数据库连接

使用方法：
    python scripts/init_sqlite.py [--reset] [--demo]
    
参数：
    --reset: 删除现有数据库并重新创建
    --demo: 创建演示数据
"""
import asyncio
import argparse
import sys
from pathlib import Path
from datetime import datetime
import hashlib

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from loguru import logger
from app.database import db_manager, init_database, close_database
from app.database.dao import (
    UserDAO,
    DocumentDAO,
    ConversationDAO,
    QueryLogDAO,
    PermissionDAO,
    AnalyticsDAO,
)


def hash_password(password: str) -> str:
    """生成密码哈希（生产环境应使用bcrypt等安全方案）"""
    return hashlib.sha256(password.encode()).hexdigest()


async def create_default_admin() -> None:
    """创建默认管理员账户"""
    async with db_manager.get_session() as session:
        user_dao = UserDAO(session)
        
        # 检查是否已存在管理员
        admin = await user_dao.get_by_username("admin")
        if admin:
            logger.info("管理员账户已存在")
            return
        
        # 创建管理员
        admin = await user_dao.create(
            username="admin",
            email="admin@example.com",
            password_hash=hash_password("admin123"),  # 生产环境请修改
            full_name="系统管理员",
            role="admin",
            is_superuser=True,
        )
        
        # 创建普通用户
        user = await user_dao.create(
            username="user",
            email="user@example.com",
            password_hash=hash_password("user123"),
            full_name="演示用户",
            role="user",
        )
        
        await session.commit()
        logger.success(f"创建管理员账户: {admin.username}")
        logger.success(f"创建演示用户: {user.username}")


async def create_demo_data() -> None:
    """创建演示数据"""
    async with db_manager.get_session() as session:
        user_dao = UserDAO(session)
        doc_dao = DocumentDAO(session)
        conv_dao = ConversationDAO(session)
        query_dao = QueryLogDAO(session)
        analytics_dao = AnalyticsDAO(session)
        
        # 获取用户
        user = await user_dao.get_by_username("user")
        if not user:
            logger.warning("演示用户不存在，跳过创建演示数据")
            return
        
        # 创建演示文档
        docs = []
        for i in range(3):
            doc = await doc_dao.create(
                owner_id=user.id,
                filename=f"demo_document_{i+1}.txt",
                file_path=f"uploads/demo_{i+1}.txt",
                file_type="txt",
                content_hash=hashlib.sha256(f"demo content {i}".encode()).hexdigest(),
                file_size_bytes=1024 * (i + 1),
                chunk_count=10 * (i + 1),
                is_public=i == 0,
            )
            docs.append(doc)
        
        # 创建演示对话
        for i in range(5):
            await conv_dao.create(
                user_id=user.id,
                session_id=f"demo_session_{i//2}",
                query=f"这是第{i+1}个演示查询问题",
                response=f"这是第{i+1}个演示回答内容",
                title=f"演示对话{i+1}",
                model_name="qwen",
                retrieval_count=5,
                response_time_ms=500 + i * 100,
            )
        
        # 创建演示查询日志
        for i in range(10):
            await query_dao.create(
                query_text=f"演示查询{i+1}",
                query_type="rag" if i % 2 == 0 else "hybrid",
                user_id=user.id,
                session_id=f"demo_session_{i//3}",
                retrieved_docs_count=10 + i,
                reranked_docs_count=5 + i // 2,
                final_docs_count=3,
                retrieval_time_ms=100 + i * 10,
                rerank_time_ms=50 + i * 5,
                total_time_ms=200 + i * 20,
                ip_address="127.0.0.1",
            )
        
        # 创建演示统计数据
        for i in range(7):
            await analytics_dao.record(
                metric_name="daily_queries",
                metric_value=100 + i * 10,
                metric_unit="count",
                user_id=user.id,
            )
            await analytics_dao.record(
                metric_name="avg_response_time",
                metric_value=500 + i * 20,
                metric_unit="ms",
            )
        
        await session.commit()
        logger.success("演示数据创建完成")


async def verify_database() -> bool:
    """验证数据库连接和数据"""
    try:
        async with db_manager.get_session() as session:
            user_dao = UserDAO(session)
            doc_dao = DocumentDAO(session)
            conv_dao = ConversationDAO(session)
            
            # 验证用户
            user_count = await user_dao.count()
            logger.info(f"用户数量: {user_count}")
            
            # 验证管理员
            admin = await user_dao.get_by_username("admin")
            if admin:
                logger.info(f"管理员账户验证成功: {admin.username}")
            
            return True
    except Exception as e:
        logger.error(f"数据库验证失败: {e}")
        return False


async def main() -> None:
    """主函数"""
    parser = argparse.ArgumentParser(description="SQLite数据库初始化脚本")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="删除现有数据库并重新创建",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="创建演示数据",
    )
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("SQLite数据库初始化脚本")
    logger.info("=" * 60)
    
    try:
        # 如果指定了reset，删除现有数据库
        if args.reset:
            db_path = Path(db_manager.db_path)
            if db_path.exists():
                logger.warning(f"删除现有数据库: {db_path}")
                db_path.unlink()
                # 删除WAL文件
                wal_file = db_path.with_suffix(".db-wal")
                shm_file = db_path.with_suffix(".db-shm")
                for f in [wal_file, shm_file]:
                    if f.exists():
                        f.unlink()
        
        # 创建数据库表
        logger.info("创建数据库表...")
        await init_database()
        logger.success("数据库表创建完成")
        
        # 创建默认管理员
        logger.info("创建默认管理员账户...")
        await create_default_admin()
        
        # 创建演示数据
        if args.demo:
            logger.info("创建演示数据...")
            await create_demo_data()
        
        # 验证数据库
        logger.info("验证数据库...")
        if await verify_database():
            logger.success("数据库验证成功")
        else:
            logger.error("数据库验证失败")
            sys.exit(1)
        
        logger.info("=" * 60)
        logger.success("数据库初始化完成！")
        logger.info(f"数据库文件: {db_manager.db_path}")
        logger.info("默认管理员: admin / admin123")
        logger.info("演示用户: user / user123")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"初始化失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        await close_database()


if __name__ == "__main__":
    asyncio.run(main())
