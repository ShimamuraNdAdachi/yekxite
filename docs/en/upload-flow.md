# Upload Flow (OSS Direct Upload)

## Flow

1. GET `/upload/config` → get chunk_size / max_file_size and other configuration
2. POST `/upload/task` → register an upload task (file_hash + file_size + file_name + file_info + scene-specific context, which is parent_folder_id for the drive). With the instant-upload master switch on:
   - No matching content → returns `upload_id` + OSS direct-upload signature (`signature`)
   - Matching content (hash AND size match) → returns a possession-proof challenge (`challenge`)
   - With the master switch off, no lookup happens at all: always returns `upload_id` + `signature` (the client may send an empty `file_hash`)
3. On a challenge (instant upload): the client reads the local file range `[offset, offset+length)`, computes `sha256(challenge_token || range bytes)`, and POSTs it to `/upload/proof`; on success, the existing OSS object is reused and bound (upload is skipped)
4. Otherwise: the client uploads directly to OSS with the signature (file bytes never pass through the backend)
5. OSS callback POST `/callback` → after validation, persists FileEntity, then finalizes via the scene handler (for the drive: DriveFile + DriveFileShare owner)

## Key Conventions

- Instant-upload deduplication is based on the file-level `file_hash` (computed by `spark-md5` on the frontend; the backend only uses it for dedup and storage, and does not recompute the content hash)
- **Instant-upload master switch**: `Config.upload.instant_upload_enabled` (enabled by default). When off, no upload — encrypted ones included — participates in dedup, and `/upload/proof` rejects outstanding challenges; it takes precedence over `Config.encryption.dedup_enabled_for_encrypted` (a reserved switch, see below). The frontend reads `instant_upload_enabled` from `/upload/config`, skips MD5 hashing when off, and sends an empty `file_hash`, which the backend normalizes to NULL on persist; an empty hash is never used as a dedup lookup key
- **Instant-upload hits no longer bind directly**: the backend issues a possession-proof challenge by sampling a random byte range from OSS and precomputing `sha256(challenge_token || range bytes)`. The client must prove it actually holds the content before reusing the object, preventing hash-only cross-user IDOR reads
- Sampling block size / challenge expiry / rate-limit parameters live under `Config.upload.instant_upload_proof_*`; the challenge store and rate limiter are process-in-memory
- File bytes never pass through the backend; the client uploads directly to OSS, and the backend only issues upload signatures via STS temporary credentials
- The upload session (`UploadTask`) is persisted to the database and records a 2-hour expiry (`Config.upload.default_file_upload_session_expiry`); the plaintext `handle_callback` still does not check `expired_at`, but the **encrypted multipart path enforces it** (`part-urls` / `complete` both reject expired tasks), and `clean_up_stale_multipart_uploads_tasks` periodically aborts stale multipart uploads (`Config.cleanup.stale_multipart_clean_up_time`)
- The upload task ID (`upload_id`) is exposed at API boundaries only as a hashids-encrypted string (input `SecretID`, output `SecretIDOut`); raw ints are rejected. Services and the database still use the auto-increment int internally, consistent across plaintext and encrypted multipart paths
- Plaintext files are uploaded as a **single whole object** (no chunking), so the 5MB chunk size / 50GB max file size under `Config.upload.chunk.*` remain legacy config for that path; encrypted uploads chunk by `default_chunk_size` on OSS Multipart Upload
- The client does call `/upload/config` for pre-upload validation (size cap / type blacklist; skipped if the config request fails, and the backend remains the final authority)
- Download links are generated via OSS presigned URLs (`GET /drive/file/download-url`); the bucket is resolved from the database `FileEntity.uri`; the upload bucket comes from env `OSS_BUCKET`
- File metadata is stored in the `file` table (`FileEntity`), and ownership relationships are stored in the `drive_file_share` table (owner/editor/viewer)
- Upload logic is layered: the generic `FileUploadService` owns FileEntity / UploadTask / OSS / instant-upload, while scene differences are injected via `UploadSceneHandler` (see `service/upload/`); `UploadTask.context` (JSON column) carries scene-specific data (drive `parent_folder_id`, encryption params and the OSS upload_id, etc.), and the drive facade `DriveFileUploadService` pins the `DRIVE_FILE` scene and delegates to the generic service

## Encrypted Upload (client-side chunked AES-GCM + OSS Multipart)

`encryption_enabled` from `/upload/config` decides whether the frontend shows the "encrypted upload" toggle (server-side switch: `Config.encryption.enabled`).

1. POST `/upload/multipart/task` → create an encrypted task: the backend generates a per-file 32-byte DEK (`os.urandom`) and an 8-byte `content_nonce`, wraps the DEK with the current master-key version (`encryption.master_key_version` in the keyring) into the task context, calls `InitiateMultipartUpload` to obtain the OSS `upload_id`, and returns the encryption params (`signature.strategy = "multipart"`) plus the **first batch** of presigned part URLs
2. Per chunk on the client: `file.slice()` → AES-GCM encrypt (IV = `content_nonce(8) ‖ uint32_be(chunk_index)`, AAD = `"ykx1" ‖ nonce ‖ index`, ciphertext = plaintext + 16-byte tag) → `PUT` to the presigned part URL; only one ciphertext chunk is held in memory at a time
3. When the first batch runs out, POST `/upload/multipart/part-urls` to request more in batches (capped by `Config.encryption.max_part_url_batch_size`)
4. Once all parts are uploaded → POST `/upload/multipart/complete`: the backend calls OSS `ListParts` for **authoritative** sizes (part numbers must cover exactly `1..chunk_count`; non-last parts `chunk_size+16`, last part remaining plaintext+16), completes the multipart upload with the OSS etags, then persists `FileEntity` + `FileEncryption` in a single transaction
5. On failure/cancel → POST `/upload/multipart/abort` to clean up orphaned OSS parts and mark the task FAILED

Download: for encrypted files, `GET /drive/file/download-url` also returns `encryption` (including the unwrapped DEK); the frontend Range-fetches each ciphertext chunk, decrypts it, and streams it to disk (File System Access API on Chromium, otherwise an in-memory whole-file fallback).

### Encrypted-upload conventions

- **Not zero-knowledge**: the DEK is generated server-side and stored wrapped with the matching version in the master-key keyring, so the backend can decrypt; the TLS terminator sees the DEK; read access (owner/editor/viewer) equals decryption capability. `file_encryption.wrapping_scheme` / `key_version` are the seam for true end-to-end encryption and master-key rotation
- Encrypted tasks **skip instant-upload dedup** (the `file_hash` semantics conflict with encrypted content, and the server-side possession proof needs plaintext ranges): the dedup code is kept and `Config.encryption.dedup_enabled_for_encrypted` is a reserved switch **subordinate to the instant-upload master switch** `Config.upload.instant_upload_enabled` (disabled entirely while the master switch is off). Encrypted files store no plaintext hash, so any hit can only be a plaintext object; reusing it would silently downgrade encryption, so even with the reserved switch on the server falls back to a normal encrypted upload. On finalize, `FileEntity.hash` is set to NULL so dedup structurally cannot match
- The OSS form callback only fires for PostObject and **does not apply** to `CompleteMultipartUpload`; encrypted tasks are finalized by an authenticated client call to `/upload/multipart/complete` (task ownership checked), and `handle_callback` returns early for any task whose context carries `encryption`
- Only one new table is added (`file_encryption`) — `create_all` creates missing tables on an existing database but never ALTERs; all encryption/multipart params live in the existing `UploadTask.context` JSON column, so no migration is needed
- **OSS CORS is a hard prerequisite**: the bucket must allow the web origin and methods `PUT/GET/HEAD` (`PUT` for part upload, `GET` + `Range` for decrypt-on-download). Part ETags are read server-side via `ListParts`, and the client does not read response headers, so `ETag` need not be exposed

### Master key versions and rotation

The master key is a versioned keyring rather than a single fixed value:

- `E2EE_MASTER_KEYS` (`.env`): a JSON object such as `{"1": "<secret>", "2": "<secret>"}` mapping version numbers to raw secrets (the server derives a Fernet key via SHA-256).
- `E2EE_MASTER_KEY` (legacy): compatibility fallback. It is v1 when `E2EE_MASTER_KEYS` is absent; if the JSON ring has no v1 it is also backfilled as v1 (so a rolling rotation can add the new version first). If both declare v1 with different values, `E2EE_MASTER_KEYS` wins and a warning is emitted.
- **Current write version**: defaults to `encryption.master_key_version` in `config.yml` (repository default `1`); a deployment can override it with `ENCRYPTION__MASTER_KEY_VERSION`. Precedence is environment variable > `backend/.env` > `config.yml`. Every new DEK is wrapped with this version, and startup fails if it is missing from the keyring.
- Reads dispatch by `file_encryption.key_version`, so old records stay decryptable while new files use the current version. `file_encryption.wrapping_scheme` currently supports only `server_master_v1`.
- Unwrap failures (missing version / wrong key / corrupted ciphertext / unknown scheme) return a structured 500 `file encryption key unavailable` whose detail carries `reason` / `file_id` / `key_version` / `wrapping_scheme`, and are written to `app.log` — no more opaque raw 500.
- An upload task records the `key_version` used at creation in `UploadTask.context`; on `complete` the backend unwraps with that version and **re-wraps with the current write version** before writing `file_encryption`. A rotation between task creation and completion therefore still lands correctly, but the old key must remain until in-flight tasks finish.

**Recommended layout**: keep `config.yml` at a bootable default and override the write version per environment, so one `config.yml` does not force every environment to rotate together.

```yaml
# backend/config.yml (committed)
encryption:
  master_key_version: 1
```

```dotenv
# A rotated environment (backend/.env or deployment env)
E2EE_MASTER_KEYS={"1": "<secret1>", "2": "<secret2>"}
ENCRYPTION__MASTER_KEY_VERSION=2
```

**Rotation steps** (v1 → v2):

1. Back up the current keyring; keep both v1 and v2 in `E2EE_MASTER_KEYS` and set `ENCRYPTION__MASTER_KEY_VERSION` to `2` in that environment's deployment config (a single-environment setup may edit `config.yml` instead), then roll out the backend (dual-read, new writes on v2).
2. Rehearse: `cd backend && uv run python rewrap_dek.py --dry-run` and confirm every old record unwraps (`failed` is 0).
3. Migrate: `uv run python rewrap_dek.py --batch-size 500` (optionally `--source-version 1` to migrate one version, `--limit` for a canary). The script pages by primary-key keyset and commits per batch, so re-running after an interruption resumes; it exits with code 1 if any record failed, leaving those rows untouched for the next run.
4. Verify: a second `--dry-run` should scan 0 old-version rows, or check `SELECT key_version, count(*) FROM file_encryption GROUP BY key_version` directly.
5. Only after all old-version `upload_task` rows have completed or been cleaned up may you remove v1 from `E2EE_MASTER_KEYS` (removing it early makes in-flight tasks and un-migrated records permanently undecryptable).

> Losing the master key means every encrypted file is permanently unrecoverable. The keyring must be backed up offline, and a restore drill is a release prerequisite.
