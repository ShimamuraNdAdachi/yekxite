# API Reference

## Project Overview

This is a FastAPI-based web application that provides user authentication, article management, and file upload features.

**Base URL**: `/api/v1`

---

## Auth Module

### 1. User Sign-up

- **Endpoint**: `POST /api/v1/auth/sign-up`
- **Description**: Create a new user account
- **Request Body**:
  ```json
  {
    "user_name": "string (1-15 chars, must start with a letter, may contain letters, digits, underscores)",
    "password": "string (3-20 chars)",
    "nick_name": "string (optional, max 255 chars)",
    "email": "string (optional, email format)"
  }
  ```
- **Response**:
  - Success: `201 Created` - returns the user info
  - Failure: `403 Forbidden` - username or email already exists

### 2. User Sign-in

- **Endpoint**: `POST /api/v1/auth/sign-in`
- **Description**: Sign in to obtain an access token
- **Request Body**:
  ```json
  {
    "unique_identifier": "string (username or email)",
    "password": "string"
  }
  ```
- **Response**:
  - Success: `200 OK` - returns `access_token` and `refresh_token`
  - Failure: `403 Forbidden` - authentication failed; `401 Unauthorized` - missing/expired token

### 3. User Log-out

- **Endpoint**: `POST /api/v1/auth/log-out`
- **Description**: Log out and revoke the session (both the `access_token` from the header and its paired `refresh_token`)
- **Auth**: Requires Bearer Token
- **Response**:
  - Success: `200 OK` - logout success message

### 4. Refresh Access Token

- **Endpoint**: `POST /api/v1/auth/refresh`
- **Description**: Exchange the `refresh_token` issued at sign-in for a new `access_token`. The `refresh_token` is not rotated and stays usable until it expires or its session is logged out
- **Auth**: No `Authorization` header; the `refresh_token` in the body is the credential
- **Request Body**:
  ```json
  {
    "refresh_token": "string (the refresh_token returned by sign-in)"
  }
  ```
- **Response**:
  - Success: `200 OK` - returns a new `access_token`
    ```json
    {
      "success": true,
      "message": "Refresh Token Success!",
      "detail": null,
      "data": { "access_token": "string" }
    }
    ```
  - Failure: `400 Bad Request` - missing or malformed body; `401 Unauthorized` - invalid or expired `refresh_token`

---

## User Module

### 1. Get Current User

- **Endpoint**: `POST /api/v1/user/me`
- **Description**: Get the current logged-in user's info
- **Auth**: Requires Bearer Token
- **Response**:
  - Success: `200 OK` - returns user details

---

## Admin Module

> Only the `admin` role can access these endpoints; otherwise `403 Forbidden` is returned.

### 1. List Users

- **Endpoint**: `GET /api/v1/admin/users`
- **Description**: Paginated list of all users
- **Auth**: Requires Bearer Token (admin role)
- **Query Parameters**:
  - `page` (optional): page number, default `1`
  - `page_size` (optional): items per page, default `10`
- **Response**:
  - Success: `200 OK` - returns `{items, total, page, page_size}`, where each item contains encrypted `id`, `user_name`, `nick_name`, `email`, `role`, `created_at`

### 2. Update User Role

- **Endpoint**: `POST /api/v1/admin/users/{user_id}/role`
- **Description**: Change a user's role
- **Auth**: Requires Bearer Token (admin role)
- **Path Parameters**:
  - `user_id`: the user's encrypted ID
- **Request Body**:
  ```json
  { "role": "admin | user | guest" }
  ```
- **Response**:
  - Success: `200 OK` - returns the updated user info
  - Failure: `403 Forbidden` - no permission, or attempting to modify one's own role

---

## Article Module

### 1. List Articles

- **Endpoint**: `POST /api/v1/article/list`
- **Description**: Paginated list of all visible articles (no auth required)
- **Query Parameters**:
  - `content_max_length` (optional): max content length, default `10000`, clamped to the upper bound
  - `page` (optional): page number, default `1`
  - `page_size` (optional): items per page, default `10`
- **Response**:
  - Success: `200 OK` - returns `{items, total, page, page_size}`
  - Failure: `400 Bad Request` - `page` / `page_size` out of range (`page >= 1`, `1 <= page_size <= 100`)

### 2. Create Article

- **Endpoint**: `POST /api/v1/article/create`
- **Description**: Create a new article
- **Auth**: Requires Bearer Token
- **Request Body**:
  ```json
  {
    "title": "string (1-100 chars)",
    "content": "string (optional, max 1000000 chars)",
    "is_visible": "boolean"
  }
  ```
- **Response**:
  - Success: `201 Created` - returns the created article info

### 3. Delete Article

- **Endpoint**: `POST /api/v1/article/delete`
- **Description**: Delete an article (owner only)
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `article_id`: article ID
- **Response**:
  - Success: `200 OK` - deletion success message
  - Failure: `403 Forbidden` - no permission or article does not exist

### 4. Modify Article

- **Endpoint**: `POST /api/v1/article/modify`
- **Description**: Modify an article (owner only)
- **Auth**: Requires Bearer Token
- **Request Body**:
  ```json
  {
    "id": "string (required, the article's encrypted ID)",
    "title": "string (1-100 chars)",
    "content": "string (optional, max 1000000 chars)",
    "is_visible": "boolean"
  }
  ```
- **Response**:
  - Success: `200 OK` - returns the updated article info
  - Failure: `403 Forbidden` - no permission or article does not exist
  - Failure: `422 Unprocessable Entity` - missing `id` or invalid article ID

### 5. Get User Article

- **Endpoint**: `GET /api/v1/article/show`
- **Description**: Get a specific article of the current user
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `article_id`: article ID (string)
- **Response**:
  - Success: `200 OK` - returns the article details
  - Failure: `403 Forbidden` - the article does not belong to the current user; `422` - invalid article ID

### 6. Get All Article IDs of Current User

- **Endpoint**: `GET /api/v1/article/all-id`
- **Description**: Get all article IDs of the current user
- **Auth**: Requires Bearer Token
- **Response**:
  - Success: `200 OK` - returns article IDs

### 7. Get All Truncated Articles of Current User

- **Endpoint**: `GET /api/v1/article/my-articles`
- **Description**: Paginated list of all truncated articles of the current user
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `content_max_length` (optional): max content length, default `10000`
  - `page` (optional): page number, default `1`
  - `page_size` (optional): items per page, default `10`
- **Response**:
  - Success: `200 OK` - returns `{items, total, page, page_size}`
  - Failure: `400 Bad Request` - `page` / `page_size` out of range (`page >= 1`, `1 <= page_size <= 100`)

### 8. View Public Article Details

- **Endpoint**: `GET /api/v1/article/public-show`
- **Description**: No login required; get the full content of a single visible article
- **Query Parameters**:
  - `article_id`: article ID (string)
- **Response**:
  - Success: `200 OK` - returns article details (including full content)
  - Not found or not visible: `200 OK` - `data` is `null`

---

## File Module

### 1. File Metadata

- **Endpoint**: `GET /api/v1/drive/file/get-data`
- **Description**: Get file metadata
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `file_id`: the file's encrypted ID
- **Response**:
  - Success: `200 OK` - returns file metadata; a soft-deleted file returns `data: null`
  - Failure: `403 Forbidden` - the file does not belong to the current user

### 2. Delete File

- **Endpoint**: `GET /api/v1/drive/file/delete`
- **Description**: Soft-delete a file (OWNER only)
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `file_id`: the file's encrypted ID
- **Response**:
  - Success: `200 OK` - the outcome is in `success`; `data` is `null`
  - Failure: `403 Forbidden` - not the OWNER, or the file does not belong to the current user

### 3. Get File Download URL

- **Endpoint**: `GET /api/v1/drive/file/download-url`
- **Description**: Get a presigned download URL for a file (OSS)
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `file_id`: the file's encrypted ID
- **Response**:
  - Success: `200 OK` - returns `{url, method, expires_at}`
  - Failure: `403 Forbidden` - the file does not belong to the current user
  - Failure: `500 Internal Server Error` - the master-key version or wrapping scheme for an encrypted file is unavailable (`message` is `file encryption key unavailable`; detail carries `reason` / `key_version` / `file_id`)

---

## File Upload Module

### 1. Get Upload Config

- **Endpoint**: `GET /api/v1/drive/file/upload/config`
- **Description**: Get file upload configuration
- **Response**:
  - Success: `200 OK` - returns chunk size, max file size, allowed file types, etc., the instant-upload master switch (`instant_upload_enabled`; when false the client skips MD5 hashing), plus encrypted-upload capabilities (`encryption_enabled` / `encryption_algorithm` / `min_part_size` / `part_url_batch_size`)

### 2. Create Upload Task

- **Endpoint**: `POST /api/v1/drive/file/upload/task`
- **Description**: Create a file upload session and obtain an encrypted upload task ID and direct-upload signature; returns a possession-proof challenge when the content already exists
- **Auth**: Requires Bearer Token
- **Request Body**:
  ```json
  {
    "file_hash": "string (file hash)",
    "file_size": "integer (file size in bytes)",
    "file_name": "string (file name)",
    "file_info": "string (optional, file metadata)",
    "parent_folder_id": "string (optional, parent folder encrypted ID)"
  }
  ```
- **Response**:
  - No matching content: `200 OK` - `data` is `{ "upload_id": "string (encrypted upload task ID)", "signature": {...} }`
  - Matching content: `200 OK` - `data` is `{ "challenge": { "challenge_token", "offset", "length", "algorithm", "expires_at" } }`
  - Failure: `400 Bad Request` - invalid file name, or `file_size` outside `0-50GB`
  - Failure: `403 Forbidden` - `parent_folder_id` does not belong to the current user
  - Failure: `429 Too Many Requests` - too many instant-upload hits (likely hash probing)

### 3. Submit Instant-upload Proof

- **Endpoint**: `POST /api/v1/drive/file/upload/proof`
- **Description**: Submit a possession proof to reuse the existing OSS object and complete instant upload
- **Auth**: Requires Bearer Token
- **Request Body**:
  ```json
  {
    "challenge_token": "string (challenge token)",
    "proof_hash": "string (hex of sha256(challenge_token || local file range bytes))"
  }
  ```
- **Response**:
  - Success: `200 OK` - `data` is `{ "instant": true }`
  - Failure: `400 Bad Request` - the instant-upload master switch is off (`instant_upload_enabled=false`)
  - Failure: `403 Forbidden` - possession proof verification failed

### 4. Create Encrypted Multipart Upload Task

- **Endpoint**: `POST /api/v1/drive/file/upload/multipart/task`
- **Description**: Create a client-side-encrypted (chunked AES-GCM + OSS Multipart) upload task; returns the DEK / nonce / chunk params and the **first batch** of presigned part URLs
- **Auth**: Requires Bearer Token
- **Request Body**: same as "Create Upload Task" (`file_hash` is audit-only for encrypted content and never used for dedup; even the reserved `dedup_enabled_for_encrypted` switch falls back to a normal encrypted upload)
- **Response**:
  - Success: `200 OK` - `data` is `{ "upload_id": "string (encrypted upload task ID)", "signature": { "strategy": "multipart", "multipart": { ... } } }`
  - Failure: `400 Bad Request` - invalid file name / invalid size / encrypted upload disabled server-side (`Config.encryption.enabled=false`)
  - Failure: `403 Forbidden` - `parent_folder_id` does not belong to the current user

### 5. Issue Part Upload URLs

- **Endpoint**: `POST /api/v1/drive/file/upload/multipart/part-urls`
- **Description**: Request more presigned part URLs in batches after the first batch is exhausted
- **Auth**: Requires Bearer Token (task ownership and expiry are checked)
- **Request Body**: `{ "upload_id": "string (encrypted upload task ID)", "part_numbers": [integer] }` (at least 1, hard cap 1000)
- **Response**:
  - Success: `200 OK` - `data` is `{ "parts": [ { "part_number", "url", "method": "PUT", "headers", "expires_at" } ] }`
  - Failure: `400 Bad Request` - batch exceeds `Config.encryption.max_part_url_batch_size`, or a `part_number` is out of range
  - Failure: `403 Forbidden` - task does not belong to the current user / has expired

### 6. Complete Encrypted Multipart Upload

- **Endpoint**: `POST /api/v1/drive/file/upload/multipart/complete`
- **Description**: The backend validates completeness against the **authoritative** part sizes from OSS `ListParts`, then completes the multipart upload and persists (idempotent; client-reported part info never drives the decision)
- **Auth**: Requires Bearer Token
- **Request Body**: `{ "upload_id": "string (encrypted upload task ID)" }`
- **Response**:
  - Success: `200 OK` - `data` is `{ "file_id": integer|null, "instant": false }` (repeat calls return `file_id: null`)
  - Failure: `400 Bad Request` - missing parts or a length that does not match the encryption layout
  - Failure: `403 Forbidden` - task does not belong to the current user / has expired / is not a multipart task

### 7. Abort Encrypted Multipart Upload

- **Endpoint**: `POST /api/v1/drive/file/upload/multipart/abort`
- **Description**: Abort the task and clean up already-uploaded OSS parts (idempotent; completed tasks are left alone)
- **Auth**: Requires Bearer Token
- **Request Body**: `{ "upload_id": "string (encrypted upload task ID)" }`
- **Response**:
  - Success: `200 OK` - `data` is `{ "aborted": true }`
  - Failure: `403 Forbidden` - task does not belong to the current user / is not a multipart task

> Plaintext uploading is the first three steps only: the client uses the returned `signature` to POST the **whole file**
> directly to object storage; file bytes never pass through the backend. OSS then calls back to persist metadata.
> Encrypted uploading uses steps 4–7: the client encrypts per chunk and `PUT`s to part URLs, then finalizes via
> `/multipart/complete` (the OSS form callback only fires for PostObject and does not apply to `CompleteMultipartUpload`).
> Earlier versions exposed chunked-upload endpoints (`upload/chunk`, `upload/single`, `upload/complete`);
> they have been removed and now return `404`.

---

## Utils Module

### 1. Health Check

- **Endpoint**: `GET /api/v1/utils/health-check`
- **Description**: Service health check
- **Response**:
  - Success: `200 OK` - service is running normally

---

## Response Format

All endpoints use the following unified response format:

```json
{
  "message": "string (status message)",
  "detail": "string (detailed info, optional)",
  "data": "object (returned data, optional)",
  "success": "boolean (whether the operation succeeded)"
}
```

## Error Codes

- `200 OK` - request succeeded
- `201 Created` - resource created
- `400 Bad Request` - invalid request parameters
- `401 Unauthorized` - not authenticated or token expired
- `403 Forbidden` - insufficient permissions (includes failed sign-in and resources not owned by the caller)
- `404 Not Found` - resource does not exist
- `409 Conflict` - conflicting state (e.g. a folder ancestry cycle)
- `422 Unprocessable Entity` - malformed parameter or encrypted ID
- `429 Too Many Requests` - rate limited (e.g. too many instant-upload hits)
- `500 Internal Server Error` - internal server error

## Authentication

Use Bearer Token authentication; add the following request header:

```
Authorization: Bearer {access_token}
```

## Folder Management Module

### 1. Create Folder

- **Endpoint**: `POST /api/v1/drive/folder/create-folder`
- **Description**: Create a new folder
- **Auth**: Requires Bearer Token
- **Request Body**:
  ```json
  {
    "folder_name": "string (folder name)",
    "parent_id": "string (optional, parent folder's encrypted ID)"
  }
  ```
- **Response**:
  - Success: `200 OK` - returns the created folder info

### 2. Get Folder Contents

- **Endpoint**: `GET /api/v1/drive/folder/{folder_id}/items`
- **Description**: Get the contents of a folder (subfolders and files); use the sentinel `home` for the root folder
- **Auth**: Requires Bearer Token
- **Path Parameters**:
  - `folder_id`: the folder's encrypted ID, or the root sentinel `home`
- **Response**:
  - Success: `200 OK` - returns the folder content list, including subfolders, files, and breadcrumb navigation
  - Failure: `403 Forbidden` - the folder does not belong to the current user
  - Failure: `422 Unprocessable Entity` - invalid folder ID

### 3. Get Folder Metadata

- **Endpoint**: `GET /api/v1/drive/folder/get-data`
- **Description**: Get the metadata of a folder
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - returns folder metadata
  - Failure: `403 Forbidden` - the folder does not belong to the current user

### 4. Delete Folder

- **Endpoint**: `GET /api/v1/drive/folder/delete`
- **Description**: Soft-delete a folder (owner only)
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - the outcome is in `success`; `data` is `null`
  - Failure: `403 Forbidden` - the folder does not belong to the current user

---

## Callback Module

### 1. Upload Callback

- **Endpoint**: `POST /api/v1/callback`
- **Description**: OSS upload-completion callback. **No Bearer token** — authenticity comes from OSS's `Authorization` and `x-oss-pub-key-url` signature headers
- **Form Parameters** (`application/x-www-form-urlencoded`):
  - `object`: the object key issued when the upload task was registered
  - `size`: file size in bytes, must match the registered task
- **Response**:
  - Success: `200 OK` - persists the FileEntity and runs the scene handler for `task.scene` (drive: DriveFile + DriveFileShare owner)
  - Failure: `400 Bad Request` - missing required field, or non-numeric / mismatched size
  - Failure: `403 Forbidden` - signature verification failed, or no matching upload task
- **Idempotency**: repeating a callback for the same `object` persists only once (an already-COMPLETED task returns success immediately)

---

## File Upload Limits

- For plaintext uploads the client POSTs the **whole file** to object storage via the OSS PostObject form — no chunking
- For encrypted uploads (steps 4–7) the client encrypts per chunk (AES-GCM) and PUTs each ciphertext part via OSS Multipart Upload; chunk size is `Config.upload.chunk.default_chunk_size` (5 MiB)
- Allowed file types: `video/mp4`, `application/zip` (advisory only; not enforced by the backend)
- Max file size (50GB) and chunk size come from the config endpoint (`max_chunks` is a legacy field with no effect)
- Instant upload (dedup): while `upload.instant_upload_enabled` is on (default), the backend looks up `file_hash` first; a hit still requires passing the possession-proof check before the existing OSS object is reused. When the master switch is off, no lookup or challenge occurs — every upload is a normal upload and `/upload/proof` returns 400
