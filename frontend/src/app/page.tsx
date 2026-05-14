'use client'

import { useState, useEffect, useRef } from 'react'
import axios from 'axios'
import {
  Menu, X, Upload, FileText, Trash2, Loader2, Send,
  ChevronDown, Plus, MessageSquare, Settings,
  BarChart3, Pencil,
} from 'lucide-react'

const apiBaseUrlRaw = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
const apiBaseUrl = typeof window !== 'undefined' && window.location.protocol === 'https:'
  ? apiBaseUrlRaw.replace(/^http:\/\//, 'https://')
  : apiBaseUrlRaw
const axiosInstance = axios.create({ baseURL: apiBaseUrl, timeout: 0 })

interface Message {
  id: string; role: 'user' | 'assistant'; content: string
  sources?: { content: string; score?: number | null; file_name?: string | null; page_label?: string | null }[]
  sourcesExpanded?: boolean; question?: string
}
interface ChatSession {
  id: string; name: string; messages: Message[]; createdAt: number
}

const Popover = ({ open, onClose, title, children, right }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode; right?: boolean }) =>
  open ? <><div className="fixed inset-0 z-40" onClick={onClose} />
    <div className={`absolute bottom-full mb-2 ${right ? 'right-0' : 'left-0'} w-80 bg-white border border-gray-200 rounded-xl shadow-xl z-50 max-h-[70vh] flex flex-col`}>
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
        <span className="text-sm font-semibold text-gray-900">{title}</span>
        <button onClick={onClose} className="p-1 hover:bg-gray-100 rounded-lg"><X size={16} /></button>
      </div>
      <div className="overflow-y-auto p-4">{children}</div>
    </div></> : null

export default function Home() {
  const [files, setFiles] = useState<string[]>([])
  const [ragReady, setRagReady] = useState(false)
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(false)
  const [useLLM, setUseLLM] = useState(false)
  const [llmProvider, setLlmProvider] = useState('deepseek')
  const [statusMsg, setStatusMsg] = useState('')
  const [buildProgress, setBuildProgress] = useState(0)
  const [buildMessage, setBuildMessage] = useState('Idle')

  // Sidebar
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [chatSessions, setChatSessions] = useState<ChatSession[]>([
    { id: 'default', name: 'New Chat', messages: [], createdAt: Date.now() }
  ])
  const [currentSessionId, setCurrentSessionId] = useState('default')
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null)
  const [editingSessionName, setEditingSessionName] = useState('')

  // Popovers
  const [showUpload, setShowUpload] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [showMonitor, setShowMonitor] = useState(false)
  const [monSummary, setMonSummary] = useState<any>(null)
  const [recentQueries, setRecentQueries] = useState<any[]>([])
  const [monLoading, setMonLoading] = useState(false)

  const messagesEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    loadFiles(); checkHealth()
    const h = setInterval(checkHealth, 10000)
    const b = setInterval(checkBuildStatus, 2000)
    return () => { clearInterval(h); clearInterval(b) }
  }, [])

  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const checkHealth = async () => {
    try { const r = await axiosInstance.get('/api/health'); if (r.data.rag_ready) setRagReady(true) } catch {}
  }
  const loadFiles = async () => {
    try { const r = await axiosInstance.get('/api/files'); setFiles(r.data.files || []) } catch {}
  }
  const checkBuildStatus = async () => {
    try { const r = await axiosInstance.get('/api/build/status'); setBuildProgress(r.data.progress ?? 0); setBuildMessage(r.data.message ?? 'Idle') } catch {}
  }

  const uploadFiles = async (fileList: FileList) => {
    setLoading(true); setStatusMsg('')
    try {
      for (const file of Array.from(fileList)) {
        const fd = new FormData(); fd.append('file', file)
        await axiosInstance.post('/api/files/upload', fd)
      }
      setStatusMsg('✓ Uploaded'); loadFiles()
      // Auto-build after upload
      buildRAG()
    } catch (err: any) { setStatusMsg('✗ ' + (err.response?.data?.detail || err.message))
    } finally { setLoading(false) }
  }

  const deleteFile = async (filename: string) => {
    try {
      await axiosInstance.delete(`/api/files/${filename}`)
      loadFiles(); setBuildProgress(0); setBuildMessage('Idle'); setRagReady(false)
    } catch {}
  }

  const buildRAG = async () => {
    setLoading(true); setBuildProgress(0); setBuildMessage('Building...')
    try {
      await axiosInstance.post('/api/build', {})
      setStatusMsg('✓ Index built'); setBuildProgress(100); setBuildMessage('Build complete'); setRagReady(true)
    } catch (err: any) {
      setStatusMsg('✗ Build failed: ' + (err.response?.data?.detail || err.message))
    } finally { setLoading(false) }
  }

  const sendMessage = async () => {
    if (!question.trim()) return
    const q = question
    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: q }
    setQuestion(''); setLoading(true)
    try {
      const r = await axiosInstance.post('/api/query', {
        question: q, mode: useLLM ? 'rag' : 'semantic_search',
        ...(useLLM ? { llm_provider: llmProvider } : {}),
      })
      const asst: Message = {
        id: (Date.now() + 1).toString(), role: 'assistant', content: r.data.answer || 'No answer.',
        sources: r.data.sources || [], sourcesExpanded: false, question: q,
      }
      setMessages(prev => [...prev, userMsg, asst])
      setChatSessions(prev => prev.map(s =>
        s.id === currentSessionId ? { ...s, messages: [...s.messages, userMsg, asst] } : s
      ))
      const session = chatSessions.find(s => s.id === currentSessionId)
      if (session && session.messages.length === 0) {
        setChatSessions(prev => prev.map(s =>
          s.id === currentSessionId ? { ...s, name: q.slice(0, 30) + (q.length > 30 ? '...' : '') } : s
        ))
      }
    } catch (err: any) {
      setMessages(prev => [...prev, userMsg, {
        id: (Date.now() + 1).toString(), role: 'assistant',
        content: 'Error: ' + (err.response?.data?.detail || err.message),
      }])
    } finally { setLoading(false) }
  }

  const fetchMonitor = async () => {
    setMonLoading(true)
    try {
      const [s, q] = await Promise.all([
        axiosInstance.get('/api/monitoring/summary?hours=24'),
        axiosInstance.get('/api/monitoring/queries?limit=10'),
      ])
      setMonSummary(s.data); setRecentQueries(q.data.queries || [])
    } catch {} finally { setMonLoading(false) }
  }

  const createNewChat = () => {
    const newS: ChatSession = { id: Date.now().toString(), name: 'New Chat', messages: [], createdAt: Date.now() }
    setChatSessions(prev => [newS, ...prev]); setCurrentSessionId(newS.id); setMessages([])
  }

  const switchSession = (id: string) => {
    setCurrentSessionId(id)
    const s = chatSessions.find(x => x.id === id)
    if (s) setMessages(s.messages)
  }

  const deleteSession = (id: string) => {
    if (chatSessions.length <= 1) return
    setChatSessions(prev => prev.filter(s => s.id !== id))
    if (currentSessionId === id) {
      const rem = chatSessions.filter(s => s.id !== id)
      setCurrentSessionId(rem[0].id); setMessages(rem[0].messages)
    }
  }

  const highlightText = (text: string, query: string, answerWords?: string[]) => {
    if (!text) return text
    try {
      const terms: string[] = []
      if (query) terms.push(query)
      const skip = new Set(['the','is','at','which','on','a','an','in','to','for','of','and','or',
        'do','does','did','what','when','where','why','how','who','we','you','i','it','its',
        'that','this','with','be','are','was','not','no','but','about','into','up','out',
        'all','can','just','also','very','too','has','had','have'])
      if (answerWords) for (const w of answerWords) if (w.length > 3 && !skip.has(w.toLowerCase())) terms.push(w)
      terms.sort((a, b) => b.length - a.length)
      let r = text
      for (const t of terms) r = r.replace(new RegExp(`(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi'),
        '<mark class="bg-yellow-300 text-gray-900 px-1 rounded font-semibold">$1</mark>')
      return r
    } catch { return text }
  }

  const deduplicateSources = (sources: any[]) =>
    sources.map((s, i) => ({
      content: s.content || '', score: s.score,
      file_name: s.file_name ? `${s.file_name} (chunk ${i + 1})` : `chunk ${i + 1}`,
      page_label: s.page_label || null,
    }))

  // ── Render ──
  return (
    <div className="flex h-screen bg-white">
      {/* ── Backdrop (mobile only) ── */}
      {sidebarOpen && (
        <div className="fixed inset-0 bg-black/30 z-30 lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      {/* ── Sidebar: Chat sessions only ── */}
      <aside className={`
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
        lg:translate-x-0 lg:relative
        fixed lg:static inset-y-0 left-0 z-40 w-72
        flex-shrink-0 transition-all duration-200 bg-gray-50 border-r border-gray-200 flex flex-col shadow-2xl lg:shadow-none
      `}>
        <div className="p-3 border-b border-gray-200 flex items-center justify-between flex-shrink-0">
          <h1 className="text-sm font-bold text-gray-900">RAGFlow</h1>
          <button onClick={() => setSidebarOpen(false)} className="p-1.5 hover:bg-gray-200 rounded-lg"><X size={16} className="text-gray-400" /></button>
        </div>

        <div className="p-3">
          <button onClick={createNewChat} className="flex items-center gap-2 w-full px-3 py-2.5 bg-white border border-gray-200 hover:bg-gray-50 rounded-lg text-sm text-gray-700 transition shadow-sm">
            <Plus size={16} /> New Chat
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2 space-y-0.5 pb-4">
          {chatSessions.map(s => (
            <div key={s.id} className={`group flex items-center rounded-lg ${s.id === currentSessionId ? 'bg-blue-100' : 'hover:bg-gray-100'}`}>
              {editingSessionId === s.id ? (
                <input type="text" value={editingSessionName}
                  onChange={e => setEditingSessionName(e.target.value)}
                  onBlur={() => { setChatSessions(prev => prev.map(x => x.id === s.id ? { ...x, name: editingSessionName } : x)); setEditingSessionId(null) }}
                  onKeyDown={e => { if (e.key === 'Enter') { setChatSessions(prev => prev.map(x => x.id === s.id ? { ...x, name: editingSessionName } : x)); setEditingSessionId(null) } }}
                  className="flex-1 px-3 py-2 text-sm bg-white border border-gray-300 rounded-lg outline-none" autoFocus />
              ) : (
                <button onClick={() => { switchSession(s.id); if (window.innerWidth < 1024) setSidebarOpen(false) }} className="flex-1 text-left truncate px-3 py-2 text-sm text-gray-700">{s.name}</button>
              )}
              {editingSessionId !== s.id && (
                <div className="hidden group-hover:flex items-center pr-1 gap-0.5">
                  <button onClick={() => { setEditingSessionId(s.id); setEditingSessionName(s.name) }} className="p-1 hover:bg-gray-200 rounded text-gray-400"><Pencil size={13} /></button>
                  {chatSessions.length > 1 && (
                    <button onClick={() => deleteSession(s.id)} className="p-1 hover:bg-gray-200 rounded text-gray-400"><X size={13} /></button>
                  )}
                </div>
              )}
            </div>
          ))}
        </nav>
      </aside>

      {/* ── Main ── */}
      <div className="flex-1 flex flex-col min-w-0 max-w-full">
        {/* Header */}
        <header className="flex items-center justify-between px-3 lg:px-4 py-2.5 border-b border-gray-200 bg-white flex-shrink-0">
          <div className="flex items-center gap-2">
            <button onClick={() => setSidebarOpen(!sidebarOpen)} className="p-1.5 hover:bg-gray-100 rounded-lg">
              <Menu size={18} className="text-gray-500" />
            </button>
            <span className="text-sm font-medium text-gray-500 hidden sm:block">RAG Assistant</span>
          </div>
          <div className="flex items-center gap-2">
            <span className={`flex items-center gap-1.5 text-xs ${ragReady ? 'text-green-600' : 'text-yellow-600'}`}>
              <span className={`w-2 h-2 rounded-full ${ragReady ? 'bg-green-500' : 'bg-yellow-500'}`} />
              <span className="hidden sm:inline">{ragReady ? 'Ready' : 'Building...'}</span>
            </span>
            <button onClick={createNewChat} className="p-1.5 hover:bg-gray-100 rounded-lg"><Plus size={18} className="text-gray-500" /></button>
          </div>
        </header>

        {/* Messages */}
        <main className="flex-1 overflow-y-auto px-4 lg:px-8 py-4 lg:py-6 w-full">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full text-center px-4">
              <div className="w-14 h-14 bg-gradient-to-br from-blue-50 to-blue-100 rounded-2xl flex items-center justify-center mb-4">
                <MessageSquare size={28} className="text-blue-600" />
              </div>
              <h2 className="text-lg font-semibold text-gray-900 mb-1">Ask about your documents</h2>
              <p className="text-sm text-gray-500">Upload a document, build the index, then start asking.</p>
            </div>
          ) : (
            <div className="space-y-5">
              {messages.map(msg => (
                <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] lg:max-w-2xl ${msg.role === 'user'
                    ? 'bg-blue-600 text-white rounded-2xl rounded-br-sm px-4 py-3'
                    : 'bg-gray-50 text-gray-900 rounded-2xl rounded-bl-sm px-4 py-3'}`}>
                    <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                    {msg.sources && msg.sources.length > 0 && (
                      <>
                        <button onClick={() => setMessages(prev => prev.map(m => m.id === msg.id ? { ...m, sourcesExpanded: !m.sourcesExpanded } : m))}
                          className="flex items-center gap-1 mt-2 text-xs font-medium text-gray-500 hover:text-gray-700">
                          Sources ({deduplicateSources(msg.sources).length})
                          <ChevronDown size={14} className={`transition ${msg.sourcesExpanded ? 'rotate-180' : ''}`} />
                        </button>
                        {msg.sourcesExpanded && (
                          <div className="mt-2 space-y-2">
                            {deduplicateSources(msg.sources).map((s, i) => (
                              <div key={i} className="bg-white border border-gray-200 rounded-xl p-3">
                                <div className="flex items-center justify-between mb-1.5">
                                  <span className="text-xs font-medium text-gray-700 truncate max-w-[150px] lg:max-w-[200px]">{s.file_name}</span>
                                  {s.score != null && <span className="text-xs text-gray-400">{s.score.toFixed(3)}</span>}
                                </div>
                                <div className="text-xs text-gray-600 leading-relaxed max-h-32 overflow-y-auto"
                                  dangerouslySetInnerHTML={{
                                    __html: highlightText(s.content, msg.question || '',
                                      msg.role === 'assistant' ? msg.content.split(/\s+/) : [])
                                  }} />
                              </div>
                            ))}
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>
              ))}
              {loading && (
                <div className="flex justify-start">
                  <div className="bg-gray-50 rounded-2xl rounded-bl-sm px-4 py-3"><Loader2 size={20} className="animate-spin text-gray-400" /></div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </main>

        {/* Build progress bar */}
        {buildMessage !== 'Idle' && buildMessage !== 'Build complete' && buildProgress > 0 && buildProgress < 100 && (
          <div className="h-1 bg-gray-100 flex-shrink-0">
            <div className="h-full bg-blue-600 transition-all" style={{ width: `${buildProgress}%` }} />
          </div>
        )}

        {/* ── Bottom bar ── */}
        <div className="border-t border-gray-200 bg-white flex-shrink-0">
          {/* Action buttons row */}
          <div className="flex items-center gap-1 px-3 lg:px-4 pt-2 pb-1 max-w-3xl mx-auto w-full">
            <button onClick={() => { setShowUpload(!showUpload); setShowSettings(false); setShowMonitor(false) }}
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg hover:bg-gray-100 text-xs text-gray-500">
              <Upload size={15} /> <span className="hidden sm:inline">Files</span>
              {files.length > 0 && <span className="bg-blue-100 text-blue-700 rounded-full px-1.5 py-0.5 text-[10px] font-medium">{files.length}</span>}
            </button>
            <div className="flex-1" />
            <button onClick={() => { setShowSettings(!showSettings); setShowMonitor(false); setShowUpload(false) }}
              className="p-1.5 rounded-lg hover:bg-gray-100 text-gray-400"><Settings size={16} /></button>
            <button onClick={() => { setShowMonitor(!showMonitor); setShowSettings(false); setShowUpload(false); if (!showMonitor) fetchMonitor() }}
              className="p-1.5 rounded-lg hover:bg-gray-100 text-gray-400"><BarChart3 size={16} /></button>
          </div>

          {/* Input row */}
          <div className="relative px-3 lg:px-4 pb-3 max-w-3xl mx-auto w-full">
            {/* Upload popover */}
            <Popover open={showUpload} onClose={() => setShowUpload(false)} title="Documents">
              <div className="space-y-3">
                <div className="border-2 border-dashed border-gray-300 rounded-xl p-4 text-center cursor-pointer hover:border-gray-400"
                  onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (e.dataTransfer.files) uploadFiles(e.dataTransfer.files) }}>
                  <Upload size={24} className="mx-auto mb-2 text-gray-400" />
                  <p className="text-xs text-gray-500 mb-1">Drag or tap to browse</p>
                  <input type="file" multiple
                    onChange={e => { if (e.currentTarget.files) { uploadFiles(e.currentTarget.files); e.currentTarget.value = '' } }}
                    className="hidden" id="file-input" />
                  <label htmlFor="file-input" className="text-xs text-blue-600 cursor-pointer font-medium">Browse</label>
                </div>
                {files.length > 0 && (
                  <div className="max-h-32 overflow-y-auto space-y-1">
                    {files.map(f => (
                      <div key={f} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-1.5">
                        <span className="text-xs text-gray-700 break-all flex-1">{f}</span>
                        <button onClick={() => deleteFile(f)} className="text-gray-300 hover:text-red-500 ml-2"><Trash2 size={13} /></button>
                      </div>
                    ))}
                  </div>
                )}
                <button onClick={buildRAG} disabled={loading || files.length === 0}
                  className="w-full py-2.5 bg-gray-900 text-white hover:bg-gray-800 disabled:bg-gray-200 disabled:text-gray-400 rounded-lg text-xs font-medium transition">
                  {loading ? 'Building...' : 'Build Index'}
                </button>
                {buildProgress > 0 && buildProgress < 100 && (
                  <div className="w-full bg-gray-200 rounded-full h-1">
                    <div className="bg-blue-600 h-1 rounded-full transition-all" style={{ width: `${buildProgress}%` }} />
                  </div>
                )}
                {statusMsg && <p className={`text-xs ${statusMsg.startsWith('✓') ? 'text-green-600' : 'text-red-600'}`}>{statusMsg}</p>}
              </div>
            </Popover>

            {/* Settings popover */}
            <Popover open={showSettings} onClose={() => setShowSettings(false)} title="LLM Settings" right>
              <div className="space-y-4">
                <label className="flex items-center gap-3 cursor-pointer">
                  <input type="checkbox" checked={useLLM} onChange={e => setUseLLM(e.target.checked)}
                    className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-600" />
                  <span className="text-sm text-gray-700">Use LLM for answers</span>
                </label>
                {useLLM && (
                  <select value={llmProvider} onChange={e => setLlmProvider(e.target.value)}
                    className="w-full p-2 bg-white border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 outline-none">
                    <option value="deepseek">DeepSeek ($0.14/M tok)</option>
                    <option value="gemini">Gemini ($0.15/M tok)</option>
                    <option value="claude">Claude ($3.00/M tok)</option>
                  </select>
                )}
                <div className="pt-2 text-xs text-gray-400 border-t border-gray-100">
                  <p className="font-medium text-gray-600 mb-1">Routing</p>
                  <p>Simple queries → DeepSeek. Complex queries auto-route to the selected model.</p>
                </div>
              </div>
            </Popover>

            {/* Monitoring popover */}
            <Popover open={showMonitor} onClose={() => setShowMonitor(false)} title="Monitoring" right>
              {monLoading ? (
                <div className="flex justify-center py-8"><Loader2 size={20} className="animate-spin text-gray-400" /></div>
              ) : monSummary ? (
                <div className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-2">
                    {[
                      ['Queries (24h)', monSummary.total_queries, ''],
                      ['Avg Latency', `${(monSummary.avg_latency_ms || 0).toFixed(0)}ms`, ''],
                      ['Avg Cost', `${((monSummary.avg_cost_per_query || 0) * 1000).toFixed(3)}¢`, ''],
                      ['Confidence', (monSummary.avg_confidence || 0).toFixed(2), ''],
                    ].map(([label, val]) => (
                      <div key={label as string} className="bg-gray-50 rounded-lg p-2.5 text-center">
                        <div className="text-lg font-bold text-gray-900">{val}</div>
                        <div className="text-gray-500 mt-0.5">{label}</div>
                      </div>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    {['p50', 'p95', 'p99'].map(p => (
                      <div key={p} className="flex-1 bg-gray-50 rounded-lg p-2 text-center">
                        <div className="text-sm font-semibold text-gray-900">{((monSummary[`${p}_latency_ms`] || 0)).toFixed(0)}ms</div>
                        <div className="text-gray-400 text-xs">{p.toUpperCase()}</div>
                      </div>
                    ))}
                  </div>
                  {monSummary.model_usage && Object.keys(monSummary.model_usage).length > 0 && (
                    <div>
                      <p className="font-medium text-gray-700 mb-1.5">Models</p>
                      {Object.entries(monSummary.model_usage).map(([m, c]: [string, any]) => {
                        const total = Object.values(monSummary.model_usage).reduce((a: number, b: any) => a + b, 0) as number
                        return <div key={m} className="flex items-center gap-2 mb-1">
                          <span className="w-14 text-gray-600 text-xs">{m}</span>
                          <div className="flex-1 bg-gray-200 rounded-full h-1.5">
                            <div className="bg-blue-600 h-1.5 rounded-full" style={{ width: `${total > 0 ? (c as number) / total * 100 : 0}%` }} />
                          </div>
                          <span className="text-gray-500 text-xs w-8 text-right">{c as number}</span>
                        </div>
                      })}
                    </div>
                  )}
                  {recentQueries.length > 0 && (
                    <div>
                      <p className="font-medium text-gray-700 mb-1.5">Recent Queries</p>
                      {recentQueries.slice(0, 5).map((q, i) => (
                        <div key={i} className="border-b border-gray-100 pb-1.5 mb-1.5 last:border-0">
                          <div className="truncate text-gray-900 text-xs font-medium">{q.question}</div>
                          <div className="flex gap-3 text-xs text-gray-400 mt-0.5">
                            <span>{q.model_used || '—'}</span>
                            <span>{q.latency_ms?.toFixed(0)}ms</span>
                            <span>${(q.cost_usd || 0).toFixed(5)}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : <div className="text-center py-6 text-xs text-gray-400">Run queries to see data</div>}
            </Popover>

            {/* Input */}
            <div className="flex items-center gap-2 bg-gray-50 rounded-xl border border-gray-200 focus-within:border-blue-400 focus-within:ring-2 focus-within:ring-blue-100 transition px-3 py-2.5">
              <input type="text" value={question} onChange={e => setQuestion(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && !loading && sendMessage()}
                placeholder={!ragReady ? 'Upload files and build the index first...' : 'Ask about your documents...'}
                disabled={!ragReady || loading}
                className="flex-1 bg-transparent text-sm outline-none disabled:opacity-50 text-gray-900 placeholder-gray-400" />
              <button onClick={sendMessage} disabled={!ragReady || loading || !question.trim()}
                className="p-2 bg-blue-600 text-white hover:bg-blue-700 disabled:bg-gray-200 disabled:text-gray-400 rounded-lg transition flex-shrink-0">
                <Send size={16} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
