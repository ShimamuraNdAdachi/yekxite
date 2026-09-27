# Architecture & Directory Structure

## Project Overview

A full-stack file management system (drive + articles). Files are uploaded via OSS direct upload (STS temporary credentials) with instant-upload deduplication, plus an article management module.

## Tech Stack

- **Backend**: FastAPI + SQLModel, Python 3.14+, entry point `backend/main.py`
- **Frontend**: React 19 + TypeScript + Vite + TailwindCSS v4, entry point `web/src/main.tsx`
- **Database**: PostgreSQL (production) / SQLite (development), connection string in `DATABASE_URL` in `.env`
- **Auth**: JWT (access + refresh token)
- **Package management**: backend uses uv, frontend uses npm

## Directory Structure

```
backend/app/
  api/routes/drive/file/upload.py   # upload routes (config / task / proof / multipart/*)
  api/routes/drive/file/file.py     # file data / delete / download URL
  api/routes/drive/folder/folder.py # folder management
  api/routes/article.py             # article endpoints (list/create/show/public-show, etc.)
  service/file_upload_service.py        # generic upload orchestration (register task → signature → callback / encrypted multipart persistence)
  service/drive_file_upload_service.py  # drive upload facade (pins DRIVE_FILE scene, delegates to generic service)
  service/file_encryption_service.py    # file encryption metadata (DEK wrap/unwrap, download decryption params)
  service/upload/                       # scene handlers (protocol + registry + drive scene)
  service/upload_callback_service.py    # OSS callback entry (routes to generic service, finalizes by task.scene)
  service/upload_task_service.py        # upload session state machine (incl. stale multipart task query)
  service/storage/                  # storage facade (OSS / database backend, incl. OSS Multipart)
  entity/persistent/upload_task.py  # upload session (persisted, records a 2-hour expiry)
  entity/persistent/file_encryption.py  # file encryption metadata (standalone new table; a row means encrypted, no migration)
  core/config.py                    # global config (50GB max file, encryption switch, etc.; reads config.yml/.env)
  scheduled_task/tasks.py           # scheduled jobs (token cleanup / stale multipart cleanup)
web/src/
  pages/DrivePage.tsx               # drive main page (composition and interaction only)
  hooks/useDirectory.ts             # directory loading (abortable, race-safe)
  hooks/useFileUpload.ts            # upload flow (pre-check → MD5 → instant-upload proof / direct upload, or encrypted multipart)
  hooks/useCurrentUser.ts           # loads the current user at startup
  components/drive/                 # Breadcrumbs / FolderRow / FileRow / CreateFolderForm
  api/file.ts                       # upload API wrapper (incl. the four multipart endpoints)
  utils/crypto.ts                   # client-side chunked AES-GCM (byte-for-byte layout shared with the backend)
  utils/file.ts                     # file utilities (MD5, OSS direct upload, encrypted multipart upload, decrypt-on-download)
  utils/http.ts                     # error message extraction and 401 decision
  types/index.ts                    # global type definitions
```

## Permission Model (RBAC)

System-level permissions use a "fixed roles + hard-coded permission set" model, separate from resource-level ACL (file/article ownership).

- **Roles**: `User.role` (`enum`: `ADMIN` / `USER` / `GUEST`), default `USER` on registration.
- **Permission codes**: `enum/permission.py` defines `Permission(StrEnum)` (currently only `USER_MANAGE`); `ROLE_PERMISSIONS` maps roles → permission sets.
- **Enforcement**: the `require_permission(permission)` dependency factory in `api/deps.py`, injected into routes via `Depends(require_permission(...))`; insufficient role raises `PermissionDeniedException` (403).
- **Admin endpoints**: `api/routes/admin.py` (`GET /admin/users`, `POST /admin/users/{id}/role`); admins can view users and modify roles, but cannot modify their own role.
- **First admin**: `backend/app/scripts/promote_user.py`, run `cd backend && uv run python -m app.scripts.promote_user <user_name> admin`.
- **Resource-level ACL** (unchanged): folder `Folder.user_id`, file `DriveFileShare` (owner/editor/viewer), article `ArticleUserLink`.
- **Frontend**: the `RequireRole` component guards role-based routes, `Navbar` shows the Admin entry by role, and `AdminUsersPage` provides the user management UI.
