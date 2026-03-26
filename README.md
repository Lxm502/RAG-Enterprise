# RAG企业版智能知识管理系统

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?style=flat&logo=python" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-0.104+-green?style=flat&logo=fastapi" alt="FastAPI">
  <img src="https://img.shields.io/badge/Vue3-3.5+-42b883?style=flat&logo=vue.js" alt="Vue3">
  <img src="https://img.shields.io/badge/Qdrant-1.8+-46a0ef?style=flat" alt="Qdrant">
  <img src="https://img.shields.io/badge/LangGraph-0.0.20+-orange?style=flat" alt="LangGraph">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=flat" alt="License">
</p>

## 📋 项目简介

RAG企业版是一款面向企业的智能知识管理与问答系统，基于RAG（检索增强生成）技术构建，采用 **LangGraph 工作流** 实现智能对话流程。系统支持混合检索、重排序、多级权限控制等功能，提供完善的用户认证、文档管理和数据分析能力。

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                         前端 (Vue3 + Element Plus)                   │
│    登录/注册 │ 智能对话 │ 文档管理 │ 知识库 │ 数据分析 │ 用户管理     │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ HTTP / WebSocket
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        后端 (FastAPI + LangGraph)                    │
│   认证 │ 用户管理 │ 文档管理 │ 对话 │ 检索 │ 日志分析 │ 系统设置      │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
         ┌───────────────────────┼───────────────────────┐
         ▼                       ▼                       ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│    SQLAlchemy   │   │     Qdrant      │   │  Transformers   │
│    (SQLite)     │   │   (向量数据库)   │   │   (Embedding)  │
└─────────────────┘   └─────────────────┘   └─────────────────┘
```

### LangGraph RAG 工作流

```
用户问题 ──► 查询分析 ──► 检索器 ──► 评分器 ──► 生成器 ──► 回答
                │           │          │          │
                ▼           ▼          ▼          ▼
            意图识别    混合检索    多维打分    LLM生成
                      +权限过滤    +排序       +引用来源
```

## ✨ 核心特性

### 🔍 智能检索

- **Small-to-Big 检索**: 小块精准匹配，父块完整上下文
- **混合检索**: 向量检索 + BM25关键词检索 + RRF融合算法
- **重排序**: BGE-Reranker 精确相关性计算
- **多维打分**: 综合评分机制，智能筛选优质结果
- **权限过滤**: 基于用户级别和部门的文档访问控制

### 🔐 权限管理

- **六级权限体系**: P1 → P2 → P3 → P4 → Admin → SuperAdmin
- **文档安全等级**: public → internal → confidential → secret
- **部门隔离**: 支持14个部门的文档隔离策略
- **细粒度控制**: 基于用户级别和部门的访问控制

### 💬 智能对话

- **多轮对话**: 支持上下文记忆，实现连贯问答
- **流式输出**: Server-Sent Events (SSE) 实时流式响应
- **对话历史**: 自动保存对话记录，随时回顾
- **来源追溯**: 生成回答时附带文档来源引用

### 📊 管理功能

- 用户管理（管理员后台创建）
- 文档上传与管理（支持标签强制）
- 查询日志分析
- 系统配置管理
- 敏感数据检测

## 🛠️ 技术栈

### 后端

| 技术           | 版本        | 说明     |
| ------------ | ----------- | ------ |
| FastAPI      | ≥0.104      | Web框架  |
| LangGraph    | ≥0.0.20     | RAG工作流 |
| SQLAlchemy   | ≥2.0        | ORM框架  |
| Qdrant       | ≥1.8        | 向量数据库  |
| Transformers | ≥4.35       | 模型推理   |
| LangChain    | ≥0.3        | RAG基础组件 |
| JWT          | python-jose | 身份认证   |
| Bcrypt       | ≥4.0        | 密码加密   |
| Pydantic     | ≥2.0        | 数据验证   |
| Loguru       | ≥0.7        | 日志框架   |

### 前端

| 技术           | 版本    | 说明      |
| ------------ | ----- | ------- |
| Vue3         | ≥3.5  | 框架      |
| Vue Router   | ≥5.0  | 路由      |
| Pinia        | ≥3.0  | 状态管理    |
| Element Plus | ≥2.13 | UI组件库   |
| Axios        | ≥1.13 | HTTP客户端 |
| Vite         | ≥8.0  | 构建工具    |
| TypeScript   | ≥5.0  | 类型支持    |
| Sass         | ≥1.70 | CSS预处理器 |

## 📁 项目结构

```
RAG企业版/
├── app/                              # 后端应用
│   ├── api/                          # API路由
│   │   └── routes/                   # 各模块路由
│   │       ├── auth.py               # 认证
│   │       ├── chat.py               # 对话
│   │       ├── documents.py           # 文档
│   │       ├── retrieval.py           # 检索
│   │       ├── users.py              # 用户
│   │       ├── query_log.py          # 查询日志
│   │       ├── health.py             # 健康检查
│   │       └── settings.py           # 系统设置
│   ├── core/                         # 核心功能
│   │   ├── embedding.py              # 向量化
│   │   ├── llm.py                    # LLM调用
│   │   ├── vectorstore.py            # 向量存储
│   │   ├── keyword_search.py         # 关键词检索
│   │   ├── reranker.py               # 重排序
│   │   ├── cache.py                  # 缓存
│   │   ├── cache_decorator.py        # 缓存装饰器
│   │   └── security.py               # 安全工具
│   ├── database/                     # 数据库
│   │   ├── models.py                 # 数据模型
│   │   └── dao.py                    # 数据访问
│   ├── graph/                        # LangGraph RAG工作流
│   │   ├── state.py                  # 状态定义
│   │   ├── rag_graph.py              # 工作流图
│   │   ├── edges.py                  # 边定义
│   │   └── nodes/                    # 节点
│   │       ├── query_analyze.py      # 查询分析节点
│   │       ├── retriever.py          # 检索节点
│   │       ├── scorer.py              # 评分节点
│   │       ├── generator.py          # 生成节点
│   │       ├── sufficiency_checker.py # 充分性检查节点
│   │       └── history_manager.py    # 历史管理节点
│   ├── retrieval/                     # 检索策略
│   │   ├── pipeline.py               # 检索管道
│   │   ├── hybrid_search.py          # 混合检索
│   │   ├── small_to_big.py           # Small-to-Big检索
│   │   ├── reranker.py               # 重排序
│   │   ├── scorer.py                 # 评分
│   │   └── filter.py                 # 权限过滤
│   ├── middleware/                    # 中间件
│   │   ├── auth.py                   # 认证中间件
│   │   ├── permissions.py            # 权限中间件
│   │   └── sensitive_data.py         # 敏感数据检测
│   ├── models/                       # 数据模型
│   │   ├── schemas.py                # Pydantic模型
│   │   ├── permission.py             # 权限定义
│   │   ├── document.py               # 文档模型
│   │   └── sensitive_data.py         # 敏感数据模型
│   ├── services/                     # 业务服务
│   │   ├── auth_service.py           # 认证服务
│   │   ├── document_service.py       # 文档服务
│   │   ├── chat_service.py          # 对话服务
│   │   ├── permission_service.py     # 权限服务
│   │   ├── query_log_service.py     # 查询日志服务
│   │   └── sensitive_data_service.py # 敏感数据服务
│   ├── decorators/                   # 装饰器
│   │   └── query_log.py             # 查询日志装饰器
│   ├── utils/                        # 工具函数
│   │   ├── text_splitter.py         # 文本分块
│   │   ├── logger.py                # 日志
│   │   ├── log_queue.py             # 日志队列
│   │   ├── cache.py                 # 缓存工具
│   │   └── sensitive_detector.py    # 敏感信息检测
│   ├── config.py                    # 配置
│   └── main.py                      # 应用入口
├── frontend/
│   └── vue3-app/                     # 前端应用
│       └── src/
│           ├── api/                  # API调用
│           ├── components/           # 组件
│           │   ├── chat/           # 对话组件
│           │   ├── document/        # 文档组件
│           │   ├── common/          # 通用组件
│           │   └── layout/          # 布局组件
│           ├── router/              # 路由
│           ├── stores/              # 状态管理
│           ├── views/               # 页面视图
│           │   ├── auth/           # 登录注册
│           │   ├── chat/           # 智能对话
│           │   ├── document/        # 文档管理
│           │   ├── knowledge-base/  # 知识库
│           │   ├── analytics/       # 数据分析
│           │   ├── user-management/ # 用户管理
│           │   └── settings/       # 系统设置
│           ├── locales/            # 国际化
│           ├── styles/             # 样式
│           └── utils/              # 工具函数
├── docker/                         # Docker配置
├── data/                           # 数据存储
│   ├── qdrant/                     # 向量数据
│   └── rag_system.db               # SQLite数据库
├── .env                            # 环境配置
├── .env.example                    # 环境配置模板
├── requirements.txt                # Python依赖
└── README.md                       # 项目文档
```

## 🚀 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- Windows / Linux / macOS

### 1. 克隆项目

```bash
git clone <repository-url>
cd RAG企业版
```

### 2. 配置后端

```bash
# 复制环境配置文件
copy .env.example .env

# 编辑 .env 文件，配置以下关键项：
# - DASHSCOPE_API_KEY: 阿里云DashScope API密钥
# - JWT_SECRET_KEY: JWT密钥（生产环境必须修改）
# - API_PORT: 服务端口（默认8003）
```

### 3. 安装Python依赖

```bash
pip install -r requirements.txt
```

### 4. 启动后端服务

```bash
cd RAG企业版
python -m app.main
```

服务将在 `http://localhost:8003` 启动

### 5. 安装前端依赖

```bash
cd frontend/vue3-app
npm install
```

### 6. 启动前端开发服务器

```bash
npm run dev
```

前端将在 `http://localhost:5173` 启动

### 7. 默认账户

| 用户名     | 邮箱                    | 密码              | 权限         |
| ------- | --------------------- | --------------- | ---------- |
| admin   | <admin@example.com>   | Admin\@123456   | SuperAdmin |
| manager | <manager@example.com> | Manager\@123456 | Admin      |

## 📖 使用指南

### 权限说明

| 级别         | 权限描述                    |
| ---------- | ----------------------- |
| P1         | 基础用户，仅可查看公开内容           |
| P2         | 普通用户，可使用基础检索功能          |
| P3         | 高级用户，可使用高级检索和文档上传       |
| P4         | 专业用户，经理级别，可管理自己的文档和对话历史 |
| Admin      | 管理员，可管理用户和系统配置          |
| SuperAdmin | 超级管理员，拥有所有权限            |

### 文档安全等级

| 等级           | 说明   | 访问权限      |
| ------------ | ---- | --------- |
| public       | 公开文档 | 公司全部员工    |
| internal     | 内部文档 | 本部门员工     |
| confidential | 机密文档 | P4+管理员    |
| secret       | 核心机密 | 管理员+文档所有者 |

### 部门列表

系统支持以下14个部门：

- 管理层、人力资源部、财务部、研发部、数据部
- 产品部、市场部、销售部、客服部、供应链部
- 法务部、信息技术部、行政部、运营部

## 📡 API文档

启动服务后访问：

- Swagger UI: `http://localhost:8003/docs`
- ReDoc: `http://localhost:8003/redoc`

### 主要接口

| 端点               | 方法   | 说明   |
| ---------------- | ---- | ---- |
| `/auth/login`    | POST | 用户登录 |
| `/auth/register` | POST | 用户注册 |
| `/auth/logout`   | POST | 用户登出 |
| `/users`         | GET  | 用户列表 |
| `/users`         | POST | 创建用户 |
| `/documents`     | POST | 上传文档 |
| `/documents`     | GET  | 文档列表 |
| `/documents/{id}` | GET  | 文档详情 |
| `/documents/{id}` | PUT  | 更新文档 |
| `/documents/{id}` | DELETE | 删除文档 |
| `/chat`          | POST | 智能对话 |
| `/retrieval`     | POST | 知识检索 |
| `/query_log`     | GET  | 查询日志 |
| `/settings`      | GET  | 系统设置 |
| `/health`        | GET  | 健康检查 |

## ⚙️ 配置说明

### LLM配置

```env
# LLM提供商: qwen / deepseek / zhipu / openai
LLM_PROVIDER=qwen
USE_API_MODEL=true
QWEN_MODEL=qwen3.5-plus
QWEN_API_KEY=your_api_key_here
```

### 向量模型配置

```env
# Embedding提供商: local / dashscope / openai
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=BAAI/bge-m3
EMBEDDING_DEVICE=cuda
```

### Reranker配置

```env
# 重排序模型: local / dashscope / openai
RERANKER_PROVIDER=local
RERANKER_MODEL=BAAI/bge-reranker-base
RERANKER_DEVICE=cuda
```

### 检索配置

```env
RETRIEVAL_TOP_K=20
RERANK_TOP_K=15
FINAL_TOP_K=5
SCORE_THRESHOLD=0.5
```

### Small-to-Big 切块配置

```env
CHILD_CHUNK_SIZE=200
CHILD_CHUNK_OVERLAP=50
PARENT_CHUNK_SIZE=1000
PARENT_CHUNK_OVERLAP=200
```

### 向量缓存配置

```env
VECTOR_CACHE_ENABLED=true
VECTOR_CACHE_TTL=1800
CACHE_KEY_PREFIX=rag:cache
```

### Qdrant配置

```env
QDRANT_HOST=:memory:
QDRANT_PORT=6333
QDRANT_COLLECTION=rag_documents
```

## 🔧 性能优化

- **向量缓存**: 启用向量结果缓存，减少重复计算
- **异步处理**: 使用asyncio提高并发处理能力
- **批量处理**: 支持批量文档向量化
- **混合检索**: RRF融合算法平衡精确度和召回率
- **日志队列**: 异步日志处理，减少主线程阻塞

## 📝 更新日志

### v1.0.0

- 初始版本发布
- 基于 LangGraph 的 RAG 工作流编排
- 支持 Small-to-Big 检索（小块精准匹配，父块完整上下文）
- 实现混合检索（向量检索 + BM25 + RRF 融合算法）
- 集成 BGE-Reranker 精确重排序
- 实现六级权限管理体系（P1 → P2 → P3 → P4 → Admin → SuperAdmin）
- 支持文档安全等级（public → internal → confidential → secret）
- 支持 14 个部门文档隔离策略
- 前后端分离架构（FastAPI + Vue3）
- 多轮对话与对话历史管理
- 流式输出（SSE）实时响应
- 文档上传与标签管理
- 查询日志分析与统计
- 敏感数据检测功能
- 系统配置管理
- Docker 容器化部署支持

## 📄 许可证

MIT License

## 🤝 贡献指南

欢迎提交Issue和Pull Request！

## 📮 联系方式

如有问题，请提交Issue或联系维护团队。
