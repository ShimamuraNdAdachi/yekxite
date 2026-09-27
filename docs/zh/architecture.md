# 架构与目录结构

## 项目概况

全栈文件管理系统（云盘 + 文章），文件通过 OSS 直传上传（STS 临时凭证）并支持秒传去重，另含文章管理模块。

## 技术栈

- **后端**: FastAPI + SQLModel，Python 3.14+，入口 `backend/main.py`
- **前端**: React 19 + TypeScript + Vite + TailwindCSS v4，入口 `web/src/main.tsx`
- **数据库**: PostgreSQL（生产）/ SQLite（开发），连接串在 `.env` 的 `DATABASE_URL`
- **认证**: JWT（access + refresh token）
- **包管理**: 后端 uv，前端 npm

## 目录结构

```
backend/app/
  api/routes/drive/file/upload.py   # 上传路由（config / task / proof / multipart/*）
  api/routes/drive/file/file.py     # 文件数据 / 删除 / 下载链接
  api/routes/drive/folder/folder.py # 文件夹管理
  api/routes/article.py             # 文章接口（list/create/show/public-show 等）
  service/file_upload_service.py        # 通用上传编排（注册任务 → 直传签名 → 回调/加密分片落地）
  service/drive_file_upload_service.py  # 云盘上传门面（固定 DRIVE_FILE 场景，转发到通用服务）
  service/file_encryption_service.py    # 文件加密元数据（DEK 包裹/解包、下载解密参数）
  service/upload/                       # 场景处理器（协议 + 注册表 + 云盘场景）
  service/upload_callback_service.py    # OSS 回调入口（统一走通用服务，按 task.scene 落地）
  service/upload_task_service.py        # 上传会话状态机（含超时分片任务查询）
  service/storage/                  # 存储 facade（OSS / 数据库 backend，含 OSS Multipart）
  entity/persistent/upload_task.py  # 上传会话（持久化，记录 2 小时过期时间）
  entity/persistent/file_encryption.py  # 文件加密元数据（独立新表，加密即存在行，无需迁移）
  core/config.py                    # 全局配置（最大文件 50GB、加密开关等，读 config.yml/.env）
  scheduled_task/tasks.py           # 定时任务（token 清理 / 超时分片上传清理）
web/src/
  pages/DrivePage.tsx               # 云盘主页面（只做组合与交互）
  hooks/useDirectory.ts             # 目录加载（可中止请求、防切换竞态）
  hooks/useFileUpload.ts            # 上传流程（预校验 → MD5 → 秒传证明/直传，或加密分片上传）
  hooks/useCurrentUser.ts           # 启动时加载当前用户信息
  components/drive/                 # Breadcrumbs / FolderRow / FileRow / CreateFolderForm
  api/file.ts                       # 上传 API 封装（含 multipart 四个接口）
  utils/crypto.ts                   # 客户端分块 AES-GCM（与后端逐字节一致的加密布局）
  utils/file.ts                     # 文件工具（MD5 计算、OSS 直传、加密分片上传、下载解密）
  utils/http.ts                     # 错误文案提取与 401 判定
  types/index.ts                    # 全局类型定义
```

## 权限模型 (RBAC)

系统级权限采用「固定角色 + 代码硬编码权限集」，与资源级 ACL（文件/文章所有权）分离。

- **角色**：`User.role`（`enum`：`ADMIN` / `USER` / `GUEST`），注册默认 `USER`。
- **权限码**：`enum/permission.py` 定义 `Permission(StrEnum)`（当前仅 `USER_MANAGE`），`ROLE_PERMISSIONS` 映射角色 → 权限集合。
- **强制校验**：`api/deps.py` 的 `require_permission(permission)` 依赖工厂，路由用 `Depends(require_permission(...))` 注入；角色不足抛 `PermissionDeniedException`（403）。
- **admin 接口**：`api/routes/admin.py`（`GET /admin/users`、`POST /admin/users/{id}/role`），管理员可查看用户、修改角色，禁止修改自己角色。
- **首个 admin**：`backend/app/scripts/promote_user.py`，运行 `cd backend && uv run python -m app.scripts.promote_user <user_name> admin`。
- **资源级 ACL**（不变）：文件夹 `Folder.user_id`、文件 `DriveFileShare`（owner/editor/viewer）、文章 `ArticleUserLink`。
- 前端：`RequireRole` 组件做角色路由守卫，`Navbar` 按角色显示 Admin 入口，`AdminUsersPage` 提供用户管理界面。
