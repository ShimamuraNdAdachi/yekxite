# API 接口文档

## 项目概述
这是一个基于 FastAPI 的 Web 应用，提供用户认证、文章管理和文件上传等功能。

**基础URL**: `/api/v1`

---

## 认证模块 (Auth)

### 1. 用户注册
- **接口**: `POST /api/v1/auth/sign-up`
- **描述**: 创建新用户账户
- **请求参数**:
  ```json
  {
    "user_name": "string (1-15字符，字母开头，可包含字母、数字、下划线)",
    "password": "string (3-20字符)",
    "nick_name": "string (可选，最大255字符)",
    "email": "string (可选，邮箱格式)"
  }
  ```
- **响应**:
  - 成功: `201 Created` - 返回用户信息
  - 失败: `403 Forbidden` - 用户名或邮箱已存在

### 2. 用户登录
- **接口**: `POST /api/v1/auth/sign-in`
- **描述**: 用户登录获取访问令牌
- **请求参数**:
  ```json
  {
    "unique_identifier": "string (用户名或邮箱)",
    "password": "string"
  }
  ```
- **响应**:
  - 成功: `200 OK` - 返回 access_token 和 refresh_token
  - 失败: `403 Forbidden` - 认证失败；`401 Unauthorized` - 令牌缺失/失效

### 3. 用户登出
- **接口**: `POST /api/v1/auth/log-out`
- **描述**: 用户登出，撤销整个会话（请求头中的 access_token 以及与之配对的 refresh_token）
- **认证**: 需要 Bearer Token
- **响应**:
  - 成功: `200 OK` - 登出成功消息

### 4. 刷新访问令牌
- **接口**: `POST /api/v1/auth/refresh`
- **描述**: 用登录时下发的 refresh_token 换取新的 access_token（refresh_token 不轮换，可重复使用至其过期；`log-out` 会连同该 refresh_token 一起撤销）
- **认证**: 无需 Authorization 头，凭请求体中的 refresh_token 校验
- **请求参数**:
  ```json
  {
    "refresh_token": "string (登录接口返回的 refresh_token)"
  }
  ```
- **响应**:
  - 成功: `200 OK` - 返回新的 access_token
    ```json
    {
      "success": true,
      "message": "Refresh Token Success!",
      "detail": null,
      "data": { "access_token": "string" }
    }
    ```
  - 失败: `400 Bad Request` - 请求体缺失/格式错误；`401 Unauthorized` - refresh_token 无效或已过期

---

## 用户模块 (User)

### 1. 获取当前用户信息
- **接口**: `POST /api/v1/user/me`
- **描述**: 获取当前登录用户的信息
- **认证**: 需要 Bearer Token
- **响应**:
  - 成功: `200 OK` - 返回用户详细信息

---

## 管理模块 (Admin)

> 仅 `admin` 角色可访问，缺少权限返回 `403 Forbidden`。

### 1. 用户列表
- **接口**: `GET /api/v1/admin/users`
- **描述**: 分页获取所有用户
- **认证**: 需要 Bearer Token（admin 角色）
- **查询参数**:
  - `page` (可选): 页码，默认 1
  - `page_size` (可选): 每页条数，默认 10
- **响应**:
  - 成功: `200 OK` - 返回 `{items, total, page, page_size}`，item 含加密 `id`、`user_name`、`nick_name`、`email`、`role`、`created_at`

### 2. 修改用户角色
- **接口**: `POST /api/v1/admin/users/{user_id}/role`
- **描述**: 修改指定用户的角色
- **认证**: 需要 Bearer Token（admin 角色）
- **路径参数**:
  - `user_id`: 用户的加密ID
- **请求参数**:
  ```json
  { "role": "admin | user | guest" }
  ```
- **响应**:
  - 成功: `200 OK` - 返回更新后的用户信息
  - 失败: `403 Forbidden` - 无权限或尝试修改自己角色

---

## 文章模块 (Article)

### 1. 获取文章列表
- **接口**: `POST /api/v1/article/list`
- **描述**: 分页获取所有可见文章列表（无需登录）
- **查询参数**:
  - `content_max_length` (可选): 内容最大长度限制，默认 10000，超出上限时被夹到上限
  - `page` (可选): 页码，默认 1
  - `page_size` (可选): 每页条数，默认 10
- **响应**:
  - 成功: `200 OK` - 返回 `{items, total, page, page_size}`
  - 失败: `400 Bad Request` - `page` / `page_size` 越界（`page >= 1`，`1 <= page_size <= 100`）

### 2. 创建文章
- **接口**: `POST /api/v1/article/create`
- **描述**: 创建新文章
- **认证**: 需要 Bearer Token
- **请求参数**:
  ```json
  {
    "title": "string (1-100字符)",
    "content": "string (可选，最大1000000字符)",
    "is_visible": "boolean"
  }
  ```
- **响应**:
  - 成功: `201 Created` - 返回创建的文章信息

### 3. 删除文章
- **接口**: `POST /api/v1/article/delete`
- **描述**: 删除指定文章（仅文章所有者）
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `article_id`: 文章ID
- **响应**:
  - 成功: `200 OK` - 删除成功消息
  - 失败: `403 Forbidden` - 无权限或文章不存在

### 4. 修改文章
- **接口**: `POST /api/v1/article/modify`
- **描述**: 修改指定文章（仅文章所有者）
- **认证**: 需要 Bearer Token
- **请求参数**:
  ```json
  {
    "id": "string (必填，文章加密ID)",
    "title": "string (1-100字符)",
    "content": "string (可选，最大1000000字符)",
    "is_visible": "boolean"
  }
  ```
- **响应**:
  - 成功: `200 OK` - 返回修改后的文章信息
  - 失败: `403 Forbidden` - 无权限或文章不存在
  - 失败: `422 Unprocessable Entity` - 缺少 `id` 或文章ID非法

### 5. 查看用户文章
- **接口**: `GET /api/v1/article/show`
- **描述**: 获取当前用户的特定文章
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `article_id`: 文章ID (字符串)
- **响应**:
  - 成功: `200 OK` - 返回文章详细信息
  - 失败: `403 Forbidden` - 文章不属于当前用户；`422` - 文章ID非法

### 6. 获取当前用户所有文章ID
- **接口**: `GET /api/v1/article/all-id`
- **描述**: 获取当前用户所有文章的id
- **认证**: 需要 Bearer Token
- **响应**:
  - 成功: `200 OK` - 返回文章ID

### 7. 获取当前用户所有截断文章
- **接口**: `GET /api/v1/article/my-articles`
- **描述**: 分页获取当前用户所有截断文章
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `content_max_length` (可选): 内容最大长度限制，默认 10000
  - `page` (可选): 页码，默认 1
  - `page_size` (可选): 每页条数，默认 10
- **响应**:
  - 成功: `200 OK` - 返回 `{items, total, page, page_size}`
  - 失败: `400 Bad Request` - `page` / `page_size` 越界（`page >= 1`，`1 <= page_size <= 100`）

### 8. 查看公开文章详情
- **接口**: `GET /api/v1/article/public-show`
- **描述**: 无需登录，获取单篇可见文章的完整内容
- **查询参数**:
  - `article_id`: 文章ID (字符串)
- **响应**:
  - 成功: `200 OK` - 返回文章详细信息（含完整内容）
  - 不存在或不可见: `200 OK` - `data` 为 `null`
---

## 文件模块 (File)

### 1. 文件元数据
- **接口**: `GET /api/v1/drive/file/get-data`
- **描述**: 获取文件元数据
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `file_id`: 文件的加密ID
- **响应**:
  - 成功: `200 OK` - 返回文件元数据；已软删除的文件返回 `data` 为 `null`
  - 失败: `403 Forbidden` - 文件不属于当前用户

### 2. 删除文件
- **接口**: `GET /api/v1/drive/file/delete`
- **描述**: 软删除文件（仅 OWNER 可执行）
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `file_id`: 文件的加密ID
- **响应**:
  - 成功: `200 OK` - 操作结果在 `success` 字段，`data` 为 `null`
  - 失败: `403 Forbidden` - 非 OWNER 或文件不属于当前用户

### 3. 获取文件下载链接
- **接口**: `GET /api/v1/drive/file/download-url`
- **描述**: 获取文件的预签名下载链接（OSS）
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `file_id`: 文件的加密ID
- **响应**:
  - 成功: `200 OK` - 返回 `{url, method, expires_at}`
  - 失败: `403 Forbidden` - 文件不属于当前用户
  - 失败: `500 Internal Server Error` - 加密文件的主密钥版本或包裹方案不可用（`message` 为 `file encryption key unavailable`，detail 含 `reason` / `key_version` / `file_id`）

---

## 文件上传模块 (File Upload)

### 1. 获取上传配置
- **接口**: `GET /api/v1/drive/file/upload/config`
- **描述**: 获取文件上传配置信息（`allowed_types` / `disallowed_types` 目前为占位值，后端未强制校验）
- **响应**:
  - 成功: `200 OK` - 返回最大文件大小、分片大小、允许的文件类型等配置，秒传总开关（`instant_upload_enabled`，false 时客户端跳过 MD5 计算），以及加密上传能力（`encryption_enabled` / `encryption_algorithm` / `min_part_size` / `part_url_batch_size`）

### 2. 创建上传任务
- **接口**: `POST /api/v1/drive/file/upload/task`
- **描述**: 创建文件上传会话，返回上传任务加密ID与直传签名；命中已有内容时返回持有证明挑战
- **认证**: 需要 Bearer Token
- **请求参数**:
  ```json
  {
    "file_hash": "string (文件哈希)",
    "file_size": "integer (文件大小，字节)",
    "file_name": "string (文件名)",
    "file_info": "string (可选，文件元信息)",
    "parent_folder_id": "string (可选，父文件夹加密ID)"
  }
  ```
- **响应**:
  - 未命中已有内容: `200 OK` - `data` 为 `{ "upload_id": "string (上传任务加密ID)", "signature": {...} }`
  - 命中已有内容: `200 OK` - `data` 为 `{ "challenge": { "challenge_token", "offset", "length", "algorithm", "expires_at" } }`
  - 失败: `400 Bad Request` - 文件名非法或 `file_size` 超出 `0-50GB`
  - 失败: `403 Forbidden` - `parent_folder_id` 不属于当前用户
  - 失败: `429 Too Many Requests` - 秒传命中过于频繁（疑似哈希探测）

### 3. 提交秒传持有证明
- **接口**: `POST /api/v1/drive/file/upload/proof`
- **描述**: 提交持有证明，通过后复用已有 OSS 对象完成秒传绑定
- **认证**: 需要 Bearer Token
- **请求参数**:
  ```json
  {
    "challenge_token": "string (挑战令牌)",
    "proof_hash": "string (sha256(challenge_token || 本地文件区间字节) 的 hex)"
  }
  ```
- **响应**:
  - 成功: `200 OK` - `data` 为 `{ "instant": true }`
  - 失败: `400 Bad Request` - 秒传总开关已关闭（`instant_upload_enabled=false`）
  - 失败: `403 Forbidden` - 持有证明校验失败

### 4. 创建加密分片上传任务
- **接口**: `POST /api/v1/drive/file/upload/multipart/task`
- **描述**: 创建客户端加密（分块 AES-GCM + OSS Multipart）上传任务，返回 DEK / nonce / 分块参数与**首批**分片预签名地址
- **认证**: 需要 Bearer Token
- **请求参数**: 同「创建上传任务」（`file_hash` 对加密内容仅作审计，不参与去重；即使预留开关 `dedup_enabled_for_encrypted` 开启也会回退为正常加密上传）
- **响应**:
  - 成功: `200 OK` - `data` 为 `{ "upload_id": "string (上传任务加密ID)", "signature": { "strategy": "multipart", "multipart": { ... } } }`
  - 失败: `400 Bad Request` - 文件名非法 / 大小非法 / 服务端未开启加密上传（`Config.encryption.enabled=false`）
  - 失败: `403 Forbidden` - `parent_folder_id` 不属于当前用户

### 5. 按批申请分片上传地址
- **接口**: `POST /api/v1/drive/file/upload/multipart/part-urls`
- **描述**: 首批地址用尽后按批申请分片预签名 URL
- **认证**: 需要 Bearer Token（同时校验任务归属与未过期）
- **请求参数**: `{ "upload_id": "string (上传任务加密ID)", "part_numbers": [integer] }`（1 个起，硬上限 1000）
- **响应**:
  - 成功: `200 OK` - `data` 为 `{ "parts": [ { "part_number", "url", "method": "PUT", "headers", "expires_at" } ] }`
  - 失败: `400 Bad Request` - 批次超过 `Config.encryption.max_part_url_batch_size` 或 `part_number` 越界
  - 失败: `403 Forbidden` - 任务不属于当前用户 / 已过期

### 6. 完成加密分片上传
- **接口**: `POST /api/v1/drive/file/upload/multipart/complete`
- **描述**: 后端以 OSS `ListParts` 的**权威**分片大小为准确认完整性后合并分片并落地（幂等；客户端上报的分片信息不参与决策）
- **认证**: 需要 Bearer Token
- **请求参数**: `{ "upload_id": "string (上传任务加密ID)" }`
- **响应**:
  - 成功: `200 OK` - `data` 为 `{ "file_id": integer|null, "instant": false }`（重复调用返回 `file_id: null`）
  - 失败: `400 Bad Request` - 分片缺失或长度不符合加密布局
  - 失败: `403 Forbidden` - 任务不属于当前用户 / 已过期 / 非分片任务

### 7. 中止加密分片上传
- **接口**: `POST /api/v1/drive/file/upload/multipart/abort`
- **描述**: 中止任务并清理 OSS 已上传分片（幂等；已完成的任务不做处理）
- **认证**: 需要 Bearer Token
- **请求参数**: `{ "upload_id": "string (上传任务加密ID)" }`
- **响应**:
  - 成功: `200 OK` - `data` 为 `{ "aborted": true }`
  - 失败: `403 Forbidden` - 任务不属于当前用户 / 非分片任务

> 明文上传只有前三步：客户端拿到 `signature` 后用 OSS PostObject 表单**整体直传**对象存储，
> 文件字节不经过后端；上传完成后由 OSS 回调后端落地元数据。
> 加密上传走第 4–7 步：客户端分块加密后 `PUT` 分片地址，再由 `/multipart/complete` 落地
> （OSS 表单回调只对 PostObject 触发，不适用于 `CompleteMultipartUpload`）。
> 历史版本存在过分片上传接口（`upload/chunk`、`upload/single`、`upload/complete`），现已移除，
> 请求这些路径会返回 `404`。

---

## 工具模块 (Utils)

### 1. 健康检查
- **接口**: `GET /api/v1/utils/health-check`
- **描述**: 服务健康状态检查
- **响应**:
  - 成功: `200 OK` - 服务正常运行

---

## 响应格式

所有接口统一使用以下响应格式：

```json
{
  "message": "string (提示消息)",
  "detail": "string (详细信息，可选)",
  "data": "object (返回数据，可选)",
  "success": "boolean (操作是否成功)"
}
```

## 错误码说明

- `200 OK` - 请求成功
- `201 Created` - 资源创建成功
- `400 Bad Request` - 请求参数错误
- `401 Unauthorized` - 未认证或令牌失效
- `403 Forbidden` - 权限不足（含登录失败、资源不属于当前用户）
- `404 Not Found` - 资源不存在
- `409 Conflict` - 状态冲突（如文件夹祖先链成环）
- `422 Unprocessable Entity` - 参数格式/加密ID非法
- `429 Too Many Requests` - 触发限流（如秒传命中过于频繁）
- `500 Internal Server Error` - 服务器内部错误

## 认证方式

使用 Bearer Token 认证，在请求头中添加：
```
Authorization: Bearer {access_token}
```

## 文件夹管理模块 (Folder Management)

### 1. 创建文件夹
- **接口**: `POST /api/v1/drive/folder/create-folder`
- **描述**: 创建新文件夹
- **认证**: 需要 Bearer Token
- **请求参数**:
  ```json
  {
    "folder_name": "string (文件夹名称)",
    "parent_id": "string (可选，父文件夹的加密ID)"
  }
  ```
- **响应**:
  - 成功: `200 OK` - 返回创建的文件夹信息

### 2. 获取文件夹内容
- **接口**: `GET /api/v1/drive/folder/{folder_id}/items`
- **描述**: 获取指定文件夹的内容（子文件夹和文件）；根目录用哨兵值 `home` 代替嵌套 ID
- **认证**: 需要 Bearer Token
- **路径参数**:
  - `folder_id`: 文件夹的加密ID，或根目录哨兵 `home`
- **响应**:
  - 成功: `200 OK` - 返回文件夹内容列表，包含子文件夹、文件和面包屑导航
  - 失败: `403 Forbidden` - 文件夹不属于当前用户
  - 失败: `422 Unprocessable Entity` - 文件夹ID非法

### 3. 获取文件夹元数据
- **接口**: `GET /api/v1/drive/folder/get-data`
- **描述**: 获取指定文件夹的元数据
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 返回文件夹元数据
  - 失败: `403 Forbidden` - 文件夹不属于当前用户

### 4. 删除文件夹
- **接口**: `GET /api/v1/drive/folder/delete`
- **描述**: 软删除指定文件夹（仅所有者可执行）
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 操作结果在 `success` 字段，`data` 为 `null`
  - 失败: `403 Forbidden` - 文件夹不属于当前用户

---

## OSS 回调模块 (Callback)

### 1. 上传回调
- **接口**: `POST /api/v1/callback`
- **描述**: OSS 上传完成后的回调入口；**不需要 Bearer Token**，改为校验 OSS 的 `Authorization` 与 `x-oss-pub-key-url` 签名
- **表单参数**（`application/x-www-form-urlencoded`）:
  - `object`: 对象 key（注册上传任务时签发的 `object_key`）
  - `size`: 文件字节数，必须与注册任务时一致
- **响应**:
  - 成功: `200 OK` - 落地 FileEntity，并按 `task.scene` 走场景处理器（云盘：DriveFile + DriveFileShare owner）
  - 失败: `400 Bad Request` - 缺少必填字段或 size 非数字/与任务不一致
  - 失败: `403 Forbidden` - 验签失败，或找不到对应上传任务
- **幂等性**: 同一 `object` 重复回调只会落地一次（任务已是 COMPLETED 时直接返回成功）

---

## 文件上传限制

- 明文上传将整个文件通过 OSS PostObject 表单直传到对象存储，**不做分片上传**
- 加密上传（第 4–7 步）按分块 AES-GCM 加密后 `PUT` 密文分片（OSS Multipart Upload），分块大小为 `Config.upload.chunk.default_chunk_size`（5 MiB）
- 允许的文件类型：video/mp4, application/zip（该列表目前仅为约定值，后端未强制校验）
- 单文件最大 50GB、分片大小等参数通过上传配置接口获取（`max_chunks` 为历史遗留字段，当前无实际作用）
- 秒传去重：`upload.instant_upload_enabled`（默认开启）开启时，上传前先按 `file_hash` 查重，命中后需通过持有证明校验才会复用已有 OSS 对象；总开关关闭时不查重、不签发挑战，所有上传均为普通上传，`/upload/proof` 返回 400