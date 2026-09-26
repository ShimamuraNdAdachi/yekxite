# 开发指南

## 环境配置

- `.env` 文件在 `backend/` 目录，含敏感配置（DATABASE_URL、JWT_SECRET_KEY、ID_SECRET_SALT、OSS_ACCESS_KEY_ID/SECRET、OSS_BUCKET 等）；从 `backend/.env.example` 复制一份并填写实际值。
- 非敏感配置在 `backend/config.yml`（分片大小、过期时间等）。

## 开发命令

- 后端启动: `cd backend && uv run fastapi dev main.py`
- 前端开发: `cd web && npm run dev`
- 前端构建: `cd web && npm run build`
- 前端测试: `cd web && npm run test`
- 后端测试: `cd backend && uv run pytest`
- 类型检查: `cd web && npx tsc -b`
- 提升用户为管理员: `cd backend && uv run python -m app.scripts.promote_user <user_name> admin`

## 注意事项

- 测试文件在 `backend/test/`，用 Faker 生成测试数据，运行用 `uv run pytest`
- 前端单测用 vitest，默认 node 环境；需要 DOM 的用例（hooks / 组件）在文件顶部加 `// @vitest-environment jsdom`（已装 jsdom 与 @testing-library/react），文件后缀用 `.test.tsx`
- 前端 API 响应统一格式（详细在 `backend/app/schema/response/result_response.py`）：`{ success, message, data?, detail? }`
- 接口前缀: `/api/v1/...`；完整接口见 [API 文档](api.md)
