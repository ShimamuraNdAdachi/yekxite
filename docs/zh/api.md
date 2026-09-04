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
  - 失败: `400 Bad Request` - 用户名已存在等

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
  - 失败: `401 Unauthorized` - 认证失败

### 3. 用户登出
- **接口**: `POST /api/v1/auth/log-out`
- **描述**: 用户登出，撤销令牌
- **认证**: 需要 Bearer Token
- **响应**:
  - 成功: `200 OK` - 登出成功消息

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
- **描述**: 分页获取所有可见文章列表
- **查询参数**:
  - `content_max_length` (可选): 内容最大长度限制，默认 100
  - `page` (可选): 页码，默认 1
  - `page_size` (可选): 每页条数，默认 10
- **响应**:
  - 成功: `200 OK` - 返回 `{items, total, page, page_size}`

### 2. 创建文章
- **接口**: `POST /api/v1/article/create`
- **描述**: 创建新文章
- **认证**: 需要 Bearer Token
- **请求参数**:
  ```json
  {
    "title": "string (1-100字符)",
    "content": "string (可选，最大10000字符)",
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
    "title": "string (1-100字符)",
    "content": "string (可选，最大10000字符)",
    "is_visible": "boolean"
  }
  ```
- **响应**:
  - 成功: `200 OK` - 返回修改后的文章信息
  - 失败: `403 Forbidden` - 无权限或文章不存在

### 5. 查看用户文章
- **接口**: `GET /api/v1/article/show`
- **描述**: 获取当前用户的特定文章
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `article_id`: 文章ID (字符串)
- **响应**:
  - 成功: `200 OK` - 返回文章详细信息
  - 失败: `404 Not Found` - 文章不存在或无权访问
  - 
### 6. 获取当前用户所有文章ID
- **接口**: `GET /api/v1/article/all-id`
- **描述**: 获取当前用户所有文章的id
- **认证**: 需要 Bearer Token
- **响应**:
  - 成功: `200 OK` - 返回文章ID
  - 失败: `404 Not Found`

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
  - 失败: `404 Not Found`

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
- **路径参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 返回文件元数据

### 2. 删除文件
- **接口**: `GET /api/v1/drive/file/delete`
- **描述**: 删除文件
- **认证**: 需要 Bearer Token
- **路径参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 返回bool

### 3. 获取文件下载链接
- **接口**: `GET /api/v1/drive/file/download-url`
- **描述**: 获取文件的预签名下载链接（OSS）
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `file_id`: 文件的加密ID
- **响应**:
  - 成功: `200 OK` - 返回 `{url, method, expires_at}`

---

## 文件上传模块 (File Upload)

### 1. 获取上传配置
- **接口**: `GET /api/v1/drive/file/upload/config`
- **描述**: 获取文件上传配置信息
- **响应**:
  - 成功: `200 OK` - 返回分片大小、最大文件大小、允许的文件类型等配置

### 2. 创建上传任务
- **接口**: `POST /api/v1/drive/file/upload/task`
- **描述**: 创建文件上传会话，返回上传ID与直传签名；命中已有内容时返回持有证明挑战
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
  - 未命中已有内容: `200 OK` - `data` 为 `{ "upload_id": ..., "signature": {...} }`
  - 命中已有内容: `200 OK` - `data` 为 `{ "challenge": { "challenge_token", "offset", "length", "algorithm", "expires_at" } }`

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
  - 失败: `403 Forbidden` - 持有证明校验失败

### 4. 上传分片文件
- **接口**: `POST /api/v1/drive/file/upload/chunk`
- **描述**: 上传单个文件分片
- **认证**: 需要 Bearer Token
- **表单参数**:
  - `upload_id`: 上传会话ID
  - `chunk_hash`: 分片哈希
  - `chunk`: 分片文件数据
- **响应**:
  - 成功: `200 OK` - 分片上传成功消息

### 5. 上传单个文件
- **接口**: `POST /api/v1/drive/file/upload/single`
- **描述**: 上传单个完整文件（小文件）
- **认证**: 需要 Bearer Token
- **表单参数**:
  - `upload_id`: 上传会话ID
  - `file`: 文件数据
- **响应**:
  - 成功: `200 OK` - 文件上传成功消息

### 6. 合并分片文件
- **接口**: `POST /api/v1/drive/file/upload/complete`
- **描述**: 合并所有分片为完整文件
- **认证**: 需要 Bearer Token
- **查询参数**:
  - `upload_id`: 上传会话ID
- **响应**:
  - 成功: `200 OK` - 文件合并成功消息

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
- `401 Unauthorized` - 未认证或认证失败
- `403 Forbidden` - 权限不足
- `404 Not Found` - 资源不存在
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
- **描述**: 获取指定文件夹的内容（子文件夹和文件）
- **认证**: 需要 Bearer Token
- **路径参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 返回文件夹内容列表，包含子文件夹、文件和面包屑导航

### 3. 获取文件夹元数据
- **接口**: `GET /api/v1/drive/folder/get-data`
- **描述**: 获取指定文件夹的元数据
- **认证**: 需要 Bearer Token
- **路径参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 返回文件夹元数据

### 4. 删除文件夹
- **接口**: `GET /api/v1/drive/folder/delete`
- **描述**: 删除指定文件夹
- **认证**: 需要 Bearer Token
- **路径参数**:
  - `folder_id`: 文件夹的加密ID
- **响应**:
  - 成功: `200 OK` - 返回bool
---

## 文件上传限制

- 支持分片上传，适合大文件
- 允许的文件类型：video/mp4, application/zip
- 分片大小和最大文件大小通过配置接口获取