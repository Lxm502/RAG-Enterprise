"""
RAG企业版 - 统一启动脚本

使用方法:
    python run.py              # 同时启动后端API和Vue3前端
    python run.py --api        # 仅启动后端API
    python run.py --vue3-only  # 仅启动Vue3前端
    python run.py --help       # 显示帮助信息
"""
import sys
import os
import argparse
import subprocess
import threading
import time
import webbrowser

project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)


def run_api():
    print("=" * 60)
    print("🚀 启动后端API服务...")
    print("=" * 60)
    
    import uvicorn
    from app.config import settings
    
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )


def run_vue3():
    print("=" * 60)
    print("🎨 启动Vue3前端...")
    print("=" * 60)
    
    vue3_dir = os.path.join(project_root, "frontend", "vue3-app")
    
    if not os.path.exists(vue3_dir):
        print(f"错误: Vue3前端目录不存在: {vue3_dir}")
        return
    
    original_cwd = os.getcwd()
    
    try:
        os.chdir(vue3_dir)
        if sys.platform == "win32":
            subprocess.run("npm run dev", shell=True)
        else:
            subprocess.run(["npm", "run", "dev"])
    except KeyboardInterrupt:
        print("\nVue3前端已停止")
    except Exception as e:
        print(f"启动Vue3前端失败: {e}")
    finally:
        os.chdir(original_cwd)


def run_all():
    print("=" * 60)
    print("🏢 RAG企业版 - 完整服务启动")
    print("=" * 60)

    from app.config import settings

    def api_thread():
        import uvicorn
        uvicorn.run(
            "app.main:app",
            host=settings.API_HOST,
            port=settings.API_PORT,
            log_level=settings.LOG_LEVEL.lower()
        )

    api_t = threading.Thread(target=api_thread, daemon=True)
    api_t.start()

    print("⏳ 等待API服务启动...")
    time.sleep(3)

    print("\n" + "=" * 60)
    print(f"✅ API服务已启动: http://localhost:{settings.API_PORT}")
    print("🎨 启动Vue3前端...")
    print("=" * 60 + "\n")

    def open_browser():
        time.sleep(5)
        frontend_url = "http://localhost:3000"
        print(f"🌐 正在打开浏览器: {frontend_url}")
        webbrowser.open(frontend_url)

    browser_t = threading.Thread(target=open_browser, daemon=True)
    browser_t.start()

    run_vue3()


def main():
    parser = argparse.ArgumentParser(
        description="RAG企业版启动脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python run.py              # 同时启动后端API和Vue3前端
    python run.py --api        # 仅启动后端API服务
    python run.py --vue3-only  # 仅启动Vue3前端
        """
    )
    
    parser.add_argument(
        "--api",
        action="store_true",
        help="仅启动后端API服务"
    )
    
    parser.add_argument(
        "--vue3-only",
        action="store_true",
        help="仅启动Vue3前端"
    )
    
    args = parser.parse_args()
    
    if args.api:
        run_api()
    elif args.vue3_only:
        run_vue3()
    else:
        run_all()


if __name__ == "__main__":
    main()
