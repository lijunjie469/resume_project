import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { talentAPI } from '../api'
import { Users, Loader2, Search, ChevronLeft, ChevronRight, Sparkles, Plus, X, SlidersHorizontal, Trash2 } from 'lucide-react'

interface ConditionRow {
  field: string
  operator: string
  value: string
  logic: 'AND' | 'OR'
}

const FIELDS = [
  { value: 'name', label: '姓名' },
  { value: 'phone', label: '手机号' },
  { value: 'gender', label: '性别' },
  { value: 'age', label: '年龄' },
  { value: 'education', label: '学历' },
  { value: 'work_years', label: '工作年限' },
  { value: 'job_intention', label: '求职意向' },
]

const OPERATORS = [
  { value: 'contains', label: '包含' },
  { value: 'eq', label: '等于' },
  { value: 'ne', label: '不等于' },
  { value: 'gt', label: '大于' },
  { value: 'lt', label: '小于' },
  { value: 'gte', label: '大于等于' },
  { value: 'lte', label: '小于等于' },
  { value: 'in', label: '在列表中' },
  { value: 'not_in', label: '不在列表中' },
]

const newCondition = (): ConditionRow => ({ field: 'name', operator: 'contains', value: '', logic: 'AND' })

interface Talent {
  id: number
  name: string | null
  phone: string | null
  gender: string | null
  age: number | null
  education: string | null
  work_years: number | null
  job_intention: string | null
  filter_reason?: string | null
}

interface PaginationInfo {
  current_page: number
  page_size: number
  total_items: number
  total_pages: number
  has_next: boolean
  has_prev: boolean
}

export default function TalentsPage() {
  const navigate = useNavigate()
  const [talents, setTalents] = useState<Talent[]>([])
  const [pagination, setPagination] = useState<PaginationInfo | null>(null)
  const [loading, setLoading] = useState(false)
  const [filtering, setFiltering] = useState(false)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [searchKeyword, setSearchKeyword] = useState('')
  const [advancedMode, setAdvancedMode] = useState(false)
  const [conditions, setConditions] = useState<ConditionRow[]>([newCondition()])
  const [cleaning, setCleaning] = useState(false)
  const [cleanResult, setCleanResult] = useState<any>(null)
  const [physicallyCleaning, setPhysicallyCleaning] = useState(false)
  const [physicallyCleanResult, setPhysicallyCleanResult] = useState<any>(null)

  const loadTalents = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      let conditionGroup = undefined
      if (advancedMode) {
        const filled = conditions.filter((c) => c.value.trim())
        if (filled.length > 0) {
          conditionGroup = { logic: 'AND', conditions: filled.map((c) => ({ ...c })) }
        }
      } else if (searchKeyword) {
        conditionGroup = {
          logic: 'OR',
          conditions: [
            { field: 'name', operator: 'contains', value: searchKeyword, logic: 'OR' },
            { field: 'education', operator: 'contains', value: searchKeyword, logic: 'OR' },
            { field: 'job_intention', operator: 'contains', value: searchKeyword, logic: 'OR' },
          ],
        }
      }
      const res = await talentAPI.complexSearch({
        page,
        page_size: 9,
        order_by: 'create_time',
        order_dir: 'DESC',
        condition_group: conditionGroup,
      })
      // 合并 filter_reason（复杂搜索不返回此字段，需要单独获取）
      const list = res.data.data || []
      try {
        const detailRes = await talentAPI.getQualifiedTalents()
        const detailMap = new Map(detailRes.data.data?.map((t: any) => [t.resume_id, t.filter_reason]) || [])
        list.forEach((t: any) => { t.filter_reason = detailMap.get(t.id) || t.filter_reason })
      } catch { /* ignore */ }
      setTalents(list)
      setPagination(res.data.pagination || null)
    } catch (err: any) {
      setError(err.response?.data?.detail || '加载失败')
    } finally {
      setLoading(false)
    }
  }, [page, searchKeyword, advancedMode, conditions])

  useEffect(() => {
    loadTalents()
  }, [loadTalents])

  const handleFilterByLLM = async () => {
    setFiltering(true)
    setError('')
    try {
      await talentAPI.filterByLLM()
      await loadTalents()
    } catch (err: any) {
      setError(err.response?.data?.detail || '大模型筛选失败')
    } finally {
      setFiltering(false)
    }
  }

  const handleCleanDuplicates = async () => {
    if (!window.confirm('确定要清理数据库中的重复人才记录吗？将保留最新的记录，删除旧的。')) {
      return
    }
    setCleaning(true)
    setError('')
    try {
      const response = await talentAPI.cleanDuplicates()
      setCleanResult(response.data.data)
      setPage(1) // 重置到第1页
      // 延迟加载，确保状态更新完成
      setTimeout(() => loadTalents(), 100)
    } catch (err: any) {
      setError(err.response?.data?.detail || '清理失败')
    } finally {
      setCleaning(false)
    }
  }

  const handlePhysicalClean = async () => {
    if (!window.confirm('确定要物理删除所有已标记删除的人才记录吗？此操作不可恢复！')) {
      return
    }
    setPhysicallyCleaning(true)
    setError('')
    try {
      const response = await talentAPI.physicalClean()
      setPhysicallyCleanResult(response.data.data)
      loadTalents()
    } catch (err: any) {
      setError(err.response?.data?.detail || '物理清理失败')
    } finally {
      setPhysicallyCleaning(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <button onClick={() => navigate('/dashboard')} className="text-blue-600 hover:text-blue-700 font-medium">
            ← 返回仪表板
          </button>
          <div className="flex gap-2">
            <button
              onClick={handleCleanDuplicates}
              disabled={cleaning || loading}
              className="flex items-center gap-2 bg-orange-600 hover:bg-orange-700 disabled:bg-gray-400 text-white px-4 py-2 rounded-lg font-medium transition"
            >
              <Trash2 className="w-4 h-4" />
              {cleaning ? '清理中...' : '清理重复'}
            </button>
            <button
              onClick={handlePhysicalClean}
              disabled={physicallyCleaning || loading}
              className="flex items-center gap-2 bg-red-600 hover:bg-red-700 disabled:bg-gray-400 text-white px-4 py-2 rounded-lg font-medium transition"
            >
              <Trash2 className="w-4 h-4" />
              {physicallyCleaning ? '清理中...' : '物理清理'}
            </button>
            <button
              onClick={handleFilterByLLM}
              disabled={filtering || loading}
              className="flex items-center gap-2 bg-green-600 hover:bg-green-700 disabled:bg-gray-400 text-white px-4 py-2 rounded-lg font-medium transition"
            >
              <Sparkles className="w-4 h-4" />
              {filtering ? '筛选中...' : '大模型筛选'}
            </button>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-6">优质人才库</h1>

        {/* 搜索栏 */}
        <div className="bg-white rounded-lg shadow p-4 mb-6">
          <div className="flex gap-3 items-center mb-3">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={searchKeyword}
                onChange={(e) => { setSearchKeyword(e.target.value); setPage(1) }}
                placeholder={advancedMode ? '快捷搜索（高级模式下仍可用）...' : '搜索姓名、学历、求职意向...'}
                className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
            <button
              onClick={() => { setAdvancedMode(!advancedMode); setPage(1) }}
              className={`flex items-center gap-1 px-4 py-2 border rounded-lg font-medium transition ${
                advancedMode ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 hover:bg-gray-50'
              }`}
            >
              <SlidersHorizontal className="w-4 h-4" />
              高级
            </button>
            <button
              onClick={loadTalents}
              disabled={loading}
              className="flex items-center gap-1 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition"
            >
              <Search className="w-4 h-4" />
              搜索
            </button>
            {pagination && (
              <span className="text-sm text-gray-500 whitespace-nowrap">共 {pagination.total_items} 人</span>
            )}
          </div>

          {advancedMode && (
            <div className="border-t border-gray-200 pt-3 space-y-2">
              {conditions.map((c, i) => (
                <div key={i} className="flex items-center gap-2 flex-wrap">
                  <select
                    value={c.field}
                    onChange={(e) => {
                      const next = [...conditions]
                      next[i] = { ...next[i], field: e.target.value }
                      setConditions(next)
                    }}
                    className="px-2 py-1.5 border border-gray-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    {FIELDS.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}
                  </select>
                  <select
                    value={c.operator}
                    onChange={(e) => {
                      const next = [...conditions]
                      next[i] = { ...next[i], operator: e.target.value }
                      setConditions(next)
                    }}
                    className="px-2 py-1.5 border border-gray-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    {OPERATORS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                  <input
                    type="text"
                    value={c.value}
                    onChange={(e) => {
                      const next = [...conditions]
                      next[i] = { ...next[i], value: e.target.value }
                      setConditions(next)
                    }}
                    placeholder="值"
                    className="flex-1 min-w-[120px] px-2 py-1.5 border border-gray-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                  {i > 0 && (
                    <select
                      value={c.logic}
                      onChange={(e) => {
                        const next = [...conditions]
                        next[i] = { ...next[i], logic: e.target.value as 'AND' | 'OR' }
                        setConditions(next)
                      }}
                      className="px-2 py-1.5 border border-gray-300 rounded text-sm font-medium text-blue-600 focus:outline-none"
                    >
                      <option value="AND">AND</option>
                      <option value="OR">OR</option>
                    </select>
                  )}
                  <button
                    onClick={() => setConditions(conditions.filter((_, idx) => idx !== i))}
                    className="p-1 text-gray-400 hover:text-red-500 transition"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ))}
              <button
                onClick={() => setConditions([...conditions, newCondition()])}
                className="flex items-center gap-1 text-sm text-blue-600 hover:text-blue-700 font-medium transition"
              >
                <Plus className="w-3.5 h-3.5" />
                添加条件
              </button>
            </div>
          )}
        </div>

        {error && (
          <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded-lg text-red-600 text-sm">{error}</div>
        )}

        {cleanResult && (
          <div className="mb-6 p-4 bg-orange-50 border border-orange-200 rounded-lg">
            <p className="font-semibold text-orange-900 mb-2">清理完成</p>
            <p className="text-sm text-orange-800">删除了 {cleanResult.cleaned_count} 条重复记录</p>
            {cleanResult.duplicate_groups?.length > 0 && (
              <div className="mt-3 space-y-2">
                {cleanResult.duplicate_groups.map((group: any, i: number) => (
                  <div key={i} className="text-xs text-orange-700 bg-white p-2 rounded">
                    <p><span className="font-medium">{group.name}</span> ({group.phone}): 共 {group.total_count} 条，删除了 {group.deleted_count} 条</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {physicallyCleanResult && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg">
            <p className="font-semibold text-red-900 mb-2">物理清理完成</p>
            <p className="text-sm text-red-800">永久删除了 {physicallyCleanResult.deleted_count} 条记录</p>
            <button
              onClick={() => setPhysicallyCleanResult(null)}
              className="mt-3 text-sm text-red-600 hover:text-red-700 font-medium"
            >
              关闭
            </button>
          </div>
        )}

        {loading ? (
          <div className="flex justify-center items-center h-64">
            <Loader2 className="w-8 h-8 text-blue-600 animate-spin" />
          </div>
        ) : talents.length === 0 ? (
          <div className="bg-white rounded-lg shadow p-12 text-center">
            <Users className="w-16 h-16 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-600 text-lg">暂无优质人才</p>
            <p className="text-gray-500 text-sm mt-2">点击"大模型筛选"按钮开始筛选人才</p>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {talents.map((talent) => (
                <div key={talent.id} className="bg-white rounded-lg shadow p-6 hover:shadow-lg transition">
                  <div className="flex justify-between items-start mb-3">
                    <h3 className="text-lg font-semibold text-gray-900">{talent.name || '未知'}</h3>
                    <span className="text-xs text-gray-400">#{talent.id}</span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-sm text-gray-600">
                    <p><span className="font-medium">性别：</span>{talent.gender || '-'}</p>
                    <p><span className="font-medium">年龄：</span>{talent.age ?? '-'}</p>
                    <p><span className="font-medium">学历：</span>{talent.education || '-'}</p>
                    <p><span className="font-medium">工作年限：</span>{talent.work_years ?? '-'}</p>
                    <p className="col-span-2"><span className="font-medium">手机：</span>{talent.phone || '-'}</p>
                    <p className="col-span-2"><span className="font-medium">求职意向：</span>{talent.job_intention || '-'}</p>
                  </div>
                  {talent.filter_reason && (
                    <p className="mt-4 p-3 bg-blue-50 rounded text-sm text-blue-900">
                      <span className="font-medium">筛选原因：</span>{talent.filter_reason}
                    </p>
                  )}
                </div>
              ))}
            </div>

            {/* 分页 */}
            {pagination && pagination.total_pages > 1 && (
              <div className="mt-6 flex items-center justify-center gap-4">
                <button
                  onClick={() => setPage(p => p - 1)}
                  disabled={!pagination.has_prev}
                  className="px-4 py-2 border border-gray-300 rounded-lg disabled:opacity-50 hover:bg-gray-50 transition flex items-center gap-1"
                >
                  <ChevronLeft className="w-4 h-4" />上一页
                </button>
                <span className="text-sm text-gray-600">
                  {pagination.current_page} / {pagination.total_pages}
                </span>
                <button
                  onClick={() => setPage(p => p + 1)}
                  disabled={!pagination.has_next}
                  className="px-4 py-2 border border-gray-300 rounded-lg disabled:opacity-50 hover:bg-gray-50 transition flex items-center gap-1"
                >
                  下一页<ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
