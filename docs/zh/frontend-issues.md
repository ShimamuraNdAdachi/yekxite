# 前端结构问题清单（阶段 6）

> 从代码审查报告第 12–21 项中提取并展开。**第 1–5 节只描述问题，不含修复实现**；实际处理结果见第 6 节。
>
> 核实基准：`web/src`（21 个源文件）+ `vite.config.ts` / `package.json` / `eslint.config.js` / `tsconfig*`
> 核实日期状态：`npx tsc -b` 通过（exit 0）；`npx eslint .` **失败，5 errors + 2 warnings**

## 0. 与前几阶段的关系

已在阶段 1/5 修掉、**不在本文档范围**的内容：

- 编辑器保存时把私密文章改成公开 —— 已通过后端 `ArticlePrivate.is_visible` + 前端回填 + 类型补齐修掉
- `types/index.ts` 指向不存在 schema 的注释、`DrivePage.tsx` 头部"大文件分片上传+合并"的过期注释

本文档是**剩余**的前端结构问题。按"是否影响功能正确性"排序，不按代码美观度。

---

## 1. 问题总览

| # | 严重度 | 问题 | 主要位置 |
|---|---|---|---|
| F1 | **High** | 登录/刷新后 `user` 从未加载 → Admin 页面永久进不去 | `store/authStore.ts:32`、`components/RequireRole.tsx:27`、`components/Navbar.tsx:51` |
| F2 | **High** | 目录切换竞态：可显示**错误文件夹**的内容 | `pages/DrivePage.tsx:44-68` |
| F3 | **High** | 4 处 `.catch(console.error)` 吞掉错误，用户看不到失败 | `HomePage:26`、`ProfilePage:26`、`ArticleDetailPage:40`、`ArticleEditorPage:41` |
| F4 | **High** | 秒传证明提交结果被忽略 → 上传静默失败 | `pages/DrivePage.tsx:125` |
| F5 | **Medium** | 未登录读者永远打不开公开文章链接 | `pages/ArticleDetailPage.tsx:31`（`articleApi.publicShow` 零调用） |
| F6 | **Medium** | `DrivePage.tsx` 392 行 / 12 个 state，职责混杂 | `pages/DrivePage.tsx` 整体 |
| F7 | **Medium** | `deleting: Set<string>` 混用文件 ID 与文件夹 ID | `pages/DrivePage.tsx:39,363,400` |
| F8 | **Medium** | 错误消息提取重复 8 处，另有 2 处 `catch {` 丢弃服务端消息 | 5 个 page + `LoginPage`/`RegisterPage`；`AdminUsersPage:48`、`MyArticlesPage:55` |
| F9 | **Medium** | eslint 门禁为红：5 errors + 2 warnings | `AdminUsersPage:36`、`ArticleDetailPage:32`、`DrivePage:62,67,68`、`MyArticlesPage:41` |
| F10 | **Medium** | `refresh_token` 存了从不使用；401 直接 `window.location.href` | `store/authStore.ts:34`、`api/client.ts:35`（已修复：401 静默续期并重放，见 F10 小节） |
| F11 | **Low** | 死 API 覆盖与近重复类型 | `api/file.ts`、`api/folder.ts`、`api/article.ts`、`types/index.ts` |
| F12 | **Low** | `useAuthStore()` 未用 selector，每次写入都重渲染 Navbar | `components/Navbar.tsx:24`、`pages/ProfilePage.tsx:14` |
| F13 | **Low** | 无大小/类型预校验；`strategy`/`headers` 声明了但没用 | `utils/file.ts:81-92`、`types/index.ts:127-144` |
| F14 | **Low** | 可访问性缺口：加载态/错误态/行按钮无 aria 语义 | 6 个 page |
| F15 | **Low** | `prose` class 是 no-op（未装 typography 插件） | `ArticleDetailPage.tsx:89` |
| F16 | **Low** | 注册页密码提示与后端规则矛盾（6-20 vs 3-20） | `RegisterPage.tsx:102` |
| F17 | **Nit** | 根目录哨兵 `'home'` 硬编码；`handleDeleteFolder` 的 `folderId` 参数遮蔽路由参数 | `DrivePage.tsx:25,49,193` |

---

## 2. 重点问题详解

### F1 — 登录后 Admin 页面永久不可达（High）

**证据**

```ts
// store/authStore.ts:32-36  setAuth 只写 token，不写 user
setAuth: (tokenData: TokenData) => {
  localStorage.setItem('access_token', tokenData.access_token)
  localStorage.setItem('refresh_token', tokenData.refresh_token)
  set({ token: tokenData.access_token, isAuthenticated: true })
}
```

全项目 `setUser` **只有一处调用**：`ProfilePage.tsx:24`。而守卫与导航都依赖 `user`：

```ts
// components/RequireRole.tsx:27
if (user?.role !== role) return <Navigate to="/" replace />
// components/Navbar.tsx:51
if (item.adminOnly && user?.role !== 'admin') return null
```

`user` 初值为 `null`，且不从 localStorage 恢复（只恢复 token）。

**后果**：新登录或刷新页面后，`user` 为 `null` →
- `/admin/users` 一律重定向首页，**即使当前是 admin**
- Navbar 的 Admin 入口不显示
- Navbar 用户名位置回落到字面量 `'Profile'`
- 唯一"解药"是先手动访问 `/profile`（`ProfilePage` 用 `useEffect` 拉 `getMe` 并 `setUser`）

**补充**：`ProfilePage.tsx:28` 的依赖数组含 `user`，而 `:20` 的守卫是 `if (user || !isAuthenticated) return` —— 一旦 `user` 被设置，effect 重跑后立即返回，**`setLoading(false)` 不会执行**。所以 `/profile` 自身在"user 已存在但 loading 仍为 true"的路径上也有隐患。

**修复方向**：应用启动时（`App.tsx` 或一个 `useCurrentUser` hook）统一拉一次 `getMe` 并写入 store；或让 `RequireRole` 在 `user === null` 时自行加载并渲染 loading，而不是直接重定向。

---

### F2 — 目录切换竞态（High）

**证据**（`DrivePage.tsx:44-68`）

```ts
const fetchItems = () => {
  setLoading(true)
  folderApi.getFolderItems(id)
    .then((res) => { if (res.success && res.data) setData(res.data) })
    .catch(...)
    .finally(() => setLoading(false))
}
useEffect(() => { fetchItems() }, [currentFolder, isAuthenticated])
```

没有 `AbortController`，没有请求序号，也没有在 fetch 开始时清 `error`。

**后果**：
- 快速点文件夹 A → B，两个请求在飞；**后返回者覆盖**，B 的 URL 可能显示 A 的内容（反之亦然）
- 先返回者的 `.finally` 会在较新请求仍在进行时就把 `loading` 置 false
- 请求进行中离开页面 → 卸载后仍写 state
- 上一次删除/上传失败留下的错误横幅，在后续成功导航后**不会清除**

**修复方向**：effect 返回清理函数 abort，或捕获请求的 folder id 并比较 `requestId !== latestId`；fetch 开始时 `setError('')`。

---

### F3 — 错误被吞掉，用户看不到任何失败（High）

**证据**

| 文件 | 行 | 后果 |
|---|---|---|
| `HomePage.tsx` | 26 | 服务端 500 被显示成"暂无文章" |
| `ProfilePage.tsx` | 26 | 失败后 `user` 为 null，只显示加载态，无提示 |
| `ArticleDetailPage.tsx` | 40 | 网络错误被显示成 "Article not found" |
| `ArticleEditorPage.tsx` | 41 | 编辑模式下加载失败 → 表单空白，用户以为文章是空的，**保存会覆盖原文** |

四处完全相同：`.catch(console.error)`。唯一信号是开发者控制台的 console 记录。

**修复方向**：每个 page 增加 `error` 状态 + 可见告警 + 重试按钮；空态/404 只在请求**成功**时展示。

---

### F4 — 秒传证明结果被忽略（High）

**证据**（`DrivePage.tsx:125`）

```ts
await fileApi.createUploadProof({ challenge_token: challenge.challenge_token, proof_hash: proofHash })
fetchItems()
return
```

`createUploadProof` 返回 `ApiResponse<{ instant: boolean }>`，但返回值**从未被检查**，且代码在 `try` 内直接 `return`。

**后果**：证明校验失败（算法不一致 / 挑战过期，TTL 5 分钟）或 `success: false` 时，用户看到的是"转圈结束、文件没出现"，与 UI bug 无法区分，也没有任何错误信息。

**修复方向**：检查 `res.success && res.data?.instant`，失败时 `setError(res.message || '秒传校验失败')`。

---

### F5 — 未登录读者打不开公开文章（Medium）

**证据**（`ArticleDetailPage.tsx:31`）

```ts
if (!id || !isAuthenticated) { setLoading(false); return }
```

路由 `/articles/:id` 是**公开**的（`App.tsx:36`），后端也提供无需登录的 `GET /article/public-show`。但 `articleApi.publicShow` 除了自己的单测，**没有任何调用方**。

**后果**：把文章链接分享给未登录读者、或登出后刷新详情页，一律显示 "Article not found"。

**修复方向**：`!isAuthenticated` 时走 `publicShow`；仅在真正的 404 显示未找到，其余显示错误态。

---

### F6 — `DrivePage.tsx` 职责混杂（Medium）

**规模**：392 行、**12 个 `useState`**（`:29-41`）、5 个异步 handler（建文件夹 / 上传 / 下载 / 删文件 / 删文件夹）、约 190 行 JSX，另有模块级 `formatUploadError`。

**具体问题**
- `currentFolder`（`:41`）镜像了路由参数 `folderId`，再由 effect 同步（`:62`）—— URL 本身就是唯一真相，这个 state 是多余的，也是 F2 的成因之一
- `handleDeleteFile` 与 `handleDeleteFolder` 只差一行 API 调用和 `confirm()` 文案
- 文件夹行与文件行两段 JSX 高度相似，未抽组件

**后果**：任何新增云盘功能（重命名、移动、预览、进度条）都必须继续往这个组件里塞。

**修复方向**：抽出 `useDirectory(folderId)`（数据/loading/error + 可中止请求）、`useFileUpload(folderId)`，以及 `<Breadcrumbs>` / `<FolderRow>` / `<FileRow>`。

---

### F9 — eslint 门禁为红（Medium）

```
36:5  error  Calling setState synchronously within an effect can trigger cascading renders   (AdminUsersPage)
32:7  error  ...                                                                              (ArticleDetailPage)
62:5  error  ...                                                                              (DrivePage)
67:5  error  ...                                                                              (DrivePage)
41:5  error  ...                                                                              (MyArticlesPage)
68:6  warning React Hook useEffect has a missing dependency: 'fetchItems'                     (DrivePage)
37:6  warning React Hook useEffect has a missing dependency: 'fetchUsers'                     (AdminUsersPage)
✖ 7 problems (5 errors, 2 warnings)
```

`package.json` 暴露了 `npm run lint`，**当前非零退出**。

注意 `DrivePage.tsx:68` 缺失 `fetchItems` 依赖正是 F2 的机制：effect 目前只在 `currentFolder` 变化时读到新闭包；一旦有人补上依赖，行为会静默改变。

`npx tsc -b` 是干净的，所以这纯属 lint 层问题。

---

### F10 — refresh token 与 401 处理（Medium）

**证据**

```ts
localStorage.setItem('refresh_token', tokenData.refresh_token)   // authStore.ts:34，全项目无读取方
```

```ts
if (error.response?.status === 401) {
  useAuthStore.getState().logout()
  window.location.href = '/login'                                 // client.ts:35
}
```

**后果**
- 有 refresh token 却不用：access token 过期即强制登出，而不是静默续期
- `window.location.href` 绕过 React Router，整页重载，**进行中的表单与上传全部丢失**
- 该分支对登录/注册接口自身的 401 也会触发

**修复方向**：实现刷新 + 重试（或彻底去掉 refresh token 存储）；改用路由跳转；把 auth 接口排除在登出分支外。

> **已修复**：后端补上 `POST /api/v1/auth/refresh`（且 `log-out` 会按会话一并撤销配对的 refresh_token），前端随即接入静默续期：
> - `store/authStore.ts` 恢复持久化 `refresh_token`，新增 `setToken()` 供续期时只替换 access_token（不动已加载的用户信息）
> - 新增 `api/tokenRefresh.ts`：用**独立 axios 实例**调 `/auth/refresh`（公开接口，且避免刷新自身的 401 再次进入 401 分支造成递归），并以模块级 Promise 做**单飞**——并发 401 只发一次刷新
> - `api/client.ts` 的响应拦截器：401 且属于当前会话、非认证接口、未重放过 → 续期成功后用新令牌**重放原请求**（标记 `_retried`，最多一次）；续期失败、或重放后仍是 401（新令牌也被拒，不再续期因此不会循环）则登出，并按原 F10 的方式路由跳登录页
> - 用例：`api/tokenRefresh.test.ts`（刷新状态机 + 拦截器重放/失败登出/认证接口排除/迟到 401/防循环/并发共用一次续期）、`store/authStore.test.ts`、`api/auth.test.ts`（`refresh`）、`utils/http.test.ts`（移除已废弃的 `shouldForceLogout`）

---

### F7 — `deleting` 集合混用两种 ID（Medium）

**证据**

```ts
const [deleting, setDeleting] = useState<Set<string>>(new Set())   // :39
setDeleting(prev => new Set(prev).add(fileId))                     // 文件
setDeleting(prev => new Set(prev).add(folderId))                   // 文件夹
disabled={deleting.has(folder.id)}  /  disabled={deleting.has(file.id)}   // :363 / :400
```

后端 hashids 是**全局单例、无表前缀**（`backend/app/utils/id.py:9`），所以文件夹 #5 与 drive_file #5 编码成**同一个字符串**。

**后果**：正在删除的文件夹会禁用（并显示"删除中..."）一个 ID 数值恰好相同、但完全无关的文件行。

**修复方向**：key 加命名空间（`folder:${id}` / `file:${id}`），或用两个 Set。

---

### F8 — 错误提取重复 + 行为不一致（Medium）

**重复**：同一段内联强转出现 8 次

```ts
(err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || '...'
```

**不一致**：另外两处直接把服务端消息丢掉（`catch {` 无错误参数）

```ts
// MyArticlesPage.tsx:55    catch { setError('Delete failed') }
// AdminUsersPage.tsx:48    catch { setError('Update failed') }
```

> 注：`Navbar.tsx:32` 也有一个裸 `catch {`，但那是**有意为之**（注释写明"即使服务端报错也不影响前端登出"），不属于本问题。

**后果**：axios 错误形状在每个 page 各写一遍；同类失败在不同页面显示不同粒度 —— 一处是后端 `detail`，一处是通用文案。

**修复方向**：在 `api/client.ts` 导出 `getErrorMessage(err, fallback)`，统一处理 `AxiosError.response.data.detail` / `OssUploadError` / `Error.message`，所有页面（含 `formatUploadError`）复用。

---

## 3. 低优先项（F11–F17）

- **F11 死 API 与重复类型**：`fileApi.getUploadConfig` / `getFileData`、`folderApi.getFolderData`、`articleApi.publicShow` / `allId` 在 `pages`/`components` 中**零调用**（只有各自的 `.test.ts` 引用）。`DriveFileShow` 与 `FileDataShow` 仅差 `file_hash` 一个可空字段，属于近重复；`MyArticlesPage` 用 `ArticlePublic[]` 标注实际返回 `ArticlePrivate` 的数据（阶段 1 已让两者字段对齐，仍然靠结构兼容编译通过，但语义标注是错的）。
- **F12 zustand 无 selector**：`Navbar.tsx:24` 与 `ProfilePage.tsx:14` 用 `useAuthStore()` 取整个 state，而其它消费方都用了 selector（`DrivePage:26`、`ProtectedRoute:12`、`RequireRole:20-21`）。zustand v5 默认无浅比较，任何 store 写入都会重渲染。
- **F13 上传无预校验**：`handleUpload` 从不调用 `getUploadConfig`，所以 `max_file_size` / `allowed_types` 均未强制，`<input>` 也没有 `accept`。`signature.strategy`（`'form'|'put'|'multipart'`）与 `signature.headers` 声明了但从未被读取（`utils/file.ts:84-87` 只 `fetch(upload_url, {method, body})`）。**注意**：后端当前恒返回 `strategy="form"`，所以这是潜在漂移而非现行故障。
- **F14 可访问性**：加载态是裸 `<div className="animate-spin">`，无 `role="status"`/`aria-live`（6 个页面重复）；错误横幅是普通 div，无 `role="alert"`；每行删除按钮的可访问名完全相同（`删除`），屏幕阅读器无法区分；`AdminUsersPage` 的角色 `<select>` 无 label；破坏性操作用阻塞式 `confirm()`。
- **F15**：`ArticleDetailPage.tsx:89` 的 `prose` 无对应插件（Tailwind v4 需显式 `@plugin`），是 no-op。
- **F16**：`RegisterPage.tsx:102` 占位符写 "6-20 characters"，但 `PASSWORD_MIN_LENGTH = 3`；"密码强度"警告也从不阻止提交。
- **F17**：`DrivePage.tsx:25` 硬编码根目录哨兵 `'home'`，未与后端 `ROOT_FOLDER_NAME` 共享常量；`handleDeleteFolder(folderId, ...)`（`:193`）遮蔽了 `:25` 解构出的路由参数 `folderId`。

---

## 4. 建议的修复顺序

按"修一个能消掉多个"分组，而不是按严重度逐个修：

| 批次 | 内容 | 消解的问题 |
|---|---|---|
| **B1** | 抽出 `useDirectory(folderId)`：可中止请求 + 请求序号 + 开始清 error；删掉镜像 state `currentFolder` | F2、F6（部分）、F9 中 DrivePage 的 3 条 |
| **B2** | 统一错误处理：`getErrorMessage()` + 4 个 page 补错误态与重试 | F3、F8、F14（错误语义部分） |
| **B3** | 启动时加载 `user`（`useCurrentUser`）；`RequireRole` 支持 loading 而非直接重定向 | F1 |
| **B4** | 秒传返回值检查；未登录走 `publicShow` | F4、F5 |
| **B5** | `deleting` 加命名空间；修 eslint 5 errors / 2 warnings | F7、F9 |
| **B6** | 抽 `<FolderRow>` / `<FileRow>` / `<Breadcrumbs>`，`DrivePage` 拆到 ~150 行；合并两个 delete handler | F6、F17 |
| **B7** | 决定 refresh token 的去留；401 改路由跳转 | F10 |

> 后端已提供 `POST /api/v1/auth/refresh`（见 `docs/zh/api.md` 认证模块第 4 条），B7 的"实现刷新 + 重试"现在可直接对接；若选择不保留 refresh token，则该接口暂无人调用。
| **B8** | 清理死 API 与重复类型；zustand selector；a11y；`prose`；密码提示 | F11、F12、F14、F15、F16 |

**风险提示**：B1/B6 会大改 `DrivePage.tsx`。该组件**当前没有任何测试**（`web/src` 只有 `utils/file.test.ts` 与 `api/*.test.ts` 单测，无组件测试），且 `vite.config.ts` 用的是 `environment: 'node'` + `include: ['src/**/*.test.ts']`，未装 jsdom / Testing Library —— **重构前需要先补测试基建**，否则无法验证行为未变。

---

## 5. 核实方式说明

- `npx eslint .` / `npx tsc -b` 均为本次实际执行结果，非引用历史结论
- F1、F2、F3、F4、F5、F7、F8、F10 逐条回到源码确认了行号与代码原文
- F13 中"后端恒返回 form"一条，对照 `backend/app/service/storage/oss/oss_service.py` 的 `create_upload_signature` 确认
- F7 的"hashids 无表前缀"对照 `backend/app/utils/id.py` 确认
- 未能验证项：F2 的竞态与 F14 的屏幕阅读器体验需要实际运行/人工体验，本文档是从代码推理得出

---

## 6. 修复记录（本次已处理）

按第 4 节的批次实施，验证结果（含 F10 的静默续期改造）：`npx eslint .` → exit 0；`npx tsc -b` → exit 0；`npm run test` → 68 passed（11 个测试文件）；`npm run build` → 成功。

### 6.1 新增文件

| 文件 | 作用 |
|---|---|
| `web/src/hooks/useDirectory.ts` | 目录加载：AbortController 中止过期请求、按 folderKey 归属数据、错误清理，供 DrivePage 使用 |
| `web/src/hooks/useFileUpload.ts` | 上传流程：预校验 → MD5 → 秒传证明（检查返回值）/ 直传 OSS |
| `web/src/hooks/useCurrentUser.ts` | `ensureCurrentUser()`（应用启动/登录后拉取 getMe）+ `useCurrentUser()` |
| `web/src/components/drive/Breadcrumbs.tsx` | 面包屑（纯 Link，不再依赖镜像 state） |
| `web/src/components/drive/FolderRow.tsx` / `FileRow.tsx` | 文件夹行 / 文件行（含可区分的 aria-label） |
| `web/src/components/drive/CreateFolderForm.tsx` | 新建文件夹表单（自带输入与提交中状态） |
| `web/src/components/Spinner.tsx` | 统一加载态（`role="status"` + `aria-live`） |
| `web/src/components/ErrorAlert.tsx` | 统一错误条（`role="alert"`，可选重试/关闭） |
| `web/src/components/ConfirmDialog.tsx` | 无障碍确认对话框，替代 `window.confirm()` |
| `web/src/components/NavigationBridge.tsx` | 把 `useNavigate` 注入 axios 拦截器（避免整页重载） |
| `web/src/utils/http.ts` | `getErrorMessage()` / `isAuthEndpoint()` / `requestAuthorizationHeader()` / `isNotFoundError()`（`shouldForceLogout()` 在接入静默续期后废弃移除） |
| `web/src/api/tokenRefresh.ts` | access_token 静默续期：独立 axios 实例 + 单飞 + 会话更换保护（F10 后续改动） |
| `web/src/store/authStore.test.ts`、`web/src/api/tokenRefresh.test.ts` | 令牌存储与"续期 + 重放"状态机用例 |
| `web/src/utils/navigation.ts` | `navigateTo()` 路由跳转桥 |
| `web/src/constants.ts` | `ROOT_FOLDER_ID = 'home'`（对齐后端 `ROOT_FOLDER_NAME`） |

### 6.2 逐条对照

| # | 处理方式 |
|---|---|
| F1 | `main.tsx` 启动即 `void ensureCurrentUser()`，登录成功后 `LoginPage` 再拉一次；store 新增 `userStatus`；`RequireRole` 在用户信息未就绪时渲染加载态（失败给重试），不再直接重定向；Navbar/ProfilePage 共享同一份状态，ProfilePage 的 `loading` 卡死路径一并消除 |
| F2 | `useDirectory` 用 AbortController + `state.key` 归属判定：旧请求的回调即使到达也不会显示，切换目录瞬间不展示上一个目录内容；请求开始（reload）清 error；DrivePage 的内容组件按 `key={folderId}` 重建，旧目录的失败横幅、删除中状态与确认框不会残留 |
| F3 | HomePage / ProfilePage / ArticleDetailPage / ArticleEditorPage 全部补 `error` 状态 + `ErrorAlert` + 重试；空态/404 只在请求成功时展示；编辑页原文加载失败时**不渲染表单**，避免空白表单覆盖原文 |
| F4 | `useFileUpload` 检查 `createUploadProof` 的 `success` 与 `data.instant`，失败 `setError` 并**不刷新目录** |
| F5 | `ArticleDetailPage` 未登录直接走 `articleApi.publicShow`；已登录先试 `show`，失败回退 `publicShow`；只有明确"不存在"才显示未找到，其余显示错误与重试 |
| F6 | `DrivePage` 392 → 250 行、state 12 → 4（清单建议的 ~150 行为参考值，未强压）；逻辑拆到 `useDirectory` / `useFileUpload`，列表行与面包屑、新建文件夹表单拆成组件；两个 delete handler 合并为一个 `handleDelete(target)` |
| F7 | 删除中集合的 key 改为 `${kind}:${id}`（`folder:` / `file:` 命名空间），不再互相禁用 |
| F8 | 统一 `getErrorMessage(err, fallback)`（detail → message → Error.message → fallback，兼容 OSS 错误）；5 个 page + Login/Register 全部复用；`MyArticlesPage` / `AdminUsersPage` 的裸 `catch {` 改为 `catch (err)` 并取服务端文案 |
| F9 | eslint 恢复 exit 0：effect 内不再同步 setState（改为取消标志 + reloadToken），依赖数组补齐 |
| F10 | 后端补齐 `POST /auth/refresh` 后，按清单**首选方案**实现"静默续期 + 重放"：store 恢复持久化 refresh_token 并新增 `setToken()`；`api/tokenRefresh.ts` 用独立实例 + 单飞续期；`api/client.ts` 在 401（属于当前会话、非认证接口、未重放过）时续期并重放一次；续期失败**或重放后仍是 401**（新令牌也被拒）则兜底登出，跳转仍走 React Router（不用 `window.location.href`）。**会话保护**：续期期间若发生登出/换账号，既不写回旧令牌、不登出新会话，也不因重放失败而误登出 |
| F11 | 删除零调用 API：`fileApi.getFileData` / `folderApi.getFolderData` / `articleApi.allId`（含各自单测）；删除近重复类型 `DriveFileShow`（保留 `FileDataShow`）；`MyArticlesPage` 改用 `ArticlePrivate` 标注 |
| F12 | Navbar 与 ProfilePage 改用 selector 订阅（`s.isAuthenticated` / `s.user` / `s.logout`） |
| F13 | 上传前调用 `loadUploadConfig()`（会话内缓存）做预校验：`max_file_size` 与 `disallowed_types` 生效；`uploadToOss` 依据 `strategy` 选择 PostObject 表单或原始字节 PUT，并透传签名 `headers`。**例外**：`allowed_types` 未在前端强制 —— 后端 `/drive/file/upload/config` 目前返回占位白名单（`["video/mp4","application/zip"]`）且服务端不校验，强制会挡住正常上传；待后端给出真实白名单后再启用 |
| F14 | 加载态统一 `role="status"`；错误条 `role="alert"`；每行下载/删除按钮带条目名 aria-label；角色 `<select>` 与表单输入补 `aria-label`/`<label htmlFor>`；`window.confirm()` 换成 `ConfirmDialog`（聚焦确认按钮、Esc 取消） |
| F15 | 未安装 typography 插件，故移除 no-op 的 `prose`，改用 `leading-relaxed whitespace-pre-wrap` 显式排版 |
| F16 | 注册页占位符改为由 `PASSWORD_MIN_LENGTH/MAX_LENGTH` 生成（与后端 3-20 一致）；"密码强度"仍只作提示不阻止提交 |
| F17 | 根目录哨兵抽到 `constants.ts` 的 `ROOT_FOLDER_ID`；删除文件夹的处理函数改为接收 `DriveDeleteTarget`，不再遮蔽路由参数 `folderId` |

### 6.3 测试基建（第 4 节的风险提示）

- 新增 devDependencies：`jsdom`、`@testing-library/react`、`@testing-library/dom`
- `vite.config.ts` 的 `test.include` 扩展为 `src/**/*.test.{ts,tsx}`，默认仍为 node 环境，DOM 用例在文件顶部用 `// @vitest-environment jsdom` 声明
- 新增用例：`utils/http.test.ts`（错误文案优先级、auth 接口判定、Authorization 头读取）、`hooks/useDirectory.test.tsx`（切换目录竞态、迟到响应丢弃、错误与重试、卸载中止）、`hooks/useFileUpload.test.tsx`（秒传证明失败/成功、缺签名、超限预校验、OSS 失败）；`utils/file.test.ts` 增补 `validateUploadFile` 与 `strategy=put` 用例
- F10 续期改造的用例：`api/tokenRefresh.test.ts`（换取新令牌、无 refresh_token、刷新失败、缺字段、单飞、会话更换时丢弃结果；拦截器的重放、失败登出、认证接口排除、迟到 401 排除、重放后仍 401 兜底登出、重放后已非当前会话不登出、并发共用一次续期、续期期间换账号不登出新会话）、`store/authStore.test.ts`（setAuth / setToken / logout 的令牌与用户信息边界）

### 6.4 与清单"修复方向"的偏差（需产品/后端确认）

| # | 偏差 | 原因 |
|---|---|---|
| F10 | ~~未实现"刷新 + 重试"，改为彻底去掉 refresh_token 存储（清单给出的第二选项）~~ **后端补上 refresh 接口后，已按清单首选方案实现"刷新 + 重试"**（见 F10 小节） | 当时的偏差原因是后端只有 sign-up / sign-in / log-out，没有 refresh 接口，无法实现静默续期 |
| F13 | `allowed_types` 未在前端强制，`<input type="file">` 也未加 `accept` | 后端 `/drive/file/upload/config` 返回的占位白名单（`["video/mp4","application/zip"]`）并非真实策略且服务端不校验，强制会挡住正常上传；`max_file_size` / `disallowed_types` 已强制 |
| F15 | 未安装 `@tailwindcss/typography`，改为移除 no-op 的 `prose` 并显式排版 | 避免为单个类新增依赖；若希望继续用 Markdown 风格排版，需装插件并在 `index.css` 里 `@plugin` |
| F16 | 占位符已改为与后端一致（3-20）；"密码强度弱"提示仍不阻止提交 | 该提示本就是建议性的（代码注释已说明），如需阻止提交需另行确认策略 |

