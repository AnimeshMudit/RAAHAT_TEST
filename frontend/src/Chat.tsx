import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, type Api, type Message } from './api'
import { RichText, type Helplines } from './Help'
import { Icon } from './Icon'

type Bubble = Pick<Message, 'role' | 'content'>
type ChatProps = {
  api: Api
  doctor: string
  helplines: Helplines
  pinHelp: (visible: boolean | string) => void
  refresh: () => void
}

export default function Chat({ api, doctor, helplines, pinHelp, refresh }: ChatProps) {
  const [messages, setMessages] = useState<Bubble[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [pendingHistory, setPendingHistory] = useState(true)
  const [notice, setNotice] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)
  const log = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let active = true
    api<{ messages: Message[] }>('/history').then(({ messages }) => {
      if (!active) return
      if (messages.some(message => message.is_crisis)) pinHelp(true)
      setMessages(current => [...messages, ...current])
    }).catch(err => {
      if (!active) return
      if (err instanceof ApiError && ['not_linked', 'consent_required'].includes(err.code)) refresh()
      else setNotice('Earlier messages could not be loaded.')
    }).finally(() => {
      if (active) setPendingHistory(false)
    })
    return () => { active = false }
  }, [api, pinHelp, refresh])

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight
  }, [messages, sending])

  async function send(e: FormEvent) {
    e.preventDefault()
    const message = input.trim()
    if (!message || sending || deleting) return
    setInput('')
    setSending(true)
    setMessages(current => [...current, { role: 'user', content: message }])
    try {
      const data = await api<{ response: string; is_crisis: boolean }>('/chat', 'POST', { message })
      if (typeof data.response !== 'string' || !data.response.trim() || typeof data.is_crisis !== 'boolean') {
        throw new Error()
      }
      // A calmer follow-up does not mean the person is safe.
      if (data.is_crisis) pinHelp(data.response)
      setMessages(current => [...current, { role: 'assistant', content: data.response }])
    } catch (err) {
      pinHelp(true)
      if (err instanceof ApiError && ['not_linked', 'consent_required'].includes(err.code)) refresh()
      setMessages(current => [...current, {
        role: 'assistant',
        content: 'I can’t reply right now. If you need someone to talk to, the helplines above are available.',
      }])
    } finally {
      setSending(false)
    }
  }

  async function clear() {
    dialog.current?.close()
    setDeleting(true)
    try {
      await api('/history', 'DELETE')
      setMessages([])
      setInput('')
      pinHelp(false)
      setNotice('')
    } catch {
      setNotice('Your chat could not be deleted. Please try again.')
    } finally {
      setDeleting(false)
    }
  }

  return (
    <main className="chat">
      <div className="row chat-head">
        <span>Shared with <strong>{doctor}</strong></span>
        <button className="secondary" onClick={() => dialog.current?.showModal()}
          disabled={sending || deleting || pendingHistory || !messages.length}><Icon name="plus" />New chat</button>
      </div>
      {notice && <p className="notice" role="status">{notice}</p>}
      <div className="messages" role="log" aria-label="Chat messages" ref={log}>
        {!messages.length && (pendingHistory ? <p>Loading messages…</p> :
          <section className="welcome">
            <img src={import.meta.env.BASE_URL + 'lake.svg'} alt="" />
            <h1>Hi, I’m here to listen.</h1>
            <p>Tell me how you’re feeling in English, Hindi or Hinglish.</p>
          </section>)}
        {messages.map((message, i) => (
          <div key={i} className={'msg ' + message.role}>
            {message.role === 'assistant' ? <RichText text={message.content} data={helplines} /> : message.content}
          </div>
        ))}
        {sending && <div className="msg assistant" aria-label="RAAHAT is replying">…</div>}
      </div>
      <form className="compose" onSubmit={send}>
        <input value={input} onChange={e => setInput(e.target.value)} maxLength={2000}
          disabled={deleting} aria-label="Your message" placeholder="How are you feeling?" />
        <button aria-label="Send" disabled={sending || deleting || !input.trim()}><Icon name="send" /></button>
      </form>
      <p className="disclaimer">RAAHAT is an AI. No one monitors this chat live.</p>
      <dialog ref={dialog} aria-labelledby="delete-title">
        <h2 id="delete-title">Delete this chat?</h2>
        <p>Starting a new chat permanently deletes these messages for you and your doctor.</p>
        <div className="actions">
          <button className="secondary" autoFocus onClick={() => dialog.current?.close()}>Keep chat</button>
          <button className="danger" onClick={clear}>Delete and start new</button>
        </div>
      </dialog>
    </main>
  )
}
