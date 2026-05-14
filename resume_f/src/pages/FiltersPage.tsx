import { useEffect, useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { filterAPI } from '../api'
import {
  Plus, Search, Pencil, Trash2, ChevronLeft, ChevronRight,
  RotateCcw, X, Loader2, SlidersHorizontal,
} from 'lucide-react'

interface ConditionRow {
  field: string
  operator: string
  value: string
  logic: 'AND' | 'OR'
}

const FIELDS = [
  { value: 'filter_params', label: '关键词' },
  { value: 'prompt_key', label: '提示词标识' },
  { value: 'status', label: '状态' },
  { value: 'create_by', label: '创建人' },
  { value: 'update_by', label: '更新人' },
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

const newCondition = (): ConditionRow => ({ field: 'filter_params', operator: 'contains', value: '', logic: 'AND' })

interface FilterItem {
  id: number
  filter_params: string
  prompt_key: string
  status: boolean
  create_by: string | null
  update_by: string | null
  create_time: string
  update_time: string
  is_deleted: boolean
}

interface Pagination {
  current_page: number
  page_size: number
  total_items: number
  total_pages: number
  has_next: boolean
  has_prev: boolean
}

interface FormData {
  filter_params: string
  prompt_key: string
  status: boolean
}

const emptyForm: FormData = { filter_params: '', prompt_key: '', status: true }

export default function FiltersPage() {
  const navigate = useNavigate()

  const [filters, setFilters] = useState<FilterItem[]>([])
  const [pagination, setPagination] = useState<Pagination | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [searchKeyword, setSearchKeyword] = useState('')
  const [showDeleted, setShowDeleted] = useState(false)
  const [advancedMode, setAdvancedMode] = useState(false)
  const [conditions, setConditions] = useState<ConditionRow[]>([newCondition()])

  // 创建/编辑模态框
  const [modalOpen, setModalOpen] = useState(false)
  const [editId, setEditId] = useState<number | null>(null)
  const [form, setForm] = useState<FormData>(emptyForm)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  // 删除确认
  const [deleteTarget, setDeleteTarget] = useState<FilterItem | null>(null)
  const [deleting, setDeleting] = useState(false)

  const loadFilters = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      let conditionGroup = undefined
      if (advancedMode) {
        const filled = conditions.filter((c) => c.value.trim())
        if (filled.length > 0) {
          conditionGroup = {
            logic: 'AND',
            conditions: filled.map((c) => ({ ...c })),
          }
        }
      } else if (searchKeyword) {
        conditionGroup = {
          logic: 'AND',
          conditions: [{ field: 'filter_params', operator: 'contains', value: searchKeyword, logic: 'AND' }],
        }
      }
      const res = await filterAPI.complexSearch({
        page,
        page_size: 10,
        include_deleted: showDeleted,
        order_by: 'create_time',
        order_dir: 'DESC',
        condition_group: conditionGroup,
      })
      setFilters(res.data.data || [])
      setPagination(res.data.pagination || null)
    } catch (err: any) {
      setError(err.response?.data?.detail || '加载失败')
    } finally {
      setLoading(false)
    }
  }, [page, searchKeyword, showDeleted, advancedMode, conditions])

  useEffect(() => {
    loadFilters()
  }, [loadFilters])

  const openCreate = () => {
    setEditId(null)
    setForm(emptyForm)
    setFormError('')
    setModalOpen(true)
  }

  const openEdit = (item: FilterItem) => {
    setEditId(item.id)
    setForm({
      filter_params: item.filter_params,
      prompt_key: item.prompt_key,
      status: item.status,
    })
    setFormError('')
    setModalOpen(true)
  }

  const handleSave = async () => {
    if (!form.filter_params.trim()) {
      setFormError('关键词不能为空')
      return
    }
    setSaving(true)
    setFormError('')
    try {
      if (editId) {
        await filterAPI.updateFilter(String(editId), form)
      } else {
        await filterAPI.createFilter(form)
      }
      setModalOpen(false)
      loadFilters()
    } catch (err: any) {
      setFormError(err.response?.data?.detail || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await filterAPI.deleteFilter(String(deleteTarget.id))
      setDeleteTarget(null)
      loadFilters()
    } catch (err: any) {
      setError(err.response?.data?.detail || '删除失败')
    } finally {
      setDeleting(false)
    }
  }

  const handleRestore = async (id: number) => {
    try {
      await filterAPI.restoreFilter(String(id))
      loadFilters()
    } catch (err: any) {
      setError(err.response?.data?.detail || '恢复失败')
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <button
            onClick={() => navigate('/dashboard')}
            className="text-blue-600 hover:text-blue-700 font-medium"
          >
            ← 返回仪表板
          </button>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-3xl font-bold text-gray-900">筛选条件管理</h1>
          <button
            onClick={openCreate}
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium transition"
          >
            <Plus className="w-5 h-5" />
            添加条件
          </button>
        </div>

        {/* 搜索栏 */}
        <div className="bg-white rounded-lg shadow p-4 mb-6">
          <div className="flex gap-3 items-center mb-3">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={searchKeyword}
                onChange={(e) => { setSearchKeyword(e.target.value); setPage(1) }}
                placeholder={advancedMode ? '快捷搜索（高级模式下仍可用）...' : '搜索关键词...'}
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
              onClick={loadFilters}
              disabled={loading}
              className="flex items-center gap-1 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition"
            >
              <Search className="w-4 h-4" />
              搜索
            </button>
            <label className="flex items-center gap-2 cursor-pointer whitespace-nowrap">
              <input
                type="checkbox"
                checked={showDeleted}
                onChange={(e) => { setShowDeleted(e.target.checked); setPage(1) }}
                className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
              />
              <span className="text-sm text-gray-600">显示已删除</span>
            </label>
          </div>

          {/* 高级搜索条件构建器 */}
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
                    title="删除条件"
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

        {/* 错误提示 */}
        {error && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-red-600 text-sm flex items-center justify-between">
            <span>{error}</span>
            <button onClick={() => setError('')}><X className="w-4 h-4" /></button>
          </div>
        )}

        {/* 列表 */}
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="bg-gray-50 text-left text-sm font-medium text-gray-600">
                  <th className="px-6 py-3">ID</th>
                  <th className="px-6 py-3">关键词</th>
                  <th className="px-6 py-3">提示词标识</th>
                  <th className="px-6 py-3">状态</th>
                  <th className="px-6 py-3">创建人</th>
                  <th className="px-6 py-3">创建时间</th>
                  <th className="px-6 py-3">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {loading ? (
                  <tr>
                    <td colSpan={7} className="px-6 py-12 text-center text-gray-500">
                      <Loader2 className="w-5 h-5 animate-spin inline-block mr-2" />
                      加载中...
                    </td>
                  </tr>
                ) : filters.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-6 py-12 text-center text-gray-500">
                      暂无数据
                    </td>
                  </tr>
                ) : (
                  filters.map((item) => (
                    <tr
                      key={item.id}
                      className={`hover:bg-gray-50 ${item.is_deleted ? 'opacity-50 bg-gray-100' : ''}`}
                    >
                      <td className="px-6 py-4 text-sm text-gray-900">{item.id}</td>
                      <td className="px-6 py-4 text-sm text-gray-900 max-w-xs truncate">
                        {item.filter_params}
                      </td>
                      <td className="px-6 py-4 text-sm text-gray-500">{item.prompt_key || '-'}</td>
                      <td className="px-6 py-4">
                        <span
                          className={`inline-block px-2 py-0.5 text-xs rounded-full ${
                            item.status
                              ? 'bg-green-100 text-green-700'
                              : 'bg-gray-100 text-gray-600'
                          }`}
                        >
                          {item.status ? '启用' : '禁用'}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-sm text-gray-500">
                        {item.create_by || '-'}
                      </td>
                      <td className="px-6 py-4 text-sm text-gray-500">
                        {item.create_time ? new Date(item.create_time).toLocaleString('zh-CN') : '-'}
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-2">
                          {item.is_deleted ? (
                            <button
                              onClick={() => handleRestore(item.id)}
                              className="flex items-center gap-1 text-xs text-green-600 hover:text-green-700 hover:bg-green-50 px-2 py-1 rounded transition"
                              title="恢复"
                            >
                              <RotateCcw className="w-3.5 h-3.5" />
                              恢复
                            </button>
                          ) : (
                            <>
                              <button
                                onClick={() => openEdit(item)}
                                className="flex items-center gap-1 text-xs text-blue-600 hover:text-blue-700 hover:bg-blue-50 px-2 py-1 rounded transition"
                              >
                                <Pencil className="w-3.5 h-3.5" />
                                编辑
                              </button>
                              <button
                                onClick={() => setDeleteTarget(item)}
                                className="flex items-center gap-1 text-xs text-red-600 hover:text-red-700 hover:bg-red-50 px-2 py-1 rounded transition"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                                删除
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* 分页 */}
          {pagination && pagination.total_pages > 1 && (
            <div className="px-6 py-4 border-t border-gray-200 flex items-center justify-between">
              <span className="text-sm text-gray-600">
                共 {pagination.total_items} 条，第 {pagination.current_page} / {pagination.total_pages} 页
              </span>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setPage((p) => p - 1)}
                  disabled={!pagination.has_prev}
                  className="px-3 py-1 border border-gray-300 rounded disabled:opacity-50 hover:bg-gray-50 transition"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <button
                  onClick={() => setPage((p) => p + 1)}
                  disabled={!pagination.has_next}
                  className="px-3 py-1 border border-gray-300 rounded disabled:opacity-50 hover:bg-gray-50 transition"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 创建/编辑模态框 */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-md mx-4">
            <div className="flex justify-between items-center px-6 py-4 border-b border-gray-200">
              <h2 className="text-lg font-bold text-gray-900">
                {editId ? '编辑筛选条件' : '添加筛选条件'}
              </h2>
              <button
                onClick={() => setModalOpen(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="px-6 py-4 space-y-4">
              {formError && (
                <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-red-600 text-sm">
                  {formError}
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  关键词 <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  value={form.filter_params}
                  onChange={(e) => setForm({ ...form, filter_params: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  placeholder="请输入关键词"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  提示词标识
                </label>
                <input
                  type="text"
                  value={form.prompt_key}
                  onChange={(e) => setForm({ ...form, prompt_key: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  placeholder="提示词唯一标识"
                />
              </div>

              <div>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={form.status}
                    onChange={(e) => setForm({ ...form, status: e.target.checked })}
                    className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                  />
                  <span className="text-sm text-gray-700">启用</span>
                </label>
              </div>
            </div>

            <div className="flex justify-end gap-3 px-6 py-4 border-t border-gray-200">
              <button
                onClick={() => setModalOpen(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 transition"
              >
                取消
              </button>
              <button
                onClick={handleSave}
                disabled={saving}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg font-medium transition flex items-center gap-2"
              >
                {saving && <Loader2 className="w-4 h-4 animate-spin" />}
                {saving ? '保存中...' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 删除确认 */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-bold text-gray-900 mb-2">确认删除</h3>
            <p className="text-sm text-gray-600 mb-6">
              确定要删除「{deleteTarget.filter_params}」吗？此操作为软删除，可恢复。
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 transition"
              >
                取消
              </button>
              <button
                onClick={handleDelete}
                disabled={deleting}
                className="px-4 py-2 bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white rounded-lg font-medium transition"
              >
                {deleting ? '删除中...' : '确认删除'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
