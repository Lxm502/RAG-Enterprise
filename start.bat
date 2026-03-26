@echo off
echo ========================================
echo    RAG企业版 - 启动脚本
echo ========================================
echo.

if not exist .env (
    echo 正在创建 .env 文件...
    copy .env.example .env
    echo 请编辑 .env 文件配置您的API密钥
    echo.
)

echo 正在启动服务...
echo.
echo API文档: http://localhost:8000/docs
echo 健康检查: http://localhost:8000/health
echo.

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
