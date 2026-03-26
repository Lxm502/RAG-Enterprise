"""
文档管理API路由

提供文档相关的API接口，包括：
- 文档上传（P3及以上）
- 文档处理
- 文档搜索（P3及以上）
- 文档删除（分级权限）
- 文档标签管理
- 访问角色管理
"""
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query
from typing import List, Optional
from pydantic import BaseModel
import uuid
import os
from pathlib import Path
from datetime import datetime
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import DocumentResponse, DocumentListResponse
from app.services.document_service import get_document_service
from app.config import settings
from app.database import get_db
from app.database.models import User
from app.middleware.auth import get_current_active_user
from app.middleware.permissions import (
    require_permission,
    require_permission_level,
    check_permission,
    PermissionDeniedError,
)
from app.models.permission import Permission, PermissionLevel, DocumentPermissionLevel

router = APIRouter(prefix="/documents", tags=["文档管理"])


class DocumentTagsUpdate(BaseModel):
    tags: Optional[List[str]] = None


class DocumentSearchRequest(BaseModel):
    query: Optional[str] = None
    tags: Optional[List[str]] = None


class TagsListResponse(BaseModel):
    tags: List[str]


class DepartmentListResponse(BaseModel):
    departments: List[str]
    user_department: Optional[str] = None


class AccessRolesResponse(BaseModel):
    access_roles: List[str]


class DeleteConfirmationResponse(BaseModel):
    id: int
    document_id: int
    document_name: str
    requested_by: str
    created_at: str
    status: str


UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    tags: str = Form(..., description="文档标签，多个标签用逗号分隔"),
    permission_level: str = Form(..., description="文档安全等级"),
    departments: Optional[str] = Form(None, description="所属部门列表，多个部门用逗号分隔"),
    access_roles: Optional[str] = Form(None, description="访问角色列表，多个角色用逗号分隔"),
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    上传文档（需要P3及以上权限）
    
    必填字段：
    - tags: 文档标签（至少一个）
    - permission_level: 文档安全等级
    - departments: 非公开文档必须指定所属部门
    - access_roles: 非公开文档必须指定访问角色
    
    Args:
        file: 上传的文件
        tags: 文档标签列表（必填，多个标签用逗号分隔）
        permission_level: 文档安全等级（必填）
        departments: 所属部门列表（公开等级时可选，多个部门用逗号分隔）
        access_roles: 访问角色列表（公开等级时可选，多个角色用逗号分隔）
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        文档响应
    """
    # 验证标签（必填）
    tags_list = [tag.strip() for tag in tags.split(',') if tag.strip()]
    
    if not tags_list:
        raise HTTPException(
            status_code=400,
            detail="标签为必填字段"
        )
    
    # 验证安全等级（必填）
    if not permission_level or not permission_level.strip():
        raise HTTPException(
            status_code=400,
            detail="安全等级为必填字段"
        )
    
    departments_list = [dept.strip() for dept in departments.split(',') if dept.strip()] if departments else None
    access_roles_list = [role.strip() for role in access_roles.split(',') if role.strip()] if access_roles else None
    
    permission_level_clean = permission_level.strip().lower()
    try:
        perm_level = DocumentPermissionLevel(permission_level_clean)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"无效的安全等级: {permission_level}，有效值: public, internal, confidential, secret"
        )
    
    # 非公开且非绝密文档必须指定所属部门
    if perm_level != DocumentPermissionLevel.PUBLIC and perm_level != DocumentPermissionLevel.SECRET and not departments_list:
        raise HTTPException(
            status_code=400,
            detail="非公开和非绝密文档必须指定所属部门"
        )

    # 非公开且非绝密文档必须指定访问角色
    if perm_level != DocumentPermissionLevel.PUBLIC and perm_level != DocumentPermissionLevel.SECRET and not access_roles_list:
        raise HTTPException(
            status_code=400,
            detail="非公开和非绝密文档必须指定访问角色"
        )
    
    logger.info(
        f"用户 {current_user.username} 上传文档: {file.filename} "
        f"(级别: {current_user.permission_level.value}, 安全等级: {permission_level}, "
        f"部门: {departments_list}, 访问角色: {access_roles_list}, 标签: {tags_list})"
    )
    
    document_service = get_document_service(db)
    
    document_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{document_id}_{file.filename}"
    
    content = await file.read()
    file_size = len(content)
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    result = await document_service.process_document(
        file_path=str(file_path),
        filename=file.filename,
        user=current_user,
        document_id=document_id,
        tags=tags,
        permission_level=perm_level,
        departments=departments,
        access_roles=access_roles
    )
    
    if result.get("status") == "duplicate":
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=409,
            detail=result.get("message", "该文档已存在于数据库中！")
        )
    
    if result.get("status") == "error":
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=400,
            detail=result.get("message", "文档处理失败")
        )
    
    return DocumentResponse(
        id=result.get("document_id", document_id),
        filename=file.filename,
        content_type=file.content_type,
        file_size=file_size,
        chunk_count=result.get("chunk_count", 0),
        created_at=result.get("created_at", datetime.now().isoformat()),
        status=result.get("status", "processed"),
        tags=tags_list,
        permission_level=permission_level,
        departments=departments_list,
        access_roles=access_roles_list
    )


@router.post("/check-duplicate")
async def check_duplicate(
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    检查文档是否重复（需要P3及以上权限）
    
    Args:
        file: 上传的文件
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        重复检查结果
    """
    logger.info(f"用户 {current_user.username} 检查文档重复: {file.filename}")
    
    document_service = get_document_service(db)
    
    temp_path = UPLOAD_DIR / f"temp_{uuid.uuid4()}_{file.filename}"
    content = await file.read()
    
    with open(temp_path, "wb") as f:
        f.write(content)
    
    try:
        result = await document_service.check_duplicate(
            file_path=str(temp_path),
            filename=file.filename,
            user_id=current_user.id
        )
        return result
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/process/{document_id}")
async def process_document(
    document_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    处理文档（需要P3及以上权限）
    
    Args:
        document_id: 文档ID
        file: 上传的文件
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        处理结果
    """
    logger.info(
        f"用户 {current_user.username} 处理文档: {document_id} - {file.filename}"
    )
    
    document_service = get_document_service(db)
    
    file_path = UPLOAD_DIR / f"{document_id}_{file.filename}"
    content = await file.read()
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    result = await document_service.process_document(
        file_path=str(file_path),
        filename=file.filename,
        document_id=document_id
    )
    
    if result.get("status") == "duplicate":
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=409,
            detail=result.get("message", "该文档已存在于数据库中！")
        )
    
    return result


@router.post("/search", response_model=DocumentListResponse)
async def search_documents(
    search_request: DocumentSearchRequest,
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    搜索文档（需要P3及以上权限，基于用户权限自动过滤）
    
    后端自动根据用户信息控制检索范围：
    - 获取用户的权限级别和所在部门
    - 根据用户权限自动过滤可见文档
    - P3: 本部门文档（公开+内部）+ 自己上传的文档 + 无部门限制的公开文档
    - P4+: 包含本部门机密文档
    - Admin+: 包含绝密文档
    
    Args:
        search_request: 搜索请求参数（仅包含关键词和标签）
        current_user: 当前用户（自动获取权限级别和部门）
        db: 数据库会话
        
    Returns:
        搜索结果文档列表
    """
    logger.info(
        f"用户 {current_user.username} (级别: {current_user.permission_level.value}, 部门: {current_user.department}) 搜索文档: "
        f"query={search_request.query}, tags={search_request.tags}"
    )
    
    document_service = get_document_service(db)
    documents = await document_service.search_documents(
        user=current_user,
        query_text=search_request.query,
        tags=search_request.tags
    )
    
    return DocumentListResponse(
        total=len(documents),
        documents=documents
    )


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    skip: int = 0,
    limit: int = 20,
    tags: Optional[List[str]] = Query(None),
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取文档列表（需要P3及以上权限）
    
    注意：默认返回空列表，请使用搜索接口获取文档
    
    Args:
        skip: 跳过数量
        limit: 限制数量
        tags: 可选的标签筛选列表
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        空列表（请使用搜索接口）
    """
    logger.info(
        f"用户 {current_user.username} 查询文档列表: "
        f"skip={skip}, limit={limit}, tags={tags}"
    )
    
    document_service = get_document_service(db)
    documents = await document_service.list_documents(user=current_user, tags=tags)
    
    return DocumentListResponse(
        total=len(documents),
        documents=documents[skip:skip+limit]
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取文档详情（需要P3及以上权限）
    
    Args:
        document_id: 文档ID
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        文档详情
    """
    logger.info(f"用户 {current_user.username} 查询文档: {document_id}")
    
    document_service = get_document_service(db)
    doc = await document_service.get_document_by_id(document_id, current_user)
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return DocumentResponse(
        id=doc["id"],
        filename=doc["filename"],
        file_size=doc["file_size"],
        chunk_count=doc["chunk_count"],
        created_at=doc["created_at"],
        status=doc["status"],
        tags=doc["tags"],
        permission_level=doc.get("permission_level"),
        departments=doc.get("departments"),
        access_roles=doc.get("access_roles")
    )


@router.get("/meta/departments", response_model=DepartmentListResponse)
async def get_departments(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    获取部门列表
    
    返回系统中所有部门列表和当前用户所在部门
    
    Args:
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        部门列表和用户部门
    """
    from app.services.permission_service import PermissionService
    
    departments = PermissionService.get_departments()
    
    logger.info(f"用户 {current_user.username} 获取部门列表: {departments}")
    
    return DepartmentListResponse(
        departments=departments,
        user_department=current_user.department
    )


@router.get("/meta/access-roles", response_model=AccessRolesResponse)
async def get_access_roles(
    current_user: User = Depends(get_current_active_user),
):
    """
    获取访问角色选项列表
    
    Returns:
        访问角色列表
    """
    from app.services.permission_service import PermissionService
    
    access_roles = PermissionService.get_access_roles()
    
    logger.info(f"用户 {current_user.username} 获取访问角色列表: {access_roles}")
    
    return AccessRolesResponse(access_roles=access_roles)


@router.get("/meta/tags", response_model=TagsListResponse)
async def get_tags(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    获取标签列表
    
    返回系统中所有已使用的标签列表
    
    Args:
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        标签列表
    """
    document_service = get_document_service(db)
    tags = await document_service.get_all_tags()
    
    logger.info(f"用户 {current_user.username} 获取标签列表: {tags}")
    
    return TagsListResponse(tags=tags)


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    confirm: bool = Query(False, description="机密或绝密文档确认删除"),
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    删除文档（分级权限）

    权限要求：
    - P3: 只能删除自己上传的文档
    - P4: 可以删除本部门文档
    - Admin/SuperAdmin: 可以删除所有文档

    二次确认：
    - 机密文档：需要confirm=True
    - 绝密文档：需要confirm=True（超级管理员删除时需再次确认）

    Args:
        document_id: 文档ID
        confirm: 机密或绝密文档确认删除
        current_user: 当前用户
        db: 数据库会话

    Returns:
        成功消息或确认请求
    """
    logger.info(f"用户 {current_user.username} 尝试删除文档: {document_id}")

    document_service = get_document_service(db)
    result = await document_service.delete_document(document_id, current_user, confirm)

    if result.get("success"):
        logger.info(f"用户 {current_user.username} 成功删除文档: {document_id}")
        return {"message": "文档删除成功", "success": True}
    else:
        if result.get("require_confirmation"):
            return {
                "success": False,
                "require_confirmation": True,
                "message": result.get("message", "此文档为机密或绝密级别，确认删除？此操作不可撤销！")
            }
        else:
            error_message = result.get("message", "删除文档失败")
            if "无效的文档ID" in error_message or "文档不存在" in error_message:
                status_code = 400
            elif "权限不足" in error_message:
                status_code = 403
            else:
                status_code = 500
            raise HTTPException(
                status_code=status_code,
                detail=error_message
            )


@router.post("/delete-confirm/{confirmation_id}")
async def confirm_delete_document(
    confirmation_id: int,
    current_user: User = Depends(require_permission_level(PermissionLevel.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """
    确认删除绝密文档（需要另一个管理员确认）
    
    Args:
        confirmation_id: 确认ID
        current_user: 当前用户（必须是另一个管理员）
        db: 数据库会话
        
    Returns:
        确认结果
    """
    from app.services.permission_service import PermissionService
    
    logger.info(f"管理员 {current_user.username} 确认删除文档: confirmation_id={confirmation_id}")
    
    permission_service = PermissionService(db)
    success, message = await permission_service.confirm_delete(confirmation_id, current_user)
    
    if not success:
        raise HTTPException(status_code=400, detail=message)
    
    confirmation = await db.execute(
        select(DocumentDeleteConfirmation).where(
            DocumentDeleteConfirmation.id == confirmation_id
        )
    )
    confirmation_obj = confirmation.scalar_one_or_none()
    
    if confirmation_obj:
        document_service = get_document_service(db)
        from sqlalchemy import select
        from app.database.models import Document, DocumentDeleteConfirmation
        
        doc_result = await db.execute(
            select(Document).where(Document.id == confirmation_obj.document_id)
        )
        document = doc_result.scalar_one_or_none()
        
        if document:
            await document_service.delete_document(str(document.id), current_user, confirm=True)
    
    return {"message": "文档删除已确认并执行", "success": True}


@router.get("/delete-confirmations/pending", response_model=List[DeleteConfirmationResponse])
async def get_pending_delete_confirmations(
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(require_permission_level(PermissionLevel.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取待处理的删除确认请求（管理员）
    
    Args:
        limit: 限制数量
        offset: 偏移量
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        待处理的确认请求列表
    """
    from app.services.permission_service import PermissionService
    from sqlalchemy import select
    from app.database.models import Document, DocumentDeleteConfirmation
    
    permission_service = PermissionService(db)
    confirmations = await permission_service.get_pending_delete_confirmations(limit, offset)
    
    result = []
    for conf in confirmations:
        doc_result = await db.execute(
            select(Document).where(Document.id == conf.document_id)
        )
        document = doc_result.scalar_one_or_none()
        
        user_result = await db.execute(
            select(User).where(User.id == conf.requested_by)
        )
        requester = user_result.scalar_one_or_none()
        
        result.append(DeleteConfirmationResponse(
            id=conf.id,
            document_id=conf.document_id,
            document_name=document.filename if document else "未知",
            requested_by=requester.username if requester else "未知",
            created_at=conf.created_at.isoformat(),
            status=conf.status
        ))
    
    return result


class DocumentContentResponse(BaseModel):
    id: str
    filename: str
    content: str
    truncated: bool = False


class DocumentUpdateRequest(BaseModel):
    tags: Optional[List[str]] = None
    departments: Optional[List[str]] = None
    access_roles: Optional[List[str]] = None
    permission_level: Optional[str] = None


@router.get("/{document_id}/content", response_model=DocumentContentResponse)
async def get_document_content(
    document_id: str,
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取文档内容预览（需要P3及以上权限）
    
    Args:
        document_id: 文档ID
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        文档内容响应
    """
    logger.info(f"用户 {current_user.username} 获取文档内容: {document_id}")
    
    document_service = get_document_service(db)
    result = await document_service.get_document_content(
        document_id=document_id,
        user=current_user,
        max_length=10000
    )
    
    if not result:
        raise HTTPException(status_code=404, detail="文档不存在或无权限访问")
    
    return DocumentContentResponse(**result)


@router.put("/{document_id}/tags", response_model=DocumentResponse)
async def update_document_tags(
    document_id: str,
    tags_update: DocumentTagsUpdate,
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    更新文档标签（需要P3及以上权限）
    
    Args:
        document_id: 文档ID
        tags_update: 标签更新请求
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        更新后的文档响应
    """
    logger.info(
        f"用户 {current_user.username} 更新文档标签: {document_id}, tags={tags_update.tags}"
    )
    
    document_service = get_document_service(db)
    result = await document_service.update_document_tags(
        document_id=document_id,
        tags=tags_update.tags,
        user=current_user
    )
    
    if not result.get("success"):
        raise HTTPException(
            status_code=400 if result.get("message") == "文档不存在" else 403,
            detail=result.get("message", "更新标签失败")
        )
    
    doc = await document_service.get_document_by_id(document_id, current_user)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    return DocumentResponse(
        id=doc["id"],
        filename=doc["filename"],
        file_size=doc["file_size"],
        chunk_count=doc["chunk_count"],
        created_at=doc["created_at"],
        status=doc["status"],
        tags=doc["tags"],
        permission_level=doc.get("permission_level"),
        departments=doc.get("departments"),
        access_roles=doc.get("access_roles")
    )


@router.put("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: str,
    update_request: DocumentUpdateRequest,
    current_user: User = Depends(require_permission_level(PermissionLevel.P3)),
    db: AsyncSession = Depends(get_db),
):
    """
    更新文档元数据（需要P3及以上权限）
    
    支持更新：
    - tags: 文档标签
    - departments: 所属部门
    - access_roles: 访问角色
    - permission_level: 安全等级
    
    Args:
        document_id: 文档ID
        update_request: 更新请求
        current_user: 当前用户
        db: 数据库会话
        
    Returns:
        更新后的文档响应
    """
    logger.info(
        f"用户 {current_user.username} 更新文档: {document_id}, "
        f"tags={update_request.tags}, "
        f"departments={update_request.departments}, "
        f"access_roles={update_request.access_roles}, "
        f"permission_level={update_request.permission_level}"
    )
    
    document_service = get_document_service(db)
    result = await document_service.update_document(
        document_id=document_id,
        update_data=update_request.dict(exclude_none=True),
        user=current_user
    )
    
    if not result.get("success"):
        raise HTTPException(
            status_code=400 if result.get("message") in ["文档不存在", "无效的安全等级", "非公开文档必须指定所属部门", "非公开文档必须指定访问角色"] else 403,
            detail=result.get("message", "更新文档失败")
        )
    
    doc = await document_service.get_document_by_id(document_id, current_user)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    return DocumentResponse(
        id=doc["id"],
        filename=doc["filename"],
        file_size=doc["file_size"],
        chunk_count=doc["chunk_count"],
        created_at=doc["created_at"],
        status=doc["status"],
        tags=doc["tags"],
        permission_level=doc.get("permission_level"),
        departments=doc.get("departments"),
        access_roles=doc.get("access_roles")
    )
