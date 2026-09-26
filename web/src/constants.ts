/**
 * constants.ts — 前后端共享约定的前端镜像常量
 *
 * 目前仅包含云盘根目录哨兵。
 */

/**
 * 云盘根目录哨兵值。
 *
 * 与后端 `backend/app/constant/message/file.py` 的 `ROOT_FOLDER_NAME` 保持一致：
 * 获取目录内容时 `/drive/folder/{ROOT_FOLDER_ID}/items` 表示根目录。
 */
export const ROOT_FOLDER_ID = 'home'
