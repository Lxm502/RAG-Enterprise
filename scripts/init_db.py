"""
数据库初始化脚本

功能：
1. 创建所有数据库表
2. 创建默认管理员账户
3. 初始化权限数据

使用方法：
    python scripts/init_db.py
"""
import asyncio
import sys
from pathlib import Path
from datetime import datetime
from typing import List

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from loguru import logger
from sqlalchemy import select

from app.database import db_manager, init_database
from app.database.models import User, Base
from app.models.permission import PermissionLevel


# 默认管理员账户配置
DEFAULT_ADMINS = [
    {
        "username": "admin",
        "email": "admin@example.com",
        "password": "Admin@123456",
        "full_name": "系统管理员",
        "permission_level": PermissionLevel.SUPER_ADMIN,
        "is_superuser": True,
        "is_active": True,
    },
    {
        "username": "manager",
        "email": "manager@example.com",
        "password": "Manager@123456",
        "full_name": "文档管理员",
        "permission_level": PermissionLevel.ADMIN,
        "is_superuser": False,
        "is_active": True,
    },
]


async def create_default_admins() -> List[User]:
    """
    创建默认管理员账户
    
    Returns:
        创建的管理员用户列表
    """
    created_admins = []
    
    async with db_manager.get_session() as session:
        for admin_config in DEFAULT_ADMINS:
            result = await session.execute(
                select(User).where(User.username == admin_config["username"])
            )
            existing_admin = result.scalar_one_or_none()
            
            if existing_admin:
                logger.info(f"管理员已存在: {existing_admin.username}")
                created_admins.append(existing_admin)
                continue
            
            admin = User(
                username=admin_config["username"],
                email=admin_config["email"],
                full_name=admin_config["full_name"],
                permission_level=admin_config["permission_level"],
                is_superuser=admin_config["is_superuser"],
                is_active=admin_config["is_active"],
            )
            
            admin.set_password(admin_config["password"])
            
            session.add(admin)
            await session.flush()
            await session.refresh(admin)
            
            logger.success(f"✅ 默认管理员创建成功!")
            logger.info(f"   用户名: {admin.username}")
            logger.info(f"   邮箱: {admin.email}")
            logger.info(f"   权限级别: {admin.permission_level.value}")
            logger.warning(f"   ⚠️  默认密码: {admin_config['password']}")
            
            created_admins.append(admin)
        
        logger.warning(f"   ⚠️  请在生产环境中立即修改默认密码!")
        
        return created_admins


async def init_db():
    """初始化数据库"""
    logger.info("=" * 60)
    logger.info("🚀 开始初始化数据库")
    logger.info("=" * 60)
    
    try:
        logger.info("📋 创建数据库表...")
        await init_database()
        logger.success("✅ 数据库表创建完成")
        
        logger.info("👤 创建默认管理员账户...")
        await create_default_admins()
        
        logger.info("=" * 60)
        logger.success("🎉 数据库初始化完成!")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"❌ 数据库初始化失败: {e}")
        raise
    finally:
        await db_manager.close()


async def reset_db():
    """重置数据库（删除所有表并重新创建）"""
    logger.warning("⚠️  即将删除所有数据库表并重新创建...")
    
    try:
        # 删除所有表
        await db_manager.drop_tables()
        logger.info("✅ 所有表已删除")
        
        # 重新初始化
        await init_db()
        
    except Exception as e:
        logger.error(f"❌ 数据库重置失败: {e}")
        raise
    finally:
        await db_manager.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="数据库初始化脚本")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="重置数据库（删除所有表并重新创建）"
    )
    
    args = parser.parse_args()
    
    if args.reset:
        asyncio.run(reset_db())
    else:
        asyncio.run(init_db())


if __name__ == "__main__":
    main()
