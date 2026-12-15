import { useEffect, useRef, useState } from 'react'

type Message = { role: 'user' | 'assistant'; content: string }

const CRISIS_BANNER =
  'If you are in crisis, please call Kiran 14416 (24/7, free), iCall 9152987821, or Vandrevala 9999-666-555 (24/7).'

export default function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [crisis, setCrisis] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    fetch('/api/history')
      .then((r) => r.json())
      .then((d) => setMessages(d.messages))
      .catch(() => {})
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send(e: React.FormEvent) {
    e.preventDefault()
    const text = input.trim()
    if (!text || loading) return
    setInput('')
    setLoading(true)
    setMessages((m) => [...m, { role: 'user', content: text }])
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      })
      const data = await res.json()
      setCrisis(data.is_crisis === true)
      setMessages((m) => [...m, { role: 'assistant', content: data.response ?? 'Something went wrong.' }])
    } catch {
      setMessages((m) => [...m, { role: 'assistant', content: 'Could not reach the server.' }])
    } finally {
      setLoading(false)
    }
  }

  async function newChat() {
    await fetch('/api/history', { method: 'DELETE' })
    setMessages([])
    setCrisis(false)
  }

  return (
    <div className="app">
      <header>
        <h1>RAAHAT · राहत</h1>
        <button onClick={newChat}>New Chat</button>
      </header>
      {crisis && <div className="banner">{CRISIS_BANNER}</div>}
      <div className="messages">
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>{m.content}</div>
        ))}
        {loading && <div className="msg assistant">…</div>}
        <div ref={bottomRef} />
      </div>
      <form onSubmit={send}>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="How are you feeling?" />
        <button disabled={loading || !input.trim()}>Send</button>
      </form>
    </div>
  )
}
