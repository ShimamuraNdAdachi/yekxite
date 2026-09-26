/**
 * App.tsx — 根组件，定义整个应用的路由配置
 *
 * 路由结构说明：
 * - 所有路由包裹在 <Layout /> 中，共享导航栏和页面布局
 * - /（首页）、/login、/register、/articles/:id 为公开路由
 * - 其余路由由 <ProtectedRoute /> 保护，需要登录后才能访问
 * - * 为 404 兜底页面
 */

import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import NavigationBridge from './components/NavigationBridge'
import ProtectedRoute from './components/ProtectedRoute'
import RequireRole from './components/RequireRole'
import HomePage from './pages/HomePage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ArticleDetailPage from './pages/ArticleDetailPage'
import ArticleEditorPage from './pages/ArticleEditorPage'
import MyArticlesPage from './pages/MyArticlesPage'
import DrivePage from './pages/DrivePage'
import ProfilePage from './pages/ProfilePage'
import AdminUsersPage from './pages/AdminUsersPage'
import NotFoundPage from './pages/NotFoundPage'

export default function App() {
  return (
    <BrowserRouter>
      {/* 把 useNavigate 暴露给 axios 拦截器，401 跳转不再整页重载 */}
      <NavigationBridge />
      <Routes>
        {/* Layout 作为父路由，提供统一的页面框架（导航栏 + 内容区） */}
        <Route element={<Layout />}>
          {/* 公开路由：无需登录即可访问 */}
          <Route path="/" element={<HomePage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/articles/:id" element={<ArticleDetailPage />} />

          {/* 受保护路由：需要登录 */}
          <Route
            path="/articles/new"
            element={
              <ProtectedRoute>
                <ArticleEditorPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/articles/:id/edit"
            element={
              <ProtectedRoute>
                <ArticleEditorPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/my-articles"
            element={
              <ProtectedRoute>
                <MyArticlesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/drive"
            element={
              <ProtectedRoute>
                <DrivePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/drive/:folderId"
            element={
              <ProtectedRoute>
                <DrivePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <ProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/users"
            element={
              <RequireRole role="admin">
                <AdminUsersPage />
              </RequireRole>
            }
          />

          {/* 404 兜底：匹配所有未定义路由 */}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
