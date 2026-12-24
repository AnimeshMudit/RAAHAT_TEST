import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ApiError, bootstrap, createApi, errorText, type Api, type Profile } from './api'
import bundled from './helplines.json'
import { HelplineList, RichText } from './Help'
import { Icon } from './Icon'
import LoginPage from './LoginPage'
import { ConsentPage, InvitePage } from './Onboarding'
import Chat from './Chat'
import Doctor from './Doctor'

function Panel({ children }: { children: ReactNode }) {
  return (
    <main className="panel-wrap">
      <div className="panel">
        <div className="lake" aria-hidden="true" />
        <section className="panel-content">{children}</section>
      </div>
    </main>
  )
}

export default function App() {
  const [config, setConfig] = useState<Awaited<ReturnType<typeof bootstrap>>>()
  const [user, setUser] = useState<string | null>()
  const [profile, setProfile] = useState<{ api: Api; value: Profile }>()
  const [revision, setRevision] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [help, setHelp] = useState<boolean | string>(false)
  const [helplines, setHelplines] = useState(bundled)
  const dialog = useRef<HTMLDialogElement>(null)
  const client = config?.client

  useEffect(() => {
    const controller = new AbortController()
    bootstrap(controller.signal).then(setConfig).catch(() => {
      if (!controller.signal.aborted) setError('We couldn’t connect to RAAHAT. Please try again.')
    })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!client) return
    const { data } = client.auth.onAuthStateChange((_event, session) => {
      // Leave async auth calls to the effect below, outside Supabase's session lock.
      setUser(session?.user.id ?? null)
      if (!session) {
        setProfile(undefined)
        setError('')
      }
    })
    return () => data.subscription.unsubscribe()
  }, [client])

  const refresh = useCallback(() => {
    setProfile(undefined)
    setError('')
    setRevision(value => value + 1)
  }, [])

  const api = useMemo(() => client && user ? createApi(client, user, () => {
    setUser(current => current === user ? null : current)
    setNotice('Your session has expired. Please sign in again.')
  }) : null, [client, user])

  useEffect(() => {
    if (!api) return
    let active = true
    api<Profile>('/me').then(data => {
      if (!active) return
      setProfile({ api, value: data })
      setNotice('')
      setError('')
      if (data.role !== 'patient') return
      api<typeof bundled>('/helplines').then(lines => {
        if (active && lines.helplines?.length && lines.emergency) setHelplines(lines)
      }).catch(() => {}) // The bundled numbers work even when the service is down.
    }).catch(err => {
      if (!active) return
      if (err instanceof ApiError && err.code === 'email_not_confirmed') {
        setNotice(err.message)
        setUser(null)
      } else setError(errorText(err))
    })
    return () => { active = false }
  }, [api, revision])

  async function signOut() {
    if (!client) return
    setHelp(false)
    setNotice('')
    const { error } = await client.auth.signOut({ scope: 'local' })
    if (error) setError('Could not sign out. Please try again.')
  }

  // Never render one account's profile while a different account is loading.
  const me = profile?.api === api ? profile.value : undefined
  const doctor = me?.role === 'doctor'
  const chat = me?.role === 'patient' && me.patient?.has_consent

  function screen() {
    if (config && user === null) return <Panel><LoginPage client={config.client} notice={notice} /></Panel>
    if (error) return <Panel>
      <div className="stack">
        <h1>Connection problem</h1>
        <p role="alert">{error}</p>
        <button onClick={config ? refresh : () => location.reload()}>Try again</button>
      </div>
    </Panel>
    if (!config || !api || !me) return <main className="loading" role="status">Connecting to RAAHAT…</main>
    if (doctor) return <Doctor key={me.id} api={api} name={me.full_name} />
    if (!me.patient) return <Panel><InvitePage api={api} refresh={refresh} /></Panel>
    if (!chat) return <Panel><ConsentPage api={api} refresh={refresh} signOut={signOut}
      doctor={me.patient.doctor_name} version={config.version} /></Panel>
    return <Chat key={me.patient.id} api={api} refresh={refresh} doctor={me.patient.doctor_name}
      helplines={helplines} pinHelp={setHelp} />
  }

  return (
    <div className={chat ? 'app chatting' : 'app'}>
      <header>
        <div className="row topbar">
          <div className="brand"><img alt="" src={import.meta.env.BASE_URL + 'favicon.svg'} />
            RAAHAT <span lang="hi">राहत</span>
          </div>
          <div className="actions">
            {!doctor && <button className="help" onClick={() => dialog.current?.showModal()}>
              <Icon name="phone" />Get help now
            </button>}
            {user && <button className="plain logout" onClick={signOut} aria-label="Sign out" title="Sign out">
              <Icon name="logout" /><span>Sign out</span>
            </button>}
          </div>
        </div>
      </header>
      {help && !doctor && <section className="banner" role="alert">
        {typeof help === 'string' && !chat
          ? <div className="crisis"><RichText text={help} data={helplines} /></div>
          : <><strong>Please reach out now. No one monitors this chat live.</strong>
            <HelplineList data={helplines} /></>}
      </section>}
      {screen()}
      <dialog ref={dialog} aria-labelledby="help-title">
        <h2 id="help-title">Get help now</h2>
        <p>No one monitors this chat live. Tap a number to call.</p>
        <HelplineList data={helplines} />
        <button className="secondary" onClick={() => dialog.current?.close()}>Close</button>
      </dialog>
    </div>
  )
}
