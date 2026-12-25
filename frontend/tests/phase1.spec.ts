import { expect, test, type Page } from '@playwright/test'
import { preview, type PreviewServer } from 'vite'

let server: PreviewServer
test.beforeAll(async () => {
  server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
})
test.afterAll(async () => { await server?.close() })

const account = { id: 'user-id', email: 'demo@example.com', user_metadata: {}, app_metadata: {} }
const profile = { id: 'profile-id', full_name: 'Aarav', role: 'patient', patient: null }
const patient = { id: 'pat-id', doctor_name: 'Dr. Meera', display_name: 'Aarav', has_consent: true }
const signedIn = { ...profile, patient }
const timestamp = '2026-12-24T08:30:00Z'
const session = { access_token: 'test-token', refresh_token: 'test-refresh', expires_in: 3600, user: account, token_type: 'bearer' }

type Handler = (url: string, method: string, data: unknown) => { status?: number; json: unknown }
async function mock(page: Page, handle: Handler) {
  await page.route('https://auth.example.com/auth/v1/**', async route => {
    const { pathname } = new URL(route.request().url())
    if (pathname.endsWith('/signup')) {
      expect(route.request().postDataJSON().data).toEqual({ full_name: 'Aarav' })
      return route.fulfill({ json: account })
    }
    if (pathname.endsWith('/logout')) return route.fulfill({ status: 204 })
    await route.fulfill({ json: session })
  })
  await page.route('**/api/**', async route => {
    const req = route.request()
    const url = new URL(req.url())
    if (url.pathname === '/api/config') {
      return route.fulfill({ json: {
        supabase_url: 'https://auth.example.com', supabase_anon_key: 'test-key', consent_version: 'v3',
      } })
    }
    expect(req.headers().authorization).toBe('Bearer test-token')
    if (url.pathname === '/api/helplines') return route.abort()
    await route.fulfill(handle(url.pathname.slice(4) + url.search, req.method(), req.postDataJSON()))
  })
  await page.goto(server.resolvedUrls!.local[0])
}

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
}
async function capture(page: Page, name: string) {
  if (process.env.CAPTURE) await page.screenshot({ path: 'node_modules/.screens/' + name + '.png' })
}
async function login(page: Page) {
  await page.getByLabel('Email address').fill(account.email)
  await page.locator('#password').fill('fake-password')
  await button(page, 'Sign in').click()
}
async function send(page: Page, message: string) {
  await page.getByLabel('Your message').fill(message)
  await button(page, 'Send').click()
}

test('bundled help stays available if configuration fails', async ({ page }) => {
  await page.route('**/api/config', route => route.abort())
  await page.goto(server.resolvedUrls!.local[0])
  await expect(button(page, 'Try again')).toBeVisible()
  await button(page, 'Get help now').click()
  await expect(page.locator('dialog a[href="tel:14416"]')).toBeInViewport()
})

test('a dropped chat request pins help and a restored session reloads history', async ({ page }) => {
  await mock(page, url => url === '/me' ? { json: signedIn } : { json: { messages: [] } })
  await page.route('**/api/chat', route => route.abort())
  await login(page)
  await send(page, 'hello')
  await expect(page.locator('.banner a[href="tel:14416"]')).toBeInViewport()
  await page.route('**/api/history', route => route.fulfill({ json: {
    messages: [{ role: 'assistant', content: 'Previous reply', is_crisis: true }],
  } }))
  await page.reload()
  await expect(page.getByText('Previous reply')).toBeVisible()
  await expect(page.locator('.banner a[href="tel:14416"]')).toBeInViewport()
})

test('sign up, confirm email, accept invite, consent and open chat', async ({ page }) => {
  let linked = false
  let consent = false
  await mock(page, (url, method, data) => {
    if (url === '/me') return { json: { ...profile, patient: linked ? { ...patient, has_consent: consent } : null } }
    if (url === '/invites/accept') {
      expect(method).toBe('POST')
      if (!linked && (data as { code: string }).code === 'bad') return { status: 400, json: { detail: 'invalid_invite' } }
      expect(data).toEqual({ code: 'ab12cd34ef56' })
      linked = true
      return { json: { patient_id: patient.id } }
    }
    if (url === '/consent') {
      expect(method).toBe('POST')
      expect(data).toEqual({ version: 'v3', emergency_contact: { name: 'Sana', phone: '0000' } })
      consent = true
      return { json: { status: 'saved' } }
    }
    expect(url).toBe('/history')
    return { json: { messages: [] } }
  })
  await expect(button(page, 'Sign in')).toBeVisible()
  await fits(page)
  await capture(page, 'mobile')
  await page.setViewportSize({ width: 1280, height: 800 })
  await capture(page, 'login')
  await page.setViewportSize({ width: 375, height: 812 })
  await button(page, 'Get help now').click()
  await expect(page.locator('dialog a[href="tel:112"]')).toBeVisible()
  await button(page, 'Close').click()
  await button(page, 'Sign up').click()
  await page.getByLabel('Full name').fill('Aarav')
  await page.getByLabel('Email address').fill(account.email)
  await page.locator('#password').fill('fake-password')
  await button(page, 'Create account').click()
  await expect(page.getByText(/confirmation link/)).toBeVisible()
  await login(page)
  await page.getByLabel('Invite code').fill('bad')
  await button(page, 'Continue').click()
  await expect(page.getByText(/incorrect, expired/)).toBeVisible()
  await page.getByLabel('Invite code').fill('ab12cd34ef56')
  await button(page, 'Continue').click()
  await expect(page.getByText(/can read your full chat/)).toBeVisible()
  await expect(button(page, 'Get help now')).toBeInViewport()
  await expect(button(page, 'Start chatting')).toBeDisabled()
  await capture(page, 'consent')
  await page.getByRole('checkbox').check()
  await page.getByLabel('Name', { exact: true }).fill('Sana')
  await expect(button(page, 'Start chatting')).toBeDisabled()
  await page.getByLabel('Phone').fill('0000')
  await fits(page)
  await button(page, 'Start chatting').click()
  await expect(page.getByText(/here to listen/)).toBeVisible()
  await capture(page, 'chat')
  await button(page, 'Sign out').click()
  await expect(button(page, 'Sign in')).toBeVisible()
})

test('history, crisis, failure fallback, deletion and expired session', async ({ page }) => {
  let cleared = false
  await mock(page, (url, method, data) => {
    if (url === '/me') return { json: signedIn }
    if (url === '/history') {
      if (method === 'DELETE') {
        cleared = true
        return { json: { status: 'cleared' } }
      }
      return { json: { messages: [{ role: 'user', content: 'Earlier' }] } }
    }
    expect(url).toBe('/chat')
    expect(method).toBe('POST')
    const { message } = data as { message: string }
    if (message === 'expired') return { status: 401, json: { detail: 'not_signed_in' } }
    if (message === 'fail') return { status: 503, json: { detail: 'service_unavailable' } }
    return { json: { response: 'Reply to ' + message, is_crisis: message === 'urgent' } }
  })
  await login(page)
  await expect(page.getByText('Earlier')).toBeVisible()
  await send(page, 'urgent')
  await expect(page.getByText('Reply to urgent')).toBeVisible()
  await send(page, 'hello')
  await expect(page.getByText('Reply to hello')).toBeVisible()
  await expect(page.locator('.banner a[href="tel:14416"]')).toBeInViewport()
  await expect(button(page, 'Send')).toBeInViewport()
  await capture(page, 'pinned')
  await fits(page)
  await button(page, 'New chat').click()
  await button(page, 'Keep chat').click()
  expect(cleared).toBe(false)
  await button(page, 'New chat').click()
  await button(page, 'Delete and start new').click()
  await expect(page.locator('.banner')).toHaveCount(0)
  expect(cleared).toBe(true)
  await send(page, 'fail')
  await expect(page.locator('.banner a[href="tel:14416"]')).toBeVisible()
  await send(page, 'expired')
  await expect(button(page, 'Sign in')).toBeVisible()
  await expect(page.locator('.banner a[href="tel:14416"]')).toBeInViewport()
  await expect(page.getByText('Earlier')).toHaveCount(0)
})

test('expired login cannot discard a crisis response', async ({ page }) => {
  await mock(page, url => {
    if (url === '/me') return { json: signedIn }
    if (url === '/history') return { json: { messages: [] } }
    return { status: 401, json: { is_crisis: true, response: 'Please call 14416 now' } }
  })
  await login(page)
  await send(page, 'urgent')
  await expect(button(page, 'Sign in')).toBeVisible()
  await expect(page.locator('.banner')).toContainText('Please call 14416 now')
  await expect(page.locator('.banner a[href="tel:14416"]')).toBeVisible()
})

test('consent without contact handles an outdated version and requires review', async ({ page }) => {
  await mock(page, (url, _method, data) => {
    if (url === '/me') return { json: { ...profile, patient: { ...patient, has_consent: false } } }
    expect(data).toEqual({ version: 'v3' })
    return { status: 409, json: { detail: 'consent_text_outdated' } }
  })
  await login(page)
  await page.getByRole('checkbox').check()
  await button(page, 'Start chatting').click()
  await button(page, 'Reload consent').click()
  await expect(button(page, 'Start chatting')).toBeDisabled()
  await button(page, 'Not now').click()
  await expect(button(page, 'Sign in')).toBeVisible()
})

test('doctor creates, copies, cancels, handles a used invite and reads older messages', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  const entry = { ...patient, status: 'active', created_at: timestamp, invite_expires_at: null }
  const invite = { ...entry, display_name: 'Sana', id: 'invite', status: 'invited', invite_expires_at: timestamp }
  const waiting = { ...invite, display_name: 'A very long patient name for narrow screens', id: 'waiting' }
  let patients = [entry, waiting]
  let deletes = 0
  await mock(page, (url, method, data) => {
    if (url === '/me') return { json: { ...profile, role: 'doctor', full_name: 'Dr. Meera' } }
    if (url === '/doctor/patients') {
      if (method === 'GET') return { json: { patients } }
      expect(data).toEqual({ display_name: 'Sana' })
      patients = [...patients, invite]
      return { json: { patient_id: invite.id, invite_code: 'AB12-CD34-EF56', expires_at: timestamp } }
    }
    if (method === 'DELETE') {
      deletes++
      if (url.endsWith('/waiting')) {
        waiting.status = 'awaiting_consent'
        return { status: 409, json: { detail: 'invite_already_used' } }
      }
      expect(url).toBe('/doctor/patients/invite')
      patients = patients.filter(p => p.id !== invite.id)
      return { status: 204, json: null }
    }
    if (url === '/doctor/patients/pat-id') return { json: { ...entry, emergency_contact: { name: 'Test', phone: '0000' } } }
    expect(url).toMatch(/^\/doctor\/patients\/pat-id\/messages\?limit=50(&before=1)?$/)
    const older = url.endsWith('before=1')
    return { json: { messages: Array.from({ length: older ? 1 : 50 }, (_, i) => ({
      id: String(older ? 0 : i + 1), content: 'Line ' + (older ? 0 : i + 1), created_at: timestamp, role: 'user',
    })) } }
  })
  await login(page)
  await button(page, 'Invite').click()
  await page.getByLabel('Patient name').fill('Sana')
  await button(page, 'Create invite').click()
  await button(page, 'Copy code').click()
  await expect(button(page, 'Copied')).toBeVisible()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('AB12-CD34-EF56')
  await button(page, 'Done').click()
  await expect(page.getByText('AB12-CD34-EF56')).toHaveCount(0)
  await button(page, 'Cancel invite').first().click()
  await button(page, 'Keep invite').click()
  expect(deletes).toBe(0)
  await button(page, 'Cancel invite').first().click()
  await page.getByRole('dialog').getByText('Cancel invite', { exact: true }).click()
  await expect(page.getByText('Awaiting consent')).toBeVisible()
  await fits(page)
  await capture(page, 'doctor')
  await button(page, 'Cancel invite').click()
  await page.getByRole('dialog').getByText('Cancel invite', { exact: true }).click()
  await expect(page.getByText('Sana', { exact: false })).toHaveCount(0)
  await page.getByRole('button', { name: /Aarav/ }).click()
  await expect(page.getByText(/Test · 0000/)).toBeVisible()
  await button(page, 'Load older messages').click()
  await expect(page.locator('.msg')).toHaveCount(51)
  await expect(page.locator('.msg').first()).toContainText('Line 0')
  await expect(page.locator('.msg').last()).toContainText('Line 50')
  await fits(page)
  await button(page, 'All patients').click()
  await expect(page.getByRole('heading', { name: 'Patients' })).toBeVisible()
})
