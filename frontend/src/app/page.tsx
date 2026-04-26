'use client'

import { useState, useEffect, useRef } from 'react'
import axios from 'axios'
import {
  Menu,
  X,
  Upload,
  FileText,
  Trash2,
  Loader2,
  Send,
  ChevronDown,
  ChevronRight,
  Settings,
  Plus,
  MessageSquare,
  Pencil
} from 'lucide-react'

// Configure axios with longer timeout for uploads
const axiosInstance = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 0, // no client-side timeout
})

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: { content: string; score?: number | null; file_name?: string | null; page_label?: string | null }[]
  sourcesExpanded?: boolean
  question?: string
}

interface ChatSession {
  id: string
  name: string
  messages: Message[]
  createdAt: number
}

export default function Home() {
  const [files, setFiles] = useState<string[]>([])
  const [ragReady, setRagReady] = useState(false)
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(false)
  const [useLLM, setUseLLM] = useState(false)
  const [llmProvider, setLlmProvider] = useState('deepseek')
  const [message, setMessage] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const [buildProgress, setBuildProgress] = useState(0)
  const [buildMessage, setBuildMessage] = useState('Idle')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [showSettings, setShowSettings] = useState(false)
  const [filesExpanded, setFilesExpanded] = useState(true)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [inputPanelExpanded, setInputPanelExpanded] = useState(false)
  const [chatSessions, setChatSessions] = useState<ChatSession[]>([
    { id: 'default', name: 'New Chat', messages: [], createdAt: Date.now() }
  ])
  const [currentSessionId, setCurrentSessionId] = useState('default')
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null)
  const [editingSessionName, setEditingSessionName] = useState('')
  const messagesEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    loadFiles()
    checkHealth()
    checkBuildStatus()
    const interval = setInterval(checkHealth, 5000)
    const buildInterval = setInterval(checkBuildStatus, 1000)
    return () => {
      clearInterval(interval)
      clearInterval(buildInterval)
    }
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  const checkHealth = async (): Promise<void> => {
    try {
      const res = await axiosInstance.get(`/api/health`)
      if (res.data.rag_ready) {
        setRagReady(true)
      }
    } catch {
      // Don't disable ragReady on error once it's been set to true
    }
  }

  const loadFiles = async (): Promise<void> => {
    try {
      const res = await axiosInstance.get(`/api/files`)
      setFiles(res.data.files || [])
    } catch (err) {
      console.error(err)
    }
  }

  const checkBuildStatus = async (): Promise<void> => {
    try {
      const res = await axiosInstance.get(`/api/build/status`)
      setBuildProgress(res.data.progress ?? 0)
      setBuildMessage(res.data.message ?? 'Idle')
    } catch {
      // ignore polling errors
    }
  }

  const handleDrop = (e: React.DragEvent<HTMLDivElement>): void => {
    e.preventDefault()
    setDragOver(false)
    if (e.dataTransfer.files) {
      uploadFiles(e.dataTransfer.files)
    }
  }

  const uploadFiles = async (fileList: FileList): Promise<void> => {
    setLoading(true)
    setMessage('')

    try {
      for (let file of Array.from(fileList)) {
        const formData = new FormData()
        formData.append('file', file)
        await axiosInstance.post(`/api/files/upload`, formData)
      }
      setMessage('✓ Files uploaded successfully')
      loadFiles()
    } catch (err: any) {
      setMessage('✗ Upload failed: ' + (err.response?.data?.detail || err.message))
    } finally {
      setLoading(false)
    }
  }

  const deleteFile = async (filename: string): Promise<void> => {
    try {
      await axiosInstance.delete(`/api/files/${filename}`)
      loadFiles()
      setMessage('')
      setBuildProgress(0)
      setBuildMessage('Idle')
      setRagReady(false)
    } catch (err: any) {
      setMessage('✗ Delete failed')
    }
  }

  const buildRAG = async (): Promise<void> => {
    setLoading(true)
    setMessage('')
    setBuildProgress(0)
    setBuildMessage('Starting build')

    try {
      await axiosInstance.post(`/api/build`, {})
      setMessage('✓ RAG built successfully')
      setBuildProgress(100)
      setBuildMessage('Build complete')
      setRagReady(true)
      checkHealth()
    } catch (err: any) {
      setMessage('✗ Build failed: ' + (err.response?.data?.detail || err.message))
    } finally {
      setLoading(false)
    }
  }

  const sendMessage = async (): Promise<void> => {
    if (!question.trim()) return

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: question
    }
    const currentQuestion = question
    setQuestion('')
    setLoading(true)

    try {
      const payload: any = {
        question: currentQuestion,
        mode: useLLM ? 'rag' : 'semantic_search'
      }
      if (useLLM) {
        payload.llm_provider = llmProvider
      }
      const res = await axiosInstance.post(`/api/query`, payload)
      
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: res.data.answer || 'No answer generated.',
        sources: res.data.sources || [],
        sourcesExpanded: false,
        question: currentQuestion
      }
      
      // Update messages and save to current session
      setMessages(prev => [...prev, userMessage, assistantMessage])
      setChatSessions(prev => prev.map(session => 
        session.id === currentSessionId 
          ? { ...session, messages: [...session.messages, userMessage, assistantMessage] }
          : session
      ))
      
      // Auto-rename session based on first message
      const currentSession = chatSessions.find(s => s.id === currentSessionId)
      if (currentSession && currentSession.messages.length === 0) {
        const newName = currentQuestion.slice(0, 30) + (currentQuestion.length > 30 ? '...' : '')
        setChatSessions(prev => prev.map(s => 
          s.id === currentSessionId ? { ...s, name: newName } : s
        ))
      }
    } catch (err: any) {
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: 'Error: ' + (err.response?.data?.detail || err.message)
      }
      setMessages(prev => [...prev, userMessage, errorMessage])
      setChatSessions(prev => prev.map(session => 
        session.id === currentSessionId 
          ? { ...session, messages: [...session.messages, userMessage, errorMessage] }
          : session
      ))
    } finally {
      setLoading(false)
    }
  }

  const toggleSources = (messageId: string) => {
    setMessages(prev => prev.map(msg => 
      msg.id === messageId 
        ? { ...msg, sourcesExpanded: !msg.sourcesExpanded }
        : msg
    ))
  }

  const highlightText = (text: string, query: string) => {
    if (!query || !text) return text
    try {
      const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
      const regex = new RegExp(`(${escapedQuery})`, 'gi')
      return text.replace(regex, '<mark class="bg-yellow-300 text-gray-900 px-1 rounded font-semibold">$1</mark>')
    } catch (e) {
      return text
    }
  }

  const deduplicateSources = (sources: { content: string; score?: number | null; file_name?: string | null; page_label?: string | null }[]) => {
    const grouped = new Map<string, { content: string; score?: number | null; file_name?: string | null; page_labels: string[] }>()
    
    sources.forEach(source => {
      const fileName = source.file_name || 'Unknown'
      if (!grouped.has(fileName)) {
        grouped.set(fileName, {
          content: source.content,
          score: source.score,
          file_name: source.file_name,
          page_labels: []
        })
      }
      if (source.page_label && !grouped.get(fileName)!.page_labels.includes(source.page_label)) {
        grouped.get(fileName)!.page_labels.push(source.page_label)
      }
    })
    
    return Array.from(grouped.values()).map(item => ({
      content: item.content,
      score: item.score,
      file_name: item.file_name,
      page_label: item.page_labels.length > 0 ? item.page_labels.sort((a, b) => {
        const numA = parseInt(a.replace(/\D/g, '')) || 0
        const numB = parseInt(b.replace(/\D/g, '')) || 0
        return numA - numB
      }).join(', ') : null
    }))
  }

  const clearChat = () => {
    setMessages([])
  }

  const createNewChat = () => {
    const newSession: ChatSession = {
      id: Date.now().toString(),
      name: 'New Chat',
      messages: [],
      createdAt: Date.now()
    }
    setChatSessions(prev => [newSession, ...prev])
    setCurrentSessionId(newSession.id)
    setMessages([])
  }

  const switchSession = (sessionId: string) => {
    setCurrentSessionId(sessionId)
    const session = chatSessions.find(s => s.id === sessionId)
    if (session) {
      setMessages(session.messages)
    }
  }

  const renameSession = (sessionId: string, newName: string) => {
    setChatSessions(prev => prev.map(s => 
      s.id === sessionId ? { ...s, name: newName } : s
    ))
    setEditingSessionId(null)
    setEditingSessionName('')
  }

  const deleteSession = (sessionId: string) => {
    if (chatSessions.length <= 1) return
    setChatSessions(prev => prev.filter(s => s.id !== sessionId))
    if (currentSessionId === sessionId) {
      const remaining = chatSessions.filter(s => s.id !== sessionId)
      setCurrentSessionId(remaining[0].id)
      setMessages(remaining[0].messages)
    }
  }

  const startEditingSession = (sessionId: string, currentName: string) => {
    setEditingSessionId(sessionId)
    setEditingSessionName(currentName)
  }

  return (
    <div className="flex h-screen bg-gradient-to-br from-gray-50 to-gray-100 text-gray-900">
      {/* Mobile Menu Overlay */}
      {mobileMenuOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Sidebar */}
      <div className={`${sidebarOpen ? 'w-80' : 'w-0'} ${mobileMenuOpen ? 'fixed' : 'relative'} flex-shrink-0 transition-all duration-300 bg-white border-r border-gray-200 overflow-hidden shadow-lg z-50 lg:z-0 h-full`}>
        <div className="h-full flex flex-col p-6">
          <div className="flex items-center justify-between mb-6">
            <h1 className="text-2xl font-bold text-gray-900">RAG Chat</h1>
            <button 
              onClick={() => {
                setSidebarOpen(false)
                setMobileMenuOpen(false)
              }} 
              className="p-2 hover:bg-gray-100 rounded-lg transition"
            >
              <X size={20} className="text-gray-600" />
            </button>
          </div>

          <button 
            onClick={createNewChat} 
            className="flex items-center gap-3 w-full p-4 rounded-xl bg-gradient-to-r from-blue-600 to-blue-700 text-white hover:from-blue-700 hover:to-blue-800 transition mb-6 font-medium shadow-md hover:shadow-lg"
          >
            <Plus size={18} />
            <span className="text-sm">New Chat</span>
          </button>

          {/* Chat Sessions */}
          <div className="flex-1 overflow-y-auto mb-6 space-y-2">
            {chatSessions.map((session) => (
              <div
                key={session.id}
                className={`group relative rounded-xl transition ${
                  currentSessionId === session.id 
                    ? 'bg-blue-50 border border-blue-200' 
                    : 'hover:bg-gray-100 border border-transparent'
                }`}
              >
                {editingSessionId === session.id ? (
                  <div className="p-3">
                    <input
                      type="text"
                      value={editingSessionName}
                      onChange={(e) => setEditingSessionName(e.target.value)}
                      onBlur={() => renameSession(session.id, editingSessionName)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') renameSession(session.id, editingSessionName)
                        if (e.key === 'Escape') {
                          setEditingSessionId(null)
                          setEditingSessionName('')
                        }
                      }}
                      className="w-full px-2 py-1 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none"
                      autoFocus
                    />
                  </div>
                ) : (
                  <button
                    onClick={() => switchSession(session.id)}
                    className="w-full p-3 text-left flex items-center gap-3"
                  >
                    <MessageSquare size={16} className={currentSessionId === session.id ? 'text-blue-600' : 'text-gray-400'} />
                    <span className={`text-sm font-medium truncate flex-1 ${
                      currentSessionId === session.id ? 'text-blue-900' : 'text-gray-700'
                    }`}>
                      {session.name}
                    </span>
                  </button>
                )}
                
                {/* Edit/Delete buttons */}
                {editingSessionId !== session.id && (
                  <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition">
                    <button
                      onClick={() => startEditingSession(session.id, session.name)}
                      className="p-1.5 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition"
                    >
                      <Pencil size={14} />
                    </button>
                    {chatSessions.length > 1 && (
                      <button
                        onClick={() => deleteSession(session.id)}
                        className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition"
                      >
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Upload Section */}
          <div className="mb-6">
            <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-4 flex items-center gap-2">
              <Upload size={16} />
              Documents
            </h2>
            
            <div
              onDragOver={() => setDragOver(true)}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              className={`border-2 border-dashed rounded-2xl p-4 text-center transition-all cursor-pointer ${
                dragOver ? 'border-blue-500 bg-blue-50' : 'border-gray-300 bg-gray-50 hover:border-gray-400'
              }`}
            >
              <div className="flex flex-col items-center gap-2">
                <Upload size={24} className="text-gray-400" />
                <p className="text-xs text-gray-600">Drag files here</p>
                <input
                  type="file"
                  multiple
                  onChange={(e) => e.currentTarget.files && uploadFiles(e.currentTarget.files)}
                  className="hidden"
                  id="file-input"
                />
                <label htmlFor="file-input" className="text-xs text-blue-600 hover:text-blue-700 cursor-pointer font-medium">
                  Browse Files
                </label>
              </div>
            </div>

            {files.length > 0 && (
              <div className="mt-3">
                <button
                  onClick={() => setFilesExpanded(!filesExpanded)}
                  className="flex items-center gap-2 w-full p-2 text-left text-xs font-medium text-gray-700 hover:bg-gray-100 rounded-lg transition"
                >
                  {filesExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                  <span>Files ({files.length})</span>
                </button>
                {filesExpanded && (
                  <div className="mt-2 space-y-2 max-h-32 overflow-y-auto">
                    {files.map((f) => (
                      <div key={f} className="flex items-center justify-between bg-gray-100 p-2 rounded-lg text-xs hover:bg-gray-200 transition group">
                        <div className="flex items-center gap-2 flex-1 min-w-0">
                          <FileText size={14} className="text-gray-500 flex-shrink-0" />
                          <span className="truncate text-gray-700">{f}</span>
                        </div>
                        <button 
                          onClick={() => deleteFile(f)} 
                          className="text-gray-400 hover:text-red-500 transition opacity-0 group-hover:opacity-100 flex-shrink-0"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Build Section */}
          <div className="mb-6">
            <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-4">Build Index</h2>
            <div className="space-y-3">
              <div className="flex items-center gap-3">
                <div className="relative w-10 h-10">
                  <svg className="w-10 h-10 -rotate-90" viewBox="0 0 64 64">
                    <circle cx="32" cy="32" r="28" stroke="#E5E7EB" strokeWidth="8" fill="none" />
                    <circle
                      cx="32"
                      cy="32"
                      r="28"
                      stroke="#3B82F6"
                      strokeWidth="8"
                      fill="none"
                      strokeLinecap="round"
                      strokeDasharray={2 * Math.PI * 28}
                      strokeDashoffset={(1 - buildProgress / 100) * 2 * Math.PI * 28}
                    />
                  </svg>
                  <span className="absolute inset-0 flex items-center justify-center text-xs font-semibold text-gray-700">
                    {buildProgress}%
                  </span>
                </div>
                <div className="flex-1">
                  <p className="text-xs text-gray-600 font-medium">{buildMessage}</p>
                </div>
              </div>
              <button
                onClick={buildRAG}
                disabled={loading || files.length === 0}
                className="w-full p-3 bg-gray-900 text-white hover:bg-gray-800 disabled:bg-gray-300 disabled:text-gray-500 rounded-xl text-xs font-medium transition shadow-md hover:shadow-lg"
              >
                {loading ? 'Building...' : 'Build Index'}
              </button>
            </div>
          </div>

          {/* Settings */}
          <div className="mt-auto">
            <button 
              onClick={() => setShowSettings(!showSettings)} 
              className="flex items-center gap-3 w-full p-3 rounded-xl hover:bg-gray-100 transition text-gray-700"
            >
              <Settings size={16} />
              <span className="text-xs font-medium">Settings</span>
            </button>

            {showSettings && (
              <div className="mt-3 p-4 bg-gray-100 rounded-xl space-y-3 overflow-hidden">
                <label className="flex items-center gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useLLM}
                    onChange={(e) => setUseLLM(e.target.checked)}
                    className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-600 flex-shrink-0"
                  />
                  <span className="text-xs text-gray-700 font-medium flex-1">Use LLM</span>
                </label>
                {useLLM && (
                  <select
                    value={llmProvider}
                    onChange={(e) => setLlmProvider(e.target.value)}
                    className="w-full p-2 bg-white border border-gray-300 rounded-xl text-xs focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none min-w-0"
                  >
                    <option value="deepseek">DeepSeek</option>
                    <option value="gemini">Gemini</option>
                  </select>
                )}
              </div>
            )}

            {message && (
              <div className={`mt-3 p-3 rounded-xl text-xs break-words ${
                message.startsWith('✓') ? 'bg-green-50 text-green-700 border border-green-200' : 'bg-red-50 text-red-700 border border-red-200'
              }`}>
                {message}
              </div>
            )}

            <div className="mt-3 flex items-center gap-2 flex-shrink-0">
              <div className={`w-2 h-2 rounded-full ${ragReady ? 'bg-green-500' : 'bg-yellow-500'}`}></div>
              <span className="text-xs text-gray-500 font-medium">{ragReady ? 'Ready' : 'Building...'}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col bg-white">
        {/* Header */}
        <div className="flex items-center justify-between p-4 lg:p-6 border-b border-gray-200 bg-white">
          <div className="flex items-center gap-3">
            {!sidebarOpen && (
              <button 
                onClick={() => {
                  setSidebarOpen(true)
                  setMobileMenuOpen(true)
                }} 
                className="p-2 hover:bg-gray-100 rounded-lg transition"
              >
                <Menu size={20} className="text-gray-600" />
              </button>
            )}
            <h2 className="font-semibold text-gray-900 text-lg lg:text-xl">RAG Assistant</h2>
          </div>
          <button 
            onClick={clearChat} 
            className="p-2 hover:bg-gray-100 rounded-lg transition"
          >
            <Plus size={20} className="text-gray-600" />
          </button>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 lg:p-8 space-y-6 lg:space-y-8">
          {messages.length === 0 && (
            <div className="flex flex-col items-center justify-center h-full text-center px-4">
              <div className="w-24 h-24 bg-gradient-to-br from-blue-50 to-blue-100 rounded-full flex items-center justify-center mb-8 shadow-lg">
                <MessageSquare size={48} className="text-blue-600" />
              </div>
              <h3 className="text-2xl lg:text-3xl font-bold text-gray-900 mb-3">How can I help you today?</h3>
              <p className="text-gray-500 text-base lg:text-lg max-w-lg leading-relaxed">
                Upload documents, build the index, and ask questions about your content.
              </p>
            </div>
          )}

          {messages.map((msg) => (
            <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-2xl lg:max-w-3xl ${msg.role === 'user' ? 'bg-gradient-to-br from-blue-600 to-blue-700 text-white' : 'bg-gray-100 text-gray-900'} rounded-2xl lg:rounded-3xl px-5 lg:px-7 py-4 lg:py-5 shadow-md`}>
                <p className="text-sm lg:text-base whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                {msg.sources && msg.sources.length > 0 && (
                  <div className={`mt-4 lg:mt-5 pt-4 lg:pt-5 border-t ${msg.role === 'user' ? 'border-blue-500' : 'border-gray-200'}`}>
                    <button
                      onClick={() => toggleSources(msg.id)}
                      className="flex items-center gap-2 w-full text-left"
                    >
                      {msg.sourcesExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                      <p className={`text-sm font-semibold ${msg.role === 'user' ? 'text-blue-100' : 'text-gray-500'}`}>Sources ({deduplicateSources(msg.sources).length})</p>
                    </button>
                    {msg.sourcesExpanded && (
                      <div className="mt-4 space-y-3 lg:space-y-4">
                        {deduplicateSources(msg.sources).map((s, idx) => (
                          <div key={idx} className={`rounded-xl lg:rounded-2xl p-4 lg:p-5 ${msg.role === 'user' ? 'bg-blue-800' : 'bg-white border border-gray-200 shadow-sm'}`}>
                            <div className="flex items-center justify-between mb-3">
                              <div className="flex items-center gap-2">
                                <span className={`text-sm font-semibold ${msg.role === 'user' ? 'text-blue-100' : 'text-gray-700'}`}>{s.file_name || 'Source'}</span>
                                {s.page_label && (
                                  <span className={`text-xs px-2 py-1 rounded ${msg.role === 'user' ? 'bg-blue-700 text-blue-100' : 'bg-gray-200 text-gray-600'}`}>Page {s.page_label}</span>
                                )}
                              </div>
                              {typeof s.score === 'number' && (
                                <span className={`text-sm ${msg.role === 'user' ? 'text-blue-200' : 'text-gray-500'}`}>{s.score.toFixed(3)}</span>
                              )}
                            </div>
                            <p 
                              className={`text-sm lg:text-base ${msg.role === 'user' ? 'text-blue-100' : 'text-gray-600'} leading-relaxed`}
                              dangerouslySetInnerHTML={{ __html: highlightText(s.content, msg.question || '') }}
                            />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="bg-gray-100 rounded-2xl lg:rounded-3xl px-5 lg:px-7 py-4 lg:py-5 shadow-md">
                <Loader2 size={24} className="animate-spin text-gray-600" />
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <div className="p-4 lg:p-6 border-t border-gray-200 bg-white">
          <div className="max-w-4xl mx-auto">
            <div className="flex items-center gap-2 lg:gap-3 bg-gray-50 rounded-2xl p-2 lg:p-3 border border-gray-200 focus-within:border-blue-400 focus-within:ring-2 focus-within:ring-blue-100 transition shadow-sm">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && !loading && sendMessage()}
                placeholder={!ragReady ? 'Build index first...' : 'Ask about your documents...'}
                disabled={!ragReady || loading}
                className="flex-1 bg-transparent px-4 lg:px-5 py-3 lg:py-4 text-sm lg:text-base outline-none disabled:opacity-50 text-gray-900 placeholder-gray-400"
              />
              <button
                onClick={sendMessage}
                disabled={!ragReady || loading || !question.trim()}
                className="p-3 lg:p-4 bg-gradient-to-r from-blue-600 to-blue-700 text-white hover:from-blue-700 hover:to-blue-800 disabled:bg-gray-300 rounded-xl transition shadow-md hover:shadow-lg"
              >
                <Send size={18} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
