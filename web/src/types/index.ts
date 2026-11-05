/**
 * types/index.ts — 全局 TypeScript 类型定义
 *
 * 定义了前后端通信所需的所有数据结构和接口约定。
 * 按功能模块分为：通用响应、认证、用户、文章、文件上传、文件夹、目录内容。
 *
 * 字段命名与后端 schema（backend/app/schema/）保持一致。
 */

// ========== 通用 API 响应格式 ==========
export interface ApiResponse<T = unknown> {
  message: string
  detail?: string
  data?: T
  success: boolean
}

/** 后端分页响应结构（backend/app/schema/page.py） */
export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

// ========== Auth ==========
export interface UserCreate {
  user_name: string
  password: string
  nick_name?: string
  email?: string
}

export interface UserLogin {
  unique_identifier: string
  password: string
}

export interface TokenData {
  access_token: string
  refresh_token: string
  user_id: number
  user_name?: string
  email?: string
}

/** 刷新访问令牌响应（backend/app/api/routes/auth.py 的 POST /auth/refresh） */
export interface RefreshTokenData {
  access_token: string
}

// ========== User ==========
export type UserRole = 'admin' | 'user' | 'guest'

/** 注册接口返回（backend/app/schema/response/user_response.py） */
export interface UserResponse {
  id?: number
  user_name?: string
  role: UserRole
  created_at: string
  nick_name?: string
  email?: string
}

/** 当前用户信息（backend/app/schema/response/user_show.py） */
export interface UserPublic {
  user_name?: string
  nick_name?: string
  email?: string
  role: UserRole
  created_at: string
  updated_at?: string
}

/** 管理端用户列表项（backend/app/schema/response/user_admin_show.py） */
export interface UserAdminItem {
  id: string // encrypted ID
  user_name?: string
  nick_name?: string
  email?: string
  role: UserRole
  created_at: string
}

/** 修改用户角色请求（backend/app/schema/request/role_update.py） */
export interface RoleUpdate {
  role: UserRole
}

// ========== Article ==========
export interface ArticleCreate {
  title: string
  content?: string
  is_visible: boolean
}

export interface ArticleUpdate {
  id: string // encrypted ID
  title: string
  content?: string
  is_visible: boolean
}

/** 公开文章（backend/app/schema/response/article_public.py）
 *  注意：公开视图不暴露 is_visible —— 该字段恒为 true，只有 ArticlePrivate 才携带 */
export interface ArticlePublic {
  id: string // encrypted ID
  title: string
  content?: string
  created_at: string
  updated_at?: string
}

/** 私有文章（backend/app/schema/response/article_private.py）
 *  携带 is_visible，供编辑器回填可见性，避免保存时把私密文章改成公开 */
export interface ArticlePrivate {
  id: string // encrypted ID
  title: string
  content?: string
  is_visible: boolean
  created_at: string
  updated_at?: string
}

// ========== File Upload ==========
/** 创建上传任务请求（backend/app/schema/request/drive_file_upload_request.py） */
export interface FileUploadBasicData {
  file_hash: string
  file_size: number
  file_name: string
  file_info?: string
  parent_folder_id?: string | null // encrypted ID
}

export interface UploadConfig {
  chunk_size: number
  max_file_size: number
  /** 大小单位，后端当前恒为 'B' */
  size_units?: string
  max_chunks: number
  allowed_types: string[]
  disallowed_types: string[]
  /** 秒传总开关；false 时前端跳过 MD5 计算，服务端也不会返回持有证明挑战 */
  instant_upload_enabled?: boolean
  /** 服务端是否开启加密上传（关闭时不展示加密开关） */
  encryption_enabled?: boolean
  encryption_algorithm?: string
  /** OSS 非末块分片最小字节数 */
  min_part_size?: number
  /** 建任务时返回的首批分片 URL 数量 */
  part_url_batch_size?: number
}

/** 单个分片的上传预签名地址（backend/app/schema/response/multipart_upload.py） */
export interface PartUrl {
  part_number: number
  url: string
  method: 'PUT'
  headers: Record<string, string>
  expires_at: string
}

/** 加密分片上传参数（随上传任务返回） */
export interface MultipartUploadInfo {
  algorithm: string
  /** base64 编码的 DEK */
  key: string
  /** hex 编码的每文件随机前缀（8 字节） */
  content_nonce: string
  chunk_size: number
  chunk_count: number
  plaintext_size: number
  ciphertext_size: number
  part_url_batch_size: number
  /** 首批 part_urls 覆盖 1..next_part_number-1 */
  next_part_number: number
  part_urls: PartUrl[]
}

/** OSS 直传签名（backend/app/schema/response/upload_signature.py） */
export interface UploadSignature {
  upload_url: string
  method: 'POST' | 'PUT'
  object_key: string
  expire_at: string
  strategy: 'form' | 'put' | 'multipart'
  headers: Record<string, string>
  form_data: Record<string, string>
  /** strategy='multipart' 时携带：客户端加密分片上传参数 */
  multipart?: MultipartUploadInfo
}

/** 下载解密参数（backend/app/schema/response/encryption_metadata.py） */
export interface EncryptionMetadata {
  algorithm: string
  /** base64 编码的 DEK */
  key: string
  content_nonce: string
  chunk_size: number
  chunk_count: number
  plaintext_size: number
  ciphertext_size: number
}

/** 秒传持有证明挑战（backend/app/schema/response/possession_challenge.py） */
export interface PossessionChallenge {
  challenge_token: string
  offset: number
  length: number
  algorithm: 'sha256'
  expires_at: string
}

/** 创建上传任务响应：命中已有内容返回 { challenge }，否则返回 { upload_id, signature } */
export interface UploadTaskResult {
  /** 上传任务加密 ID（hashids 字符串，后端 UploadTask.id） */
  upload_id?: string
  signature?: UploadSignature
  challenge?: PossessionChallenge
}

/** 目录列表中的文件项（backend/app/schema/response/drive_file_data_show.py） */
export interface FileDataShow {
  id: string // encrypted ID
  file_name: string
  /** 加密上传的文件 hash 为 null（后端 FileEntity.hash 置空） */
  file_hash: string | null
  file_size: number
  file_info?: string | null
  folder_id: string | null // encrypted ID
  created_at: string
  updated_at?: string
}

/** 下载链接（backend/app/schema/response/download_url.py） */
export interface DownloadURL {
  url: string
  method: 'GET'
  expires_at: string
  /** 加密文件携带解密参数；明文文件为 undefined */
  encryption?: EncryptionMetadata
}

// ========== Folder ==========
export interface FolderCreate {
  folder_name: string
  parent_id?: string | null // encrypted ID
}

export interface FolderShow {
  id: string // encrypted ID
  parent_id?: string | null // encrypted ID
  name: string
  created_at: string
  updated_at?: string
}

// ========== Directory Content ==========
export interface BreadcrumbItem {
  id: string // encrypted folder ID
  name: string
}

export interface DirectoryContent {
  folder_list?: FolderShow[]
  file_list?: FileDataShow[]
  breadcrumbs?: BreadcrumbItem[]
}

/** 目录内的条目类型 */
export type DriveEntryKind = 'file' | 'folder'

/** 待删除条目：kind 用于区分同一 id 数值可能撞车的文件与文件夹（frontend-issues.md F7） */
export interface DriveDeleteTarget {
  kind: DriveEntryKind
  id: string // encrypted ID
  name: string
}
