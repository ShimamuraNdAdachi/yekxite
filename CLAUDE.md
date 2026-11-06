# CLAUDE.md

## 项目概况
全栈文件管理系统（云盘 + 文章），文件通过阿里云 OSS 直传（STS 临时凭证）上传并支持秒传去重，另含文章管理模块。详见 `README.md`。

## 技术栈
- 后端: FastAPI + SQLModel，Python 3.14+，入口 `backend/main.py`
- 前端: React 19 + TypeScript + Vite + TailwindCSS v4，入口 `web/src/main.tsx`
- 数据库: PostgreSQL（生产）/ SQLite（开发），连接串在 `backend/.env` 的 `DATABASE_URL`
- 认证: JWT（access + refresh token）
- 包管理: 后端 uv，前端 npm

## 目录结构
- `backend/app/api/routes/` 路由（薄层，只做依赖注入 + 返回响应）
- `backend/app/service/` 业务逻辑
- `backend/app/entity/persistent/` SQLModel 表实体
- `backend/app/schema/` request / response / Page / SecretID 等 Pydantic 模型
- `backend/app/repository/` 仅内存存储（token 黑名单等，非数据库实体）
- `backend/app/constant/` url / message / value 常量
- `backend/app/enum/` 枚举；`backend/app/exception/` 异常；`backend/app/utils/` 工具
- `web/src/api/` API 封装；`web/src/pages/` 页面；`web/src/store/` zustand；`web/src/types/` 类型
- 完整说明见 `docs/zh/architecture.md`

## 代码习惯（后端）
- 分层: route → service → entity/schema；service 直接写 SQLModel `select`，不走 repository（repository 只用于内存存储）
- URL 常量集中在 `constant/url.py`（`Final[str]`），路由 prefix 用常量拼出；整体前缀 `/api/v1`
- 统一响应 `ResultResponse`（`JSONResponse` 子类），字段 `{ success, message, data, detail }`：
  - 原始数据用 `ResultResponse(status_code=..., data=...)`
  - Pydantic 模型用 `ResultResponse.from_pydantic_object(status_code=..., data=...)`
- 路由处理函数多数使用 keyword-only 参数 `*,`；`drive/file/file.py` 与 `drive/folder/folder.py` 下若干路由仍是普通位置参数（未统一）
- ID 对外加密：`SecretID = Annotated[int, EncryptedID]`（hashids，salt=`ID_SECRET_SALT`，min_length=8）；在 API 边界自动加解密——路径/查询参数、请求体字段标注 `SecretID` 即自动解密为 `int`；**响应字段标注 `SecretIDOut`**（`SecretID` 只接受字符串输入，不能用于出参），由序列化器自动加密；service 全程只收 `int`（根目录哨兵 `ROOT_FOLDER_NAME` 在 route 转换为 `None`）
- service 构造器收 `session`；写操作加 `@transactional()`（自动 commit/rollback + refresh，见 `db/decorators.py`）；可继承 `SoftDeleteService[Entity]` 获得 create/soft_delete/update_by_id/get_by_id
- 异常：`exception/errors.py` 自定义层级（`ApplicationError` → `BusinessException`/`InternalException` → 领域异常，带 code/message/detail）；消息在 `constant/message/exceptions.py`；经 `exception/register.py` 注册全局处理
- 配置：`core/config.py` 的 `Configuration(BaseSettings)`；敏感项读 `backend/.env`（DATABASE_URL、JWT_SECRET_KEY、ID_SECRET_SALT、OSS_*），非敏感读 `backend/config.yml`（`YamlConfigSettingsSource`），嵌套分隔符 `__`；访问如 `Config.upload.default_file_upload_session_expiry`
- 分页：`schema/page.py` 的 `Page[T]`（items/total/page/page_size）；service 返回 `(rows, total)`，route 组 `Page[T]`
- 实体：SQLModel `table=True`，显式 `__tablename__`；软删除字段 `is_deleted` / `is_visible`；时间戳 `created_at` / `updated_at`（UTC）；用 `@classmethod from_xxx(...)` 做 request→entity 转换

## 代码习惯（前端）
- `api/client.ts`：axios 实例，`baseURL: '/api/v1'`；请求拦截器自动带 Bearer token（取自 zustand），响应拦截器 401 → 登出并跳 `/login`
- `api/*.ts`：导出对象，方法统一 `client.get/post<ApiResponse<T>>(path, ...).then(r => r.data)`
- 类型集中在 `types/index.ts`；`ApiResponse<T> = { success, message, data?, detail? }`
- 状态用 zustand（`store/authStore.ts`），token 持久化到 localStorage（`access_token`/`refresh_token`）
- 文件相关工具在 `utils/file.ts`（spark-md5 算 `file_hash`、OSS 直传、formatSize）
- 开发代理：`vite.config.ts` 把 `/api` 代理到 `http://localhost:8000`

## 关键约定（上传）
- 秒传去重基于文件级 `file_hash`（前端 spark-md5 计算，后端仅去重与存储，不重算内容哈希）；总开关 `Config.upload.instant_upload_enabled` 关闭后所有上传（含加密）跳过去重，且 `/upload/proof` 拒绝历史挑战；前端从 `/upload/config` 读取该开关，关闭时跳过 MD5
- 文件字节不经过后端，客户端直传 OSS；后端仅用 STS 临时凭证签发上传签名
- 上传会话 `UploadTask` 持久化到 DB，记录 2 小时过期时间；明文回调仍只记录不强制，加密分片路径已强制校验并由 `clean_up_stale_multipart_uploads_tasks` 定时清理
- 明文文件整体直传（无分片）；`Config.upload.chunk.*` 对明文路径为历史遗留配置，前端已调用上传配置接口做预校验（后端仍按 50GB 兜底）
- **客户端加密上传**（可选开关，`Config.encryption.enabled`）：每文件 DEK + 8 字节 nonce，按 `default_chunk_size` 分块 AES-GCM 后走 OSS Multipart Upload，落地写 `file_encryption` 表；DEK 由服务端用 `E2EE_MASTER_KEYS` keyring 中**当前写入版本**（`encryption.master_key_version`，可按环境用 `ENCRYPTION__MASTER_KEY_VERSION` 覆盖）包裹托管（**后端可解密，非零知识 E2EE**），读取按 `file_encryption.key_version` 分派；加密任务跳过秒传去重且 `FileEntity.hash` 置 NULL，去重代码保留在 `Config.encryption.dedup_enabled_for_encrypted` 预留开关后（从属于秒传总开关 `upload.instant_upload_enabled`；即使开启也回退为正常加密上传，避免复用明文对象造成静默加密降级）
- 文件元信息存 `file` 表（FileEntity），归属关系存 `drive_file_share` 表（owner/editor/viewer）
- 详见 `docs/zh/upload-flow.md`

## 开发命令
- 后端启动: `cd backend && uv run fastapi dev main.py`
- 前端开发: `cd web && npm run dev`
- 前端构建: `cd web && npm run build`
- 前端测试: `cd web && npm run test`
- 后端测试: `cd backend && uv run pytest`
- 类型检查: `cd web && npx tsc -b`
- 详见 `docs/zh/development.md`

## 文档
- 架构与目录结构: `docs/zh/architecture.md`（英文版 `docs/en/architecture.md`）
- 上传流程: `docs/zh/upload-flow.md`
- 开发指南: `docs/zh/development.md`
- API 文档: `docs/zh/api.md`
