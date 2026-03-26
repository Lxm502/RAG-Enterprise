"""
Reranker模块 - 支持本地模型和API调用

配置切换说明:
=============

方式1: 使用本地模型 (推荐，保护隐私)
----------------------------------
在 .env 文件中设置:
    RERANKER_PROVIDER=local
    RERANKER_MODEL=BAAI/bge-reranker-large
    RERANKER_DEVICE=cuda  # 或 cpu

方式2: 使用API调用
-----------------
在 .env 文件中设置:
    RERANKER_PROVIDER=api
    RERANKER_API_KEY=your_api_key
    RERANKER_API_BASE=https://api.jina.ai/v1
    RERANKER_API_MODEL=jina-reranker-v2-base-multilingual
"""
import os
os.environ['HF_HUB_DISABLE_SYMLINKS'] = '1'
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

from typing import List, Tuple, Optional
from loguru import logger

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


class BaseReranker:
    def rerank(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        raise NotImplementedError
    
    def rerank_with_metadata(
        self,
        query: str,
        documents: List[dict],
        top_k: Optional[int] = None,
        content_key: str = "content"
    ) -> List[dict]:
        if not documents:
            return []
        
        contents = [doc.get(content_key, "") for doc in documents]
        scored_indices = self.rerank(query, contents, top_k)
        
        reranked_docs = []
        for idx, score in scored_indices:
            doc = documents[idx].copy()
            doc["rerank_score"] = float(score)
            reranked_docs.append(doc)
        
        return reranked_docs


class LocalReranker(BaseReranker):
    def __init__(self):
        from pathlib import Path
        device = get_device()
        
        model_path = self._get_model_path()
        logger.info(f"加载本地Reranker模型: {model_path}, 设备: {device}")
        
        from FlagEmbedding import FlagReranker
        
        use_fp16 = (device == "cuda")
        
        self._model = FlagReranker(
            model_path,
            use_fp16=use_fp16,
            device=device
        )
        
        logger.info(f"✅ Reranker模型加载完成 (设备: {device}, FP16: {use_fp16})")
    
    def _get_model_path(self) -> str:
        """获取模型路径（优先使用本地缓存）"""
        from pathlib import Path
        
        # 直接使用配置的模型路径 (bge-reranker-base)
        model_path = Path(settings.BGE_RERANKER_MODEL_PATH)
        
        logger.info(f"检查配置的模型路径: {model_path}")
        logger.info(f"路径是否存在: {model_path.exists()}")
        
        if model_path.exists():
            config_json = model_path / "config.json"
            model_safetensors = model_path / "model.safetensors"
            pytorch_model_bin = model_path / "pytorch_model.bin"
            
            logger.info(f"config.json 存在: {config_json.exists()}")
            logger.info(f"model.safetensors 存在: {model_safetensors.exists()}")
            logger.info(f"pytorch_model.bin 存在: {pytorch_model_bin.exists()}")
            
            if config_json.exists() and (model_safetensors.exists() or pytorch_model_bin.exists()):
                logger.info(f"✅ 使用本地模型: {model_path}")
                return str(model_path)
        
        # 如果配置路径没有模型文件，尝试直接返回模型名称让库自己处理
        logger.warning(f"⚠️ 本地模型文件不完整，将使用模型名称: {settings.RERANKER_MODEL}")
        return settings.RERANKER_MODEL
    
    def rerank(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        if not documents:
            return []
        
        pairs = [[query, doc] for doc in documents]
        scores = self._model.compute_score(pairs, normalize=True)
        
        if isinstance(scores, (int, float)):
            scores = [scores]
        
        scored_indices = list(enumerate(scores))
        scored_indices.sort(key=lambda x: x[1], reverse=True)
        
        if top_k:
            scored_indices = scored_indices[:top_k]
        
        return scored_indices


class APIReranker(BaseReranker):
    def __init__(self):
        import httpx
        
        self.api_key = settings.RERANKER_API_KEY
        self.api_base = settings.RERANKER_API_BASE or "https://api.jina.ai/v1"
        self.model = settings.RERANKER_API_MODEL
        self.client = httpx.AsyncClient(timeout=60.0)
        
        logger.info(f"使用API Reranker服务: {self.api_base}, 模型: {self.model}")
        logger.warning("⚠️ 使用API Reranker服务，数据将发送到外部服务器，请注意隐私保护")
    
    async def rerank_async(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        response = await self.client.post(
            f"{self.api_base}/rerank",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "query": query,
                "documents": documents,
                "model": self.model,
                "top_n": top_k or len(documents)
            }
        )
        response.raise_for_status()
        data = response.json()
        
        results = []
        for item in data.get("results", []):
            idx = item.get("index", 0)
            score = item.get("relevance_score", 0)
            results.append((idx, float(score)))
        
        return results
    
    def rerank(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        import asyncio
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(
                self.rerank_async(query, documents, top_k)
            )
        finally:
            loop.close()


class Reranker(BaseReranker):
    def __init__(self):
        self._reranker = None
        self._load_model()
    
    def _load_model(self):
        provider = settings.RERANKER_PROVIDER.lower()
        
        if provider == "local":
            try:
                self._reranker = LocalReranker()
                logger.info("✅ 使用本地Reranker模型")
            except Exception as e:
                logger.error(f"❌ 本地Reranker模型加载失败: {e}")
                logger.error("=" * 60)
                logger.error("请检查以下问题:")
                logger.error("1. 模型是否已下载到本地缓存")
                logger.error("2. GPU/CPU 设备是否可用")
                logger.error("3. 依赖包是否正确安装 (FlagEmbedding)")
                logger.error("4. transformers版本是否兼容 (建议<=4.45.0)")
                logger.error("")
                logger.error("如需切换到API模式，请修改 .env 文件:")
                logger.error("  RERANKER_PROVIDER=api")
                logger.error("  RERANKER_API_KEY=your_api_key")
                logger.error("=" * 60)
                raise RuntimeError(f"本地Reranker模型加载失败，请检查配置或手动切换到API模式。错误: {e}")
        elif provider == "api":
            if not settings.RERANKER_API_KEY:
                logger.error("❌ API模式需要设置 RERANKER_API_KEY")
                logger.error("请在 .env 文件中配置:")
                logger.error("  RERANKER_API_KEY=your_api_key")
                raise ValueError("API模式需要设置RERANKER_API_KEY")
            self._reranker = APIReranker()
        else:
            raise ValueError(f"不支持的Reranker提供商: {provider}，请使用 'local' 或 'api'")
    
    def rerank(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        return self._reranker.rerank(query, documents, top_k)


_reranker: Optional[Reranker] = None


def get_reranker() -> Reranker:
    global _reranker
    if _reranker is None:
        _reranker = Reranker()
    return _reranker
