"""
数据库迁移脚本：更新文档权限级别

将旧的权限级别迁移到新的安全等级：
- public → public
- department → confidential
- project → confidential
- private → secret
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from loguru import logger
from sqlalchemy import text
from app.database import db_manager


async def migrate_document_permission_levels():
    """迁移文档权限级别"""
    logger.info("=" * 60)
    logger.info("开始迁移文档权限级别")
    logger.info("=" * 60)
    
    async with db_manager.get_session() as session:
        result = await session.execute(text("SELECT COUNT(*) FROM documents"))
        total_count = result.scalar()
        logger.info(f"总文档数: {total_count}")
        
        result = await session.execute(
            text("SELECT COUNT(*) FROM documents WHERE permission_level = 'private'")
        )
        private_count = result.scalar()
        logger.info(f"PRIVATE 文档数: {private_count}")
        
        result = await session.execute(
            text("SELECT COUNT(*) FROM documents WHERE permission_level = 'department'")
        )
        department_count = result.scalar()
        logger.info(f"DEPARTMENT 文档数: {department_count}")
        
        result = await session.execute(
            text("SELECT COUNT(*) FROM documents WHERE permission_level = 'project'")
        )
        project_count = result.scalar()
        logger.info(f"PROJECT 文档数: {project_count}")
        
        if private_count > 0:
            logger.info("迁移 PRIVATE → SECRET...")
            await session.execute(
                text("UPDATE documents SET permission_level = 'secret' WHERE permission_level = 'private'")
            )
            logger.success(f"已迁移 {private_count} 条 PRIVATE 文档")
        
        if department_count > 0:
            logger.info("迁移 DEPARTMENT → CONFIDENTIAL...")
            await session.execute(
                text("UPDATE documents SET permission_level = 'confidential' WHERE permission_level = 'department'")
            )
            logger.success(f"已迁移 {department_count} 条 DEPARTMENT 文档")
        
        if project_count > 0:
            logger.info("迁移 PROJECT → CONFIDENTIAL...")
            await session.execute(
                text("UPDATE documents SET permission_level = 'confidential' WHERE permission_level = 'project'")
            )
            logger.success(f"已迁移 {project_count} 条 PROJECT 文档")
        
        await session.commit()
        
        logger.info("=" * 60)
        logger.success("文档权限级别迁移完成!")
        logger.info("=" * 60)


async def main():
    try:
        await migrate_document_permission_levels()
    except Exception as e:
        logger.error(f"迁移失败: {e}")
        raise
    finally:
        await db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
