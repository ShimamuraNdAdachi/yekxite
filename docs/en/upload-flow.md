# Upload Flow (OSS Direct Upload)

## Flow

1. GET `/upload/config` → get chunk_size / max_file_size and other configuration
2. POST `/upload/task` → register an upload task (file_hash + file_size + file_name + file_info + parent_folder_id), returns upload_id + OSS direct-upload signature; if file_hash already exists, the file is bound instantly via instant-upload and `instant` is returned
3. The client uploads directly to OSS with the signature (file bytes never pass through the backend)
4. OSS callback POST `/callback` → after validation, persists FileEntity + DriveFile + DriveFileShare (owner)

## Key Conventions

- Instant-upload deduplication is based on the file-level `file_hash` (computed by `spark-md5` on the frontend; the backend only uses it for dedup and storage, and does not recompute the content hash)
- File bytes never pass through the backend; the client uploads directly to OSS, and the backend only issues upload signatures via STS temporary credentials
- The upload session (`UploadTask`) is persisted to the database and expires after 2 hours by default (`Config.local_storage.upload.default_file_upload_session_expiry`)
- Default chunk size is 5MB (`Config.local_storage.chunk.default_chunk_size`) and max file size is 50GB (`default_max_file_size`)
- Download links are generated via OSS presigned URLs (`GET /drive/file/download-url`); the bucket is resolved from the database `FileEntity.uri`; the upload bucket comes from env `OSS_BUCKET`
- File metadata is stored in the `file` table (`FileEntity`), and ownership relationships are stored in the `drive_file_share` table (owner/editor/viewer)
