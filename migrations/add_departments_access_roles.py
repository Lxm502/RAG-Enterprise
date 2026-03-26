"""
数据库迁移脚本：添加departments和access_roles字段

此脚本用于：
1. 将Document表的department字段改为departments（JSON类型，支持多选）
2. 添加access_roles字段（JSON类型）
3. 创建document_delete_confirmations表

使用方法：
python migrations/add_departments_access_roles.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from app.database import async_engine, Base
from app.database.models import Document, DocumentDeleteConfirmation
from loguru import logger


async def migrate_database():
    """执行数据库迁移"""
    logger.info("开始数据库迁移...")
    
    async with async_engine.begin() as conn:
        try:
            result = await conn.execute(text("PRAGMA table_info(documents)"))
            columns = [row[1] for row in result.fetchall()]
            
            if 'department' in columns:
                logger.info("步骤1: 添加新列 departments 和 access_roles...")
                try:
                    await conn.execute(text("""
                        ALTER TABLE documents 
                        ADD COLUMN departments TEXT,
                        ADD COLUMN access_roles TEXT
                    """))
                    logger.info("新列添加成功")
                except Exception as e:
                    if "duplicate column name" in str(e).lower():
                        logger.info("列已存在，跳过添加")
                    else:
                        raise e
                
                logger.info("步骤2: 迁移数据...")
                result = await conn.execute(text("""
                    SELECT id, department FROM documents 
                    WHERE department IS NOT NULL AND department != ''
                """))
                documents = result.fetchall()
                
                for doc_id, department in documents:
                    departments_json = json.dumps([department])
                    await conn.execute(
                        text("UPDATE documents SET departments = :depts WHERE id = :id"),
                        {"depts": departments_json, "id": doc_id}
                    )
                logger.info(f"已迁移 {len(documents)} 条文档数据")
                
                logger.info("步骤3: 删除旧列 department...")
                try:
                    await conn.execute(text("""
                        CREATE TABLE documents_new AS 
                        SELECT * EXCEPT (department) FROM documents
                    """))
                    
                    await conn.execute(text("DROP TABLE documents"))
                    await conn.execute(text("ALTER TABLE documents_new RENAME TO documents"))
                    logger.info("旧列删除成功")
                except Exception as e:
                    logger.warning(f"删除旧列时出现问题（可能已删除）: {e}")
            else:
                logger.info("department列不存在，跳过迁移")
            
            logger.info("步骤4: 检查document_delete_confirmations表...")
            result = await conn.execute(text("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='document_delete_confirmations'
            """))
            table_exists = result.fetchone()
            
            if not table_exists:
                logger.info("创建document_delete_confirmations表...")
                await conn.execute(text("""
                    CREATE TABLE document_delete_confirmations (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        document_id INTEGER NOT NULL,
                        requested_by INTEGER NOT NULL,
                        confirmed_by INTEGER,
                        status VARCHAR(20) DEFAULT 'pending',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        confirmed_at TIMESTAMP,
                        FOREIGN KEY (document_id) REFERENCES documents(id),
                        FOREIGN KEY (requested_by) REFERENCES users(id),
                        FOREIGN KEY (confirmed_by) REFERENCES users(id)
                    )
                """))
                logger.info("document_delete_confirmations表创建成功")
            else:
                logger.info("document_delete_confirmations表已存在")
            
            logger.info("步骤5: 创建索引...")
            try:
                await conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS ix_delete_confirm_document_status 
                    ON document_delete_confirmations(document_id, status)
                """))
                logger.info("索引创建成功")
            except Exception as e:
                logger.warning(f"创建索引时出现问题: {e}")
            
            await conn.commit()
            logger.info("数据库迁移完成！")
            
        except Exception as e:
            logger.error(f"迁移失败: {e}")
            await conn.rollback()
            raise


async def verify_migration():
    """验证迁移结果"""
    logger.info("验证迁移结果...")
    
    async with async_engine.begin() as conn:
        result = await conn.execute(text("PRAGMA table_info(documents)"))
        columns = {row[1]: row[2] for row in result.fetchall()}
        
        logger.info("Documents表结构:")
        for col_name, col_type in columns.items():
            logger.info(f"  {col_name}: {col_type}")
        
        if 'departments' in columns:
            logger.info("✓ departments字段存在")
        else:
            logger.warning("✗ departments字段不存在")
        
        if 'access_roles' in columns:
            logger.info("✓ access_roles字段存在")
        else:
            logger.warning("✗ access_roles字段不存在")
        
        if 'department' in columns:
            logger.warning("✗ 旧department字段仍然存在")
        else:
            logger.info("✓ 旧department字段已删除")
        
        result = await conn.execute(text("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='document_delete_confirmations'
        """))
        if result.fetchone():
            logger.info("✓ document_delete_confirmations表存在")
        else:
            logger.warning("✗ document_delete_confirmations表不存在")


async def main():
    """主函数"""
    try:
        await migrate_database()
        await verify_migration()
        logger.info("迁移脚本执行完成")
    except Exception as e:
        logger.error(f"迁移脚本执行失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
