


import { useState, useRef, useEffect, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {Button }from './components/button'
import Login from './modals/Login'
import Signup from './modals/Signup'
import { useAuth } from './contexts/AuthContext'
import { API_BASE_URL } from './apiServices/api'
// ── Types ──────────────────────────────────────────────────────────────────
type Role = 'user' | 'assistant'

interface ToolCall {
  tool: string
  args: Record<string, unknown>
}

interface Message {
  id: string
  role: Role
  content: string
  toolCalls: ToolCall[]
  streaming: boolean
}

interface Conversation {
  id: number
  title: string
  created_at: string
}

// ── Helpers ────────────────────────────────────────────────────────────────
const uid = () => Math.random().toString(36).slice(2)

function FileIcon({ name }: { name: string }) {
  if (name.endsWith('.pdf')) return <>📄</>
  if (name.endsWith('.csv')) return <>📊</>
  return <>📝</>
}

// ── Main App ───────────────────────────────────────────────────────────────
export default function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [files, setFiles] = useState<string[]>([])
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeConversationId, setActiveConversationId] = useState<number | null>(null)
  const [showLogin, setShowLogin] = useState(false)
  const [showSignup, setShowSignup] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const { user, token, logout } = useAuth();

  const authHeaders: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {}
  

  // Auto-scroll on new content
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Reload files and conversations when user logs in/out
  useEffect(() => {
    if (user && token) {
      fetchFiles()
      fetchConversations()
    } else {
      setFiles([])
      setConversations([])
      setActiveConversationId(null)
    }
  }, [user, token])

  async function fetchFiles() {
    try {
      const res = await fetch(`${API_BASE_URL}/files`, { headers: authHeaders })
      const data = await res.json()
      setFiles(data.files ?? [])
    } catch { /* ignore */ }
  }

  async function fetchConversations() {
    try {
      const res = await fetch(`${API_BASE_URL}/conversations`, { headers: authHeaders })
      const data = await res.json()
      setConversations(Array.isArray(data) ? data : [])
    } catch { /* ignore */ }
  }

  async function startNewChat() {
    setMessages([])
    setActiveConversationId(null)
  }

  async function loadConversation(conv: Conversation) {
    setActiveConversationId(conv.id)
    try {
      const res = await fetch(`${API_BASE_URL}/conversations/${conv.id}/messages`, {
        headers: authHeaders,
      })
      const data: Array<{ role: string; content: string }> = await res.json()
      setMessages(
        data.map(m => ({
          id: uid(),
          role: m.role as Role,
          content: m.content,
          toolCalls: [],
          streaming: false,
        }))
      )
    } catch { /* ignore */ }
  }

  // Upload a file
  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    try {
      await fetch(`${API_BASE_URL}/upload`, {
        method: 'POST',
        headers: authHeaders,
        body: form,
      })
      fetchFiles()
    } catch (err) {
      alert('Upload failed: ' + err)
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  // Delete a file
  async function handleDelete(name: string) {
    await fetch(`${API_BASE_URL}/files/${encodeURIComponent(name)}`, {
      method: 'DELETE',
      headers: authHeaders,
    })
    fetchFiles()
  }

  // Send a message and stream the response
  const sendMessage = useCallback(async () => {
    const text = input.trim()
    if (!text || loading) return

    // Create a new conversation if none is active (logged-in users only)
    let conversationId = activeConversationId
    if (user && token && !conversationId) {
      const title = text.slice(0, 60) + (text.length > 60 ? '…' : '')
      try {
        const res = await fetch(`${API_BASE_URL}/conversations`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...authHeaders },
          body: JSON.stringify({ title }),
        })
        const conv: Conversation = await res.json()
        conversationId = conv.id
        setActiveConversationId(conv.id)
        setConversations(prev => [conv, ...prev])
      } catch { /* proceed without persisting */ }
    }

    const userMsg: Message = { id: uid(), role: 'user', content: text, toolCalls: [], streaming: false }
    const assistantMsg: Message = { id: uid(), role: 'assistant', content: '', toolCalls: [], streaming: true }

    setMessages(prev => [...prev, userMsg, assistantMsg])
    setInput('')
    setLoading(true)

    const history = [...messages, userMsg].map(m => ({ role: m.role, content: m.content }))

    try {
      const res = await fetch(`${API_BASE_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders },
        body: JSON.stringify({ messages: history, conversation_id: conversationId }),
      })

      if (!res.body) throw new Error('No response body')

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const payload = line.slice(6).trim()
          if (!payload) continue
          try {
            const event = JSON.parse(payload)
            setMessages(prev =>
              prev.map(m => {
                if (m.id !== assistantMsg.id) return m
                if (event.type === 'text') {
                  return { ...m, content: m.content + event.content }
                }
                if (event.type === 'tool_call') {
                  return { ...m, toolCalls: [...m.toolCalls, { tool: event.tool, args: event.args }] }
                }
                if (event.type === 'done') {
                  return { ...m, streaming: false }
                }
                return m
              })
            )
          } catch { /* malformed chunk */ }
        }
      }
    } catch (err) {
      setMessages(prev =>
        prev.map(m =>
          m.id === assistantMsg.id
            ? { ...m, content: `Error: ${err}`, streaming: false }
            : m
        )
      )
    } finally {
      setLoading(false)
    }
  }, [input, loading, messages, activeConversationId, user, token])

  // Auto-resize textarea
  function handleTextareaInput(e: React.ChangeEvent<HTMLTextAreaElement>) {
    setInput(e.target.value)
    const el = e.target
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 180) + 'px'
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  return (
    <div className="app">
      <header >
        
        <div className="logo">
          <span style={{ fontSize: '1.4rem' }}>🔬</span>
          <h1>AI Research Assistant</h1>
          <span className="badge">GPT-4o</span>
        </div>
        <div className='login-Button'>
          {user ? (
            <>
              <span style={{ fontSize: '0.85rem', opacity: 0.75 }}>{user.email}</span>
              <Button onClick={logout}>Logout</Button>
            </>
          ) : (
            <>
              <Button onClick={() => setShowLogin(true)}>Login</Button>
              <Button onClick={() => setShowSignup(true)}>Sign Up</Button>
            </>
          )}
        </div>
      </header>

      <div className="main">
        {/* ── Sidebar ── */}
        {user ? (
          <aside className="sidebar">
            {/* ── Research Sessions ── */}
            <div style={{ marginBottom: '1.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h2>Research Sessions</h2>
                <button className="upload-btn" style={{ fontSize: '0.8rem', padding: '0.2rem 0.6rem' }} onClick={startNewChat}>
                  + New
                </button>
              </div>
              <div className="file-list">
                {conversations.length === 0 && (
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    No sessions yet. Start chatting to create one.
                  </p>
                )}
                {conversations.map(c => (
                  <div
                    key={c.id}
                    className={`file-item${activeConversationId === c.id ? ' active' : ''}`}
                    onClick={() => loadConversation(c)}
                    style={{ cursor: 'pointer' }}
                  >
                    <span>💬</span>
                    <span className="file-name" title={c.title}>{c.title}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* ── Uploaded Files ── */}
            <h2>Uploaded Files</h2>
            <button className="upload-btn" onClick={() => fileInputRef.current?.click()}>
              ＋ Upload file
            </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt,.md,.csv"
            style={{ display: 'none' }}
            onChange={handleUpload}
            />

          <div className="file-list">
            {files.length === 0 && (
              <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                No files yet. Upload a PDF or text file and ask the agent to analyse it.
              </p>
            )}
            {files.map(f => (
              <div key={f} className="file-item">
                <FileIcon name={f} />
                <span className="file-name" title={f}>{f}</span>
                <button className="del-btn" onClick={() => handleDelete(f)} title="Delete">✕</button>
              </div>
            ))}
          </div>
          
        </aside>
          ):(
            <aside className="sidebar">
              <h2>Welcome!</h2>
              <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>
                Please log in or sign up to upload files and start chatting with the AI assistant.
              </p>
            </aside>
          )}

        {/* ── Chat area ── */}
        <div className="chat-area">
          {showLogin && <Login onClose={()=>setShowLogin(false)}/>}
          {showSignup && <Signup onClose={()=>setShowSignup(false)}/>}
          <div className="messages">
            {messages.length === 0 && (
              <div className="empty-state">
                <div className="icon">🔭</div>
                <h3>What would you like to research?</h3>
                <p>
                  Ask anything — I can search the web, read pages, summarise PDFs,
                  and pull information from files you upload.
                </p>
              </div>
            )}

            {messages.map(msg => (
              <div key={msg.id} className={`message ${msg.role}`}>
                {/* Tool call pills (assistant only) */}
                {msg.toolCalls.map((tc, i) => (
                  <div key={i} className="tool-pill">
                    <span>⚙</span>
                    <span>{tc.tool}</span>
                    {!!tc.args.query && <span style={{ opacity: .7 }}>"{String(tc.args.query)}"</span>}
                    {!!tc.args.url && <span style={{ opacity: .7, maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{String(tc.args.url)}</span>}
                    {!!tc.args.filename && <span style={{ opacity: .7 }}>{String(tc.args.filename)}</span>}
                  </div>
                ))}

                <div className="bubble">
                  {msg.role === 'user' ? (
                    <span style={{ whiteSpace: 'pre-wrap' }}>{msg.content}</span>
                  ) : (
                    <>
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {msg.content || (msg.streaming ? '' : '_No response_')}
                      </ReactMarkdown>
                      {msg.streaming && <span className="cursor" />}
                    </>
                  )}
                </div>
              </div>
            ))}
            <div ref={messagesEndRef} />
          </div>

          {/* ── Input bar ── */}
          <div className="input-bar">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={handleTextareaInput}
              onKeyDown={handleKeyDown}
              placeholder="Ask anything… (Shift+Enter for new line)"
              rows={1}
              disabled={loading}
            />
            <button
              className="send-btn"
              onClick={sendMessage}
              disabled={loading || !input.trim()}
              title="Send"
            >
              ↑
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
