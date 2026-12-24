import { useState, type FormEvent } from 'react'
import { ApiError, errorText, type Api, type ConsentVersion } from './api'
import { Icon } from './Icon'

type StepProps = { api: Api; refresh: () => void }

export function InvitePage({ api, refresh }: StepProps) {
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function accept(e: FormEvent) {
    e.preventDefault()
    if (busy || !code.trim()) return
    setBusy(true)
    setError('')
    try {
      await api('/invites/accept', 'POST', { code: code.trim() })
      refresh()
    } catch (err) {
      if (err instanceof ApiError && err.code === 'already_linked') refresh()
      else setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <form className="stack" onSubmit={accept}>
      <div>
        <h1>Enter invite code</h1>
        <p>Use the code your doctor shared with you to connect your account.</p>
      </div>
      <label>Invite code
        <input className="code" placeholder="AB12-CD34-EF56" autoCapitalize="characters" autoComplete="off"
          spellCheck={false} required value={code} onChange={e => setCode(e.target.value)} />
      </label>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy || !code.trim()}>{busy ? 'Checking…' : 'Continue'}<Icon name="arrow" /></button>
      <p>Don’t have a code? Ask your doctor for an invite.</p>
    </form>
  )
}

type ConsentProps = StepProps & { doctor: string; version: ConsentVersion; signOut: () => void }

export function ConsentPage({ api, refresh, doctor, version, signOut }: ConsentProps) {
  const [agreed, setAgreed] = useState(false)
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [outdated, setOutdated] = useState(false)
  const partial = Boolean(name.trim()) !== Boolean(phone.trim())

  async function consent(e: FormEvent) {
    e.preventDefault()
    if (!agreed || partial || busy || outdated) return
    setBusy(true)
    setError('')
    try {
      await api('/consent', 'POST', {
        version,
        ...(name.trim() && { emergency_contact: { name: name.trim(), phone: phone.trim() } }),
      })
      refresh()
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === 'not_linked') refresh()
        if (err.code === 'consent_text_outdated') {
          setAgreed(false)
          setOutdated(true)
        }
      }
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <form className="stack consent" onSubmit={consent}>
      <h1>Before you start</h1>
      <ul>
        <li>RAAHAT is an AI companion, not your psychologist.</li>
        <li>No one monitors this chat live.</li>
        <li>Your doctor, <strong>{doctor}</strong>, can read your full chat.</li>
      </ul>
      <fieldset>
        <legend>Emergency contact <span>(optional)</span></legend>
        <div className="contact">
          <label>Name<input autoComplete="off" value={name} onChange={e => setName(e.target.value)} /></label>
          <label>Phone<input type="tel" autoComplete="off" value={phone} onChange={e => setPhone(e.target.value)} /></label>
        </div>
        {partial && <p>Enter both a name and phone number, or leave both blank.</p>}
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {outdated ? <button type="button" onClick={() => location.reload()}>Reload consent</button> : <>
        <label className="agree">
          <input type="checkbox" required checked={agreed} onChange={e => setAgreed(e.target.checked)} />
          I understand and agree
        </label>
        <div className="actions">
          <button type="button" className="secondary" disabled={busy} onClick={signOut}>Not now</button>
          <button disabled={busy || !agreed || partial}>{busy ? 'Saving…' : 'Start chatting'}</button>
        </div>
      </>}
    </form>
  )
}
