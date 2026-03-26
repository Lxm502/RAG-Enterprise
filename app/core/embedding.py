"""
Embedding模块 - 支持本地模型和API调用

配置切换说明:
=============

方式1: 使用本地模型 (推荐，保护隐私)
----------------------------------
在 .env 文件中设置:
    EMBEDDING_PROVIDER=local
    EMBEDDING_MODEL=BAAI/bge-m3
    EMBEDDING_DEVICE=cuda  # 或 cpu

方式2: 使用API调用
-----------------
在 .env 文件中设置:
    EMBEDDING_PROVIDER=api
    EMBEDDING_API_KEY=your_api_key
    EMBEDDING_API_BASE=https://api.openai.com/v1
    EMBEDDING_API_MODEL=text-embedding-v3

支持的API服务:
- OpenAI: https://api.openai.com/v1
- 阿里云: https://dashscope.aliyuncs.com/compatible-mode/v1
- 智谱AI: https://open.bigmodel.cn/api/paas/v4

注意:
- 本地模型加载失败时不会自动切换到API，需要手动修改配置
- 这是为了防止公司隐私数据意外上传到外部API
- 如需切换，请修改 .env 文件中的 EMBEDDING_PROVIDER 配置
"""
import os
os.environ['HF_HUB_DISABLE_SYMLINKS'] = '1'
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

from typing import List, Optional
import numpy as np
from loguru import logger
from typing import Dict
from app.config import settings


def get_device():
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            return "mps"
    except ImportError:
        pass
    return "cpu"


class BaseEmbedding:
    def encode(self, texts: List[str], **kwargs) -> np.ndarray:
        raise NotImplementedError
    
    def encode_single(self, text: str) -> np.ndarray:
        raise NotImplementedError
    
    @property
    def dimension(self) -> int:
        raise NotImplementedError


class LocalEmbedding(BaseEmbedding):
    def __init__(self):
        from sentence_transformers import SentenceTransformer
        from pathlib import Path
        from functools import lru_cache
        
        device = get_device()
        model_name_or_path = self._get_model_path()
        
        logger.info(f"加载本地Embedding模型: {model_name_or_path}, 设备: {device}")
        
        self._model = SentenceTransformer(
            model_name_or_path,
            trust_remote_code=True,
            device=device
        )
        
        if device == "cuda":
            try:
                import torch
                if torch.cuda.is_available():
                    self._model.half()
                    logger.info("已启用FP16混合精度加速")
            except Exception as e:
                logger.warning(f"无法启用混合精度: {e}")
        
        self._dimension = self._model.get_sentence_embedding_dimension()
        
        self._cache_enabled = settings.VECTOR_CACHE_ENABLED
        self._embedding_cache: Dict[str, np.ndarray] = {}
        self._cache_max_size = 1000
        
        logger.info(f"Embedding模型加载完成, 向量维度: {self._dimension}, 缓存: {'启用' if self._cache_enabled else '禁用'}")
    
    def _get_model_path(self) -> str:
        """获取模型路径（优先使用本地缓存）"""
        from pathlib import Path
        
        # 直接使用配置的 BGE_M3_MODEL_PATH 路径，它已经包含了完整的路径
        local_path = Path(settings.BGE_M3_MODEL_PATH)
        
        # 检查是否是一个完整的模型目录（包含 config.json）
        if local_path.exists() and (local_path / "config.json").exists():
            logger.info(f"使用本地模型: {local_path}")
            return str(local_path)
        
        # 如果不是，尝试查找 snapshots 目录
        snapshots_path = local_path / "snapshots"
        if snapshots_path.exists():
            snapshots = list(snapshots_path.iterdir())
            if snapshots:
                latest_snapshot = max(snapshots, key=lambda p: p.stat().st_mtime)
                if (latest_snapshot / "config.json").exists():
                    logger.info(f"使用本地缓存模型: {latest_snapshot}")
                    return str(latest_snapshot)
        
        # 尝试从 LOCAL_MODEL_BASE_PATH 查找
        hf_cache_path = Path(settings.LOCAL_MODEL_BASE_PATH) / "models--BAAI--bge-m3" / "snapshots"
        if hf_cache_path.exists():
            snapshots = list(hf_cache_path.iterdir())
            if snapshots:
                latest_snapshot = max(snapshots, key=lambda p: p.stat().st_mtime)
                if (latest_snapshot / "config.json").exists():
                    logger.info(f"使用HuggingFace缓存模型: {latest_snapshot}")
                    return str(latest_snapshot)
        
        # 如果本地不存在，使用模型名称从HuggingFace下载
        logger.info(f"本地缓存不存在，将从HuggingFace下载: {settings.EMBEDDING_MODEL}")
        return settings.EMBEDDING_MODEL
    
    def _get_cache_key(self, text: str) -> str:
        import hashlib
        return hashlib.md5(text.encode('utf-8')).hexdigest()
    
    def _get_from_cache(self, text: str) -> Optional[np.ndarray]:
        if not self._cache_enabled:
            return None
        cache_key = self._get_cache_key(text)
        return self._embedding_cache.get(cache_key)
    
    def _set_to_cache(self, text: str, embedding: np.ndarray):
        if not self._cache_enabled:
            return
        if len(self._embedding_cache) >= self._cache_max_size:
            keys_to_remove = list(self._embedding_cache.keys())[:self._cache_max_size // 4]
            for key in keys_to_remove:
                del self._embedding_cache[key]
        cache_key = self._get_cache_key(text)
        self._embedding_cache[cache_key] = embedding
    
    def encode(
        self, 
        texts: List[str], 
        batch_size: Optional[int] = None,
        show_progress_bar: bool = False
    ) -> np.ndarray:
        if batch_size is None:
            batch_size = settings.EMBEDDING_BATCH_SIZE
        
        if self._cache_enabled:
            cached_results = []
            uncached_texts = []
            uncached_indices = []
            
            for i, text in enumerate(texts):
                cached = self._get_from_cache(text)
                if cached is not None:
                    cached_results.append((i, cached))
                else:
                    uncached_texts.append(text)
                    uncached_indices.append(i)
            
            if uncached_texts:
                new_embeddings = self._model.encode(
                    uncached_texts,
                    batch_size=batch_size,
                    show_progress_bar=show_progress_bar,
                    normalize_embeddings=True
                )
                
                for idx, text in enumerate(uncached_texts):
                    self._set_to_cache(text, new_embeddings[idx])
                
                all_embeddings = [None] * len(texts)
                for i, emb in cached_results:
                    all_embeddings[i] = emb
                for idx, i in enumerate(uncached_indices):
                    all_embeddings[i] = new_embeddings[idx]
                
                return np.array(all_embeddings)
            else:
                return np.array([emb for _, emb in cached_results])
        
        embeddings = self._model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=show_progress_bar,
            normalize_embeddings=True
        )
        return embeddings
    
    def encode_single(self, text: str) -> np.ndarray:
        cached = self._get_from_cache(text)
        if cached is not None:
            return cached
        
        embedding = self._model.encode(
            text,
            normalize_embeddings=True
        )
        self._set_to_cache(text, embedding)
        return embedding
    
    @property
    def dimension(self) -> int:
        return self._dimension


class APIEmbedding(BaseEmbedding):
    def __init__(self):
        import httpx
        
        self.api_key = settings.EMBEDDING_API_KEY
        self.api_base = settings.EMBEDDING_API_BASE or "https://api.openai.com/v1"
        self.model = settings.EMBEDDING_API_MODEL
        self.client = httpx.AsyncClient(timeout=60.0)
        
        self._dimension = 1024
        logger.info(f"使用API Embedding服务: {self.api_base}, 模型: {self.model}")
        logger.warning("⚠️ 使用API Embedding服务，数据将发送到外部服务器，请注意隐私保护")
    
    async def encode_async(self, texts: List[str]) -> np.ndarray:
        response = await self.client.post(
            f"{self.api_base}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "input": texts,
                "model": self.model
            }
        )
        response.raise_for_status()
        data = response.json()
        
        embeddings = [item["embedding"] for item in data["data"]]
        return np.array(embeddings)
    
    def encode(
        self, 
        texts: List[str], 
        batch_size: Optional[int] = None,
        show_progress_bar: bool = False
    ) -> np.ndarray:
        import asyncio
        
        async def _encode():
            all_embeddings = []
            batch = batch_size or 32
            
            for i in range(0, len(texts), batch):
                batch_texts = texts[i:i + batch]
                embeddings = await self.encode_async(batch_texts)
                all_embeddings.append(embeddings)
            
            return np.vstack(all_embeddings) if len(all_embeddings) > 1 else all_embeddings[0]
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(_encode())
        finally:
            loop.close()
    
    def encode_single(self, text: str) -> np.ndarray:
        return self.encode([text])[0]
    
    @property
    def dimension(self) -> int:
        return self._dimension


class EmbeddingModel:
    _instance: Optional['EmbeddingModel'] = None
    _embedding: Optional[BaseEmbedding] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._embedding is None:
            self._load_model()
    
    def _load_model(self):
        provider = settings.EMBEDDING_PROVIDER.lower()
        
        if provider == "local":
            try:
                self._embedding = LocalEmbedding()
                logger.info("✅ 使用本地Embedding模型")
            except Exception as e:
                logger.error(f"❌ 本地Embedding模型加载失败: {e}")
                logger.error("=" * 60)
                logger.error("请检查以下问题:")
                logger.error("1. 模型是否已下载到本地缓存")
                logger.error("2. GPU/CPU 设备是否可用")
                logger.error("3. 依赖包是否正确安装 (sentence-transformers)")
                logger.error("")
                logger.error("如需切换到API模式，请修改 .env 文件:")
                logger.error("  EMBEDDING_PROVIDER=api")
                logger.error("  EMBEDDING_API_KEY=your_api_key")
                logger.error("=" * 60)
                raise RuntimeError(f"本地Embedding模型加载失败，请检查配置或手动切换到API模式。错误: {e}")
        elif provider == "api":
            if not settings.EMBEDDING_API_KEY:
                logger.error("❌ API模式需要设置 EMBEDDING_API_KEY")
                logger.error("请在 .env 文件中配置:")
                logger.error("  EMBEDDING_API_KEY=your_api_key")
                raise ValueError("API模式需要设置EMBEDDING_API_KEY")
            self._embedding = APIEmbedding()
        else:
            raise ValueError(f"不支持的Embedding提供商: {provider}，请使用 'local' 或 'api'")
    
    def encode(
        self, 
        texts: List[str], 
        batch_size: Optional[int] = None,
        show_progress_bar: bool = False
    ) -> np.ndarray:
        return self._embedding.encode(texts, batch_size, show_progress_bar)
    
    def encode_single(self, text: str) -> np.ndarray:
        return self._embedding.encode_single(text)
    
    def similarity(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        return float(np.dot(embedding1, embedding2))
    
    def batch_similarity(
        self, 
        query_embedding: np.ndarray, 
        doc_embeddings: np.ndarray
    ) -> np.ndarray:
        return np.dot(doc_embeddings, query_embedding)
    
    @property
    def dimension(self) -> int:
        return self._embedding.dimension


_embedding_model: Optional[EmbeddingModel] = None


def get_embedding_model() -> EmbeddingModel:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = EmbeddingModel()
    return _embedding_model
