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
  - Failure: `400 Bad Request` - username already exists, etc.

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
  - Failure: `401 Unauthorized` - authentication failed

### 3. User Log-out

- **Endpoint**: `POST /api/v1/auth/log-out`
- **Description**: Log out and revoke the token
- **Auth**: Requires Bearer Token
- **Response**:
  - Success: `200 OK` - logout success message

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
- **Description**: Paginated list of all visible articles
- **Query Parameters**:
  - `content_max_length` (optional): max content length, default `100`
  - `page` (optional): page number, default `1`
  - `page_size` (optional): items per page, default `10`
- **Response**:
  - Success: `200 OK` - returns `{items, total, page, page_size}`

### 2. Create Article

- **Endpoint**: `POST /api/v1/article/create`
- **Description**: Create a new article
- **Auth**: Requires Bearer Token
- **Request Body**:
  ```json
  {
    "title": "string (1-100 chars)",
    "content": "string (optional, max 10000 chars)",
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
    "title": "string (1-100 chars)",
    "content": "string (optional, max 10000 chars)",
    "is_visible": "boolean"
  }
  ```
- **Response**:
  - Success: `200 OK` - returns the updated article info
  - Failure: `403 Forbidden` - no permission or article does not exist

### 5. Get User Article

- **Endpoint**: `GET /api/v1/article/show`
- **Description**: Get a specific article of the current user
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `article_id`: article ID (string)
- **Response**:
  - Success: `200 OK` - returns the article details
  - Failure: `404 Not Found` - article does not exist or no access

### 6. Get All Article IDs of Current User

- **Endpoint**: `GET /api/v1/article/all-id`
- **Description**: Get all article IDs of the current user
- **Auth**: Requires Bearer Token
- **Response**:
  - Success: `200 OK` - returns article IDs
  - Failure: `404 Not Found`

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
  - Failure: `404 Not Found`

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
- **Path Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - returns file metadata

### 2. Delete File

- **Endpoint**: `GET /api/v1/drive/file/delete`
- **Description**: Delete a file
- **Auth**: Requires Bearer Token
- **Path Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - returns a boolean

### 3. Get File Download URL

- **Endpoint**: `GET /api/v1/drive/file/download-url`
- **Description**: Get a presigned download URL for a file (OSS)
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `file_id`: the file's encrypted ID
- **Response**:
  - Success: `200 OK` - returns `{url, method, expires_at}`

---

## File Upload Module

### 1. Get Upload Config

- **Endpoint**: `GET /api/v1/drive/file/upload/config`
- **Description**: Get file upload configuration
- **Response**:
  - Success: `200 OK` - returns chunk size, max file size, allowed file types, etc.

### 2. Create Upload Task

- **Endpoint**: `POST /api/v1/drive/file/upload/task`
- **Description**: Create a file upload session and obtain an upload ID and direct-upload signature; returns a possession-proof challenge when the content already exists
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
  - No matching content: `200 OK` - `data` is `{ "upload_id": ..., "signature": {...} }`
  - Matching content: `200 OK` - `data` is `{ "challenge": { "challenge_token", "offset", "length", "algorithm", "expires_at" } }`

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
  - Failure: `403 Forbidden` - possession proof verification failed

### 4. Upload File Chunk

- **Endpoint**: `POST /api/v1/drive/file/upload/chunk`
- **Description**: Upload a single file chunk
- **Auth**: Requires Bearer Token
- **Form Parameters**:
  - `upload_id`: upload session ID
  - `chunk_hash`: chunk hash
  - `chunk`: chunk file data
- **Response**:
  - Success: `200 OK` - chunk upload success message

### 5. Upload Single File

- **Endpoint**: `POST /api/v1/drive/file/upload/single`
- **Description**: Upload a single complete file (small files)
- **Auth**: Requires Bearer Token
- **Form Parameters**:
  - `upload_id`: upload session ID
  - `file`: file data
- **Response**:
  - Success: `200 OK` - file upload success message

### 6. Complete Multipart Upload

- **Endpoint**: `POST /api/v1/drive/file/upload/complete`
- **Description**: Merge all chunks into a complete file
- **Auth**: Requires Bearer Token
- **Query Parameters**:
  - `upload_id`: upload session ID
- **Response**:
  - Success: `200 OK` - file merge success message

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
- `401 Unauthorized` - not authenticated or authentication failed
- `403 Forbidden` - insufficient permissions
- `404 Not Found` - resource does not exist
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
- **Description**: Get the contents of a folder (subfolders and files)
- **Auth**: Requires Bearer Token
- **Path Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - returns the folder content list, including subfolders, files, and breadcrumb navigation

### 3. Get Folder Metadata

- **Endpoint**: `GET /api/v1/drive/folder/get-data`
- **Description**: Get the metadata of a folder
- **Auth**: Requires Bearer Token
- **Path Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - returns folder metadata

### 4. Delete Folder

- **Endpoint**: `GET /api/v1/drive/folder/delete`
- **Description**: Delete a folder
- **Auth**: Requires Bearer Token
- **Path Parameters**:
  - `folder_id`: the folder's encrypted ID
- **Response**:
  - Success: `200 OK` - returns a boolean

---

## File Upload Limits

- Supports multipart (chunked) upload, suitable for large files
- Allowed file types: `video/mp4`, `application/zip`
- Chunk size and max file size are obtained via the config endpoint
