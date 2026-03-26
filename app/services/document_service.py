from typing import List, Dict, Any, Optional
import os
import uuid
import hashlib
import asyncio
import json
from pathlib import Path
from datetime import datetime
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.embedding import get_embedding_model
from app.core.vectorstore import get_vectorstore
from app.core.keyword_search import get_keyword_searcher
from app.utils.text_splitter import get_hierarchical_splitter
from app.database.models import User, Document
from app.models.permission import DocumentPermissionLevel, DocumentAccessAction
from app.services.permission_service import PermissionService


class DocumentService:
    def __init__(self, db: Optional[AsyncSession] = None):
        self.embedding_model = get_embedding_model()
        self.vectorstore = get_vectorstore()
        self.keyword_searcher = get_keyword_searcher()
        self.splitter = get_hierarchical_splitter()
        self.upload_dir = Path("uploads")
        self.upload_dir.mkdir(exist_ok=True)
        self._file_hashes: Dict[str, str] = {}
        self.db = db
        self.permission_service = PermissionService(db) if db else None
    
    async def _compute_file_hash(self, file_path: str) -> str:
        def _sync_compute_hash(path: str) -> str:
            hasher = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        
        return await asyncio.to_thread(_sync_compute_hash, file_path)
    
    async def _check_duplicate_by_name_in_db(self, filename: str, user_id: int) -> bool:
        if not self.db:
            return False
        try:
            from sqlalchemy import select
            result = await self.db.execute(
                select(Document).where(
                    Document.filename == filename,
                    Document.owner_id == user_id
                )
            )
            doc = result.scalar_one_or_none()
            return doc is not None
        except Exception as e:
            logger.error(f"数据库文件名重复检查失败: {e}")
            return False
    
    async def _check_duplicate_by_content(self, file_path: str) -> Optional[str]:
        file_hash = await self._compute_file_hash(file_path)

        if file_hash in self._file_hashes:
            return self._file_hashes[file_hash]

        return None
    
    async def _check_duplicate_in_db(self, file_hash: str, user_id: int) -> bool:
        if not self.db:
            logger.debug("数据库会话不可用，跳过数据库重复检查")
            return False
        try:
            from sqlalchemy import select
            logger.debug(f"检查数据库重复: file_hash={file_hash[:16]}..., user_id={user_id}")
            result = await self.db.execute(
                select(Document).where(
                    Document.content_hash == file_hash,
                    Document.owner_id == user_id
                )
            )
            doc = result.scalar_one_or_none()
            if doc:
                logger.info(f"发现重复文档: ID={doc.id}, filename={doc.filename}")
            return doc is not None
        except Exception as e:
            logger.error(f"数据库重复检查失败: {e}")
            return False
    
    async def check_duplicate(
        self,
        file_path: str,
        filename: str,
        user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        logger.info(f"开始重复检查: filename={filename}, user_id={user_id}, db={self.db is not None}")
        
        file_hash = await self._compute_file_hash(file_path)
        logger.info(f"计算文件哈希: {file_hash[:32]}...")
        
        name_exists = False
        if user_id and self.db:
            name_exists = await self._check_duplicate_by_name_in_db(filename, user_id)
            logger.debug(f"数据库文件名重复检查结果: {name_exists}")
        
        content_duplicate = file_hash in self._file_hashes
        logger.debug(f"内存哈希重复检查结果: {content_duplicate}")
        
        db_duplicate = False
        if user_id and self.db:
            db_duplicate = await self._check_duplicate_in_db(file_hash, user_id)
            logger.info(f"数据库内容重复检查结果: {db_duplicate}")
        
        if name_exists or content_duplicate or db_duplicate:
            logger.warning(f"发现重复文档: name_exists={name_exists}, content_duplicate={content_duplicate}, db_duplicate={db_duplicate}")
            return {
                "is_duplicate": True,
                "reason": "database" if db_duplicate else ("filename" if name_exists else "content"),
                "message": "该文档已存在于数据库中，请勿重复提交！"
            }
        
        logger.info("重复检查通过，文档不重复")
        return {
            "is_duplicate": False,
            "reason": None,
            "message": None
        }
    
    async def process_document(
        self,
        file_path: str,
        filename: str,
        user: User,
        document_id: Optional[str] = None,
        skip_duplicate_check: bool = False,
        permission_level: DocumentPermissionLevel = DocumentPermissionLevel.INTERNAL,
        departments: Optional[List[str]] = None,
        access_roles: Optional[List[str]] = None,
        project_id: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        try:
            if not skip_duplicate_check:
                duplicate_check = await self.check_duplicate(file_path, filename, user.id)
                if duplicate_check["is_duplicate"]:
                    return {
                        "status": "duplicate",
                        "message": duplicate_check["message"],
                        "reason": duplicate_check["reason"]
                    }
            
            document_id = document_id or str(uuid.uuid4())
            
            logger.info(f"开始处理文档: {filename} (ID: {document_id})")
            
            logger.info(f"正在提取文档内容: {filename}")
            content = await self._extract_content(file_path)
            logger.info(f"文档内容提取完成，长度: {len(content) if content else 0}")
            
            if not content or not content.strip():
                return {
                    "status": "error",
                    "message": "文档内容为空，无法处理"
                }
            
            documents = [{
                "content": content,
                "source": filename,
                "document_id": document_id
            }]
            
            logger.info(f"正在切分文档: {filename}")
            parent_docs, child_docs = self.splitter.split_documents(documents)
            logger.info(f"文档切分完成: {len(parent_docs)} 父块, {len(child_docs)} 子块")
            
            if not child_docs:
                return {
                    "status": "error",
                    "message": "文档切分失败，未生成任何文档块"
                }
            
            logger.info(f"正在生成向量嵌入: {filename}")
            child_contents = [doc["content"] for doc in child_docs]
            
            # 在线程池中执行同步的 embedding 编码，避免阻塞事件循环
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                None,
                self.embedding_model.encode,
                child_contents
            )
            logger.info(f"向量嵌入生成完成: {len(embeddings)} 个向量")
            
            payloads = []
            for doc in child_docs:
                payload = {
                    "content": doc["content"],
                    "source": doc.get("metadata", {}).get("source", ""),
                    "document_id": doc.get("metadata", {}).get("document_id", ""),
                    "parent_id": doc.get("parent_id", ""),
                    "parent_content": doc.get("parent_content", ""),
                    "is_parent": doc.get("is_parent", False),
                    "permission_level": permission_level.value if permission_level else None,
                    "department": departments[0] if departments and len(departments) > 0 else None,
                    "metadata": doc.get("metadata", {})
                }
                payloads.append(payload)
            
            logger.info(f"正在存储向量: {filename}")
            
            # 在线程池中执行向量存储，避免阻塞
            ids = await loop.run_in_executor(
                None,
                self.vectorstore.upsert_vectors,
                embeddings.tolist(),
                payloads
            )
            logger.info(f"向量存储完成: {len(ids)} 个向量ID")
            
            for i, doc in enumerate(child_docs):
                doc["id"] = ids[i]
            
            logger.info(f"正在建立关键词索引: {filename}")
            
            # 在线程池中执行关键词索引，避免阻塞
            await loop.run_in_executor(
                None,
                self.keyword_searcher.index_documents,
                child_docs
            )
            logger.info(f"关键词索引建立完成")
            
            file_hash = await self._compute_file_hash(file_path)
            self._file_hashes[file_hash] = document_id
            
            # 保存文档到数据库
            if self.db:
                try:
                    from pathlib import Path
                    
                    doc_id = None
                    if document_id and document_id.isdigit():
                        try:
                            doc_id = int(document_id)
                        except (ValueError, TypeError):
                            doc_id = None
                    
                    doc = Document(
                        id=doc_id,
                        owner_id=user.id,
                        filename=filename,
                        file_path=str(file_path),
                        file_type=Path(filename).suffix.lower().lstrip('.') or 'unknown',
                        file_size_bytes=os.path.getsize(file_path),
                        content_hash=file_hash,
                        chunk_count=len(child_docs),
                        status="processed",
                        permission_level=permission_level,
                        departments=departments,
                        access_roles=access_roles,
                        project_id=project_id,
                        tags=tags
                    )
                    self.db.add(doc)
                    await self.db.commit()
                    await self.db.refresh(doc)
                    document_id = str(doc.id)
                    logger.info(f"文档元数据保存到数据库: ID={document_id}")
                except Exception as e:
                    logger.error(f"保存文档到数据库失败: {e}")
                    if "UNIQUE constraint" in str(e) or "IntegrityError" in str(e):
                        return {
                            "status": "duplicate",
                            "message": "该文档已存在于数据库中，请勿重复提交！",
                            "reason": "database"
                        }
                    raise
            
            result = {
                "document_id": document_id,
                "filename": filename,
                "file_size": os.path.getsize(file_path),
                "chunk_count": len(child_docs),
                "parent_chunk_count": len(parent_docs),
                "status": "processed",
                "tags": tags,
                "created_at": datetime.now().isoformat()
            }
            
            logger.info(f"文档处理完成: {filename}, 生成 {len(child_docs)} 个子块")
            
            return result
            
        except Exception as e:
            logger.error(f"文档处理失败: {filename}, 错误: {e}")
            import traceback
            traceback.print_exc()
            return {
                "status": "error",
                "message": f"文档处理失败: {str(e)}"
            }
    
    async def _extract_content(self, file_path: str) -> str:
        ext = Path(file_path).suffix.lower()
        
        if ext == ".pdf":
            return await self._extract_pdf(file_path)
        elif ext in [".docx", ".doc"]:
            return await self._extract_docx(file_path)
        elif ext == ".txt":
            return await self._extract_txt(file_path)
        elif ext in [".md", ".markdown"]:
            return await self._extract_txt(file_path)
        else:
            return await self._extract_txt(file_path)
    
    async def _extract_pdf(self, file_path: str) -> str:
        import fitz
        doc = fitz.open(file_path)
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        return "\n\n".join(text_parts)
    
    async def _extract_docx(self, file_path: str) -> str:
        from docx import Document
        doc = Document(file_path)
        
        text_parts = []
        
        # 提取段落文本
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text.strip())
        
        # 提取表格内容
        for table in doc.tables:
            table_text = []
            for row in table.rows:
                row_text = []
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text:
                        row_text.append(cell_text)
                if row_text:
                    table_text.append(" | ".join(row_text))
            
            if table_text:
                text_parts.append("\n[表格内容]\n" + "\n".join(table_text) + "\n[表格结束]")
        
        return "\n\n".join(text_parts)
    
    async def _extract_txt(self, file_path: str) -> str:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    
    async def delete_document(
        self,
        document_id: str,
        user: User,
        confirm: bool = False
    ) -> Dict[str, Any]:
        """
        删除文档（支持分级权限和二次确认）
        
        删除权限规则：
        - P3: 只能删除自己上传的文档
        - P4: 可以删除本部门文档
        - Admin/SuperAdmin: 可以删除所有文档
        
        二次确认规则：
        - 机密文档：需要confirm=True
        - 绝密文档：需要另一个管理员确认（通过DocumentDeleteConfirmation）
        
        Args:
            document_id: 文档ID
            user: 用户对象
            confirm: 机密文档确认删除
            
        Returns:
            删除结果
        """
        try:
            if not document_id or document_id == "undefined" or document_id == "null":
                return {
                    "success": False,
                    "message": "无效的文档ID"
                }
            
            try:
                doc_id_int = int(document_id)
            except (ValueError, TypeError):
                return {
                    "success": False,
                    "message": f"无效的文档ID格式: {document_id}"
                }
            
            document = None
            
            if self.permission_service and self.db:
                from sqlalchemy import select, delete
                from app.database.models import DocumentAccessLog
                result = await self.db.execute(select(Document).where(Document.id == doc_id_int))
                document = result.scalars().first()
                
                if not document:
                    return {
                        "success": False,
                        "message": "文档不存在"
                    }
                
                # 检查删除权限
                can_delete, reason = await self.permission_service.check_delete_permission(user, document)
                
                if not can_delete:
                    await self.permission_service.log_document_access(
                        user,
                        document,
                        DocumentAccessAction.DELETE,
                        False,
                        f"权限不足: {reason}"
                    )
                    return {
                        "success": False,
                        "message": f"权限不足: {reason}",
                        "reason": reason
                    }
                
                # 机密文档需要确认
                if document.permission_level == DocumentPermissionLevel.CONFIDENTIAL and not confirm:
                    return {
                        "success": False,
                        "require_confirmation": True,
                        "message": "此文档为机密级别，确认删除？"
                    }
                
                # 绝密文档需要确认
                if document.permission_level == DocumentPermissionLevel.SECRET and not confirm:
                    return {
                        "success": False,
                        "require_confirmation": True,
                        "message": "此文档为绝密级别，确认删除？此操作不可撤销！"
                    }
                
                await self.permission_service.log_document_access(
                    user,
                    document,
                    DocumentAccessAction.DELETE,
                    True
                )
            
            self.vectorstore.delete_by_document_id(document_id)
            logger.info(f"删除向量存储中的文档: {document_id}")
            
            if document and self.db:
                from app.database.models import DocumentAccessLog, DocumentDeleteConfirmation
                await self.db.execute(
                    delete(DocumentAccessLog).where(DocumentAccessLog.document_id == document.id)
                )
                logger.info(f"删除文档访问日志: document_id={document.id}")

                await self.db.execute(
                    delete(DocumentDeleteConfirmation).where(DocumentDeleteConfirmation.document_id == document.id)
                )
                logger.info(f"删除文档删除确认记录: document_id={document.id}")

                await self.db.delete(document)
                await self.db.commit()
                logger.info(f"删除数据库中的文档记录: {document_id}")
            
            return {
                "success": True,
                "message": "文档删除成功"
            }
        except Exception as e:
            logger.error(f"删除文档失败: {e}")
            if self.db:
                await self.db.rollback()
            return {
                "success": False,
                "message": f"删除文档失败: {str(e)}"
            }
    
    async def get_document_chunks(
        self,
        document_id: str
    ) -> List[Dict[str, Any]]:
        return []
    
    async def list_documents(
        self,
        user: User,
        tags: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        获取文档列表（默认返回空列表，需要通过搜索获取文档）
        
        Args:
            user: 用户对象
            tags: 标签筛选
            
        Returns:
            空列表（需要通过search_documents搜索）
        """
        return []
    
    async def search_documents(
        self,
        user: User,
        query_text: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        搜索文档（基于用户权限自动过滤）
        
        后端自动根据用户信息控制检索范围：
        - 获取用户的权限级别和所在部门
        - 根据用户权限自动过滤可见文档
        
        Args:
            user: 用户对象（自动获取权限级别和部门）
            query_text: 搜索关键词
            tags: 标签筛选
            
        Returns:
            搜索结果文档列表
        """
        try:
            if self.permission_service:
                db_documents = await self.permission_service.search_documents(
                    user=user,
                    query_text=query_text,
                    tags=tags
                )
                
                documents = []
                for doc in db_documents:
                    tags_list = self._ensure_list(doc.tags)
                    departments_list = self._ensure_list(doc.departments)
                    access_roles_list = self._ensure_list(doc.access_roles)
                    
                    documents.append({
                        "id": str(doc.id),
                        "filename": doc.filename,
                        "file_type": doc.file_type,
                        "file_size": doc.file_size_bytes,
                        "chunk_count": doc.chunk_count,
                        "status": doc.status,
                        "permission_level": doc.permission_level.value,
                        "departments": departments_list,
                        "access_roles": access_roles_list,
                        "project_id": doc.project_id,
                        "tags": tags_list,
                        "owner_id": doc.owner_id,
                        "created_at": doc.created_at.isoformat(),
                        "updated_at": doc.updated_at.isoformat()
                    })
                return documents
            else:
                return []
        except Exception as e:
            logger.error(f"搜索文档失败: {e}")
            return []
    
    def _ensure_list(self, value: Any) -> List[str]:
        """
        确保值为列表类型
        
        处理数据库中可能存储的各种格式：
        - None -> []
        - "字符串" -> ["字符串"]
        - "逗号,分隔,字符串" -> ["逗号", "分隔", "字符串"]
        - ["已", "是", "列表"] -> ["已", "是", "列表"]
        - JSON字符串 '["a", "b"]' -> ["a", "b"]
        """
        if value is None:
            return []
        
        if isinstance(value, list):
            return value
        
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return []
            
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return parsed
                elif isinstance(parsed, str):
                    return [parsed]
                return [str(parsed)]
            except (json.JSONDecodeError, TypeError):
                if ',' in value:
                    return [item.strip() for item in value.split(',') if item.strip()]
                return [value]
        
        return [str(value)]
    
    async def update_document(
        self,
        document_id: str,
        update_data: Dict[str, Any],
        user: User
    ) -> Dict[str, Any]:
        try:
            from sqlalchemy import select
            
            # 查找文档
            try:
                doc_id_int = int(document_id)
            except (ValueError, TypeError):
                return {
                    "success": False,
                    "message": "无效的文档ID格式"
                }
            
            result = await self.db.execute(select(Document).where(Document.id == doc_id_int))
            document = result.scalars().first()
            
            if not document:
                return {
                    "success": False,
                    "message": "文档不存在"
                }
            
            # 检查权限
            if self.permission_service:
                has_access = await self.permission_service.check_document_access(
                    user,
                    document,
                    DocumentAccessAction.EDIT
                )
                
                if not has_access:
                    return {
                        "success": False,
                        "message": "权限不足，无法更新文档"
                    }
            
            # 验证安全等级
            if "permission_level" in update_data:
                perm_level_str = update_data["permission_level"].strip().lower()
                try:
                    from app.models.permission import DocumentPermissionLevel
                    perm_level = DocumentPermissionLevel(perm_level_str)
                    update_data["permission_level"] = perm_level
                except ValueError:
                    return {
                        "success": False,
                        "message": f"无效的安全等级: {update_data['permission_level']}"
                    }
                
                # 非公开文档必须指定部门和角色（绝密文档除外）
                if perm_level != DocumentPermissionLevel.PUBLIC and perm_level != DocumentPermissionLevel.SECRET:
                    departments = update_data.get("departments") if "departments" in update_data else document.departments
                    access_roles = update_data.get("access_roles") if "access_roles" in update_data else document.access_roles

                    if not departments or (isinstance(departments, list) and len(departments) == 0):
                        return {
                            "success": False,
                            "message": "非公开文档必须指定所属部门"
                        }

                    if not access_roles or (isinstance(access_roles, list) and len(access_roles) == 0):
                        return {
                            "success": False,
                            "message": "非公开文档必须指定访问角色"
                        }
            
            # 更新文档字段
            for key, value in update_data.items():
                if hasattr(document, key):
                    setattr(document, key, value)
            
            await self.db.commit()
            await self.db.refresh(document)
            
            return {
                "success": True,
                "message": "文档更新成功"
            }
        except Exception as e:
            logger.error(f"更新文档失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "message": f"更新文档失败: {str(e)}"
            }
    
    async def update_document_tags(
        self,
        document_id: str,
        tags: Optional[List[str]],
        user: User
    ) -> Dict[str, Any]:
        try:
            from sqlalchemy import select
            
            # 查找文档
            result = await self.db.execute(select(Document).where(Document.id == document_id))
            document = result.scalars().first()
            
            if not document:
                return {
                    "success": False,
                    "message": "文档不存在"
                }
            
            # 检查权限
            if self.permission_service:
                has_access = await self.permission_service.check_document_access(
                    user,
                    document,
                    DocumentAccessAction.EDIT
                )
                
                if not has_access:
                    return {
                        "success": False,
                        "message": "权限不足，无法更新文档标签"
                    }
            
            # 更新标签
            document.tags = tags
            await self.db.commit()
            await self.db.refresh(document)
            
            return {
                "success": True,
                "message": "标签更新成功",
                "document": {
                    "id": str(document.id),
                    "filename": document.filename,
                    "tags": document.tags,
                    "updated_at": document.updated_at.isoformat()
                }
            }
        except Exception as e:
            logger.error(f"更新文档标签失败: {e}")
            return {
                "success": False,
                "message": f"更新文档标签失败: {str(e)}"
            }
    
    async def get_all_tags(self) -> List[str]:
        """
        获取系统中所有已使用的标签列表
        
        Returns:
            标签列表
        """
        try:
            from sqlalchemy import select, func
            
            result = await self.db.execute(
                select(Document.tags).where(Document.tags.isnot(None))
            )
            
            all_tags = set()
            for row in result.scalars().all():
                if row:
                    tags_list = self._ensure_list(row)
                    all_tags.update(tags_list)
            
            return sorted(list(all_tags))
        except Exception as e:
            logger.error(f"获取标签列表失败: {e}")
            return []
    
    async def get_document_content(
        self,
        document_id: str,
        user: User,
        max_length: int = 10000
    ) -> Optional[Dict[str, Any]]:
        try:
            from sqlalchemy import select
            
            if not document_id or document_id == "undefined" or document_id == "null":
                return None
            
            try:
                doc_id_int = int(document_id)
            except (ValueError, TypeError):
                return None
            
            result = await self.db.execute(select(Document).where(Document.id == doc_id_int))
            document = result.scalars().first()
            
            if not document:
                return None
            
            if self.permission_service:
                has_access = await self.permission_service.check_document_access(
                    user,
                    document,
                    DocumentAccessAction.VIEW
                )
                
                if not has_access:
                    return None
            
            file_path = Path(document.file_path)
            if not file_path.exists():
                return None
            
            content = await self._extract_content(str(file_path))
            if len(content) > max_length:
                content = content[:max_length] + "\n\n[内容过长，已截断...]"
            
            return {
                "id": str(document.id),
                "filename": document.filename,
                "content": content,
                "truncated": len(content) > max_length
            }
        except Exception as e:
            logger.error(f"获取文档内容失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def get_document_by_id(
        self,
        document_id: str,
        user: User
    ) -> Optional[Dict[str, Any]]:
        try:
            from sqlalchemy import select
            
            if not document_id or document_id == "undefined" or document_id == "null":
                return None
            
            try:
                doc_id_int = int(document_id)
            except (ValueError, TypeError):
                return None
            
            result = await self.db.execute(select(Document).where(Document.id == doc_id_int))
            document = result.scalars().first()
            
            if not document:
                return None
            
            if self.permission_service:
                has_access = await self.permission_service.check_document_access(
                    user,
                    document,
                    DocumentAccessAction.VIEW
                )
                
                if not has_access:
                    return None
            
            tags_list = self._ensure_list(document.tags)
            departments_list = self._ensure_list(document.departments)
            access_roles_list = self._ensure_list(document.access_roles)
            
            return {
                "id": str(document.id),
                "filename": document.filename,
                "file_type": document.file_type,
                "file_size": document.file_size_bytes,
                "chunk_count": document.chunk_count,
                "status": document.status,
                "permission_level": document.permission_level.value,
                "departments": departments_list,
                "access_roles": access_roles_list,
                "project_id": document.project_id,
                "tags": tags_list,
                "owner_id": document.owner_id,
                "created_at": document.created_at.isoformat(),
                "updated_at": document.updated_at.isoformat()
            }
        except Exception as e:
            logger.error(f"获取文档详情失败: {e}")
            return None


_document_service: Dict[Optional[AsyncSession], DocumentService] = {}


def get_document_service(db: Optional[AsyncSession] = None) -> DocumentService:
    global _document_service
    if db not in _document_service:
        _document_service[db] = DocumentService(db)
    return _document_service[db]
