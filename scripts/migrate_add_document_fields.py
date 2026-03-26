"""
数据库迁移脚本 - 添加文档权限相关字段

功能：
为 documents 表添加缺失的字段：
- departments: 所属部门列表（JSON）
- access_roles: 访问角色列表（JSON）
- permission_level: 文档安全等级

使用方法：
    python scripts/migrate_add_document_fields.py
"""
import asyncio
import sys
import sqlite3
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from loguru import logger


def get_db_path() -> str:
    """获取数据库文件路径"""
    import os
    db_path = os.getenv("DATABASE_URL", "data/rag_system.db")
    if not os.path.isabs(db_path):
        db_path = str(project_root / db_path)
    return db_path


def check_column_exists(cursor: sqlite3.Cursor, table: str, column: str) -> bool:
    """检查列是否存在"""
    cursor.execute(f"PRAGMA table_info({table})")
    columns = [row[1] for row in cursor.fetchall()]
    return column in columns


def migrate_database():
    """执行数据库迁移"""
    db_path = get_db_path()
    
    if not Path(db_path).exists():
        logger.error(f"数据库文件不存在: {db_path}")
        logger.info("请先运行 python scripts/init_db.py 初始化数据库")
        return False
    
    logger.info(f"数据库路径: {db_path}")
    logger.info("=" * 60)
    logger.info("开始数据库迁移...")
    logger.info("=" * 60)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        columns_to_add = [
            ("permission_level", "VARCHAR(20) DEFAULT 'INTERNAL'"),
            ("departments", "JSON"),
            ("access_roles", "JSON"),
        ]
        
        added_count = 0
        
        for column_name, column_type in columns_to_add:
            if check_column_exists(cursor, "documents", column_name):
                logger.info(f"列 '{column_name}' 已存在，跳过")
                continue
            
            try:
                sql = f"ALTER TABLE documents ADD COLUMN {column_name} {column_type}"
                cursor.execute(sql)
                conn.commit()
                logger.success(f"已添加列: {column_name}")
                added_count += 1
            except sqlite3.OperationalError as e:
                if "duplicate column name" in str(e).lower():
                    logger.info(f"列 '{column_name}' 已存在，跳过")
                else:
                    raise
        
        if added_count > 0:
            cursor.execute("""
                UPDATE documents 
                SET permission_level = 'INTERNAL' 
                WHERE permission_level IS NULL
            """)
            conn.commit()
            logger.info(f"已更新 {cursor.rowcount} 条记录的默认权限级别")
        
        logger.info("=" * 60)
        logger.success(f"迁移完成！共添加 {added_count} 个新列")
        logger.info("=" * 60)
        
        cursor.execute("PRAGMA table_info(documents)")
        logger.info("当前 documents 表结构:")
        for row in cursor.fetchall():
            logger.info(f"  {row[1]}: {row[2]}")
        
        return True
        
    except Exception as e:
        logger.error(f"迁移失败: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="数据库迁移 - 添加文档权限字段")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅检查，不执行迁移"
    )
    
    args = parser.parse_args()
    
    if args.dry_run:
        db_path = get_db_path()
        logger.info(f"数据库路径: {db_path}")
        
        if Path(db_path).exists():
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            logger.info("当前 documents 表结构:")
            cursor.execute("PRAGMA table_info(documents)")
            for row in cursor.fetchall():
                logger.info(f"  {row[1]}: {row[2]}")
            
            logger.info("")
            logger.info("需要添加的列:")
            for col in ["permission_level", "departments", "access_roles"]:
                exists = check_column_exists(cursor, "documents", col)
                status = "已存在" if exists else "缺失"
                logger.info(f"  {col}: {status}")
            
            conn.close()
        else:
            logger.warning("数据库文件不存在")
    else:
        success = migrate_database()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
