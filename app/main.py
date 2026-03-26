import warnings
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from loguru import logger

# 抑制jieba的pkg_resources弃用警告
warnings.filterwarnings("ignore", category=DeprecationWarning, message="pkg_resources is deprecated")

from app.config import settings
from app.api.routes import health, documents, chat, retrieval, auth, users, query_log, settings as settings_routes
from app.database import init_database, db_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"LLM提供商: {settings.LLM_PROVIDER}")
    logger.info(f"Embedding模型: {settings.EMBEDDING_MODEL}")
    logger.info(f"Reranker模型: {settings.RERANKER_MODEL}")
    
    # 初始化数据库
    await init_database()
    logger.info("数据库初始化完成")
    
    # 启动日志队列处理器
    from app.utils.log_queue import get_log_queue
    log_queue = get_log_queue()
    await log_queue.start()
    logger.info("日志队列处理器已启动")
    
    yield
    
    # 停止日志队列处理器
    await log_queue.stop()
    logger.info("日志队列处理器已停止")
    
    logger.info("关闭应用")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## 企业级RAG系统

### 核心特性
- **Small-to-Big检索**: 小块精准匹配，大块完整上下文
- **混合检索**: 向量检索 + BM25关键词检索 + RRF融合
- **重排序**: BGE-Reranker精确相关性计算
- **综合打分**: 多维度评分机制
- **用户认证**: JWT令牌认证，支持多级权限管理

### 性能指标
- 检索延迟: 150-250ms
- 首Token延迟: 350-750ms
- 完整问答: 1.5-4秒

### API端点
- `/auth` - 用户认证（注册、登录、登出、权限查询）
- `/users` - 用户管理（需要管理员权限）
- `/documents` - 文档管理
- `/chat` - 对话问答
- `/retrieval` - 检索服务
- `/health` - 健康检查

### 权限级别
- **P1**: 基础用户，仅可查看公开内容
- **P2**: 普通用户，可使用基础检索功能
- **P3**: 高级用户，可使用高级检索和文档上传
- **P4**: 专业用户，可管理自己的文档和对话历史
- **Admin**: 管理员，可管理用户和系统配置
- **SuperAdmin**: 超级管理员，拥有所有权限
    """,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    logger.error(f"请求验证失败 - URL: {request.url}, 方法: {request.method}")
    logger.error(f"验证错误详情: {errors}")
    for error in errors:
        logger.error(f"  - 字段: {error.get('loc')}, 错误: {error.get('msg')}, 类型: {error.get('type')}")
    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(retrieval.router)
app.include_router(query_log.router)
app.include_router(settings_routes.router)


@app.get("/info")
async def info():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "llm_provider": settings.LLM_PROVIDER,
        "embedding_model": settings.EMBEDDING_MODEL,
        "reranker_model": settings.RERANKER_MODEL,
        "retrieval_config": {
            "vector_top_k": settings.RETRIEVAL_TOP_K,
            "rerank_top_k": settings.RERANK_TOP_K,
            "final_top_k": settings.FINAL_TOP_K,
            "score_threshold": settings.SCORE_THRESHOLD
        }
    }
