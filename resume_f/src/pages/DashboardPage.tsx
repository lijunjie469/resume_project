import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { resumeAPI, talentAPI } from '../api'
import { useAuthStore } from '../store/authStore'
import { FileText, Users, BarChart3, LogOut, TrendingUp, Settings } from 'lucide-react'

export default function DashboardPage() {
  const navigate = useNavigate()
  const { user, logout } = useAuthStore()
  const [stats, setStats] = useState({
    totalResumes: 0,
    qualifiedTalents: 0,
  })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadStats()
  }, [])

  const loadStats = async () => {
    try {
      const [resumesRes, talentsRes] = await Promise.all([
        resumeAPI.getAllResumes(1, 1),
        talentAPI.getQualifiedTalents(),
      ])
      setStats({
        totalResumes: resumesRes.data.pagination?.total || 0,
        qualifiedTalents: talentsRes.data.data?.length || 0,
      })
    } catch (error) {
      console.error('加载统计数据失败:', error)
    } finally {
      setLoading(false)
    }
  }

  const menuItems = [
    { label: '简历管理', path: '/resumes', icon: FileText },
    { label: '人才库', path: '/talents', icon: Users },
    { label: '筛选条件', path: '/filters', icon: BarChart3 },
    { label: '数据统计', path: '/stats', icon: TrendingUp },
    { label: 'LLM大模型配置', path: '/settings', icon: Settings },
  ]

  return (
    <div className="min-h-screen bg-gray-50">
      {/* 顶部导航 */}
      <nav className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-900">人才管理系统</h1>
          <div className="flex items-center gap-4">
            <span className="text-gray-600 text-sm">
              {user?.username || '未知用户'}
            </span>
            <button
              onClick={() => { logout(); navigate('/login') }}
              className="flex items-center gap-1 px-3 py-1.5 text-sm text-red-600 hover:text-red-700 hover:bg-red-50 rounded-lg transition"
            >
              <LogOut className="w-4 h-4" />
              退出登录
            </button>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* 统计卡片 */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-600 text-sm">总简历数</p>
                <p className="text-3xl font-bold text-gray-900 mt-2">
                  {loading ? '-' : stats.totalResumes}
                </p>
              </div>
              <FileText className="w-12 h-12 text-blue-500 opacity-20" />
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-600 text-sm">优质人才</p>
                <p className="text-3xl font-bold text-gray-900 mt-2">
                  {loading ? '-' : stats.qualifiedTalents}
                </p>
              </div>
              <Users className="w-12 h-12 text-green-500 opacity-20" />
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-600 text-sm">系统状态</p>
                <p className="text-3xl font-bold text-gray-900 mt-2">正常</p>
              </div>
              <BarChart3 className="w-12 h-12 text-purple-500 opacity-20" />
            </div>
          </div>
        </div>

        {/* 快速导航 */}
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-xl font-bold text-gray-900 mb-6">快速导航</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {menuItems.map((item) => {
              const Icon = item.icon
              return (
                <button
                  key={item.path}
                  onClick={() => navigate(item.path)}
                  className="flex items-center gap-4 p-4 border border-gray-200 rounded-lg hover:border-blue-500 hover:bg-blue-50 transition"
                >
                  <Icon className="w-8 h-8 text-blue-600" />
                  <span className="font-medium text-gray-900">{item.label}</span>
                </button>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
