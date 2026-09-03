# Yekxite

全栈文件管理系统：云盘 + 文章管理。文件通过阿里云 OSS 直传（STS 临时凭证）上传，支持秒传去重（基于文件哈希），另含文章管理模块。

## 功能特性

- **云盘**：文件夹管理、文件上传 / 下载 / 删除
- **OSS 直传**：文件字节不经过后端，客户端凭 STS 临时凭证直传 OSS
- **秒传去重**：基于文件级 `file_hash`（前端 `spark-md5` 计算）
- **文章管理**：创建 / 列表 / 详情 / 公开查看
- **认证**：JWT（access + refresh token）

## 技术栈

| 层 | 技术 |
|----|------|
| 后端 | FastAPI + SQLModel，Python 3.14+ |
| 前端 | React 19 + TypeScript + Vite + TailwindCSS v4 |
| 数据库 | PostgreSQL（生产）/ SQLite（开发） |
| 认证 | JWT（access + refresh token） |
| 包管理 | 后端 uv，前端 npm |

## 目录结构

```
backend/   # FastAPI 后端
web/       # React 前端
docs/      # 项目文档
```

## 快速开始

### 1. 配置环境

```bash
cd backend
cp .env.example .env   # 填写数据库、JWT、OSS 等配置
```

### 2. 启动后端

```bash
cd backend
uv run fastapi dev main.py
```

### 3. 启动前端

```bash
cd web
npm install
npm run dev
```

## 文档

中文：

- [架构与目录结构](docs/zh/architecture.md)
- [上传流程（OSS 直传）](docs/zh/upload-flow.md)
- [开发指南](docs/zh/development.md)
- [API 文档](docs/zh/api.md)

English:

- [Architecture & Directory Structure](docs/en/architecture.md)
- [Upload Flow (OSS Direct Upload)](docs/en/upload-flow.md)
- [Development Guide](docs/en/development.md)
- [API Reference](docs/en/api.md)
