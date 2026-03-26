from typing import Callable, Any
from fastapi import Request, Response
from app.services.sensitive_data_service import SensitiveDataService
from app.database import get_db
from app.models.user import UserRole


async def sensitive_data_middleware(request: Request, call_next: Callable[[Request], Any]) -> Response:
    """敏感数据处理中间件"""
    # 获取数据库会话
    db = next(get_db())
    
    # 获取用户信息
    user_id = getattr(request.state, "user_id", None)
    user_role = getattr(request.state, "user_role", UserRole.USER)
    ip_address = request.client.host if request.client else "unknown"
    
    # 处理请求体
    try:
        # 读取请求体
        body = await request.body()
        if body:
            # 尝试解析为字符串
            try:
                text = body.decode("utf-8")
                # 检测并处理敏感数据
                result = SensitiveDataService.process_sensitive_data(
                    db=db,
                    user_id=user_id or 0,
                    user_role=user_role,
                    text=text,
                    ip_address=ip_address
                )
                # 如果需要脱敏，更新请求体
                if not result["has_access"]:
                    # 这里可以根据需要修改请求体
                    # 注意：修改请求体需要特殊处理，这里仅做示例
                    pass
            except UnicodeDecodeError:
                # 非文本数据，跳过处理
                pass
    except Exception as e:
        # 处理异常，确保中间件不影响正常请求
        print(f"敏感数据处理中间件错误: {e}")
    
    # 继续处理请求
    response = await call_next(request)
    
    # 处理响应
    try:
        # 读取响应内容
        response_body = b""
        async for chunk in response.body_iterator:
            response_body += chunk
        
        # 尝试解析为字符串
        try:
            text = response_body.decode("utf-8")
            # 检测并处理敏感数据
            result = SensitiveDataService.process_sensitive_data(
                db=db,
                user_id=user_id or 0,
                user_role=user_role,
                text=text,
                ip_address=ip_address
            )
            # 如果需要脱敏，更新响应内容
            if not result["has_access"]:
                text = result["processed_text"]
                # 创建新的响应
                response = Response(
                    content=text,
                    status_code=response.status_code,
                    headers=dict(response.headers)
                )
        except UnicodeDecodeError:
            # 非文本数据，跳过处理
            pass
    except Exception as e:
        # 处理异常，确保中间件不影响正常响应
        print(f"敏感数据处理中间件响应处理错误: {e}")
    
    return response


def get_sensitive_data_middleware():
    """获取敏感数据中间件"""
    return sensitive_data_middleware
