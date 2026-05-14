import { useState, useRef, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { resumeAPI } from '../api'
import {
  Upload, FileText, AlertCircle, Loader2,
  ChevronLeft, ChevronRight, Zap, Trash2,
} from 'lucide-react'

interface ResumeInfo {
  id: number
  original_filename: string | null
  name: string | null
  phone: string | null
  gender: string | null
  age: number | null
  education: string | null
  work_years: number | null
  job_intention: string | null
  create_time: string
}

interface PaginationInfo {
  page: number
  page_size: number
  total: number
  total_pages: number
}

export default function ResumesPage() {
  const navigate = useNavigate()
  const fileInputRef = useRef<HTMLInputElement>(null)

  // ---- 上传 ----
  const [files, setFiles] = useState<File[]>([])
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState<any>(null)
  const [uploadError, setUploadError] = useState('')
  const [uploadMode, setUploadMode] = useState<'sync' | 'async'>('sync')
  const [taskStatus, setTaskStatus] = useState<any>(null)
  // ---- 清理重复 ----
  const [cleaning, setCleaning] = useState(false)
  const [cleanResult, setCleanResult] = useState<any>(null)

  // ---- 物理清理 ----
  const [physicallyCleaning, setPhysicallyCleaning] = useState(false)
  const [physicallyCleanResult, setPhysicallyCleanResult] = useState<any>(null)

  // ---- 列表 ----
  const [resumes, setResumes] = useState<ResumeInfo[]>([])
  const [pagination, setPagination] = useState<PaginationInfo | null>(null)
  const [loading, setLoading] = useState(false)
  const [page, setPage] = useState(1)

  const loadResumes = useCallback(async () => {
    setLoading(true)
    try {
      const res = await resumeAPI.getAllResumes(page, 10)
      setResumes(res.data.data || [])
      setPagination(res.data.pagination || null)
    } catch {
      // ignore
    } finally {
      setLoading(false)
    }
  }, [page])

  useEffect(() => {
    loadResumes()
  }, [loadResumes])

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFiles = Array.from(e.target.files || [])
    setFiles(selectedFiles)
    setUploadError('')
    setUploadResult(null)
  }

  const handleUpload = async () => {
    if (files.length === 0) {
      setUploadError('请选择至少一个文件')
      return
    }
    setUploading(true)
    setUploadError('')
    setUploadResult(null)
    setTaskStatus(null)
    try {
      if (uploadMode === 'async') {
        const response = await resumeAPI.asyncUploadResume(files)
        const taskId = response.data.data.task_id
        setUploadResult({ task_id: taskId })
        setFiles([])
        if (fileInputRef.current) fileInputRef.current.value = ''
        pollTaskStatus(taskId)
      } else {
        if (files.length === 1) {
          const response = await resumeAPI.uploadResume(files[0])
          setUploadResult({ total: 1, success: 1, failed: 0, successful_resumes: [response.data.data], failed_resumes: [] })
        } else {
          const response = await resumeAPI.batchUploadResume(files)
          setUploadResult(response.data.data)
        }
        setFiles([])
        if (fileInputRef.current) fileInputRef.current.value = ''
        loadResumes()
      }
    } catch (err: any) {
      setUploadError(err.response?.data?.detail || '上传失败')
    } finally {
      setUploading(false)
    }
  }

  const pollTaskStatus = (taskId: number) => {
    const interval = setInterval(async () => {
      try {
        const response = await resumeAPI.getTaskStatus(taskId)
        const status = response.data.data
        setTaskStatus(status)
        if (['completed', 'partial', 'failed'].includes(status.status)) {
          clearInterval(interval)
          loadResumes()
        }
      } catch {
        clearInterval(interval)
      }
    }, 2000)
  }

  const handleCleanDuplicates = async () => {
    if (!window.confirm('确定要清理数据库中的重复简历记录吗？将保留最新的记录，删除旧的。')) {
      return
    }
    setCleaning(true)
    setUploadError('')
    try {
      const response = await resumeAPI.cleanDuplicates()
      setCleanResult(response.data.data)
      setPage(1) // 重置到第1页
      // 延迟加载，确保状态更新完成
      setTimeout(() => loadResumes(), 100)
    } catch (err: any) {
      setUploadError(err.response?.data?.detail || '清理失败')
    } finally {
      setCleaning(false)
    }
  }

  const handlePhysicalClean = async () => {
    if (!window.confirm('确定要物理删除所有已标记删除的简历记录吗？此操作不可恢复！')) {
      return
    }
    setPhysicallyCleaning(true)
    setUploadError('')
    try {
      const response = await resumeAPI.physicalClean()
      setPhysicallyCleanResult(response.data.data)
      loadResumes()
    } catch (err: any) {
      setUploadError(err.response?.data?.detail || '物理清理失败')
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
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-8">简历管理</h1>

        {/* 清理结果提示 */}
        {cleanResult && (
          <div className="mb-8 p-4 bg-orange-50 border border-orange-200 rounded-lg">
            <p className="font-semibold text-orange-900 mb-2">清理完成</p>
            <p className="text-sm text-orange-800 mb-3">删除了 {cleanResult.cleaned_count} 条重复记录</p>
            {cleanResult.duplicate_groups?.length > 0 && (
              <div className="space-y-2">
                {cleanResult.duplicate_groups.map((group: any, i: number) => (
                  <div key={i} className="text-xs text-orange-700 bg-white p-2 rounded">
                    <p><span className="font-medium">{group.name}</span> ({group.phone}): 共 {group.total_count} 条，删除了 {group.deleted_count} 条</p>
                  </div>
                ))}
              </div>
            )}
            <button
              onClick={() => setCleanResult(null)}
              className="mt-3 text-sm text-orange-600 hover:text-orange-700 font-medium"
            >
              关闭
            </button>
          </div>
        )}

        {/* 物理清理结果提示 */}
        {physicallyCleanResult && (
          <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-lg">
            <p className="font-semibold text-red-900 mb-2">物理清理完成</p>
            <p className="text-sm text-red-800 mb-3">永久删除了 {physicallyCleanResult.deleted_count} 条记录</p>
            <button
              onClick={() => setPhysicallyCleanResult(null)}
              className="mt-3 text-sm text-red-600 hover:text-red-700 font-medium"
            >
              关闭
            </button>
          </div>
        )}

        {/* 上传区域 */}
        <div className="bg-white rounded-lg shadow p-8 mb-8">
          <h2 className="text-lg font-bold text-gray-900 mb-4">上传简历</h2>

          {/* 上传模式选择 */}
          <div className="mb-6 flex gap-4">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="radio"
                value="sync"
                checked={uploadMode === 'sync'}
                onChange={(e) => setUploadMode(e.target.value as 'sync' | 'async')}
                className="w-4 h-4"
              />
              <span className="text-gray-700">同步上传（立即处理）</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="radio"
                value="async"
                checked={uploadMode === 'async'}
                onChange={(e) => setUploadMode(e.target.value as 'sync' | 'async')}
                className="w-4 h-4"
              />
              <span className="text-gray-700 flex items-center gap-1">
                <Zap className="w-4 h-4" />
                异步上传（后台处理）
              </span>
            </label>
          </div>

          <div
            className="border-2 border-dashed border-gray-300 rounded-lg p-12 text-center hover:border-blue-500 transition cursor-pointer"
            onClick={() => fileInputRef.current?.click()}
          >
            <Upload className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-semibold text-gray-900 mb-2">拖拽文件或点击选择</h3>
            <p className="text-gray-600 mb-4">支持 PDF、DOCX、DOC、TXT、MD 格式</p>
            <p className="text-sm text-gray-500">最多支持 500 个文件，单个文件不超过 10MB</p>
          </div>
          <input ref={fileInputRef} type="file" multiple accept=".pdf,.docx,.doc,.txt,.md" onChange={handleFileSelect} className="hidden" />

          {files.length > 0 && (
            <div className="mt-6">
              <h4 className="font-semibold text-gray-900 mb-4">已选择 {files.length} 个文件</h4>
              <div className="space-y-2 mb-6">
                {files.map((file, idx) => (
                  <div key={idx} className="flex items-center gap-2 p-3 bg-gray-50 rounded">
                    <FileText className="w-4 h-4 text-blue-600" />
                    <span className="text-sm text-gray-700">{file.name}</span>
                    <span className="text-xs text-gray-500 ml-auto">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
                  </div>
                ))}
              </div>
              <button
                onClick={handleUpload}
                disabled={uploading}
                className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white font-semibold py-3 px-4 rounded-lg transition"
              >
                {uploading ? '上传中...' : '开始上传'}
              </button>
            </div>
          )}

          {uploadError && (
            <div className="mt-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg flex items-center gap-2">
              <AlertCircle className="w-5 h-5" />{uploadError}
            </div>
          )}

          {/* 异步上传结果 */}
          {uploadResult && uploadMode === 'async' && (
            <div className="mt-6 space-y-4">
              <div className={`p-4 rounded-lg ${!taskStatus || taskStatus.status === 'pending' || taskStatus.status === 'processing' ? 'bg-blue-50 border border-blue-200' : taskStatus.failed_count > 0 ? 'bg-yellow-50 border border-yellow-200' : 'bg-green-50 border border-green-200'}`}>
                <p className="font-semibold flex items-center gap-2">
                  {(!taskStatus || taskStatus.status === 'pending' || taskStatus.status === 'processing') && <Loader2 className="w-4 h-4 animate-spin" />}
                  {!taskStatus || taskStatus.status === 'pending'
                    ? '任务已提交，等待处理...'
                    : taskStatus.status === 'processing'
                    ? `处理中... (${taskStatus.progress})`
                    : `处理完成：成功 ${taskStatus.success_count} 个${taskStatus.failed_count > 0 ? `，失败 ${taskStatus.failed_count} 个` : ''}`
                  }
                </p>
              </div>
              {taskStatus?.results?.filter((r: any) => r.status !== 'failed' && r.status !== 'skipped').length > 0 && (
                <div className="p-4 bg-green-50 border border-green-200 rounded-lg">
                  <p className="font-medium text-green-900 mb-2">成功列表：</p>
                  {taskStatus.results.filter((r: any) => r.status !== 'failed' && r.status !== 'skipped').map((r: any, i: number) => (
                    <p key={i} className="text-sm text-green-700">
                      {r.filename}{r.name ? ` — ${r.name}` : ''}
                    </p>
                  ))}
                </div>
              )}
              {taskStatus?.results?.filter((r: any) => r.status === 'skipped').length > 0 && (
                <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
                  <p className="font-medium text-yellow-900 mb-2">跳过列表：</p>
                  {taskStatus.results.filter((r: any) => r.status === 'skipped').map((r: any, i: number) => (
                    <p key={i} className="text-sm text-yellow-700">
                      {r.filename} — {r.reason}
                    </p>
                  ))}
                </div>
              )}
              {taskStatus?.results?.filter((r: any) => r.status === 'failed').length > 0 && (
                <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
                  <p className="font-medium text-red-900 mb-2">失败列表：</p>
                  {taskStatus.results.filter((r: any) => r.status === 'failed').map((r: any, i: number) => (
                    <p key={i} className="text-sm text-red-700">
                      {r.filename} — {r.error}
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 同步上传结果 */}
          {uploadResult && uploadMode === 'sync' && (
            <div className="mt-6 space-y-4">
              <div className={`p-4 rounded-lg ${uploadResult.failed > 0 ? 'bg-yellow-50 border border-yellow-200' : 'bg-blue-50 border border-blue-200'}`}>
                <p className="font-semibold">
                  处理完成：<span className="text-green-600">成功 {uploadResult.success} 个</span>
                  {uploadResult.failed > 0 && <span className="text-red-600">，失败 {uploadResult.failed} 个</span>}
                </p>
              </div>
              {uploadResult.successful_resumes?.length > 0 && (
                <div className="p-4 bg-green-50 border border-green-200 rounded-lg">
                  <p className="font-medium text-green-900 mb-2">成功列表：</p>
                  {uploadResult.successful_resumes.map((r: any, i: number) => (
                    <p key={i} className="text-sm text-green-700">
                      {r.original_filename || r.filename}
                      {r.parsed_info?.name ? ` — ${r.parsed_info.name}` : ''}
                    </p>
                  ))}
                </div>
              )}
              {uploadResult.failed_resumes?.length > 0 && (
                <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
                  <p className="font-medium text-red-900 mb-2">失败列表：</p>
                  {uploadResult.failed_resumes.map((r: any, i: number) => (
                    <p key={i} className="text-sm text-red-700">
                      {r.filename} — {r.error}
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* 简历列表 */}
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200 flex justify-between items-center">
            <h2 className="text-lg font-bold text-gray-900">简历列表</h2>
            {pagination && <span className="text-sm text-gray-500">共 {pagination.total} 条</span>}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="bg-gray-50 text-left text-sm font-medium text-gray-600">
                  <th className="px-6 py-3">ID</th>
                  <th className="px-6 py-3">文件名</th>
                  <th className="px-6 py-3">姓名</th>
                  <th className="px-6 py-3">手机号</th>
                  <th className="px-6 py-3">性别</th>
                  <th className="px-6 py-3">年龄</th>
                  <th className="px-6 py-3">学历</th>
                  <th className="px-6 py-3">工作年限</th>
                  <th className="px-6 py-3">应聘岗位</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {loading ? (
                  <tr><td colSpan={9} className="px-6 py-12 text-center text-gray-500"><Loader2 className="w-5 h-5 animate-spin inline-block mr-2" />加载中...</td></tr>
                ) : resumes.length === 0 ? (
                  <tr><td colSpan={9} className="px-6 py-12 text-center text-gray-500">暂无数据，请上传简历</td></tr>
                ) : (
                  resumes.map((r) => (
                    <tr key={r.id} className="hover:bg-gray-50">
                      <td className="px-6 py-3 text-sm text-gray-900">{r.id}</td>
                      <td className="px-6 py-3 text-sm text-gray-600 max-w-[200px] truncate" title={r.original_filename || ''}>{r.original_filename || '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-900">{r.name || '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-600">{r.phone || '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-600">{r.gender || '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-600">{r.age ?? '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-600">{r.education || '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-600">{r.work_years ?? '-'}</td>
                      <td className="px-6 py-3 text-sm text-gray-600 max-w-[150px] truncate" title={r.job_intention || ''}>{r.job_intention || '-'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {pagination && pagination.total_pages > 1 && (
            <div className="px-6 py-4 border-t border-gray-200 flex items-center justify-between">
              <span className="text-sm text-gray-600">第 {pagination.page} / {pagination.total_pages} 页</span>
              <div className="flex items-center gap-2">
                <button onClick={() => setPage(p => p - 1)} disabled={pagination.page <= 1}
                  className="px-3 py-1 border border-gray-300 rounded disabled:opacity-50 hover:bg-gray-50 transition">
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <button onClick={() => setPage(p => p + 1)} disabled={pagination.page >= pagination.total_pages}
                  className="px-3 py-1 border border-gray-300 rounded disabled:opacity-50 hover:bg-gray-50 transition">
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
