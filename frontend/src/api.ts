import { createClient, type SupabaseClient } from '@supabase/supabase-js'

export type Contact = { name: string; phone: string }
export type Profile = {
  id: string
  full_name: string
  role: 'doctor' | 'patient'
  patient: null | {
    id: string
    display_name: string
    doctor_name: string
    has_consent: boolean
  }
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  content: string
  is_crisis: boolean
  created_at: string
}

export type ConsentVersion = string | number

export async function bootstrap(signal: AbortSignal) {
  const res = await fetch('/api/config', {
    signal: AbortSignal.any([signal, AbortSignal.timeout(20000)]),
    cache: 'no-store',
  })
  if (!res.ok) throw new Error()
  const { supabase_url, supabase_anon_key, consent_version } = await res.json()
  if (signal.aborted || consent_version == null) throw new Error()
  return {
    client: createClient(supabase_url, supabase_anon_key),
    version: consent_version as ConsentVersion,
  }
}

const errors: Record<string, string> = {
  invalid_invite: 'This code is incorrect, expired or already used. Check it or ask your doctor for a new code.',
  not_signed_in: 'Your session has expired. Please sign in again.',
  email_not_confirmed: 'Confirm your email using the link in your inbox, then sign in.',
  not_linked: 'You need an invite from your doctor to continue.',
  already_linked: 'Your account is already connected to a doctor.',
  consent_required: 'Please review the consent form before chatting.',
  consent_text_outdated: 'The consent text has changed. Reload to review it again.',
  not_a_doctor: 'This page is only available to doctors.',
  not_a_patient: 'This page is only available to patients.',
  patient_not_found: 'This patient is no longer available.',
  invite_already_used: 'The patient has already used this invite.',
  invalid_input: 'Check the details you entered and try again.',
  service_unavailable: 'The service is temporarily unavailable. Please try again.',
}

export class ApiError extends Error {
  code: string
  constructor(code: string) {
    super(errors[code] || 'The request failed. Please try again.')
    this.code = code
  }
}

export function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : 'Could not connect. Please try again.'
}

export type Api = ReturnType<typeof createApi>

export function createApi(client: SupabaseClient, userId: string, expire: () => void) {
  return async function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
    const { data: { session } } = await client.auth.getSession()
    if (!session || session.user.id !== userId) {
      if (!session) expire()
      throw new ApiError('not_signed_in')
    }
    const res = await fetch('/api' + path, {
      method,
      headers: {
        Authorization: 'Bearer ' + session.access_token,
        ...(body && { 'Content-Type': 'application/json' }),
      },
      body: JSON.stringify(body),
      cache: 'no-store',
      signal: AbortSignal.timeout(path === '/chat' ? 60000 : 20000),
    })
    if (res.status === 204) return undefined as T
    const data = await res.json().catch(() => null)
    if (res.status === 401) {
      expire()
      // A rejected token must not restore the signed-out account on reload.
      void client.auth.getSession().then(({ data }) => {
        if (data.session?.access_token === session.access_token) return client.auth.signOut({ scope: 'local' })
      })
    }
    // A crisis response takes priority even if the session expired during send.
    if (path === '/chat' && data?.is_crisis === true) return data
    if (!res.ok) {
      if (res.status === 401) throw new ApiError('not_signed_in')
      if (res.status === 422) throw new ApiError('invalid_input')
      throw new ApiError(typeof data?.detail === 'string' ? data.detail : 'service_unavailable')
    }
    if (data === null) throw new Error()
    return data
  }
}
