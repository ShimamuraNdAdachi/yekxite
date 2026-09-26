# Upload Flow (OSS Direct Upload)

## Flow

1. GET `/upload/config` → get chunk_size / max_file_size and other configuration
2. POST `/upload/task` → register an upload task (file_hash + file_size + file_name + file_info + scene-specific context, which is parent_folder_id for the drive):
   - No matching content → returns `upload_id` + OSS direct-upload signature (`signature`)
   - Matching content (hash AND size match) → returns a possession-proof challenge (`challenge`)
3. On a challenge (instant upload): the client reads the local file range `[offset, offset+length)`, computes `sha256(challenge_token || range bytes)`, and POSTs it to `/upload/proof`; on success, the existing OSS object is reused and bound (upload is skipped)
4. Otherwise: the client uploads directly to OSS with the signature (file bytes never pass through the backend)
5. OSS callback POST `/callback` → after validation, persists FileEntity, then finalizes via the scene handler (for the drive: DriveFile + DriveFileShare owner)

## Key Conventions

- Instant-upload deduplication is based on the file-level `file_hash` (computed by `spark-md5` on the frontend; the backend only uses it for dedup and storage, and does not recompute the content hash)
- **Instant-upload hits no longer bind directly**: the backend issues a possession-proof challenge by sampling a random byte range from OSS and precomputing `sha256(challenge_token || range bytes)`. The client must prove it actually holds the content before reusing the object, preventing hash-only cross-user IDOR reads
- Sampling block size / challenge expiry / rate-limit parameters live under `Config.local_storage.upload.instant_upload_proof_*`; the challenge store and rate limiter are process-in-memory
- File bytes never pass through the backend; the client uploads directly to OSS, and the backend only issues upload signatures via STS temporary credentials
- The upload session (`UploadTask`) is persisted to the database and records a 2-hour expiry (`Config.local_storage.upload.default_file_upload_session_expiry`); **expiry is recorded but not enforced** — `handle_callback` never checks `expired_at` and there is no cleanup job
- The file is uploaded as a **single whole object** (no chunking); the 5MB chunk size / 50GB max file size under `Config.local_storage.chunk.*` are legacy config — the current client **never calls the upload-config endpoint**, so there is no client-side size pre-check (the backend still validates `file_size` against `default_max_file_size`)
- Download links are generated via OSS presigned URLs (`GET /drive/file/download-url`); the bucket is resolved from the database `FileEntity.uri`; the upload bucket comes from env `OSS_BUCKET`
- File metadata is stored in the `file` table (`FileEntity`), and ownership relationships are stored in the `drive_file_share` table (owner/editor/viewer)
- Upload logic is layered: the generic `FileUploadService` owns FileEntity / UploadTask / OSS / instant-upload, while scene differences are injected via `UploadSceneHandler` (see `service/upload/`); `UploadTask.context` (JSON column) carries scene-specific data (e.g. drive `parent_folder_id`), and the drive facade `DriveFileUploadService` pins the `DRIVE_FILE` scene and delegates to the generic service
