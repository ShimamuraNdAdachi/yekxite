# 上传流程（OSS 直传）

## 流程

1. GET `/upload/config` → 获取 chunk_size / max_file_size 等配置
2. POST `/upload/task` → 注册上传任务（file_hash + file_size + file_name + file_info + 场景专属 context，云盘为 parent_folder_id）：
   - 未命中已有内容 → 返回 `upload_id` + OSS 直传签名（`signature`）
   - 命中已有内容（哈希 + size 均匹配）→ 返回持有证明挑战（`challenge`）
3. 命中挑战时（秒传）：客户端读本地文件 `[offset, offset+length)` 区间，计算 `sha256(challenge_token || 区间字节)`，POST `/upload/proof` 提交；校验通过后复用已有 OSS 对象完成绑定（跳过上传）
4. 未命中时：客户端凭签名直传 OSS（文件字节不经过后端）
5. OSS 回调 POST `/callback` → 校验后落地 FileEntity，再按场景处理器落地（云盘：DriveFile + DriveFileShare owner）

## 关键约定

- 秒传去重基于文件级 `file_hash`（前端 `spark-md5` 计算，后端仅用于去重与存储，不重新计算内容哈希）
- **秒传命中不再直接绑定**：服务端签发「持有证明」挑战，从 OSS 随机抽样一个字节区间预计算 `sha256(challenge_token || 区间字节)`，客户端必须证明自己真正持有该内容才能复用已有对象，防止仅凭哈希越权读取他人文件（IDOR）
- 抽样块大小 / 挑战过期 / 限流参数见 `Config.local_storage.upload.instant_upload_proof_*`；挑战与限流为进程内存态
- 文件字节不经过后端，客户端直传 OSS；后端仅通过 STS 临时凭证签发上传签名
- 上传会话（`UploadTask`）持久化到数据库，会记录 2 小时过期时间（`Config.local_storage.upload.default_file_upload_session_expiry`）；**过期目前只记录不强制**——`handle_callback` 不校验 `expired_at`，也没有清理任务
- 文件**整体直传**（不做分片）；`Config.local_storage.chunk.*` 里的分片大小 5MB、最大文件 50GB 是历史遗留配置，当前前端**并未调用上传配置接口**，因此没有客户端大小预校验（后端仍会按 `default_max_file_size` 校验 `file_size`）
- 下载链接由 OSS 预签名生成（`GET /drive/file/download-url`），bucket 以数据库 `FileEntity.uri` 解析为准；上传 bucket 来自 env `OSS_BUCKET`
- 文件元信息存 `file` 表（`FileEntity`），与用户的归属关系存 `drive_file_share` 表（owner/editor/viewer）
- 上传逻辑分层：通用 `FileUploadService` 负责 FileEntity / UploadTask / OSS / 秒传，场景差异由 `UploadSceneHandler` 注入（见 `service/upload/`）；`UploadTask.context`（JSON 列）承载场景专属数据（云盘 `parent_folder_id` 等），云盘门面 `DriveFileUploadService` 固定 `DRIVE_FILE` 场景并转发到通用服务
