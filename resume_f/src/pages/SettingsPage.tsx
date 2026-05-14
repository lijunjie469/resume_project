import { useEffect, useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { llmAPI } from '../api'
import { useAuthStore } from '../store/authStore'
import {
  Settings, Key, Globe, Cpu, Plus, Trash2, CheckCircle,
  AlertCircle, Loader2, Zap, FileText, Users, BarChart3,
  TrendingUp, LogOut
} from 'lucide-react'

interface LLMProvider {
  id: number
  name: string
  api_key: string
  base_url: string
  model_name: string
  is_preset: boolean
  is_active: boolean
}

export default function SettingsPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { user, logout } = useAuthStore()
  const [providers, setProviders] = useState<LLMProvider[]>([])
  const [loading, setLoading] = useState(true)
  const [testStatus, setTestStatus] = useState<Record<number, string>>({})
  const [editing, setEditing] = useState<Record<number, boolean>>({})
  const [formData, setFormData] = useState<Record<number, { api_key: string; base_url: string; model_name: string }>>({})
  const [showAdd, setShowAdd] = useState(false)
  const [newProvider, setNewProvider] = useState({ name: '', api_key: '', base_url: '', model_name: '' })

  const menuItems = [
    { label: '简历管理', path: '/resumes', icon: FileText },
    { label: '人才库', path: '/talents', icon: Users },
    { label: '筛选条件', path: '/filters', icon: BarChart3 },
    { label: '数据统计', path: '/stats', icon: TrendingUp },
    { label: 'LLM大模型配置', path: '/settings', icon: Settings },
  ]

  useEffect(() => { loadProviders() }, [])

  const loadProviders = async () => {
    try {
      const res = await llmAPI.listProviders()
      setProviders(res.data.data || [])
    } catch (e) {
      console.error('加载大模型列表失败:', e)
    } finally {
      setLoading(false)
    }
  }

  const startEdit = (p: LLMProvider) => {
    setEditing({ ...editing, [p.id]: true })
    setFormData({
      ...formData,
      [p.id]: { api_key: '', base_url: p.base_url, model_name: p.model_name }
    })
  }

  const cancelEdit = (id: number) => {
    setEditing({ ...editing, [id]: false })
  }

  const saveEdit = async (id: number) => {
    const data = formData[id]
    if (!data) return
    const body: any = { base_url: data.base_url, model_name: data.model_name }
    if (data.api_key) body.api_key = data.api_key
    try {
      await llmAPI.updateProvider(id, body)
      cancelEdit(id)
      loadProviders()
    } catch (e: any) {
      alert(e.response?.data?.detail || '更新失败')
    }
  }

  const handleActivate = async (id: number) => {
    try {
      await llmAPI.activateProvider(id)
      loadProviders()
    } catch (e: any) {
      alert(e.response?.data?.detail || '激活失败')
    }
  }

  const handleTest = async (id: number) => {
    setTestStatus({ ...testStatus, [id]: 'testing' })
    try {
      const res = await llmAPI.testProvider(id)
      setTestStatus({ ...testStatus, [id]: res.data.message || '完成' })
    } catch (e: any) {
      setTestStatus({ ...testStatus, [id]: e.response?.data?.message || '测试失败' })
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('确认删除该配置？')) return
    try {
      await llmAPI.deleteProvider(id)
      loadProviders()
    } catch (e: any) {
      alert(e.response?.data?.detail || '删除失败')
    }
  }

  const handleAdd = async () => {
    if (!newProvider.name || !newProvider.api_key || !newProvider.base_url) {
      alert('请填写名称、API Key 和接口地址')
      return
    }
    try {
      await llmAPI.createProvider(newProvider)
      setShowAdd(false)
      setNewProvider({ name: '', api_key: '', base_url: '', model_name: '' })
      loadProviders()
    } catch (e: any) {
      alert(e.response?.data?.detail || '添加失败')
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-900">人才管理系统</h1>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-500">{user?.username}</span>
            <button
              onClick={logout}
              className="flex items-center gap-1 text-sm text-gray-500 hover:text-red-600"
            >
              <LogOut className="w-4 h-4" /> 退出
            </button>
          </div>
        </div>
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-3 flex gap-6">
          {menuItems.map((item) => {
            const Icon = item.icon
            const active = location.pathname === item.path
            return (
              <button
                key={item.path}
                onClick={() => navigate(item.path)}
                className={`flex items-center gap-1.5 text-sm font-medium transition-colors ${
                  active ? 'text-blue-600 border-b-2 border-blue-600 pb-1 -mb-1' : 'text-gray-500 hover:text-gray-700'
                }`}
              >
                <Icon className="w-4 h-4" /> {item.label}
              </button>
            )
          })}
        </div>
      </nav>

      <main className="max-w-5xl mx-auto px-4 py-8">
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">大模型 API 配置</h2>
            <p className="text-sm text-gray-500 mt-1">配置用于简历解析、智能筛选、数据分析的底层大模型</p>
          </div>
          <button
            onClick={() => setShowAdd(!showAdd)}
            className="flex items-center gap-1 px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 text-sm"
          >
            <Plus className="w-4 h-4" /> 添加模型
          </button>
        </div>

        {/* 添加表单 */}
        {showAdd && (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
            <h3 className="font-medium text-gray-900 mb-4">自定义模型</h3>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-gray-500 mb-1">名称 *</label>
                <input
                  type="text" className="w-full border rounded-lg px-3 py-2 text-sm"
                  placeholder="如：本地 Ollama"
                  value={newProvider.name}
                  onChange={(e) => setNewProvider({ ...newProvider, name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">API Key *</label>
                <input
                  type="password" className="w-full border rounded-lg px-3 py-2 text-sm"
                  placeholder="sk-..."
                  value={newProvider.api_key}
                  onChange={(e) => setNewProvider({ ...newProvider, api_key: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">接口地址 *</label>
                <input
                  type="text" className="w-full border rounded-lg px-3 py-2 text-sm"
                  placeholder="https://api.xxx.com/v1"
                  value={newProvider.base_url}
                  onChange={(e) => setNewProvider({ ...newProvider, base_url: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">模型名</label>
                <input
                  type="text" className="w-full border rounded-lg px-3 py-2 text-sm"
                  placeholder="gpt-4o"
                  value={newProvider.model_name}
                  onChange={(e) => setNewProvider({ ...newProvider, model_name: e.target.value })}
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 mt-4">
              <button onClick={() => setShowAdd(false)} className="px-4 py-2 text-sm text-gray-500 hover:text-gray-700">取消</button>
              <button onClick={handleAdd} className="px-4 py-2 text-sm bg-blue-500 text-white rounded-lg hover:bg-blue-600">确认添加</button>
            </div>
          </div>
        )}

        {/* 提供商列表 */}
        <div className="space-y-4">
          {providers.map((p) => {
            const isEditing = editing[p.id]
            return (
              <div
                key={p.id}
                className={`bg-white rounded-xl shadow-sm border-2 p-6 transition-colors ${
                  p.is_active ? 'border-blue-400' : 'border-gray-200'
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${
                      p.is_active ? 'bg-blue-100 text-blue-600' : 'bg-gray-100 text-gray-400'
                    }`}>
                      {p.name === 'DeepSeek' ? <Zap className="w-5 h-5" /> :
                       p.name === 'OpenAI' ? <Cpu className="w-5 h-5" /> :
                       p.name === '智谱 GLM' ? <Globe className="w-5 h-5" /> :
                       <Settings className="w-5 h-5" />}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="font-semibold text-gray-900">{p.name}</h3>
                        {p.is_preset && <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded">预设</span>}
                        {p.is_active && <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded flex items-center gap-1"><CheckCircle className="w-3 h-3" /> 当前使用</span>}
                      </div>
                      <p className="text-xs text-gray-400 mt-0.5">{p.base_url}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {!p.is_preset && (
                      <button
                        onClick={() => handleDelete(p.id)}
                        className="p-2 text-gray-400 hover:text-red-500 rounded-lg hover:bg-red-50"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>

                {/* 编辑/展示区 */}
                {isEditing ? (
                  <div className="mt-4 pt-4 border-t border-gray-100 grid grid-cols-3 gap-3">
                    <div>
                      <label className="block text-xs text-gray-400 mb-1">API Key（留空不修改）</label>
                      <input
                        type="password" className="w-full border rounded-lg px-3 py-2 text-sm"
                        placeholder="留空不修改"
                        value={formData[p.id]?.api_key || ''}
                        onChange={(e) => setFormData({ ...formData, [p.id]: { ...formData[p.id], api_key: e.target.value } })}
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-gray-400 mb-1">接口地址</label>
                      <input
                        type="text" className="w-full border rounded-lg px-3 py-2 text-sm"
                        value={formData[p.id]?.base_url || ''}
                        onChange={(e) => setFormData({ ...formData, [p.id]: { ...formData[p.id], base_url: e.target.value } })}
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-gray-400 mb-1">模型名</label>
                      <input
                        type="text" className="w-full border rounded-lg px-3 py-2 text-sm"
                        value={formData[p.id]?.model_name || ''}
                        onChange={(e) => setFormData({ ...formData, [p.id]: { ...formData[p.id], model_name: e.target.value } })}
                      />
                    </div>
                    <div className="col-span-3 flex justify-end gap-2">
                      <button onClick={() => cancelEdit(p.id)} className="px-4 py-1.5 text-sm text-gray-500 hover:text-gray-700">取消</button>
                      <button onClick={() => saveEdit(p.id)} className="px-4 py-1.5 text-sm bg-blue-500 text-white rounded-lg hover:bg-blue-600">保存</button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-4 pt-4 border-t border-gray-100 flex items-center justify-between">
                    <div className="flex items-center gap-4 text-sm text-gray-500">
                      <span className="flex items-center gap-1"><Key className="w-3.5 h-3.5" /> {p.api_key || '未填写'}</span>
                      <span className="flex items-center gap-1"><Cpu className="w-3.5 h-3.5" /> {p.model_name || '-'}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleTest(p.id)}
                        disabled={!p.api_key || testStatus[p.id] === 'testing'}
                        className="px-3 py-1.5 text-sm text-gray-600 border rounded-lg hover:bg-gray-50 disabled:opacity-40"
                      >
                        {testStatus[p.id] === 'testing' ? <Loader2 className="w-4 h-4 animate-spin" /> : '测试连接'}
                      </button>
                      {!p.is_active && (
                        <button
                          onClick={() => handleActivate(p.id)}
                          disabled={!p.api_key}
                          className="px-3 py-1.5 text-sm bg-blue-500 text-white rounded-lg hover:bg-blue-600 disabled:opacity-40"
                        >
                          启用
                        </button>
                      )}
                      <button
                        onClick={() => startEdit(p)}
                        className="px-3 py-1.5 text-sm text-blue-600 border border-blue-200 rounded-lg hover:bg-blue-50"
                      >
                        编辑
                      </button>
                    </div>
                  </div>
                )}

                {/* 测试状态 */}
                {testStatus[p.id] && testStatus[p.id] !== 'testing' && (
                  <div className={`mt-3 text-sm flex items-center gap-1 ${
                    testStatus[p.id].includes('成功') ? 'text-green-600' : 'text-red-500'
                  }`}>
                    {testStatus[p.id].includes('成功') ? <CheckCircle className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                    {testStatus[p.id]}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </main>
    </div>
  )
}
