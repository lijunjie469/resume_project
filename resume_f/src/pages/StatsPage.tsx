import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import ReactECharts from 'echarts-for-react'
import { statsAPI } from '../api'
import { BarChart3, Loader2, Sparkles, Send } from 'lucide-react'

export default function StatsPage() {
  const navigate = useNavigate()
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState('')

  const generateChart = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await statsAPI.aiChart(question)
      setResult(res.data)
    } catch (err: any) {
      setError(err.response?.data?.detail || '请求失败')
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') generateChart()
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <button onClick={() => navigate('/dashboard')} className="text-blue-600 hover:text-blue-700 font-medium">
            ← 返回仪表板
          </button>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-6">数据统计分析</h1>

        {/* 输入区 */}
        <div className="bg-white rounded-lg shadow p-6 mb-6">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-5 h-5 text-purple-600" />
            <span className="text-sm font-medium text-gray-700">图表生成</span>
            <span className="text-xs text-gray-400">（留空则由系统自动选择最优图表）</span>
          </div>
          <div className="flex gap-3">
            <div className="flex-1 relative">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder='例如：用饼图展示学历分布、用折线图展示最近简历上传趋势...'
                className="w-full px-4 py-2.5 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-purple-500 pr-10"
              />
            </div>
            <button
              onClick={generateChart}
              disabled={loading}
              className="flex items-center gap-2 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-400 text-white px-6 py-2.5 rounded-lg font-medium transition"
            >
              {loading ? (
                <><Loader2 className="w-4 h-4 animate-spin" />生成中</>
              ) : (
                <><Send className="w-4 h-4" />生成</>
              )}
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded-lg text-red-600 text-sm">{error}</div>
        )}

        {/* 加载态 */}
        {loading && (
          <div className="bg-white rounded-lg shadow p-16 flex flex-col items-center justify-center">
            <Loader2 className="w-10 h-10 text-purple-600 animate-spin mb-4" />
            <p className="text-gray-600">正在分析数据并生成图表...</p>
          </div>
        )}

        {/* 图表区域 */}
        {result && !loading && (
          <div className="space-y-6">
            <div className="bg-white rounded-lg shadow p-6">
              <h2 className="text-lg font-bold text-gray-900 mb-4">{result.title || '数据分析图表'}</h2>
              <ReactECharts
                option={result.echarts_option}
                style={{ height: 420 }}
                notMerge
                lazyUpdate
              />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {result.insight && (
                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-purple-500">
                  <h3 className="text-sm font-semibold text-purple-700 mb-2">🤖 数据洞察</h3>
                  <p className="text-sm text-gray-700 whitespace-pre-line">{result.insight}</p>
                </div>
              )}
              {result.suggestion && (
                <div className="bg-white rounded-lg shadow p-6 border-l-4 border-amber-500">
                  <h3 className="text-sm font-semibold text-amber-700 mb-2">💡 行动建议</h3>
                  <p className="text-sm text-gray-700 whitespace-pre-line">{result.suggestion}</p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* 空态 */}
        {!result && !loading && !error && (
          <div className="bg-white rounded-lg shadow p-16 flex flex-col items-center justify-center text-center">
            <BarChart3 className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500 text-lg">点击"生成"按钮，系统将自动分析数据并生成图表</p>
            <p className="text-gray-400 text-sm mt-2">也可以在输入框中指定图表类型、数据维度、展示方式</p>
          </div>
        )}
      </div>
    </div>
  )
}
