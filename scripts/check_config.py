"""
RAG企业版 - 配置验证脚本

用于诊断系统配置问题，检查：
1. GPU/CUDA 可用性
2. 模型文件是否存在
3. 依赖包是否安装
4. 配置是否正确
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))


def check_gpu():
    """检查GPU可用性"""
    print("\n" + "=" * 60)
    print("🔍 检查GPU/CUDA")
    print("=" * 60)
    
    try:
        import torch
        print(f"✅ PyTorch 版本: {torch.__version__}")
        
        if torch.cuda.is_available():
            print(f"✅ CUDA 可用")
            print(f"   CUDA 版本: {torch.version.cuda}")
            print(f"   GPU 数量: {torch.cuda.device_count()}")
            for i in range(torch.cuda.device_count()):
                print(f"   GPU {i}: {torch.cuda.get_device_name(i)}")
                mem_total = torch.cuda.get_device_properties(i).total_memory / 1024**3
                print(f"   显存: {mem_total:.2f} GB")
        else:
            print("⚠️ CUDA 不可用，将使用CPU运行（速度较慢）")
            print("   建议：修改 .env 文件中的 DEVICE 配置为 cpu")
        
        # 检查MPS (Apple Silicon)
        if hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            print("✅ MPS (Apple Silicon) 可用")
        
        return True
        
    except ImportError:
        print("❌ PyTorch 未安装")
        print("   安装命令: pip install torch")
        return False


def check_dependencies():
    """检查依赖包"""
    print("\n" + "=" * 60)
    print("🔍 检查依赖包")
    print("=" * 60)
    
    dependencies = {
        "sentence-transformers": "用于加载本地Embedding模型",
        "FlagEmbedding": "用于加载BGE Reranker模型",
        "transformers": "HuggingFace Transformers库",
        "qdrant-client": "向量数据库客户端",
        "jieba": "中文分词",
        "rank_bm25": "BM25算法库",
        "fastapi": "Web框架",
        "uvicorn": "ASGI服务器",
        "loguru": "日志库",
        "pydantic": "数据验证",
        "pydantic-settings": "配置管理",
    }
    
    missing = []
    for package, desc in dependencies.items():
        try:
            __import__(package.replace("-", "_"))
            print(f"✅ {package:25s} - {desc}")
        except ImportError:
            print(f"❌ {package:25s} - {desc}")
            missing.append(package)
    
    if missing:
        print(f"\n⚠️ 缺少 {len(missing)} 个依赖包")
        print("   安装命令: pip install " + " ".join(missing))
        return False
    
    return True


def check_config():
    """检查配置文件"""
    print("\n" + "=" * 60)
    print("🔍 检查配置文件")
    print("=" * 60)
    
    try:
        from app.config import settings
        
        print(f"✅ 配置加载成功")
        print(f"   LLM提供商: {settings.LLM_PROVIDER}")
        print(f"   Embedding: {settings.EMBEDDING_PROVIDER} / {settings.EMBEDDING_MODEL}")
        print(f"   Reranker: {settings.RERANKER_PROVIDER} / {settings.RERANKER_MODEL}")
        print(f"   向量数据库: {settings.QDRANT_HOST}")
        
        # 检查API密钥
        llm_key = settings.get_effective_api_key(settings.LLM_PROVIDER)
        if llm_key:
            print(f"✅ {settings.LLM_PROVIDER.upper()} API密钥已配置")
        else:
            print(f"⚠️ {settings.LLM_PROVIDER.upper()} API密钥未配置")
            print("   请在 .env 文件中设置 API 密钥")
        
        # 检查设备配置
        if settings.EMBEDDING_DEVICE == "cuda" or settings.RERANKER_DEVICE == "cuda":
            import torch
            if not torch.cuda.is_available():
                print("⚠️ 配置使用CUDA但GPU不可用")
                print("   建议：修改 .env 文件中的 DEVICE 配置为 cpu")
        
        return True
        
    except Exception as e:
        print(f"❌ 配置加载失败: {e}")
        return False


def check_models():
    """检查模型文件"""
    print("\n" + "=" * 60)
    print("🔍 检查模型文件")
    print("=" * 60)
    
    try:
        from app.config import settings
        
        # 检查Embedding模型
        if settings.EMBEDDING_PROVIDER == "local":
            print(f"\n📦 Embedding模型: {settings.EMBEDDING_MODEL}")
            try:
                from sentence_transformers import SentenceTransformer
                print("   正在检查模型文件（首次运行会自动下载）...")
                # 不实际加载模型，只检查缓存
                cache_folder = Path.home() / ".cache" / "huggingface" / "hub"
                model_name = settings.EMBEDDING_MODEL.replace("/", "_")
                model_cache = cache_folder / f"models--{model_name}"
                
                if model_cache.exists():
                    print(f"✅ 模型已缓存: {model_cache}")
                else:
                    print(f"⚠️ 模型未缓存，首次运行时会自动下载")
                    print(f"   模型大小约: 2-3 GB")
            except Exception as e:
                print(f"❌ 检查失败: {e}")
        
        # 检查Reranker模型
        if settings.RERANKER_PROVIDER == "local":
            print(f"\n📦 Reranker模型: {settings.RERANKER_MODEL}")
            try:
                cache_folder = Path.home() / ".cache" / "huggingface" / "hub"
                model_name = settings.RERANKER_MODEL.replace("/", "_")
                model_cache = cache_folder / f"models--{model_name}"
                
                if model_cache.exists():
                    print(f"✅ 模型已缓存: {model_cache}")
                else:
                    print(f"⚠️ 模型未缓存，首次运行时会自动下载")
                    print(f"   模型大小约: 1-2 GB")
            except Exception as e:
                print(f"❌ 检查失败: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        return False


def test_embedding():
    """测试Embedding模型加载"""
    print("\n" + "=" * 60)
    print("🔍 测试Embedding模型加载")
    print("=" * 60)
    
    try:
        from app.core.embedding import get_embedding_model
        
        print("正在加载Embedding模型...")
        model = get_embedding_model()
        
        print(f"✅ Embedding模型加载成功")
        print(f"   向量维度: {model.dimension}")
        
        # 测试编码
        test_text = "这是一个测试文本"
        embedding = model.encode_single(test_text)
        print(f"✅ 编码测试成功，向量形状: {embedding.shape}")
        
        return True
        
    except Exception as e:
        print(f"❌ Embedding模型加载失败: {e}")
        print("\n可能的解决方案:")
        print("1. 检查网络连接，确保能访问HuggingFace")
        print("2. 手动下载模型到本地缓存")
        print("3. 切换到API模式（修改 .env 文件）:")
        print("   EMBEDDING_PROVIDER=api")
        print("   EMBEDDING_API_KEY=your_api_key")
        return False


def test_reranker():
    """测试Reranker模型加载"""
    print("\n" + "=" * 60)
    print("🔍 测试Reranker模型加载")
    print("=" * 60)
    
    try:
        from app.core.reranker import get_reranker
        
        print("正在加载Reranker模型...")
        reranker = get_reranker()
        
        print(f"✅ Reranker模型加载成功")
        
        # 测试重排序
        query = "测试查询"
        docs = ["文档1", "文档2", "文档3"]
        results = reranker.rerank(query, docs, top_k=2)
        print(f"✅ 重排序测试成功，返回 {len(results)} 个结果")
        
        return True
        
    except Exception as e:
        print(f"❌ Reranker模型加载失败: {e}")
        print("\n可能的解决方案:")
        print("1. 检查网络连接，确保能访问HuggingFace")
        print("2. 手动下载模型到本地缓存")
        print("3. 切换到API模式（修改 .env 文件）:")
        print("   RERANKER_PROVIDER=api")
        print("   RERANKER_API_KEY=your_api_key")
        return False


def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("🏥 RAG企业版 - 系统诊断工具")
    print("=" * 60)
    
    results = {
        "GPU/CUDA": check_gpu(),
        "依赖包": check_dependencies(),
        "配置文件": check_config(),
        "模型文件": check_models(),
    }
    
    # 询问是否测试模型加载
    print("\n" + "=" * 60)
    response = input("是否测试模型加载？(y/n): ").strip().lower()
    
    if response == 'y':
        results["Embedding模型"] = test_embedding()
        results["Reranker模型"] = test_reranker()
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 诊断总结")
    print("=" * 60)
    
    all_passed = True
    for item, passed in results.items():
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{status} - {item}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n✅ 所有检查通过！系统可以正常运行。")
        print("\n启动命令:")
        print("  python run.py")
    else:
        print("\n⚠️ 存在问题，请根据上述提示修复后再运行。")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
