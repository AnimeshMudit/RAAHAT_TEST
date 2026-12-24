import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, errorText, type Api, type Contact, type Message } from './api'
import { Icon } from './Icon'

const statusLabels = {
  invited: 'Invited',
  awaiting_consent: 'Awaiting consent',
  active: 'Active',
}

type Patient = {
  id: string
  display_name: string
  status: keyof typeof statusLabels
  created_at: string
  invite_expires_at: string | null
}
type Invite = { patient_id: string; invite_code: string; expires_at: string }
type Details = Patient & { emergency_contact: Contact | null }

function date(value: string) {
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function Status({ patient }: { patient: Patient }) {
  return <span className={'status ' + patient.status}>{statusLabels[patient.status]}</span>
}

function InviteDialog({ api, close, created }: { api: Api; close: () => void; created: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [name, setName] = useState('')
  const [invite, setInvite] = useState<Invite>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)

  useEffect(() => { dialog.current?.showModal() }, [])

  async function create(e: FormEvent) {
    e.preventDefault()
    if (busy || !name.trim()) return
    setError('')
    setBusy(true)
    try {
      setInvite(await api<Invite>('/doctor/patients', 'POST', { display_name: name.trim() }))
      created()
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    if (!invite) return
    try {
      await navigator.clipboard.writeText(invite.invite_code)
      setCopied(true)
      setError('')
    } catch {
      setError('Select and copy the code above manually.')
    }
  }

  return (
    <dialog ref={dialog} onCancel={e => busy ? e.preventDefault() : close()} aria-labelledby="invite-title">
      {invite ? <div className="stack">
        <h2 id="invite-title">Invite for {name}</h2>
        <p>Copy this code now. It’s shown only once. Share it privately with your patient.</p>
        <strong className="code invite-code">{invite.invite_code}</strong>
        <p>Valid for 7 days. Expires {date(invite.expires_at)}.</p>
        {error && <p role="alert">{error}</p>}
        <div className="actions">
          <button className="secondary" onClick={close}>Done</button>
          <button onClick={copy}><Icon name="copy" />{copied ? 'Copied' : 'Copy code'}</button>
        </div>
      </div> : <form className="stack" onSubmit={create}>
        <h2 id="invite-title">Invite a patient</h2>
        <label>Patient name<input required autoComplete="off" value={name} onChange={e => setName(e.target.value)} /></label>
        {error && <p role="alert">{error}</p>}
        <div className="actions">
          <button type="button" disabled={busy} className="secondary" onClick={close}>Cancel</button>
          <button disabled={!name.trim() || busy}>{busy ? 'Creating…' : 'Create invite'}</button>
        </div>
      </form>}
    </dialog>
  )
}

export default function Doctor({ api, name }: { api: Api; name: string }) {
  const [selected, setSelected] = useState<string>()
  const [patients, setPatients] = useState<Patient[]>()
  const [inviting, setInviting] = useState(false)
  const [cancel, setCancel] = useState<Patient>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const dialog = useRef<HTMLDialogElement>(null)
  const refresh = () => setRevision(v => v + 1)

  useEffect(() => {
    if (selected) return
    let active = true
    api<{ patients: Patient[] }>('/doctor/patients').then(data => {
      if (active) setPatients(data.patients)
    }).catch(err => { if (active) setError(errorText(err)) })
    return () => { active = false }
  }, [api, selected, revision])

  async function cancelInvite() {
    if (!cancel || busy) return
    setBusy(true)
    setError('')
    try {
      await api('/doctor/patients/' + encodeURIComponent(cancel.id), 'DELETE')
      setPatients(list => list?.filter(patient => patient.id !== cancel.id))
    } catch (err) {
      setError(errorText(err))
      if (err instanceof ApiError && ['invite_already_used', 'patient_not_found'].includes(err.code)) refresh()
    } finally {
      dialog.current?.close()
      setBusy(false)
      setCancel(undefined)
    }
  }

  if (selected) return <PatientPage id={selected} api={api} back={() => setSelected(undefined)} />
  return (
    <main className="dashboard">
      <div className="row section-head">
        <div><p>{name}</p><h1>Patients</h1></div>
        <button onClick={() => setInviting(true)}><Icon name="plus" />Invite</button>
      </div>
      {error && <p className="notice" role="alert">{error}{' '}
        <button className="plain" onClick={() => { setError(''); refresh() }}>Refresh</button>
      </p>}
      {!patients && !error && <p role="status">Loading patients…</p>}
      {patients && <section className="sheet">
        {!patients.length && <p>No patients yet. Create an invite to connect with your first patient.</p>}
        {patients.map(patient => (
          <div className="patient" key={patient.id}>
            <button className="plain patient-name" onClick={() => setSelected(patient.id)}>
              <span className="initial">{patient.display_name.charAt(0)}</span>
              {patient.display_name}<Icon name="arrow" />
            </button>
            <Status patient={patient} />
            {patient.status === 'invited' && <>
              <small>{patient.invite_expires_at && 'Expires ' + date(patient.invite_expires_at)}</small>
              <button className="plain cancel" onClick={() => {
                setCancel(patient)
                dialog.current?.showModal()
              }}>Cancel invite</button>
            </>}
          </div>
        ))}
      </section>}
      {inviting && <InviteDialog api={api} close={() => setInviting(false)} created={() => { setError(''); refresh() }} />}
      <dialog ref={dialog} onCancel={e => busy && e.preventDefault()} aria-labelledby="cancel-title">
        <h2 id="cancel-title">Cancel invite for {cancel?.display_name}?</h2>
        <p>This code will stop working. You can create a new invite later.</p>
        <div className="actions">
          <button autoFocus disabled={busy} className="secondary" onClick={() => dialog.current?.close()}>Keep invite</button>
          <button disabled={busy} className="danger" onClick={cancelInvite}>{busy ? 'Cancelling…' : 'Cancel invite'}</button>
        </div>
      </dialog>
    </main>
  )
}

function PatientPage({ api, id, back }: { api: Api; id: string; back: () => void }) {
  const [patient, setPatient] = useState<Details>()
  const [error, setError] = useState('')
  const path = '/doctor/patients/' + encodeURIComponent(id)
  useEffect(() => {
    let active = true
    api<Details>(path).then(data => { if (active) setPatient(data) })
      .catch(err => { if (active) setError(errorText(err)) })
    return () => { active = false }
  }, [path, api])

  return (
    <main className="dashboard">
      <button className="plain" onClick={back}><Icon name="back" />All patients</button>
      {error && <p role="alert">{error}</p>}
      {!patient && !error && <p role="status">Loading patient…</p>}
      {patient && <>
        <div className="row section-head"><h1>{patient.display_name}</h1><Status patient={patient} /></div>
        <dl className="sheet details">
          <div><dt>Added</dt><dd>{date(patient.created_at)}</dd></div>
          {patient.status === 'invited' && patient.invite_expires_at &&
            <div><dt>Invite expires</dt><dd>{date(patient.invite_expires_at)}</dd></div>}
          <div><dt>Emergency contact</dt><dd>{patient.emergency_contact
            ? patient.emergency_contact.name + ' · ' + patient.emergency_contact.phone
            : 'None provided'}</dd></div>
        </dl>
        <h2>Full chat</h2>
        {patient.status === 'active'
          ? <Transcript api={api} path={path} name={patient.display_name} />
          : <p>Chat becomes available after the patient accepts the invite and gives consent.</p>}
      </>}
    </main>
  )
}

function Transcript({ api, path, name }: { api: Api; path: string; name: string }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [older, setOlder] = useState(true)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState<{ before?: string }>({})

  useEffect(() => {
    let active = true
    const query = new URLSearchParams({ limit: '50' })
    if (page.before) query.set('before', page.before)
    api<{ messages: Message[] }>(path + '/messages?' + query).then(({ messages }) => {
      if (!active) return
      setMessages(current => [...messages, ...current])
      setOlder(messages.length === 50)
    }).catch(err => {
      if (active) setError(errorText(err))
    }).finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [api, path, page])

  return (
    <section className="sheet messages transcript">
      {error && <p role="alert">{error}</p>}
      {busy ? <p role="status">Loading messages…</p> : older ?
        <button className="secondary" onClick={() => {
          setError('')
          setBusy(true)
          setPage({ before: messages[0]?.id })
        }}>{error ? 'Try again' : 'Load older messages'}</button>
        : !messages.length && <p>No messages yet.</p>}
      {messages.map(message => (
        <div key={message.id} className={'msg ' + message.role}>
          <small>{message.role === 'user' ? name : 'RAAHAT'} · {date(message.created_at)}
            {message.is_crisis && ' · Crisis'}</small>
          {message.content}
        </div>
      ))}
    </section>
  )
}
