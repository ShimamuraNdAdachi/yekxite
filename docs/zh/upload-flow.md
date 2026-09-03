# 上传流程（OSS 直传）

## 流程

1. GET `/upload/config` → 获取 chunk_size / max_file_size 等配置
2. POST `/upload/task` → 注册上传任务（file_hash + file_size + file_name + file_info + parent_folder_id），返回 upload_id + OSS 直传签名（signature）；若 file_hash 已存在则秒传直接绑定返回 `instant`
3. 客户端凭签名直传 OSS（文件字节不经过后端）
4. OSS 回调 POST `/callback` → 校验后落地 FileEntity + DriveFile + DriveFileShare（owner）

## 关键约定

- 秒传去重基于文件级 `file_hash`（前端 `spark-md5` 计算，后端仅用于去重与存储，不重新计算内容哈希）
- 文件字节不经过后端，客户端直传 OSS；后端仅通过 STS 临时凭证签发上传签名
- 上传会话（`UploadTask`）持久化到数据库，默认 2 小时过期（`Config.local_storage.upload.default_file_upload_session_expiry`）
- 分片大小默认 5MB（`Config.local_storage.chunk.default_chunk_size`）、最大文件 50GB（`default_max_file_size`）
- 下载链接由 OSS 预签名生成（`GET /drive/file/download-url`），bucket 以数据库 `FileEntity.uri` 解析为准；上传 bucket 来自 env `OSS_BUCKET`
- 文件元信息存 `file` 表（`FileEntity`），与用户的归属关系存 `drive_file_share` 表（owner/editor/viewer）
