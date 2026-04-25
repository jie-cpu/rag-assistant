'use client'

import { useState, useEffect } from 'react'
import axios from 'axios'

// Configure axios with longer timeout for uploads
const axiosInstance = axios.create({
  baseURL: '',
  timeout: 0, // no client-side timeout
})

export default function Home() {
  const [files, setFiles] = useState<string[]>([])
  const [ragReady, setRagReady] = useState(false)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [sources, setSources] = useState<
    { content: string; score?: number | null; file_name?: string | null }[]
  >([])
  const [activeTab, setActiveTab] = useState<'answer' | 'sources'>('answer')
  const [loading, setLoading] = useState(false)
  const [mode, setMode] = useState<'rag' | 'semantic_search'>('rag')
  const [llmProvider, setLlmProvider] = useState('claude')
  const [message, setMessage] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const [buildProgress, setBuildProgress] = useState(0)
  const [buildMessage, setBuildMessage] = useState('Idle')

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

  const checkHealth = async (): Promise<void> => {
    try {
      const res = await axiosInstance.get(`/api/health`)
      setRagReady(res.data.rag_ready)
    } catch {
      setRagReady(false)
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
      checkHealth()
    } catch (err: any) {
      setMessage('✗ Build failed: ' + (err.response?.data?.detail || err.message))
    } finally {
      setLoading(false)
    }
  }

  const queryRAG = async (): Promise<void> => {
    if (!question.trim()) return

    setLoading(true)
    setAnswer('')
    setSources([])
    setActiveTab('answer')

    try {
      const payload: any = { question, mode }
      if (mode === 'rag') {
        payload.llm_provider = llmProvider
      }
      const res = await axiosInstance.post(`/api/query`, payload)
      setAnswer(res.data.answer)
      setSources(res.data.sources || [])
    } catch (err: any) {
      setAnswer('Error: ' + (err.response?.data?.detail || err.message))
      setSources([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-screen p-4 md:p-8 py-12">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="text-center mb-12 space-y-4">
          <h1 className="text-4xl md:text-5xl font-bold text-gray-900">
            � Hybrid RAG Q&A
          </h1>
          <p className="text-lg md:text-xl text-gray-600">
            Semantic Search & RAG for intelligent document queries
          </p>
          <div className="flex justify-center items-center gap-3">
            <div
              className={`w-3 h-3 rounded-full ${
                ragReady ? 'bg-gray-900 animate-pulse' : 'bg-gray-400'
              }`}
            ></div>
            <span className="text-gray-600 font-medium">
              {ragReady ? 'Ready ✓' : 'Building...'}
            </span>
          </div>
        </div>

        {/* Main Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 md:gap-8">
          {/* Left Panel */}
          <div className="space-y-6">
            {/* Upload Card */}
            <div className="card">
              <h2 className="text-2xl font-bold text-gray-800 mb-6">📤 Upload Documents</h2>

              <div
                onDragOver={() => setDragOver(true)}
                onDragLeave={() => setDragOver(false)}
                onDrop={handleDrop}
                className={`border-2 border-dashed rounded-2xl p-8 md:p-12 text-center transition-all cursor-pointer ${
                  dragOver
                    ? 'border-gray-900 bg-gray-100'
                    : 'border-gray-300 bg-gray-50'
                }`}
              >
                <div className="text-4xl mb-3">📁</div>
                <p className="text-lg font-semibold text-gray-700 mb-1">
                  Drag files here
                </p>
                <p className="text-sm text-gray-500 mb-4">or click to select</p>
                <input
                  type="file"
                  multiple
                  onChange={(e) => e.currentTarget.files && uploadFiles(e.currentTarget.files)}
                  className="hidden"
                  id="file-input"
                />
                <label
                  htmlFor="file-input"
                  className="inline-block px-6 py-2 bg-gray-900 text-white rounded-lg font-medium hover:bg-black cursor-pointer transition"
                >
                  Browse Files
                </label>
              </div>

              {message && (
                <div
                  className={`mt-4 p-3 rounded-lg text-sm ${
                    message.startsWith('✓')
                      ? 'bg-green-100 text-green-700'
                      : 'bg-red-100 text-red-700'
                  }`}
                >
                  {message}
                </div>
              )}

              {files.length > 0 && (
                <div className="mt-6">
                  <p className="text-sm font-semibold text-gray-700 mb-3">
                    Files ({files.length})
                  </p>
                  <div className="space-y-2 max-h-48 overflow-y-auto">
                    {files.map((f) => (
                      <div
                        key={f}
                        className="flex items-center justify-between bg-gray-50 p-3 rounded-lg hover:bg-gray-100 transition"
                      >
                        <span className="text-sm text-gray-700 truncate">{f}</span>
                        <button
                          onClick={() => deleteFile(f)}
                          className="text-red-500 hover:text-red-700 font-bold text-lg"
                        >
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Build Card */}
            <div className="card">
              <h2 className="text-2xl font-bold text-gray-800 mb-6">🔨 Build RAG Index</h2>

              <div className="space-y-4">
                <div className="flex items-center gap-4">
                  <div className="relative w-16 h-16">
                    <svg className="w-16 h-16 -rotate-90" viewBox="0 0 64 64">
                      <circle
                        cx="32"
                        cy="32"
                        r="28"
                        stroke="#E5E7EB"
                        strokeWidth="8"
                        fill="none"
                      />
                      <circle
                        cx="32"
                        cy="32"
                        r="28"
                        stroke="#111827"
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
                  <div>
                    <p className="text-sm font-semibold text-gray-700">Build Progress</p>
                    <p className="text-xs text-gray-500">{buildMessage}</p>
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Embedding Model Used for Index
                  </label>
                  <div className="input-field bg-gray-100 text-gray-700">
                    BAAI/bge-small-en-v1.5
                  </div>
                </div>

                <button
                  onClick={buildRAG}
                  disabled={loading || files.length === 0}
                  className="btn-primary w-full flex items-center justify-center gap-2"
                >
                  {loading ? (
                    <>
                      <span className="animate-spin">⚙️</span>
                      Building...
                    </>
                  ) : (
                    <>
                      🚀 Build RAG Index
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Right Panel */}
          <div className="card h-fit">
            <h2 className="text-2xl font-bold text-gray-800 mb-6">❓ Ask Questions</h2>

            {!ragReady && (
                <div className="mb-4 p-4 bg-gray-50 border-l-4 border-gray-400 rounded text-sm text-gray-700">
                  ⚠️ Build the index first before asking questions
                </div>
              )}

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">
                  Query Mode
                </label>
                <div className="flex gap-2">
                  <button
                    onClick={() => setMode('rag')}
                    className={`flex-1 px-4 py-2 rounded-lg font-semibold transition ${
                      mode === 'rag'
                        ? 'bg-gray-900 text-white'
                        : 'bg-white text-gray-700 border'
                    }`}
                  >
                    🤖 RAG (with LLM)
                  </button>
                  <button
                    onClick={() => setMode('semantic_search')}
                    className={`flex-1 px-4 py-2 rounded-lg font-semibold transition ${
                      mode === 'semantic_search'
                        ? 'bg-gray-900 text-white'
                        : 'bg-white text-gray-700 border'
                    }`}
                  >
                    🔍 Semantic Search
                  </button>
                </div>
                <p className="text-xs text-gray-500 mt-2">
                  {mode === 'rag'
                    ? 'Uses LLM to generate answers from retrieved context'
                    : 'Returns relevant document chunks without LLM generation'}
                </p>
              </div>

              {mode === 'rag' && (
                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Answer Model
                  </label>
                  <select
                    value={llmProvider}
                    onChange={(e) => setLlmProvider(e.target.value)}
                    className="input-field"
                  >
                    <option value="claude">Claude (Anthropic)</option>
                    <option value="gemini">Gemini (Google)</option>
                  </select>
                </div>
              )}

              <div>
                <label className="block text-sm font-semibold text-gray-700 mb-2">
                  Your Question
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && !loading && queryRAG()}
                    placeholder="Ask something about your documents..."
                    disabled={!ragReady || loading}
                    className="input-field flex-1 disabled:bg-gray-100"
                  />
                  <button
                    onClick={queryRAG}
                    disabled={!ragReady || loading || !question.trim()}
                  className="px-6 py-2 bg-gray-900 text-white rounded-lg font-semibold hover:bg-black transition disabled:opacity-50"
                >
                  {loading ? '...' : '→'}
                </button>
              </div>
            </div>

            {(answer || sources.length > 0) && (
              <div className="bg-gray-50 border-l-4 border-gray-900 p-4 md:p-6 rounded-lg">
                <div className="flex items-center gap-2 mb-4">
                  <button
                    onClick={() => setActiveTab('answer')}
                    className={`px-3 py-1 rounded-lg text-sm font-semibold transition ${
                      activeTab === 'answer'
                        ? 'bg-gray-900 text-white'
                        : 'bg-white text-gray-700 border'
                    }`}
                  >
                    Answer
                  </button>
                  <button
                    onClick={() => setActiveTab('sources')}
                    className={`px-3 py-1 rounded-lg text-sm font-semibold transition ${
                      activeTab === 'sources'
                        ? 'bg-gray-900 text-white'
                        : 'bg-white text-gray-700 border'
                    }`}
                  >
                    Sources ({sources.length})
                  </button>
                </div>

                  {activeTab === 'answer' && (
                    <>
                      <h3 className="font-semibold text-gray-800 mb-3">Answer:</h3>
                      <p className="text-gray-700 whitespace-pre-wrap text-sm md:text-base leading-relaxed">
                        {answer || 'No answer yet.'}
                      </p>
                    </>
                  )}

                  {activeTab === 'sources' && (
                    <div className="space-y-4">
                      {sources.length === 0 && (
                        <p className="text-sm text-gray-600">No source snippets returned.</p>
                      )}
                      {sources.map((s, idx) => (
                        <div key={`${s.file_name || 'source'}-${idx}`} className="bg-white rounded-lg p-4 border">
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-xs font-semibold text-gray-600">
                              {s.file_name || 'Source'}
                            </span>
                            {typeof s.score === 'number' && (
                              <span className="text-xs font-semibold text-gray-700">
                                Similarity: {s.score.toFixed(3)}
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-gray-700 whitespace-pre-wrap">{s.content}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </main>
  )
}
