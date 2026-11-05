# 云盘客户端加密（E2EE）缺口补齐计划

> **文档状态**：Draft（待评审）
> **创建日期**：2026-10-23
> **最后更新**：2026-11-05
> **适用分支**：`feat/drive-e2ee-upload`
> **核实基准**：`551080c`（2026-10-23）
> **关联文档**：[上传流程](upload-flow.md) · [API 文档](api.md) · [架构](architecture.md) · [前端问题清单](frontend-issues.md)
> **计划范围**：云盘客户端加密上传/下载（服务端托管 DEK 模型）；不包含文章加密
>
> 状态说明：Draft = 待评审；In progress = 实施中；Done = 已验收；Cancelled = 取消。
> 文中的行号基于核实基准 commit；实施时优先按函数/符号定位，行号仅作线索。

---

## 1. 结论

当前加密上传主链路可以跑通，但按现有设计承诺仍有 **17 处确认缺口**：**7 High / 7 Medium / 3 Low**。

这些缺口可以归为四类：

1. **长耗时与大文件不可用**：预签名 URL 实际只有 15 分钟、任务固定 2 小时过期、`complete` 崩溃后无法恢复。
2. **生产数据模型不匹配**：PostgreSQL 的 size 列是 32-bit `INTEGER`，超过 2GiB 即写入失败；加密实际上限是 48.83GiB，而文档宣称 50GB。
3. **密钥生命周期缺失**：`key_version` / `wrapping_scheme` 只写不读，主密钥无法轮换；丢失主密钥会永久失去全部加密文件。
4. **体验与文档不一致**：取消语义、HTTPS 前置条件、配置缓存、API 文档与实现存在偏差。

本计划按「先可用、再容量、后密钥、最后体验」拆成 4 个批次。**B0 完成后**，长耗时上传/下载与 `complete` 幂等达到可上线标准；**B1 完成后**，大文件上限在 PostgreSQL 上可落地，文档与真实上限一致；**B2 完成后**，主密钥具备轮换与恢复能力；**B3 收尾** UX 与文档。

---

## 2. 背景

### 2.1 设计基线

| 项 | 当前设计 |
|---|---|
| 密钥模型 | 服务端为每个文件生成 32 字节 DEK，用 `E2EE_MASTER_KEY` 派生的 Fernet 密钥包裹；后端可解密，**非零知识 E2EE** |
| 分块布局 | 明文块 5 MiB；密文 = 明文 + 16 字节 GCM tag；IV = `content_nonce(8) ‖ uint32_be(chunk_index)`；AAD = `"ykx1" ‖ nonce ‖ index` |
| 上传链路 | 创建任务 → `InitiateMultipartUpload` → 批量签发 `UploadPart` 预签名 URL → 客户端逐块加密 PUT → `complete` → `ListParts` 权威校验 → `CompleteMultipartUpload` → DB 落地 |
| 下载链路 | `download-url` 返回预签名 URL + `encryption`（含解包后的 DEK）；前端按 Range 逐块拉取并 AES-GCM 解密 |
| 持久化 | `file` + `file_encryption`；任务期数据（wrapped DEK、OSS upload_id）放在 `upload_task.context` JSON 列 |
| 上限 | 50GiB 配置、10,000 分片、2 小时任务过期 |
| 升级接缝 | `file_encryption.wrapping_scheme` / `key_version` 预留密钥轮换与未来公钥 E2EE |

### 2.2 审计口径

- 按 9 个维度并行扫描：密钥与配置、任务生命周期、OSS Multipart、下载与解密、前端状态机、数据库模型、文档、安全边界、运维。
- 44 条原始候选 → 去重为 25 条 → 逐条做「实现是否真的缺失 + 是否属于当前设计范围」双重核验。
- 最终 **17 条确认缺口**；另有 **12 条实现层问题**被判为不属于当前设计承诺，记录在第 8 节 backlog。
- 非零知识密钥模型、只加密内容不加密文件名/目录、软删除不物理回收等，属于设计边界，不计入缺口。

### 2.3 严重度定义

| 严重度 | 定义 |
|---|---|
| **High** | 正常使用或运维中会直接导致失败、数据不可恢复，或与已声明的设计承诺冲突 |
| **Medium** | 属于设计范围，但触发条件较窄或只影响局部功能 |
| **Low** | 外围、体验或文档一致性问题 |

---

## 3. 缺口总览

| ID | 严重度 | 缺口 | 关键证据 | 批次 |
|---|---|---|---|---|
| E2EE-01 | **High** | 主密钥版本只写不读，无法轮换/迁移 | `core/config.py:59`、`utils/encryption.py:21-23`、`service/file_encryption_service.py:51-53` | B2 |
| E2EE-02 | **High** | 预签名 URL 实际 15 分钟过期，且客户端不复用 `expires_at` | `storage/oss/oss_service.py:229-234,293-298`、`web/src/utils/file.ts:181-219,320-336` | B0 |
| E2EE-03 | **High** | OSS 合并与 DB 落地非原子，崩溃后不可恢复 | `service/file_upload_service.py:459-464`、`scheduled_task/tasks.py:24-31` | B0 |
| E2EE-04 | **High** | 固定 2 小时任务 TTL 与 50GB 上传冲突 | `service/file_upload_service.py:259,443,497`、`config.yml:18` | B0 |
| E2EE-05 | **High** | PostgreSQL size 列是 32-bit `INTEGER` | `entity/persistent/file.py:13`、`upload_task.py:15`、`file_encryption.py:29` | B1 |
| E2EE-06 | **High** | 主密钥备份/丢失/轮换无文档与恢复路径 | `backend/.env.example:15-16`、`backend/generate_secret_key.py:6` | B2 |
| E2EE-07 | **High** | 非 Chromium 下载回退整份明文进内存，无上限 | `web/src/utils/file.ts:338-364` | B1 |
| E2EE-08 | Medium | 加密实际上限 48.83GiB，文档宣称 50GB | `service/file_upload_service.py:218-226`、`docs/zh/api.md:449` | B1 |
| E2EE-09 | Medium | `complete` 失败不 abort、不重试 | `web/src/utils/file.ts:234`、`upload-flow.md:36` | B0 |
| E2EE-10 | Medium | wrapped DEK 永久留在 `UploadTask.context` | `service/file_upload_service.py:234-246,600-637` | B2 |
| E2EE-11 | Medium | 未校验 HTTPS/secure context，UI 仍展示加密开关 | `web/src/utils/crypto.ts`、`web/src/pages/DrivePage.tsx:74-82` | B3 |
| E2EE-12 | Medium | 加密总开关只拦任务创建，不拦已建任务 | `service/file_upload_service.py:95-96` | B2 |
| E2EE-13 | Medium | `/upload/config` 失败结果被永久缓存 | `web/src/api/file.ts:22-38` | B3 |
| E2EE-14 | Medium | 配置校验允许分片低于 OSS 100KiB 下限 | `core/config.py:72-87` | B1 |
| E2EE-15 | Low | 先 `InitiateMultipartUpload` 再落任务行，失败会留孤儿 | `service/file_upload_service.py:231-260` | B3 |
| E2EE-16 | Low | 无取消按钮 / `AbortController` / 页面离开 abort | `web/src/utils/file.ts:206-234`、`web/src/pages/DrivePage.tsx:200-209` | B3 |
| E2EE-17 | Low | API/流程文档与实现不一致 | `docs/zh/api.md:238,302,449`、`docs/en/api.md:258,327,483` | B3 |
| **8.1** | Medium（相邻） | 明文 PostObject 回调失败后无 `complete` 补偿 | `service/file_upload_service.py:545-575`、`web/src/utils/file.ts:89,146`、`scheduled_task/tasks.py:15-39` | B0 |

> 8.1 是明文 PostObject 路径的相邻任务，不是 E2EE 缺口，不计入上文的 17 处统计；放在本表末尾仅为纳入统一排期。详见 8.1 节。

---

## 4. 实施批次

### 4.1 批次总览

| 批次 | 目标 | 包含 | 退出标准 | 粗略估算 |
|---|---|---|---|---|
| **B0 可靠性** | 长耗时上传/下载与 `complete` 可恢复（含明文补偿） | E2EE-02、03、04、09、8.1 | 降低预签名 TTL 后仍能完成大文件上传/下载；`complete` 故障注入后可重试；不再出现 `NoSuchUpload` 500；明文回调失败的 203 上传可经 `complete` 补偿落库 | 5–7 人日 |
| **B1 容量与迁移** | PostgreSQL 能真正承载大文件，配置边界一致 | E2EE-05、07、08、14 | PG 上 3GB 记录可写入；加密上限与文档一致；下载回退有内存上限；非法配置启动失败 | 3–5 人日 |
| **B2 密钥生命周期** | 主密钥可轮换、可恢复，任务上下文不残留第二份 DEK | E2EE-01、06、10、12 | v1→v2 轮换演练通过；旧文件可下载；完成后 context 无 wrapped DEK；关闭开关能拦住已建任务 | 4–6 人日 |
| **B3 体验与一致性** | 取消、HTTPS 前置条件、配置重试、文档对齐 | E2EE-11、13、15、16、17 | 取消可用；非安全上下文有明确提示；配置接口失败可重试；文档无矛盾 | 2–3 人日 |

> 估算仅供排期参考，未包含评审、联调与真实 50GB 环境验证。批次按依赖排序，不严格按严重度。

**实现顺序**

批次给出的是范围，实际实施按下列顺序推进；同一批次内先做被依赖项，`8.1` 排在 `E2EE-04` 之后以复用其清理任务与状态机改造。

- **B0**：E2EE-02 → E2EE-03 → E2EE-04 → **8.1** → E2EE-09
- **B1**：E2EE-05 → E2EE-14 → E2EE-08 → E2EE-07
- **B2**：E2EE-01 → E2EE-06 → E2EE-10 → E2EE-12
- **B3**：E2EE-11 → E2EE-13 → E2EE-15 → E2EE-16 → E2EE-17

---

### 4.2 B0 — 可靠性与长耗时上传

#### E2EE-02 预签名 URL 有效期与刷新（High）

**现状**

- `StorageService.get_download_url`（`backend/app/service/storage/oss/oss_service.py:229-234`）与 `presign_upload_part`（同文件 `:293-298`）调用 `client.presign(...)` 时都没有传 `expires` / `expiration`；阿里云 OSS SDK 在未指定时默认 **15 分钟**。
- `Config.oss.signature_expiry: 10800`（`backend/config.yml:69`）只用于明文 PostObject 签名，不覆盖这两个调用。
- 上传端首批缓存 20 个 part URL（`web/src/utils/file.ts:181-219`）且不检查 `expires_at`；下载端对所有 Range 请求复用同一个 URL（同文件 `:320-336`）。
- `PartUrl.expires_at` / `DownloadURL.expires_at` 已经在响应里返回，但前端没有消费。

**影响**

- 加密下载超过 15 分钟会在中途收到 403，已解密的块全部丢弃。
- 慢速上传在首批 URL 过期后失败，整次任务 abort；50GB 场景几乎必然触发。

**方案**

- [ ] 后端为下载与分片两类预签名显式传入有效期，新增独立配置（例如 `oss.presign_expiry`，默认 900 秒），不要复用 PostObject 的 3 小时签名配置。
- [ ] 前端上传：`takePartUrl` 在返回 URL 前检查 `expires_at`，留 60 秒余量；已过期则丢弃该批缓存并重新申请。PUT 收到 403 时，重新申请该分片 URL 并重试一次。
- [ ] 前端下载：`downloadAndDecrypt` 增加 `refreshUrl` 回调；开始下载前和每 N 个分块后检查 `expires_at`，临近过期时重新调用 `GET /drive/file/download-url` 并替换 URL。
- [ ] 为刷新失败定义明确行为：文件已被删除或权限被收回时停止下载并提示，不要静默重试。

**验收**

- 后端单测断言 `presign` 收到显式 `expires`。
- 前端用 fake timer 验证：part URL 过期会自动换新；PUT 403 会刷新一次并重试；长下载会中途刷新 URL。
- 手工把 TTL 调到 60 秒，下载一个多分块文件不出现 403。

**风险**：刷新会增加请求量；需要对 `download-url` 做合理限流，避免被当作探测接口。

---

#### E2EE-03 `complete` 崩溃窗口与幂等恢复（High）

**现状**

- `complete_multipart_upload` 先调用 OSS `CompleteMultipartUpload`（`backend/app/service/file_upload_service.py:459-464`），成功后才执行 `finalize_encrypted`（同文件 `:600-637`）的 DB 事务。
- 如果 OSS 合并成功但 finalize/commit 失败或进程崩溃，任务仍是 `PENDING`。
- 重试时 `ListParts` 会拿到 `NoSuchUpload`；`_translate_oss_errors` 只翻译 403，`NoSuchUpload` 会以 500 冒出。
- 清理任务把 `NoSuchUpload` 当作 abort 成功（`oss_service.py:370-379`），然后把任务标记 `EXPIRED`（`scheduled_task/tasks.py:24-31`），密文对象成为无 DB 引用的孤儿。
- 当前幂等只在 `status == COMPLETED` 时生效；合并已发生但状态未落库时没有恢复路径。

**影响**

- 与 `docs/zh/api.md` 的「complete 幂等」承诺矛盾。
- 50GB 上传在最后一步丢失，重试 500，清理后对象永久不可达。

**方案**

- [ ] 增加 `UploadTaskStatus.MERGING` 或等价的持久化「合并已开始」标记；在调用 OSS `CompleteMultipartUpload` **之前**用条件更新（`PENDING → MERGING`）抢占，只有抢占成功者执行 OSS 合并。
- [ ] `complete` 重试路径：
  - `COMPLETED`：保持现有行为，返回 `None`。
  - `MERGING`：用 `object_exists` 检查合并结果；对象存在则直接 `finalize_encrypted`，不存在则重新 `ListParts` + 合并。
  - `PENDING` 且 `ListParts` 返回 `NoSuchUpload`：对象存在则 finalize，否则返回明确的 409/410，而不是 500。
- [ ] `list_parts` 把 `NoSuchUpload` 翻译为领域异常（例如 `MultipartUploadNotFound`），与现有 403 翻译保持一致。
- [ ] `finalize_encrypted` 做 DB 级幂等：先按 `FileEntity.uri`（由 `object_key` 唯一确定）查是否已落地；已存在则复用 `FileEntity`，补齐缺失的 `FileEncryption`，再标记完成，避免重复创建文件行。
- [ ] 清理任务对 `PENDING` / `MERGING` 且对象已存在的任务不得直接标记 `EXPIRED`：应走 finalize 对账，或至少记录 error 并保留任务，等待人工/下一轮处理。
- [ ] `list_expired_pending_multipart` 需同时扫描 `MERGING` 任务；`abort_multipart_upload` 对 `MERGING` 要区分「对象已合并」与「尚未合并」：前者拒绝并提示已落地，后者允许清理。
- [ ] 补充故障注入测试：OSS 合并成功后 finalize 抛异常；并发两个 complete；对象已存在但任务仍 PENDING；清理遇到已合并对象。

**验收**

- 模拟「OSS 合并成功 + DB 失败」后重试能完成，且只产生一条 `FileEntity` / `FileEncryption`。
- `NoSuchUpload` 不再以 500 返回。
- 清理任务不会把已合并对象变成孤儿。
- 并发 complete 只有一个请求执行 OSS 合并，另一个返回成功或 `file_id: null`。

**风险**：引入 `MERGING` 状态会触及 `PENDING` 判断、abort 与清理逻辑，需要一次性梳理所有状态检查点（当前集中在 `file_upload_service.py:441,443,475,497,570`）。

---

#### E2EE-04 任务 TTL 与长耗时上传（High）

**现状**

- `expired_at = created_at + 7200s`，只在建任务时写一次（`backend/app/service/file_upload_service.py:259`）。
- `part-urls` 与 `complete` 都拒绝过期任务（同文件 `:443`、`:497`），清理任务会 abort 过期 `PENDING` 任务（`scheduled_task/tasks.py:24-31`）。
- 50GB ÷ 7200 秒 ≈ **7.1 MiB/s**；低于该速率的上传会在接近完成时被拒绝，且前端没有续期或续传。

**影响**

- 弱网、跨地域、移动网络下大文件上传基本不可用。
- 清理任务可能在客户端仍在传输时 abort。

**方案**

- [ ] 把固定 TTL 改为「空闲超时 + 最大生命周期」：例如 `multipart_idle_expiry`（默认 30 分钟）与 `multipart_max_lifetime`（默认 7 天）。
- [ ] `part-urls` 和 `complete` 在通过校验后滑动刷新 `expired_at`；可选增加 `POST /multipart/heartbeat`，供长时间单分片传输的客户端保活。
- [ ] 清理任务同时检查空闲超时与最大生命周期，避免无限续期。
- [ ] 前端在长时间无 `part-urls` 调用时按固定间隔发送 heartbeat；收到过期错误时提示重新上传，并先 abort 清理。
- [ ] 文档更新 `docs/zh/upload-flow.md` 与英文镜像中的 2 小时描述。

**验收**

- 用 fake clock 模拟 3 小时上传，期间有 `part-urls` 调用，任务不会被清理。
- 超过空闲超时无任何请求，清理任务正常回收。
- 超过最大生命周期后，即使有 heartbeat 也拒绝继续。

**风险**：`expired_at` 语义变化会影响清理任务与测试；需要同时保留明文路径的原有 TTL。

---

#### E2EE-09 `complete` 失败后的 abort 与重试（Medium）

**现状**

- `uploadChunkedEncrypted` 的 `try/catch` 只包住分片循环，`await complete(uploadId)` 在 `try` 之外（`web/src/utils/file.ts:206-234`）。
- `complete` 失败后不会 abort，任务保持 `PENDING`，OSS 分片保留到清理任务。
- 如果服务端已经落地但响应丢失，客户端直接报错；用户重试会再次上传，产生重复文件。

**影响**

- 失败后要等 2 小时 + 清理间隔才回收分片。
- 用户看到「合并失败」但文件实际已存在，重试又生成一份。

**方案**

- [ ] 把 `complete` 纳入失败处理：网络错误/5xx 先重试 2–3 次（指数退避），4xx 不重试。
- [ ] 重试仍失败时 best-effort 调用 abort；若服务端已合并，abort 的 `NoSuchUpload` 按幂等处理。
- [ ] 响应丢失场景：重试 `complete` 返回 `file_id: null` 时按成功处理，并刷新目录。
- [ ] 错误提示区分「上传可能已完成，请刷新确认」与「上传失败」，避免用户盲目重传。

**验收**

- mock `complete` 先 500 后成功：不 abort，最终成功。
- mock `complete` 持续失败：abort 被调用，UI 报错。
- mock 服务端已 COMPLETED：重试返回 `file_id: null`，前端按成功处理。

---

### 4.3 B1 — 容量、迁移与配置边界

#### E2EE-05 PostgreSQL size 列改为 BIGINT（High）

**现状**

- `FileEntity.size`（`backend/app/entity/persistent/file.py:13`）、`UploadTask.file_size`（`upload_task.py:15`）、`FileEncryption.ciphertext_size`（`file_encryption.py:29`）都是 Python `int`，SQLModel 在 PostgreSQL 上生成 `INTEGER`（32-bit）。
- SQLite 使用动态整数宽度，开发和测试不会暴露该问题。
- 项目没有 Alembic，启动只执行 `SQLModel.metadata.create_all`（`backend/app/db/database.py:43`），**不会 ALTER 已有表**。

**影响**

- PostgreSQL 生产环境超过 2GiB 的文件在创建任务或落地时整数溢出；50GB 目标不可达。
- `file_encryption.ciphertext_size` 是本次新增列，必须在首次生产部署前就修正。

**方案**

- [ ] 三个字段显式使用 `BigInteger`（`Field(sa_column=Column(BigInteger, ...))` 或 `sa_type`）。
- [ ] 新增 `backend/migrations/`，存放按日期命名的纯 SQL；首条迁移对 PostgreSQL 执行：

  ```sql
  ALTER TABLE file ALTER COLUMN size TYPE BIGINT;
  ALTER TABLE upload_task ALTER COLUMN file_size TYPE BIGINT;
  ALTER TABLE file_encryption ALTER COLUMN ciphertext_size TYPE BIGINT;
  ```

  SQLite 无需执行（动态类型）。若某张表尚未创建，可跳过对应语句；新部署由 `create_all` 直接按 `BIGINT` 建表。
- [ ] 增加 PostgreSQL 方言的 DDL 编译单测，断言三列类型为 `BIGINT`，防止回退。
- [ ] 可选：启动时查询 `information_schema.columns`，发现仍是 `integer` 时记录 error 并提示执行迁移，不自动 ALTER。

**验收**

- PostgreSQL 上插入 `3_000_000_000` 的 `file_size` / `ciphertext_size` 成功。
- SQLite 全量测试仍通过。
- 部署文档写明「先执行 SQL 迁移，再发布应用」。

**风险**：应用回滚到旧代码后，仍可读写 ≤2GiB 的值；但旧代码写入 >2GiB 会失败。迁移本身是 `integer → bigint`，不会丢数据。

---

#### E2EE-07 下载回退的内存上限（High）

**现状**

- `downloadAndDecrypt` 在 `File System Access API` 不可用或被拒绝时，把所有解密分块累积到 `parts[]` 再构造 `Blob`（`web/src/utils/file.ts:338-364`）。
- 峰值内存约等于整个明文大小；上传端允许约 48.8GiB。
- 设计文档承认该回退，但没有写大小上限或降级提示。

**影响**

- Firefox / Safari / Android / WebView 上下载大文件会 OOM，页面崩溃。
- 用户无法区分「浏览器不支持」与「文件损坏」。

**方案**

- [ ] 增加可配置上限（例如 `max_in_memory_download_bytes`，默认 512MiB），由上传配置接口或前端常量提供。
- [ ] `downloadAndDecrypt` 在回退前检查 `plaintext_size`；超限时抛出明确错误（如 `DownloadTooLargeError`），提示使用支持 File System Access API 的浏览器。
- [ ] 错误信息包含文件大小与上限，便于用户理解；不要把 HTTP/解密错误误标为「OSS 上传失败」。
- [ ] 评估后续用 OPFS 做流式落盘，作为非 Chromium 的长期方案；本计划不强制实现。

**验收**

- 回退路径下 `plaintext_size > 上限` 时不发起任何分块请求，直接报错。
- Chromium 流式路径行为不变。
- 上限可配置并有文档说明。

---

#### E2EE-08 加密上限与 50GB 口径对齐（Medium）

**现状**

- 加密任务按 `chunk_count = ceil(file_size / chunk_size)` 计算，`chunk_count > default_max_chunks` 即拒绝（`backend/app/service/file_upload_service.py:218-226`）。
- 默认 5 MiB × 10,000 = **52,428,800,000 字节（约 48.83GiB）**，低于配置/文档宣称的 53,687,091,200 字节（50GiB）。
- 前端只校验 `max_file_size`（`web/src/utils/file.ts:112-127`），48.83–50GiB 区间会「客户端通过、服务端 400」。
- `docs/zh/api.md:449` 仍称 `max_chunks` 是历史遗留字段、无实际作用。

**影响**

- 文档承诺与真实能力不一致；用户在大文件末尾才收到错误。

**方案**

- [ ] 统一口径：加密路径最大文件大小 = `default_max_chunks × default_chunk_size`（48.83GiB），或调整分块大小使乘积覆盖 50GiB；二者只能选一个并在配置中显式校验。
- [ ] `/upload/config` 返回 `max_chunks` 与 `max_encrypted_file_size`；前端在「加密上传」开启时使用后者做预校验。
- [ ] 服务端在计算 `chunk_count` 前先检查 `file_size > max_chunks × chunk_size`，返回可读的错误信息。
- [ ] 更新中英文文档，删除「max_chunks 无作用」的表述。
- [ ] 核实明文路径的 50GB 上限是否与 OSS PostObject 的实际限制一致（见第 7 节待确认问题）。

**验收**

- 48.83GiB + 1 字节在客户端被拦截；服务端错误信息包含加密上限。
- 文档中的上限与配置一致。
- 相关单测覆盖边界值。

---

#### E2EE-14 配置校验补上 OSS 硬边界（Medium）

**现状**

- `EncryptionConfig._check_chunk_layout`（`backend/app/core/config.py:72-87`）只检查 `default_chunk_size >= min_part_size` 和批次大小关系。
- 如果运维把 `min_part_size` 和 `default_chunk_size` 一起调到 65536，启动校验通过，所有分片 PUT 成功，但最终 `CompleteMultipartUpload` 会被 OSS 拒绝。
- 也没有校验 `default_max_chunks ≤ 10000` 或分片大小上限。

**影响**

- 配置错误在上传最后一步才暴露，排查成本高。

**方案**

- [ ] 校验 `min_part_size >= 102400`（100KiB，OSS 非末分片下限）。
- [ ] 校验 `default_chunk_size` 在 `[100KiB, 5GiB]` 区间内。
- [ ] 校验 `default_max_chunks <= 10000`（OSS 分片数上限）。
- [ ] 校验 `default_max_file_size` 与 `default_max_chunks × default_chunk_size` 的关系，避免配置自相矛盾。
- [ ] 校验 `default_part_url_batch_size >= 1`。

**验收**

- 非法配置在应用启动时直接失败，错误信息指出具体键与边界。
- `backend/test/unit/test_config_encryption.py` 覆盖上述边界。

---

### 4.4 B2 — 密钥生命周期与任务上下文

#### E2EE-01 主密钥版本分派与轮换（High）

**现状**

- `backend/app/utils/encryption.py:21-23` 在 import 时构造唯一的 `_master_fernet`。
- `wrap_data_key` / `unwrap_data_key`（同文件 `:53-60`）不接收版本参数。
- `file_encryption.key_version` / `wrapping_scheme` 只在写入时保存；`FileEncryptionService.unwrap`（`backend/app/service/file_encryption_service.py:51-53`）始终用当前主密钥解包。
- `backend/app/core/config.py:59` 的注释声称「解包时按 file_encryption.key_version 分派」，但代码没有实现。
- 更换 `E2EE_MASTER_KEY` 后，所有历史文件会抛 `InvalidToken`；当前没有 rewrap 工具，也没有把该异常映射为业务错误。

**影响**

- 主密钥实际上不可轮换；一次误操作会导致全部加密文件永久不可解。
- 未来升级到 `user_pubkey_v1` 时没有可用的版本分派基础。

**方案**

- [x] 配置改为 keyring：采用 `E2EE_MASTER_KEYS`（JSON：`{"1": "...", "2": "..."}`，D1 已定）；保留 `E2EE_MASTER_KEY` 作为 v1 兼容回退，避免一次性破坏现有 `.env`。
- [x] `encryption.py` 构造 `dict[int, Fernet]`；`wrap_data_key(raw_key, version)` / `unwrap_data_key(token, version)` 显式接收版本；当前写入版本仍由 `encryption.master_key_version` 决定。
- [x] `FileEncryptionService.unwrap` 按 `key_version` 选择密钥；未知版本或未知 `wrapping_scheme` 抛领域异常，并记录 file_id/version，不返回裸 500。
- [x] 新增 rewrap 脚本/服务：分批读取旧版本记录，用旧密钥解包、当前密钥重新包裹，更新 `wrapped_key` 与 `key_version`；支持 dry-run、批次大小与断点续跑。
- [x] 轮换流程：先部署双读（旧+新 key 都在 keyring）→ 运行 rewrap → 验证无旧版本记录 → 再从配置移除旧 key。
- [x] 把 `InvalidToken` 映射为明确的业务错误（例如「密钥版本不可用」），并记录足够上下文。

**验收**

- 新增 v2 后，v1 文件仍可下载；rewrap 后全部记录变为 v2；移除 v1 后仅剩 v2 文件可读。
- 未知 `key_version` 返回可诊断的错误，不再是不透明的 500。
- 轮换演练在测试库完成并有记录。

**风险**：keyring 配置格式需要与部署方式对齐；旧 key 必须保留到 rewrap 完成并验证，不能提前删除。

---

#### E2EE-06 主密钥生命周期文档与启动校验（High）

**现状**

- `backend/.env.example:15-16` 把 `E2EE_MASTER_KEY` 设为 `your_secret`。
- `backend/generate_secret_key.py:6` 每次运行都会打印一个新的 `E2EE_MASTER_KEY`；没有说明覆盖会怎样。
- 文档没有说明主密钥丢失等于全部加密文件永久不可解，也没有备份、恢复、轮换步骤。

**影响**

- 按示例重建环境时极易换掉主密钥。
- 事故发生时没有可执行的恢复流程。

**方案**

- [ ] 新增 `docs/zh/encryption-operations.md`（或在 `upload-flow.md` 增加「密钥运维」一节），覆盖：生成、存放、备份、轮换、丢失后果、演练步骤、回滚。
- [ ] `.env.example` 增加醒目注释：`E2EE_MASTER_KEY` 只生成一次；不要用 `generate_secret_key.py` 重新生成并覆盖已有值；`.env` 不入库。
- [ ] `generate_secret_key.py` 输出带注释的完整 `.env` 片段，并提示「已有 .env 时不要直接覆盖」。
- [ ] 启动校验拒绝空值、`your_secret` 等占位值、以及明显过短的密钥；更新 `backend/test/conftest.py` 的测试密钥以通过校验。
- [ ] 明确备份责任人/位置（密钥管理服务、离线备份等），并把「恢复演练」列入运维清单。

**验收**

- 新成员可以仅按文档完成配置与一次轮换演练。
- 使用占位值启动会失败并给出明确提示。
- 文档明确写出「主密钥丢失 = 加密文件不可恢复」。

---

#### E2EE-10 清理 `UploadTask.context` 中的 wrapped DEK（Medium）

**现状**

- 建任务时把 `wrapped_key`、`content_nonce`、`oss_upload_id` 写入 `UploadTask.context`（`backend/app/service/file_upload_service.py:234-246`）。
- `finalize_encrypted` 只在 `file_encryption` 写一份，任务 context 从不清理（同文件 `:600-637`）。
- `mark_completed` / `mark_failed` / `mark_expired` 只改状态，不清 context（`service/upload_task_service.py:45-61`）。
- 项目没有 `UploadTask` 的历史清理任务。

**影响**

- 每个加密文件在数据库里多留一份 wrapped DEK 和 upload_id；轮换、擦除、审计都要处理两处。
- 任务表无限增长。

**方案**

- [ ] 在 `finalize_encrypted` 成功路径中，把 context 中的 `encryption` 与 `multipart` 块清空（或只保留非敏感审计字段），并确保新 dict 赋值能触发 JSON 列更新。
- [ ] 在 `mark_failed` / `mark_expired` 中同样清理 secrets；abort 路径复用同一逻辑。
- [ ] 明确保留策略：任务行可保留用于审计，但不得保留 wrapped DEK；是否在 N 天后物理删除任务行作为独立 backlog 项。
- [ ] 增加测试：complete / abort / expire 后查询 DB，context 中不再有 `wrapped_key` 与 `oss_upload_id`。

**验收**

- 三种终态下 `UploadTask.context` 均不含 wrapped DEK。
- 解密所需信息只存在于 `file_encryption`。
- 现有 complete / abort 行为不变。

---

#### E2EE-12 加密总开关对已建任务生效（Medium）

**现状**

- `Config.encryption.enabled` 只在 `register_upload_task` 创建任务时检查（`backend/app/service/file_upload_service.py:95-96`）。
- 已创建的任务在 2 小时（未来为滑动 TTL）内仍可继续申请 part URL 并 complete。

**影响**

- 密钥事故或合规要求下关闭加密开关，已建任务仍会落地新的加密文件，关闭不彻底。

**方案**

- [ ] `issue_part_urls` 与 `complete_multipart_upload` 在读取任务后检查 `Config.encryption.enabled`；关闭时返回明确的业务错误。
- [ ] `abort_multipart_upload` 不受开关影响，始终允许清理。
- [ ] 前端收到该错误时先 abort，再提示「服务端已关闭加密上传」。
- [ ] 文档说明开关的语义：停止新任务 + 阻止已建任务继续上传，但保留 abort。

**验收**

- 任务创建后关闭开关：`part-urls` / `complete` 被拒绝，`abort` 仍成功。
- 重新开启后，未过期任务可继续（或明确要求重新创建，二选一并在文档写明）。

---

### 4.5 B3 — 体验、取消与文档一致性

#### E2EE-11 HTTPS / secure context 前置条件（Medium）

**现状**

- `crypto.subtle` 只在安全上下文（HTTPS 或 localhost）可用。
- `DrivePage` 只根据服务端 `encryption_enabled` 展示开关（`web/src/pages/DrivePage.tsx:74-82`），没有检查 `window.isSecureContext` 或 `crypto.subtle`。
- 非安全上下文下，加密上传/下载和秒传 proof 会直接抛 `TypeError`。

**影响**

- 在内网 HTTP 部署时，用户看到「加密上传」但点击后失败，错误信息不可理解。

**方案**

- [ ] 前端计算 `cryptoAvailable = window.isSecureContext && !!crypto?.subtle`；仅当 `encryptionEnabled && cryptoAvailable` 时展示/启用加密开关。
- [ ] 不可用时显示提示：加密功能需要 HTTPS 或 localhost。
- [ ] `uploadChunkedEncrypted` / `downloadAndDecrypt` 入口做防御性检查，抛出明确错误。
- [ ] 文档在「加密上传关键约定」中补充 HTTPS 前置条件（与 OSS CORS 并列）。

**验收**

- 模拟 `isSecureContext = false`：开关不展示或禁用，并显示提示。
- 直接调用加密上传/下载时得到可读错误，而不是 `TypeError`。
- 文档包含该前置条件。

---

#### E2EE-13 上传配置缓存失败重试（Medium）

**现状**

- `loadUploadConfig` 用模块级 promise 缓存首次结果（`web/src/api/file.ts:22-38`）；失败被转换成 `null` 并永久缓存。
- 一次瞬时网络失败会让整个会话隐藏加密开关、跳过预校验。

**影响**

- 用户刷新前都无法使用加密上传；问题难以复现和排查。

**方案**

- [ ] 失败结果不缓存：`.catch()` 中把 `uploadConfigPromise` 重置为 `null`，下一次调用重试。
- [ ] 成功结果增加短 TTL（例如 5 分钟）或显式 `invalidateUploadConfig()`，让服务端配置变更能生效。
- [ ] 保持单飞：并发调用共享同一个进行中的请求。
- [ ] 上传开始时如果缓存为 `null`，允许再试一次，而不是直接跳过预校验。

**验收**

- 第一次请求失败、第二次成功：加密开关出现，预校验生效。
- TTL 过期后重新请求；并发调用只发一次请求。
- 单测覆盖失败重试与 TTL。

---

#### E2EE-15 先落任务行，再发起 OSS Multipart（Low）

**现状**

- `_register_encrypted_upload_task` 先调用 `StorageService.initiate_multipart_upload`（`backend/app/service/file_upload_service.py:232`），再创建 `UploadTask`（同文件 `:248-260`）。
- 如果 DB 创建失败或进程崩溃，OSS 上会留下一个清理任务扫不到的 upload_id。

**影响**

- 孤儿分片持续计费，且没有 DB 线索可定位。

**方案**

- [ ] 调整顺序：先生成 `object_key`（UUID）并创建任务行（可用 `INITIATING` 状态或 `PENDING` + 空 upload_id）后提交，再用同一 `object_key` 调用 `InitiateMultipartUpload`，最后更新 context 与状态。`object_key` 不依赖任务 id，无需等待自增主键。
- [ ] 发起失败时把任务标记 `FAILED`，或由清理任务回收 `INITIATING` 超时任务。
- [ ] 如果保留现有顺序，至少在 DB 创建失败时 `try/except` 调用 abort 作为补偿。
- [ ] 增加故障注入测试：OSS 发起成功后 DB 失败；OSS 发起失败。

**验收**

- 两种失败场景都不留下无法追踪的 OSS upload。
- 正常路径的 object_key 与任务 id 关系不变。

---

#### E2EE-16 取消上传与页面离开清理（Low）

**现状**

- 设计写「失败/取消 → abort」（`docs/zh/upload-flow.md:36`），但前端没有取消按钮、`AbortController` 或 `beforeunload/pagehide` 处理。
- 只有分片循环内的异常会调用 abort；`complete` 在 try 外（见 E2EE-09）。
- 关闭页面后，只能等清理任务回收。

**影响**

- 用户无法主动停止大文件上传；误操作后要等待清理。
- 页面关闭会留下 PENDING 任务和 OSS 分片。

**方案**

- [ ] `useFileUpload` 暴露 `cancel()`；`uploadChunkedEncrypted` 接收 `AbortSignal`，在每次 `fetch` 与分块循环中检查。
- [ ] 取消时调用 abort 接口，重置 phase/progress，并保留「已取消」提示。
- [ ] 组件卸载时 best-effort abort；`pagehide` 可用 `fetch(..., { keepalive: true })` 尝试通知后端（需确认 Authorization 头在 keepalive 请求中的行为），失败则依赖清理任务。
- [ ] 文档说明取消的语义：已完成的任务不删除；取消后目录可能需要刷新。

**验收**

- 取消后一个分块内停止，abort 被调用，UI 恢复可上传状态。
- 卸载/离开页面不会留下本可避免的 PENDING 任务（在 keepalive 可用时）。
- 取消已完成任务时行为幂等，不误删文件。

---

#### E2EE-17 文档与实现对齐（Low）

**现状**

- `docs/zh/api.md:302` 写 `part_numbers` 硬上限 1000，实际是 `Config.encryption.max_part_url_batch_size`（默认 100）。
- `docs/zh/api.md:238` 的 download-url 响应只写 `{url, method, expires_at}`，漏了 `encryption` 块。
- `docs/zh/api.md:449` 称 `max_chunks` 是历史遗留字段、无实际作用，与加密路径的 `chunk_count` 校验矛盾。
- 英文镜像 `docs/en/api.md:258,327,483` 存在同样问题。
- `docs/zh/upload-flow.md:36` 的取消语义在前端尚未实现（由 E2EE-16 补齐）。

**影响**

- 前端/运维按文档实现会踩坑；测试与排障时对上限理解不一致。

**方案**

- [ ] 修正中英文 API 文档：批次上限、download-url 的 `encryption` 字段、加密上限与 `max_chunks` 的实际作用。
- [ ] B0/B1/B2 完成后同步更新 `docs/zh/upload-flow.md` 与 `docs/en/upload-flow.md`：预签名 TTL/刷新、滑动 TTL、complete 恢复、BIGINT、密钥轮换、HTTPS 前置条件。
- [ ] 在文档中标注「非零知识」边界，避免被误解为真正的端到端加密。
- [ ] 可选：加一个文档检查脚本，grep 明显的过时表述（如 `1000`、`legacy`）。

**验收**

- 文档与代码常量/行为一致。
- 中英文文档同步。
- 新增的配置项、接口错误码都有说明。

---

## 5. 测试计划

### 5.1 分层用例

| 层级 | 覆盖项 | 主要文件 |
|---|---|---|
| 后端单元 | 配置边界（E2EE-14）、密钥版本包裹/解包（E2EE-01）、PostgreSQL DDL 类型（E2EE-05） | `backend/test/unit/test_config_encryption.py`、新增 `test_size_columns.py`、`test_encryption_keys.py` |
| 后端 API | 预签名 `expires`（E2EE-02）、`MERGING`/`NoSuchUpload`/幂等（E2EE-03）、滑动 TTL（E2EE-04）、context 清理（E2EE-10）、开关拦截（E2EE-12） | `backend/test/api/routes/file/test_upload_multipart.py` |
| 前端单元 | URL 过期刷新与 403 重试（E2EE-02）、complete 重试/abort（E2EE-09）、secure context（E2EE-11）、配置缓存（E2EE-13）、内存上限（E2EE-07）、取消（E2EE-16） | `web/src/utils/file.test.ts`、`fileDownload.test.ts`、`hooks/useFileUpload.test.tsx`、`api/file.test.ts` |
| 集成/手工 | 短 TTL 长下载、模拟 3 小时上传、PostgreSQL 迁移、密钥轮换演练 | 测试环境 + 运维脚本 |

### 5.2 故障注入清单

- [ ] OSS `CompleteMultipartUpload` 成功，`finalize_encrypted` 抛异常。
- [ ] `complete` 并发两次。
- [ ] `ListParts` 返回 `NoSuchUpload`，对象存在 / 不存在。
- [ ] 清理任务遇到已合并对象。
- [ ] 预签名 URL TTL 设为 60 秒，下载跨多分块。
- [ ] 上传过程中 part URL 过期、PUT 返回 403。
- [ ] 任务创建成功但 OSS `InitiateMultipartUpload` 失败，以及反向顺序。
- [ ] 关闭 `encryption.enabled` 后继续 `part-urls` / `complete`。
- [ ] 主密钥版本缺失或 `InvalidToken`。

### 5.3 验证命令

```bash
cd backend && uv run pytest
cd web && npm run test
cd web && npx tsc -b
cd web && npm run build
```

PostgreSQL 迁移需在一次性测试库上执行，并核对三列类型：

```sql
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name IN ('file', 'upload_task', 'file_encryption')
  AND column_name IN ('size', 'file_size', 'ciphertext_size');
```

---

## 6. 上线、迁移与回滚

### 6.1 发布顺序

1. **B0**：无 schema 变更，可直接发布；先发后端（支持新状态/错误码），再发前端（刷新与重试逻辑）。
2. **B1**：先在 PostgreSQL 执行 `backend/migrations/` 中的 SQL，再发布后端；前端上限校验可随后发布。
3. **B2**：先以「旧 key + 新 key 并存」的 keyring 发布，运行 rewrap，验证后再移除旧 key；`UploadTask.context` 清理可随同发布。
4. **B3**：前端与文档为主，最后发布。

### 6.2 兼容性

- keyring 配置必须兼容只有 `E2EE_MASTER_KEY` 的旧 `.env`：缺省视为 v1。
- 新增配置项都应有默认值，避免滚动发布时启动失败。
- `MERGING` 状态发布后，旧版本进程无法处理；回滚前先确认没有处于 `MERGING` 的任务，或用运维脚本对账。

### 6.3 回滚

- B0/B3：直接回滚代码；已创建的 `MERGING` 任务需先对账，避免旧代码拒绝。
- B1：数据库保持 `BIGINT` 对旧代码是兼容的（旧代码读取/写入小数值不受影响）；不要尝试把 `BIGINT` 改回 `INTEGER`，除非确认没有超过 2GiB 的值。
- B2：移除旧 key 前必须完成 rewrap；回滚时保留新旧 key 并存，避免旧版本无法解包新数据。

---

## 7. 风险与待确认

| # | 问题 | 建议/需要谁决定 |
|---|---|---|
| D1 | keyring 配置格式：JSON 单变量还是多个环境变量？ | **已定（2026-11-05）**：采用 `E2EE_MASTER_KEYS` 单个 JSON 变量；旧 `E2EE_MASTER_KEY` 作为 v1 兼容回退。与 D1 原建议一致 |
| D2 | 是否引入 Alembic？本计划建议先用手写 SQL + DDL 守卫测试，Alembic 作为独立技术债 | 后端负责人 |
| D3 | 下载内存回退上限取值（256MiB / 512MiB / 1GiB）与是否投入 OPFS | 产品 + 前端 |
| D4 | 50GB 口径：加密路径改为 48.83GiB，还是调整分块大小覆盖 50GiB？ | 产品 + 后端；需同时核实明文 PostObject 的实际上限 |
| D5 | `UploadTask` 任务行是否需要在 N 天后物理删除？ | 后端 + 运维；涉及审计与成本 |
| D6 | 密钥托管/备份的具体位置与责任人 | 运维/安全 |

**主要技术风险**

- **状态机复杂度**：`MERGING` 会同时影响 complete、abort、清理与状态查询；必须有完整状态转换测试。
- **刷新放大**：预签名刷新会增加 `download-url` 与 `part-urls` 调用量，需要限流与缓存策略。
- **PostgreSQL 验证缺口**：当前测试主要跑 SQLite；若 CI 没有 PostgreSQL，BIGINT 只能靠 DDL 编译测试，建议增加一次性 PG 集成测试。
- **真实大文件验证成本**：50GB 端到端测试昂贵；用降低阈值 + fake clock 覆盖逻辑，再安排一次真实网络演练。
- **密钥丢失不可逆**：无论是否实现轮换，都必须把备份与恢复演练作为上线前置条件。

---

## 8. 不在本计划范围

以下 12 条是审计中确认的实现层问题，但不属于当前 E2EE 设计承诺；本计划不设验收项，记录为 backlog，其中 3 条已折叠进上面的工作项，另有若干条标记为 B3 顺手修。

| 项 | 说明 | 处理建议 |
|---|---|---|
| `invalid-token-unhandled` | Fernet `InvalidToken` 未映射为业务错误 | 折叠进 E2EE-01 |
| `master-key-placeholder` | `.env.example` 使用 `your_secret`，无数值校验 | 折叠进 E2EE-06 |
| `config-missing-oss-upper-bounds` | 未校验分片数/分片大小上限 | 折叠进 E2EE-14 |
| `no-encryption-status-in-listing` | 列表未显示加密标记 | 非缺口：`download-url` 已返回 `encryption` |
| `upload-session-cap` | `user_max_upload_sessions` 从未生效 | 独立 backlog；与成本/滥用防护一起做 |
| `delete-no-reclaim` | 软删除不回收 `FileEntity`、OSS 密文与 `FileEncryption` | 独立 backlog；需要保留策略与 GC |
| `part-size-unbounded` | 预签名分片 URL 不绑定 `Content-Length` | 独立 backlog；安全加固项 |
| `no-download-progress` | 下载无进度/取消/在途状态 | 可与 E2EE-16 一起做 |
| `decrypt-error-mislabeled` | 下载 HTTP 错误被显示为「OSS 上传失败」 | B3 顺手修 |
| `progress-unreachable` | 加密阶段进度显示不可达 | B3 顺手修 |
| `empty-file-semantics` | 前端 `chunkCount(0)=1`，后端拒绝 `size<=0` | 明确产品语义后再改 |
| `encrypt-toggle-resets-on-folder-nav` | 切换目录后加密开关重置 | B3 顺手修（属于 UX） |

**设计边界（不算缺口）**

- 服务端可解包 DEK、owner/editor/viewer 有读权限即可解密：这是当前「服务端托管密钥」模型的明确取舍，非零知识。
- 只加密文件内容，不加密文件名、大小、目录结构、文件元信息。
- 软删除不物理删除：项目通用约定。
- 没有真正的用户公钥 E2EE：`user_pubkey_v1` 只是未来接缝。
- 列表不单独返回加密标记：`download-url` 的 `encryption` 字段已足够。

### 8.1 相邻任务：明文 PostObject 的 complete 补偿（非 E2EE 缺口）

> 以下判断基于 2026-11-05 的 HEAD（`485d60b`；`551080c` 之后仅新增本文档提交，代码未变）。

**为什么记录在这里**

- **不是重复任务**：第 3 节的 17 处缺口没有覆盖明文 PostObject 路径。E2EE-03 只处理**加密分片**的 `complete` 崩溃恢复（`file_upload_service.py:459-464` → `finalize_encrypted`）；E2EE-09 只处理加密路径前端 `complete` 失败后的 abort/重试；E2EE-04 的清理只扫描 `multipart` 任务。
- **不属于 E2EE 设计承诺**：它发生在明文表单直传路径，因此不占用 `E2EE-xx` 编号，也不计入 17 处缺口统计与 12 条审计 backlog；第 3 节表中以 `8.1` 单独标注（Medium（相邻）），仅用于统一排期。
- **与 E2EE-03 同源**：两者都在回答「完成动作失败后如何恢复」，只是触发面一个在加密分片、一个在表单直传。按第 4.1 节的实现顺序，`8.1` 排在 `E2EE-04` 之后、`E2EE-09` 之前。

**现状**

- 明文 PostObject 依赖 OSS 回调落库（`file_upload_service.py:545-575`）。OSS 在「上传成功、回调失败」时返回 **203**，前端已把 203 判为失败（`web/src/utils/file.ts:89,146`）；此时对象已存在于 OSS，但 `UploadTask` 仍是 `PENDING`。
- 没有任何补偿入口：用户重传会留下孤儿对象与卡住的任务；任务只能等 2 小时过期，而清理任务目前只处理 `multipart` 任务（`scheduled_task/tasks.py:15-39`），明文 `PENDING` 任务会永久滞留。
- 回调与新增的 complete 入口都需要 `finalize`，但当前 `mark_completed` 是无条件写入（`service/upload_task_service.py:45-49`）、`complete_upload` 不去重（`service/file_service.py:20-40`）、场景处理器直接建 `DriveFile`（`service/upload/drive_scene.py:21-31`），并发下会重复落库。

**方案要点**

- [ ] 新增 `POST /drive/file/upload/complete`：请求体仅 `upload_id`（建议用 `SecretID`），做归属校验、状态机校验，再用 `HeadObject` 确认对象存在且 `Content-Length == task.file_size` 后 `finalize`。该校验不可省——否则客户端不上传、直接调 complete 就能拿到文件记录。
- [ ] 把回调与 complete 收敛到同一个 `finalize_pending(task)`：用条件更新 `PENDING → COMPLETED`（rowcount 判定单赢家），失败方返回幂等结果，避免重复 `FileEntity` / `DriveFile`。
- [ ] 过期语义与回调对齐：明文 `handle_callback` 目前不校验 `expired_at`（`upload-flow.md:21`），complete 若校验会产生同一任务两种行为；建议统一为校验，并在文档写明。
- [ ] 扩展清理任务覆盖明文过期任务；清理前先 `HeadObject` 对账——对象存在则 finalize，不存在才 `mark_expired`。否则把已上传对象标成 `EXPIRED` 后，迟到的回调会命中「非 PENDING → 幂等返回」，OSS 收到 200、前端显示成功，但 DB 没有记录。
- [ ] 前端仅在 PostObject 返回 203 时调用 complete；200 时回调已同步完成落库，无需再调，避免无谓请求。
- [ ] 顺带修正 `docs/zh/upload-flow.md:44` 的表述：现有「表单回调只对 PostObject 触发，不适用于 `CompleteMultipartUpload`」容易被读成 OSS 不支持分片回调；应改为「本项目未启用分片回调，落地由 `/multipart/complete` 同步完成」。

**验收**

- 模拟回调失败（5xx/超时）后调用 complete 能完成落库，且只产生一条 `FileEntity` / `DriveFile`。
- 不上传直接调用 complete 被 `HeadObject` 拒绝。
- 回调与 complete 并发时只有一方执行 finalize，另一方幂等返回。
- 过期明文任务在清理任务中被正确对账或回收，不出现「对象在、记录丢」。

---

## 9. 完成定义（DoD）

本计划整体完成需同时满足：

- [ ] B0、B1、B2、B3 的所有工作项完成，或经评审明确移入 backlog。
- [ ] `cd backend && uv run pytest` 通过。
- [ ] `cd web && npm run test`、`npx tsc -b`、`npm run build` 通过。
- [ ] PostgreSQL 迁移在测试库执行成功，三列类型为 `BIGINT`，并可写入 >2GiB 的数值。
- [ ] 故障注入清单全部通过，尤其是 complete 崩溃恢复与清理对账。
- [ ] 主密钥轮换演练完成：v1 → v2 → rewrap → 旧文件可读。
- [ ] 取消、HTTPS 前置条件、配置重试在真实浏览器验证。
- [ ] 中英文文档与实现一致，`docs/zh/upload-flow.md` 的 2 小时/取消/TTL 描述已更新。
- [ ] 上线/回滚步骤写入运维文档。

---

## 10. 进度记录

| 日期 | 批次 | 工作项 | 结果 | PR / commit |
|---|---|---|---|---|
| 2026-10-23 | — | 计划创建 | Draft | — |
| 2026-11-05 | B0 | 追加相邻任务 8.1（明文 PostObject complete 补偿）并纳入 B0 排期 | 已记录，待实施 | — |
| 2026-11-05 | B2 | E2EE-01：keyring 版本分派、解密失败领域异常、rewrap 工具与轮换文档 | Done；39 项单测 + 临时库 v1→v2 演练通过 | — |
|  |  |  |  |  |
|  |  |  |  |  |
|  |  |  |  |  |

---

## 附录 A：相关代码入口

| 主题 | 入口 |
|---|---|
| 加密任务创建 | `backend/app/service/file_upload_service.py:206-280` |
| 分片 URL / complete / abort | `backend/app/service/file_upload_service.py:411-499` |
| 加密落地 | `backend/app/service/file_upload_service.py:600-637` |
| OSS 预签名与 Multipart | `backend/app/service/storage/oss/oss_service.py:222-381` |
| 清理任务 | `backend/app/scheduled_task/tasks.py:15-39` |
| 任务状态 | `backend/app/service/upload_task_service.py:29-61` |
| 密钥包裹 | `backend/app/utils/encryption.py:10-60` |
| 前端加密上传 | `web/src/utils/file.ts:167-235` |
| 前端下载解密 | `web/src/utils/file.ts:303-365` |
| 上传状态机 | `web/src/hooks/useFileUpload.ts:58-103` |
| 上传配置缓存 | `web/src/api/file.ts:21-38` |
