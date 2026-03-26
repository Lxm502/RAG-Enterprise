"""
Qdrant本地启动脚本（无需Docker）

使用方法：
1. pip install qdrant-server
2. python scripts/start_qdrant_local.py
"""

import subprocess
import sys
import os
from pathlib import Path


def check_qdrant_installed():
    try:
        import qdrant_client
        print("✅ qdrant-client 已安装")
        return True
    except ImportError:
        print("❌ qdrant-client 未安装")
        return False


def install_qdrant():
    print("正在安装 qdrant-client...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "qdrant-client"])
    print("✅ 安装完成")


def start_qdrant_with_docker():
    print("\n" + "=" * 50)
    print("启动Qdrant (Docker方式)")
    print("=" * 50)
    
    result = subprocess.run(
        ["docker", "run", "-d", "-p", "6333:6333", "-v", "qdrant_storage:/qdrant/storage", "qdrant/qdrant"],
        capture_output=True,
        text=True
    )
    
    if result.returncode == 0:
        print("✅ Qdrant容器已启动")
        print(f"容器ID: {result.stdout.strip()}")
        print("\n访问地址:")
        print("  - API: http://localhost:6333")
        print("  - Dashboard: http://localhost:6333/dashboard")
    else:
        print(f"❌ 启动失败: {result.stderr}")


def use_in_memory_qdrant():
    print("\n" + "=" * 50)
    print("使用内存模式Qdrant（无需Docker）")
    print("=" * 50)
    
    print("""
Qdrant支持内存模式，无需Docker！

您的代码已经支持，只需确保配置正确：

from qdrant_client import QdrantClient

# 内存模式（数据不持久化）
client = QdrantClient(":memory:")

# 或者本地文件模式（数据持久化）
client = QdrantClient(path="./qdrant_data")

修改 .env 文件：
QDRANT_HOST=:memory:
# 或者
QDRANT_HOST=./qdrant_data
""")


def main():
    print("=" * 50)
    print("Qdrant 启动助手")
    print("=" * 50)
    
    print("\n请选择启动方式：")
    print("1. 使用Docker启动（需要先安装Docker Desktop）")
    print("2. 使用内存/文件模式（无需Docker）")
    print("3. 安装Docker Desktop指南")
    
    choice = input("\n请输入选项 (1/2/3): ").strip()
    
    if choice == "1":
        start_qdrant_with_docker()
    elif choice == "2":
        use_in_memory_qdrant()
    elif choice == "3":
        print("""
Docker Desktop 安装指南：
1. 访问 https://www.docker.com/products/docker-desktop/
2. 下载Windows版本
3. 运行安装程序
4. 重启电脑
5. 启动Docker Desktop
6. 重新运行此脚本选择选项1
""")
    else:
        print("无效选项")


if __name__ == "__main__":
    main()
