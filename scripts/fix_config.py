"""
RAG企业版 - 自动修复脚本

自动修复常见配置问题：
1. GPU不可用时自动切换到CPU
2. 模型加载失败时提示切换到API模式
"""
import os
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))


def check_cuda_available():
    """检查CUDA是否可用"""
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def fix_device_config():
    """修复设备配置"""
    print("\n" + "=" * 60)
    print("🔧 检查设备配置")
    print("=" * 60)
    
    env_file = Path(__file__).parent.parent / ".env"
    
    if not env_file.exists():
        print("❌ .env 文件不存在")
        return False
    
    # 读取配置
    with open(env_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # 检查CUDA可用性
    cuda_available = check_cuda_available()
    
    if cuda_available:
        print("✅ CUDA 可用，无需修改配置")
        return True
    
    print("⚠️ CUDA 不可用")
    
    # 修改配置
    modified = False
    new_lines = []
    
    for line in lines:
        new_line = line
        
        # 修改 EMBEDDING_DEVICE
        if line.strip().startswith("EMBEDDING_DEVICE="):
            if "cuda" in line.lower():
                new_line = line.replace("cuda", "cpu")
                print(f"📝 修改: {line.strip()} -> {new_line.strip()}")
                modified = True
        
        # 修改 RERANKER_DEVICE
        elif line.strip().startswith("RERANKER_DEVICE="):
            if "cuda" in line.lower():
                new_line = line.replace("cuda", "cpu")
                print(f"📝 修改: {line.strip()} -> {new_line.strip()}")
                modified = True
        
        new_lines.append(new_line)
    
    if modified:
        # 备份原文件
        backup_file = env_file.with_suffix('.env.backup')
        with open(backup_file, 'w', encoding='utf-8') as f:
            with open(env_file, 'r', encoding='utf-8') as original:
                f.write(original.read())
        print(f"✅ 已备份原配置到: {backup_file}")
        
        # 写入新配置
        with open(env_file, 'w', encoding='utf-8') as f:
            f.writelines(new_lines)
        
        print("✅ 已自动修改配置为使用CPU")
        return True
    else:
        print("✅ 配置无需修改")
        return True


def suggest_api_mode():
    """建议切换到API模式"""
    print("\n" + "=" * 60)
    print("💡 API模式建议")
    print("=" * 60)
    
    print("\n如果本地模型加载失败，可以考虑切换到API模式：")
    print("\n【Embedding API模式】")
    print("修改 .env 文件：")
    print("  EMBEDDING_PROVIDER=api")
    print("  EMBEDDING_API_KEY=your_api_key")
    print("  EMBEDDING_API_BASE=https://api.openai.com/v1")
    print("  EMBEDDING_API_MODEL=text-embedding-3-small")
    
    print("\n【Reranker API模式】")
    print("修改 .env 文件：")
    print("  RERANKER_PROVIDER=api")
    print("  RERANKER_API_KEY=your_api_key")
    print("  RERANKER_API_BASE=https://api.jina.ai/v1")
    print("  RERANKER_API_MODEL=jina-reranker-v2-base-multilingual")
    
    print("\n支持的API服务：")
    print("  - OpenAI: https://api.openai.com/v1")
    print("  - 阿里云: https://dashscope.aliyuncs.com/compatible-mode/v1")
    print("  - Jina AI: https://api.jina.ai/v1")


def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("🔧 RAG企业版 - 自动修复工具")
    print("=" * 60)
    
    # 修复设备配置
    fix_device_config()
    
    # 建议API模式
    suggest_api_mode()
    
    print("\n" + "=" * 60)
    print("✅ 修复完成！")
    print("=" * 60)
    print("\n下一步：")
    print("1. 运行诊断脚本: python scripts/check_config.py")
    print("2. 启动服务: python run.py")


if __name__ == "__main__":
    main()
