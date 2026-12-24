import { useEffect, useRef, useState } from 'react'
import bundledHelplines from './helplines.json'

type Message = { role: 'user' | 'assistant'; content: string }
type Helplines = typeof bundledHelplines

function CallLink({ number }: { number: string }) {
  return <a href={`tel:${number.replace(/\D/g, '')}`}>{number}</a>
}

function HelplineList({ data }: { data: Helplines }) {
  return (
    <ul className="helplines">
      {data.helplines.map((h) => (
        <li key={h.name}>
          <strong>{h.name}</strong>{' '}
          {h.numbers.map((n, i) => (
            <span key={n}>{i > 0 && ' or '}<CallLink number={n} /></span>
          ))}{' '}
          ({h.hours})
        </li>
      ))}
      <li><strong>Immediate danger</strong> <CallLink number={data.emergency} /></li>
    </ul>
  )
}

/** Shows **bold** as bold and turns known helpline numbers into call links. */
function RichText({ text, data }: { text: string; data: Helplines }) {
  const numbers = [...data.helplines.flatMap((h) => h.numbers), data.emergency]
  const pattern = new RegExp(`(\\*\\*.+?\\*\\*|(?<![\\d-])(?:${numbers.join('|')})(?![\\d-]))`)
  return text.split(pattern).map((part, i) => {
    if (i % 2 === 0) return part
    return part.startsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong> : <CallLink key={i} number={part} />
  })
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [showHelp, setShowHelp] = useState(false)
  const [helplines, setHelplines] = useState<Helplines>(bundledHelplines)
  const [notice, setNotice] = useState('')
  const dialogRef = useRef<HTMLDialogElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    fetch('/api/helplines')
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setHelplines)
      .catch(() => {}) // the bundled copy stays in place
    fetch('/api/history')
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d) => setMessages((current) => (current.length ? current : d.messages)))
      .catch(() => setNotice('Earlier messages could not be loaded.'))
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function send(e: React.FormEvent) {
    e.preventDefault()
    const text = input.trim()
    if (!text || loading) return
    setInput('')
    setNotice('')
    setLoading(true)
    setMessages((m) => [...m, { role: 'user', content: text }])
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      })
      if (!res.ok) throw new Error()
      const data = await res.json()
      // Stays visible until a new chat: a calmer next message does not mean the person is safe.
      if (data.is_crisis === true) setShowHelp(true)
      setMessages((m) => [...m, { role: 'assistant', content: data.response }])
    } catch {
      // The server could not check this message for risk, so show the helplines anyway.
      setShowHelp(true)
      setMessages((m) => [...m, {
        role: 'assistant',
        content: "I can't reply right now. If you need someone to talk to, the helplines above are available.",
      }])
    } finally {
      setLoading(false)
    }
  }

  async function deleteChat() {
    dialogRef.current?.close()
    try {
      const res = await fetch('/api/history', { method: 'DELETE' })
      if (!res.ok) throw new Error()
      setMessages([])
      setShowHelp(false)
      setNotice('')
    } catch {
      setNotice('Your chat could not be deleted. Please try again.')
    }
  }

  return (
    <div className="app">
      <header>
        <h1>RAAHAT · राहत</h1>
        <button onClick={() => dialogRef.current?.showModal()} disabled={loading || !messages.length}>New Chat</button>
      </header>
      {showHelp && (
        <section className="banner" role="alert">
          <strong>Please talk to someone now. Tap a number to call.</strong>
          <HelplineList data={helplines} />
        </section>
      )}
      {notice && <div className="notice" role="status">{notice}</div>}
      <div className="messages" aria-live="polite">
        {!messages.length && !loading && (
          <section className="welcome">
            <h2>Hi, I'm here to listen.</h2>
            <p>Talk to me about how you're feeling, in English, Hindi or Hinglish.</p>
            <p>I'm an AI companion, not a doctor, and no one is monitoring this chat live. If you need urgent support:</p>
            <HelplineList data={helplines} />
          </section>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.role === 'assistant' ? <RichText text={m.content} data={helplines} /> : m.content}
          </div>
        ))}
        {loading && <div className="msg assistant" aria-label="RAAHAT is replying">…</div>}
        <div ref={bottomRef} />
      </div>
      <form onSubmit={send}>
        <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={2000}
          aria-label="Your message" placeholder="How are you feeling?" />
        <button disabled={loading || !input.trim()}>Send</button>
      </form>
      <dialog ref={dialogRef} aria-labelledby="delete-title">
        <h2 id="delete-title">Delete this chat?</h2>
        <p>Starting a new chat permanently deletes the current messages.</p>
        <div className="actions">
          <button className="secondary" autoFocus onClick={() => dialogRef.current?.close()}>Keep chat</button>
          <button onClick={deleteChat}>Delete and start new</button>
        </div>
      </dialog>
    </div>
  )
}
