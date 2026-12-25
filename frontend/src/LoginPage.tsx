import { useState, type FormEvent } from 'react'
import type { SupabaseClient } from '@supabase/supabase-js'
import { Icon } from './Icon'

export default function LoginPage({ client, notice }: { client: SupabaseClient; notice: string }) {
  const [signup, setSignup] = useState(false)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState(notice)

  function switchMode() {
    setSignup(!signup)
    setPassword('')
    setVisible(false)
    setError('')
    setInfo('')
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    setInfo('')
    try {
      const credentials = { email: email.trim(), password }
      const { data, error } = signup
        ? await client.auth.signUp({ ...credentials, options: { data: { full_name: name.trim() } } })
        : await client.auth.signInWithPassword(credentials)
      if (error) {
        setError(error.code === 'email_not_confirmed'
          ? 'Check your inbox and confirm your email before signing in.'
          : error.message)
      } else if (!data.session) {
        switchMode()
        setInfo('Check your inbox for a confirmation link, then sign in.')
      }
    } catch {
      setError('Could not connect. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="stack" onSubmit={submit}>
      <div>
        <h1>{signup ? 'Create an account' : 'Welcome back'}</h1>
        <p>{signup ? 'Use your name and email to get started.' : 'Sign in to your RAAHAT account.'}</p>
      </div>
      {info && <p className="notice" role="status">{info}</p>}
      {signup && <label>Full name
        <span className="field"><Icon name="person" />
          <input autoComplete="name" placeholder="Your full name" required value={name} onChange={e => setName(e.target.value)} />
        </span>
      </label>}
      <label>Email address
        <span className="field"><Icon name="mail" />
          <input type="email" autoComplete="email" placeholder="you@example.com" required value={email} onChange={e => setEmail(e.target.value)} />
        </span>
      </label>
      <label htmlFor="password">Password
        <span className="field"><Icon name="lock" />
          <input id="password" type={visible ? 'text' : 'password'} required value={password}
            placeholder={signup ? 'Choose a password' : 'Enter your password'}
            autoComplete={signup ? 'new-password' : 'current-password'} onChange={e => setPassword(e.target.value)} />
          <button type="button" aria-label={visible ? 'Hide password' : 'Show password'} className="plain"
            onClick={() => setVisible(!visible)}><Icon name={visible ? 'hide' : 'eye'} /></button>
        </span>
      </label>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy || (signup && !name.trim())}>
        {busy ? 'Please wait…' : signup ? 'Create account' : 'Sign in'}<Icon name="arrow" />
      </button>
      <p className="switch">{signup ? 'Already have an account?' : 'New to RAAHAT?'}{' '}
        <button type="button" className="plain" onClick={switchMode} disabled={busy}>{signup ? 'Sign in' : 'Sign up'}</button>
      </p>
    </form>
  )
}
