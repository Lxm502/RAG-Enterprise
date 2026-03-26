"""
配置模块 - 支持环境变量和.env文件

配置优先级（从高到低）：
1. 系统环境变量
2. .env 文件
3. 代码默认值

敏感信息（API密钥等）推荐使用系统环境变量设置：
    Windows PowerShell: $env:DASHSCOPE_API_KEY = "sk-xxxxx"
    Linux/Mac: export DASHSCOPE_API_KEY="sk-xxxxx"
"""
import os
from typing import Optional, Set
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator, model_validator
from loguru import logger


def get_device() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            return "mps"
    except ImportError:
        pass
    return "cpu"


AUTO_DEVICE = get_device()

SENSITIVE_FIELDS: Set[str] = {
    "QWEN_API_KEY", "DASHSCOPE_API_KEY",
    "DEEPSEEK_API_KEY", 
    "ZHIPU_API_KEY", "GLM_API_KEY",
    "OPENAI_API_KEY",
    "EMBEDDING_API_KEY",
    "RERANKER_API_KEY",
    "QDRANT_API_KEY",
    "REDIS_PASSWORD"
}


def mask_sensitive(value: Optional[str]) -> str:
    if not value:
        return "<未设置>"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True
    )
    
    APP_NAME: str = "RAG企业版"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8003
    
    LLM_PROVIDER: str = "qwen"
    
    DASHSCOPE_API_KEY: Optional[str] = None
    QWEN_API_KEY: Optional[str] = None
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    QWEN_MODEL: str = "qwen3.5-plus"
    
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    
    ZHIPU_API_KEY: Optional[str] = None
    GLM_API_KEY: Optional[str] = None
    ZHIPU_MODEL: str = "glm-4"
    
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o"
    
    EMBEDDING_PROVIDER: str = "local"
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DEVICE: str = AUTO_DEVICE
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_API_KEY: Optional[str] = None
    EMBEDDING_API_BASE: Optional[str] = None
    EMBEDDING_API_MODEL: str = "text-embedding-v3"
    
    RERANKER_PROVIDER: str = "local"
    RERANKER_MODEL: str = "BAAI/bge-reranker-base"
    RERANKER_DEVICE: str = AUTO_DEVICE
    RERANKER_API_KEY: Optional[str] = None
    RERANKER_API_BASE: Optional[str] = None
    RERANKER_API_MODEL: str = "BAAI/bge-reranker-base"
    
    # Qdrant向量数据库配置
    QDRANT_HOST: str = ":memory:"
    QDRANT_PORT: int = 6333
    QDRANT_GRPC_PORT: int = 6334
    QDRANT_COLLECTION: str = "rag_documents"
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_TIMEOUT: int = 30
    QDRANT_PREFER_GRPC: bool = False
    
    # Redis缓存配置
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None
    REDIS_DB: int = 0
    REDIS_MAX_MEMORY: str = "100mb"  # Redis最大内存限制
    REDIS_EVICTION_POLICY: str = "allkeys-lru"  # LRU淘汰策略
    
    # 向量缓存配置
    VECTOR_CACHE_ENABLED: bool = True
    VECTOR_CACHE_TTL: int = 1800  # 30分钟过期
    CACHE_KEY_PREFIX: str = "rag:cache"  # 缓存键前缀
    
    # 本地模型路径配置（使用跨平台路径）
    LOCAL_MODEL_BASE_PATH: str = os.path.expanduser("~/.cache/huggingface/hub")
    BGE_M3_MODEL_PATH: str = os.path.join(os.path.expanduser("~/.cache/huggingface/hub"), "models--BAAI--bge-m3")
    BGE_RERANKER_MODEL_PATH: str = os.path.join(os.path.expanduser("~/.cache/huggingface/model"), "models--BAAI--bge--reranker--base")

    # 本地LLM模型配置
    # 模型调用方式配置（管理员设置）
    USE_API_MODEL: bool = True  # True: 使用API模型, False: 使用本地模型
    
    LOCAL_LLM_ENABLED: bool = False  # 是否启用本地LLM（默认使用API）
    LOCAL_LLM_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"  # 本地模型名称或路径
    LOCAL_LLM_DEVICE: str = AUTO_DEVICE  # 运行设备：cuda/cpu/mps
    LOCAL_LLM_MAX_MEMORY: str = "8GB"  # GPU最大内存限制
    LOCAL_LLM_TORCH_DTYPE: str = "auto"  # 数据类型：auto/float16/bfloat16/float32
    
    RETRIEVAL_TOP_K: int = 20
    RERANK_TOP_K: int = 15
    FINAL_TOP_K: int = 5
    SCORE_THRESHOLD: float = 0.5
    
    CHILD_CHUNK_SIZE: int = 200
    CHILD_CHUNK_OVERLAP: int = 50
    PARENT_CHUNK_SIZE: int = 1000
    PARENT_CHUNK_OVERLAP: int = 200
    
    # JWT认证配置
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30  # access_token 30分钟过期
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7     # refresh_token 7天过期
    JWT_ISSUER: str = "rag-enterprise"     # JWT签发者
    JWT_AUDIENCE: str = "rag-enterprise-users"  # JWT受众

    # 登录安全配置
    MAX_LOGIN_ATTEMPTS: int = 5            # 最大登录失败次数
    LOGIN_LOCKOUT_MINUTES: int = 15        # 登录锁定时长（分钟）
    TOKEN_REFRESH_MIN_INTERVAL: int = 60   # 令牌刷新最小间隔（秒）

    # Redis配置（用于分布式环境下的黑名单和登录尝试管理）
    USE_REDIS_FOR_AUTH: bool = True       # 是否使用Redis存储认证相关数据
    
    @model_validator(mode="after")
    def resolve_api_key_aliases(self):
        if not self.DASHSCOPE_API_KEY and self.QWEN_API_KEY:
            self.DASHSCOPE_API_KEY = self.QWEN_API_KEY
        if not self.ZHIPU_API_KEY and self.GLM_API_KEY:
            self.ZHIPU_API_KEY = self.GLM_API_KEY
        return self
    
    @field_validator("LLM_PROVIDER")
    @classmethod
    def validate_llm_provider(cls, v: str) -> str:
        allowed = {"qwen", "deepseek", "zhipu", "openai"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"LLM_PROVIDER 必须是 {allowed} 之一，当前: {v}")
        return v_lower
    
    @field_validator("EMBEDDING_PROVIDER")
    @classmethod
    def validate_embedding_provider(cls, v: str) -> str:
        allowed = {"local", "api"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"EMBEDDING_PROVIDER 必须是 {allowed} 之一，当前: {v}")
        return v_lower
    
    @field_validator("RERANKER_PROVIDER")
    @classmethod
    def validate_reranker_provider(cls, v: str) -> str:
        allowed = {"local", "api"}
        v_lower = v.lower()
        if v_lower not in allowed:
            raise ValueError(f"RERANKER_PROVIDER 必须是 {allowed} 之一，当前: {v}")
        return v_lower
    
    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret_key(cls, v: str) -> str:
        """
        验证JWT密钥安全性
        
        生产环境（DEBUG=False）必须使用安全的密钥：
        - 不能是空值
        - 长度至少32字符
        - 不能是简单的重复字符
        """
        import os
        
        # 检查是否为空
        if not v:
            raise ValueError("JWT_SECRET_KEY必须通过环境变量设置！")
        
        # 检查密钥长度
        if len(v) < 32:
            if os.getenv("DEBUG", "true").lower() == "false":
                raise ValueError(
                    f"JWT_SECRET_KEY长度不足（当前{len(v)}字符），"
                    "生产环境至少需要32字符。"
                )
            else:
                logger.warning(
                    f"警告: JWT_SECRET_KEY长度不足（{len(v)}字符），"
                    "建议至少32字符。"
                )
        
        # 检查是否为简单重复字符
        if len(set(v)) < 8:
            if os.getenv("DEBUG", "true").lower() == "false":
                raise ValueError(
                    "JWT_SECRET_KEY过于简单（字符种类不足），"
                    "请使用更复杂的密钥。"
                )
            else:
                logger.warning(
                    "警告: JWT_SECRET_KEY过于简单，建议使用更复杂的密钥。"
                )
        
        return v
    
    def get_effective_api_key(self, provider: str) -> Optional[str]:
        key_mapping = {
            "qwen": self.DASHSCOPE_API_KEY or self.QWEN_API_KEY,
            "deepseek": self.DEEPSEEK_API_KEY,
            "zhipu": self.ZHIPU_API_KEY or self.GLM_API_KEY,
            "openai": self.OPENAI_API_KEY
        }
        return key_mapping.get(provider.lower())
    
    def log_config_summary(self):
        logger.info("=" * 60)
        logger.info(f"📋 {self.APP_NAME} v{self.APP_VERSION} 配置摘要")
        logger.info("=" * 60)
        logger.info(f"🔧 LLM提供商: {self.LLM_PROVIDER}")
        
        llm_key = self.get_effective_api_key(self.LLM_PROVIDER)
        key_status = "✅ 已配置" if llm_key else "❌ 未配置"
        logger.info(f"🔑 {self.LLM_PROVIDER.upper()} API密钥: {key_status}")
        
        logger.info(f"📊 Embedding: {self.EMBEDDING_PROVIDER} ({self.EMBEDDING_MODEL})")
        logger.info(f"🔄 Reranker: {self.RERANKER_PROVIDER} ({self.RERANKER_MODEL})")
        logger.info(f"💾 向量数据库: {self.QDRANT_HOST}")
        logger.info(f"🖥️ 设备: EMBEDDING={self.EMBEDDING_DEVICE}, RERANKER={self.RERANKER_DEVICE}")
        logger.info("=" * 60)
        
        if self.DEBUG:
            self._log_detailed_config()
    
    def _log_detailed_config(self):
        logger.debug("📋 详细配置:")
        for field_name, value in self.model_dump().items():
            if field_name in SENSITIVE_FIELDS:
                display_value = mask_sensitive(value)
            else:
                display_value = value
            logger.debug(f"  {field_name}: {display_value}")


settings = Settings()

settings.log_config_summary()
