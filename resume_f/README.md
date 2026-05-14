# 人才管理系统 - 前端

现代化的人才管理系统前端，使用 React + TypeScript + Tailwind CSS 构建。

## 功能特性

- ✅ 用户认证（登录/退出）
- ✅ 仪表板统计
- ✅ 简历上传（单个/批量）
- ✅ 简历解析（支持 PDF、DOCX、DOC、TXT、MD）
- ✅ 人才库管理
- ✅ 大模型筛选
- ✅ 筛选条件管理

## 快速开始

### 1. 安装依赖

```bash
npm install
```

### 2. 启动开发服务器

```bash
npm run dev
```

访问 `http://localhost:3000`

### 3. 构建生产版本

```bash
npm run build
```

## 项目结构

```
src/
├── api/              # API 接口
├── pages/            # 页面组件
├── store/            # 状态管理
├── App.tsx           # 主应用
├── main.tsx          # 入口文件
└── index.css         # 全局样式
```

## 测试账号

- 用户名：`admin`
- 密码：`admin123`

## 技术栈

- React 18
- TypeScript
- Tailwind CSS
- Zustand (状态管理)
- Axios (HTTP 客户端)
- React Router (路由)
- Lucide React (图标)

## 后端 API

后端运行在 `http://127.0.0.1:8000`

所有 API 请求都会自动添加 Authorization header。

## 浏览器支持

- Chrome (最新版)
- Firefox (最新版)
- Safari (最新版)
- Edge (最新版)
