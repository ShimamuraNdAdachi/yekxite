# 上传流程（OSS 直传）

## 流程

1. GET `/upload/config` → 获取 chunk_size / max_file_size 等配置
2. POST `/upload/task` → 注册上传任务（file_hash + file_size + file_name + file_info + 场景专属 context，云盘为 parent_folder_id）。秒传总开关开启时：
   - 未命中已有内容 → 返回 `upload_id` + OSS 直传签名（`signature`）
   - 命中已有内容（哈希 + size 均匹配）→ 返回持有证明挑战（`challenge`）
   - 总开关关闭时完全不查重：始终返回 `upload_id` + `signature`（客户端可传空 `file_hash`）
3. 命中挑战时（秒传）：客户端读本地文件 `[offset, offset+length)` 区间，计算 `sha256(challenge_token || 区间字节)`，POST `/upload/proof` 提交；校验通过后复用已有 OSS 对象完成绑定（跳过上传）
4. 未命中时：客户端凭签名直传 OSS（文件字节不经过后端）
5. OSS 回调 POST `/callback` → 校验后落地 FileEntity，再按场景处理器落地（云盘：DriveFile + DriveFileShare owner）

## 关键约定

- 秒传去重基于文件级 `file_hash`（前端 `spark-md5` 计算，后端仅用于去重与存储，不重新计算内容哈希）
- **秒传总开关**：`Config.upload.instant_upload_enabled`（默认开启）。关闭后所有上传（含加密文件）都不参与秒传，`/upload/proof` 也会拒绝历史挑战；其优先级高于 `Config.encryption.dedup_enabled_for_encrypted`（后者为预留开关，见下文）。前端从 `/upload/config` 的 `instant_upload_enabled` 获知状态，关闭时跳过 MD5 计算并传空 `file_hash`，后端落库时归一为 NULL；空哈希永不参与去重查询
- **秒传命中不再直接绑定**：服务端签发「持有证明」挑战，从 OSS 随机抽样一个字节区间预计算 `sha256(challenge_token || 区间字节)`，客户端必须证明自己真正持有该内容才能复用已有对象，防止仅凭哈希越权读取他人文件（IDOR）
- 抽样块大小 / 挑战过期 / 限流参数见 `Config.upload.instant_upload_proof_*`；挑战与限流为进程内存态
- 文件字节不经过后端，客户端直传 OSS；后端仅通过 STS 临时凭证签发上传签名
- 上传会话（`UploadTask`）持久化到数据库，会记录 2 小时过期时间（`Config.upload.default_file_upload_session_expiry`）；明文路径的 `handle_callback` 仍不校验 `expired_at`，但**加密分片路径会强制校验**（`part-urls`/`complete` 均拒绝过期任务），并由 `clean_up_stale_multipart_uploads_tasks` 定时清理超时未完成的分片（`Config.cleanup.stale_multipart_clean_up_time`）
- 上传任务 id（`upload_id`）在 API 边界统一使用 hashids 加密字符串（入参 `SecretID`、出参 `SecretIDOut`），仅接受加密字符串、拒绝裸 int；service 与数据库内部仍为自增 int，明文与加密分片路径一致
- 明文文件**整体直传**（不做分片），`Config.upload.chunk.*` 的分片大小/最大文件对明文路径仍是历史遗留配置；加密上传则按 `default_chunk_size` 分块并对接 OSS Multipart Upload
- 前端会调用 `/upload/config` 做上传前预校验（大小上限 / 类型黑名单，配置获取失败时跳过，最终准入仍由后端判定）
- 下载链接由 OSS 预签名生成（`GET /drive/file/download-url`），bucket 以数据库 `FileEntity.uri` 解析为准；上传 bucket 来自 env `OSS_BUCKET`
- 文件元信息存 `file` 表（`FileEntity`），与用户的归属关系存 `drive_file_share` 表（owner/editor/viewer）
- 上传逻辑分层：通用 `FileUploadService` 负责 FileEntity / UploadTask / OSS / 秒传，场景差异由 `UploadSceneHandler` 注入（见 `service/upload/`）；`UploadTask.context`（JSON 列）承载场景专属数据（云盘 `parent_folder_id`、加密参数与 OSS upload_id 等），云盘门面 `DriveFileUploadService` 固定 `DRIVE_FILE` 场景并转发到通用服务

## 加密上传（客户端分块 AES-GCM + OSS Multipart）

由 `/upload/config` 返回的 `encryption_enabled` 决定前端是否展示「加密上传」开关（服务端开关为 `Config.encryption.enabled`）。

1. POST `/upload/multipart/task` → 创建加密任务：后端生成每文件 32 字节 DEK（`os.urandom`）与 8 字节 `content_nonce`，用当前主密钥版本（keyring 中 `encryption.master_key_version` 对应项）包裹后暂存任务上下文，`InitiateMultipartUpload` 拿到 OSS `upload_id`，返回加密参数（`signature.strategy = "multipart"`）+ **首批**分片预签名 URL
2. 客户端逐块：`file.slice()` → AES-GCM 加密（IV = `content_nonce(8) ‖ uint32_be(chunk_index)`，AAD = `"ykx1" ‖ nonce ‖ index`，密文 = 明文 + 16 字节 tag）→ `PUT` 到预签名分片地址；内存中同时只持有一个密文分块
3. 首批地址用尽时 POST `/upload/multipart/part-urls` 按批（上限 `Config.encryption.max_part_url_batch_size`）申请
4. 全部分片上传完 → POST `/upload/multipart/complete`：后端调 OSS `ListParts` 取**权威**分片大小校验（分片号必须恰好覆盖 `1..chunk_count`，非末块 `chunk_size+16`、末块剩余明文+16），以 OSS 的 etag 合并分片，再落地 `FileEntity` + `FileEncryption`（一个事务内）
5. 失败/取消 → POST `/upload/multipart/abort` 清理 OSS 孤儿分片并置任务 FAILED

下载：`GET /drive/file/download-url` 对加密文件额外返回 `encryption`（含解包后的 DEK）；前端按 Range 逐块拉取密文、解密后流式落盘（Chromium 走 File System Access API，其余回退为整份内存下载）。

### 加密上传关键约定

- **非零知识**：DEK 由服务端生成并用主密钥 keyring 中对应版本包裹存储，后端可解密；TLS 终结层可见 DEK；有读权限（owner/editor/viewer）即等于有解密能力。`file_encryption.wrapping_scheme` / `key_version` 是升级到真正端到端加密与主密钥轮换的接缝
- 加密任务**跳过秒传去重**（`file_hash` 与非加密内容语义冲突，且服务端持有证明需读明文区间）：去重代码保留，`Config.encryption.dedup_enabled_for_encrypted` 为预留开关，且**从属于秒传总开关** `Config.upload.instant_upload_enabled`（总开关关闭时一律禁用）。加密文件不存明文 hash，命中只可能是明文对象，复用会造成静默加密降级，因此即使预留开关开启，服务端也回退为正常加密上传；加密落地时 `FileEntity.hash` 置 NULL，使去重结构上不可能命中
- OSS 表单回调只对 PostObject 触发，**不适用于** `CompleteMultipartUpload`；加密任务由客户端凭 Bearer + 任务归属调 `/upload/multipart/complete` 落地，`handle_callback` 对带 `encryption` 上下文的任务直接返回
- 只新增 `file_encryption` 一张表（`create_all` 可在已有库建缺失的新表，但不会 ALTER 旧表）；加密/分片参数全部塞进已有 `UploadTask.context` JSON 列，因此本次无需迁移
- **OSS CORS 是硬前提**：bucket 必须允许 Web 源、方法 `PUT/GET/HEAD`（`PUT` 用于分片上传，`GET` + `Range` 用于下载解密）。分片 ETag 由服务端经 `ListParts` 获取，客户端不读取响应头，因此无需暴露 `ETag`

### 主密钥版本与轮换

主密钥不再是一个固定值，而是一个按版本号索引的 keyring：

- `E2EE_MASTER_KEYS`（`.env`）：JSON 对象，形如 `{"1": "<secret>", "2": "<secret>"}`，键是版本号，值是原始密钥（服务端用 SHA-256 派生 Fernet key）。
- `E2EE_MASTER_KEY`（旧变量）：兼容回退。未配置 `E2EE_MASTER_KEYS` 时作为 v1；已配置但 JSON 中没有 v1 时，也会自动补为 v1（便于「只新增新版本、暂留旧变量」的滚动轮换）。两者都声明 v1 且值不同时以 `E2EE_MASTER_KEYS` 为准并告警。
- **当前写入版本**：默认取 `config.yml` 的 `encryption.master_key_version`（仓库默认 `1`）；部署环境可用环境变量 `ENCRYPTION__MASTER_KEY_VERSION` 覆盖。优先级为「环境变量 > `backend/.env` > `config.yml`」。新 DEK 一律用它包裹；启动时若该版本不在 keyring 中，应用直接启动失败。
- 读取时按 `file_encryption.key_version` 分派：旧版本记录用旧 key 解包，新文件用当前版本包裹。`file_encryption.wrapping_scheme` 目前只支持 `server_master_v1`。
- 解包失败（版本缺失 / 密钥不匹配 / 密文损坏 / 未知 scheme）返回 500 `file encryption key unavailable`，detail 携带 `reason` / `file_id` / `key_version` / `wrapping_scheme`，并写入 `app.log`，不再是不可诊断的裸 500。
- 上传任务在 `UploadTask.context` 中记录创建时的 `key_version`；`complete` 时先用该版本解包，再按**当前写入版本**重新包裹写入 `file_encryption`。因此任务创建后发生轮换也能正确落地，但旧 key 必须保留到在途任务结束。

**推荐配置形态**：`config.yml` 只保留默认可启动的写版本，轮换状态按环境用环境变量覆盖，避免一份 `config.yml` 强迫所有环境同时切版本。

```yaml
# backend/config.yml（提交进 Git）
encryption:
  master_key_version: 1
```

```dotenv
# 已轮换环境（backend/.env 或部署环境变量）
E2EE_MASTER_KEYS={"1": "<secret1>", "2": "<secret2>"}
ENCRYPTION__MASTER_KEY_VERSION=2
```

**轮换步骤**（v1 → v2 为例）：

1. 备份当前 keyring；在 `E2EE_MASTER_KEYS` 中同时保留 v1 与 v2，并在该环境的部署配置里把 `ENCRYPTION__MASTER_KEY_VERSION` 设为 `2`（单环境也可直接改 `config.yml`），滚动发布后端（此时双读、新写入走 v2）。
2. 演练：`cd backend && uv run python rewrap_dek.py --dry-run`，确认所有旧记录都能解包（`failed` 为 0）。
3. 迁移：`uv run python rewrap_dek.py --batch-size 500`（可加 `--source-version 1` 只迁移指定版本、`--limit` 做灰度）。脚本按主键 keyset 分批、每批独立提交，中断后重复执行即续跑；有失败记录时退出码为 1，失败行保持原样并在下次运行重试。
4. 验证：再次 `--dry-run` 应扫描到 0 条旧版本；也可直接查 `SELECT key_version, count(*) FROM file_encryption GROUP BY key_version`。
5. 等待 `upload_task` 中旧版本任务全部完成/过期清理后，才从 `E2EE_MASTER_KEYS` 移除 v1（提前移除会让在途任务与未迁移记录永久不可解）。

> 主密钥丢失 = 已加密文件永久不可恢复。keyring 必须离线备份，且备份与恢复演练属于上线前置条件。
