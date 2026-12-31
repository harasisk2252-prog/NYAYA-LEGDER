import { useMemo, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import {
  Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

type Session = { token: string; user: { id: string; full_name: string }; organization: { id: string; name: string } }
type Customer = { id: string; name: string; gstin?: string | null }
type Invoice = {
  id: string; customer_id: string; customer_name: string; invoice_number: string; issue_date: string
  due_date: string; total_amount: string; paid_amount: string; outstanding_amount: string
  currency: string; status: string
}
type Payment = {
  id: string; customer_id: string; customer_name: string; received_date: string; amount: string
  allocated_amount: string; unapplied_amount: string; reference?: string | null; status?: string
}
type Org = { id: string; name: string; currency: string; role: string }
type TrialBalance = { total_debits: string; total_credits: string; balanced: boolean }

const API = import.meta.env.VITE_API_URL ?? ''
const wholeRupees = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 })
function toPaise(value: string | number): bigint {
  const match = String(value).trim().match(/^(-?)(\d+)(?:\.(\d{1,2}))?$/)
  if (!match) return 0n
  const paise = BigInt(match[2]) * 100n + BigInt((match[3] ?? '').padEnd(2, '0') || '0')
  return match[1] ? -paise : paise
}
function money(value: string | number): string {
  return moneyPaise(toPaise(value))
}
function moneyPaise(value: bigint): string {
  const absolute = value < 0n ? -value : value
  const rupees = wholeRupees.format(absolute / 100n)
  const paisa = absolute % 100n
  return `${value < 0n ? '−' : ''}₹${rupees}${paisa ? `.${String(paisa).padStart(2, '0')}` : ''}`
}
const dateLabel = (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

async function api<T>(path: string, token?: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: {
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Request failed. Check the API connection.' }))
    throw new Error(Array.isArray(error.detail) ? error.detail.map((item: { msg: string }) => item.msg).join('; ') : String(error.detail ?? 'Request failed'))
  }
  return response.json() as Promise<T>
}

const authSchema = z.object({
  email: z.string().email('Enter a valid email'),
  full_name: z.string().optional(),
  password: z.string().min(1, 'Enter your password'),
  organization_name: z.string().optional(),
})
type AuthForm = z.infer<typeof authSchema>

function AuthScreen({ onSession }: { onSession: (session: Session) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('register')
  const [error, setError] = useState('')
  const form = useForm<AuthForm>({ resolver: zodResolver(authSchema), defaultValues: { email: '', password: '', full_name: '', organization_name: '' } })
  const submit = form.handleSubmit(async (values) => {
    setError('')
    if (mode === 'register' && (!values.full_name?.trim() || !values.organization_name?.trim() || values.password.length < 12)) { setError('Enter your name, business name, and a password of at least 12 characters.'); return }
    try {
      const path = mode === 'register' ? '/api/v1/auth/register' : '/api/v1/auth/login'
      const result = await api<{ access_token: string; user: Session['user']; organization: Session['organization'] }>(path, undefined, {
        method: 'POST', body: JSON.stringify(mode === 'register' ? values : { email: values.email, password: values.password }),
      })
      const session = { token: result.access_token, user: result.user, organization: result.organization }
      sessionStorage.setItem('nyaya-session', JSON.stringify(session))
      onSession(session)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not sign in')
    }
  })

  return (
    <main className="auth-shell">
      <section className="auth-story">
        <div className="brand brand-light"><span className="brand-mark">N</span><span>NYAYA<span className="brand-light-ledger"> LEDGER</span></span></div>
        <div className="story-copy">
          <div className="eyebrow"><span className="pulse-dot" /> FINANCIAL INTELLIGENCE FOR MSMEs</div>
          <h1>Make every<br /><em>rupee make sense.</em></h1>
          <p>Bring invoices, payments and the evidence between them into one clear financial picture.</p>
          <div className="story-proof"><span className="proof-icon">✓</span><span>Traceable balances, with every posting accounted for.</span></div>
        </div>
        <div className="story-footer"><span>Built for the way Indian businesses work.</span><span>IN · 01</span></div>
      </section>
      <section className="auth-panel">
        <div className="auth-form-wrap">
          <div className="auth-heading"><div className="eyebrow">YOUR FINANCE WORKSPACE</div><h2>{mode === 'register' ? 'Create your workspace' : 'Welcome back'}</h2><p>{mode === 'register' ? 'Start with your business details. You can invite your team later.' : 'Sign in to review your receivables and payments.'}</p></div>
          <form onSubmit={submit} className="form-stack">
            {mode === 'register' && <>
              <Field label="Your name" error={form.formState.errors.full_name?.message}><input autoComplete="name" placeholder="Aarav Mehta" {...form.register('full_name')} /></Field>
              <Field label="Business name" error={form.formState.errors.organization_name?.message}><input autoComplete="organization" placeholder="Kaveri Components" {...form.register('organization_name')} /></Field>
            </>}
            <Field label="Work email" error={form.formState.errors.email?.message}><input type="email" autoComplete="email" placeholder="you@company.in" {...form.register('email')} /></Field>
            <Field label="Password" error={form.formState.errors.password?.message}><input type="password" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} placeholder="12 characters or more" {...form.register('password')} /></Field>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="button button-primary button-wide" disabled={form.formState.isSubmitting}>{form.formState.isSubmitting ? 'Please wait…' : mode === 'register' ? 'Create workspace' : 'Sign in'} <span aria-hidden="true">↗</span></button>
          </form>
          <p className="auth-toggle">{mode === 'register' ? 'Already have a workspace?' : 'New to NYAYA Ledger?'} <button onClick={() => { setMode(mode === 'register' ? 'login' : 'register'); setError('') }}>{mode === 'register' ? 'Sign in' : 'Create an account'}</button></p>
          <p className="auth-note">Demo mode · use fictional business information</p>
        </div>
      </section>
    </main>
  )
}

function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return <label className="field"><span className="field-label">{label}</span>{children}{error && <span className="field-error">{error}</span>}</label>
}

const customerSchema = z.object({ name: z.string().trim().min(1, 'Enter a customer name'), gstin: z.string().trim().optional() })
const invoiceSchema = z.object({ customer_id: z.string().min(1, 'Choose a customer'), invoice_number: z.string().trim().min(1, 'Enter an invoice number'), issue_date: z.string().min(1), due_date: z.string().min(1), total_amount: z.string().regex(/^\d+(\.\d{1,2})?$/, 'Enter an amount with up to two decimal places') })
const paymentSchema = z.object({ customer_id: z.string().min(1, 'Choose a customer'), received_date: z.string().min(1), amount: z.string().regex(/^\d+(\.\d{1,2})?$/, 'Enter an amount with up to two decimal places'), reference: z.string().optional() })
const allocationSchema = z.object({ invoice_id: z.string().min(1, 'Choose an invoice'), amount: z.string().regex(/^\d+(\.\d{1,2})?$/, 'Enter an amount with up to two decimal places') })
type Modal = 'customer' | 'invoice' | 'payment' | { allocation: Payment } | null

function App() {
  const cache = useQueryClient()
  const [session, setSession] = useState<Session | null>(() => {
    try { return JSON.parse(sessionStorage.getItem('nyaya-session') ?? 'null') as Session | null } catch { return null }
  })
  if (!session) return <AuthScreen onSession={setSession} />
  return <LedgerWorkspace session={session} onSignOut={() => { sessionStorage.removeItem('nyaya-session'); cache.clear(); setSession(null) }} />
}

function LedgerWorkspace({ session, onSignOut }: { session: Session; onSignOut: () => void }) {
  const queryClient = useQueryClient()
  const [modal, setModal] = useState<Modal>(null)
  const [toast, setToast] = useState('')
  const token = session.token
  const org = useQuery({ queryKey: ['organization', session.organization.id, session.user.id], queryFn: () => api<Org>('/api/v1/organizations/current', token) })
  const customers = useQuery({ queryKey: ['customers', session.organization.id, session.user.id], queryFn: () => api<Customer[]>('/api/v1/customers', token) })
  const invoices = useQuery({ queryKey: ['invoices', session.organization.id, session.user.id], queryFn: () => api<Invoice[]>('/api/v1/invoices', token) })
  const payments = useQuery({ queryKey: ['payments', session.organization.id, session.user.id], queryFn: () => api<Payment[]>('/api/v1/payments', token) })
  const balance = useQuery({ queryKey: ['trial-balance', session.organization.id, session.user.id], queryFn: () => api<TrialBalance>('/api/v1/ledger/trial-balance', token) })
  const refresh = () => queryClient.invalidateQueries()
  const customerMutation = useMutation({
    mutationFn: (payload: z.infer<typeof customerSchema>) => api<Customer>('/api/v1/customers', token, { method: 'POST', body: JSON.stringify({ name: payload.name, gstin: payload.gstin || null }) }),
    onSuccess: () => { refresh(); setModal(null); notify('Customer added') },
  })
  const invoiceMutation = useMutation({
    mutationFn: ({ payload, key }: { payload: z.infer<typeof invoiceSchema>; key: string }) => api<Invoice>('/api/v1/invoices', token, { method: 'POST', headers: { 'Idempotency-Key': key }, body: JSON.stringify({ ...payload, total_amount: payload.total_amount, currency: 'INR' }) }),
    onSuccess: () => { refresh(); setModal(null); notify('Invoice posted to the ledger') },
  })
  const paymentMutation = useMutation({
    mutationFn: ({ payload, key }: { payload: z.infer<typeof paymentSchema>; key: string }) => api<Payment>('/api/v1/payments', token, { method: 'POST', headers: { 'Idempotency-Key': key }, body: JSON.stringify({ ...payload, amount: payload.amount, currency: 'INR' }) }),
    onSuccess: () => { refresh(); setModal(null); notify('Receipt recorded') },
  })
  const allocationMutation = useMutation({
    mutationFn: ({ payment, payload, key }: { payment: Payment; payload: z.infer<typeof allocationSchema>; key: string }) => api(`/api/v1/payments/${payment.id}/allocations`, token, { method: 'POST', headers: { 'Idempotency-Key': key }, body: JSON.stringify(payload) }),
    onSuccess: () => { refresh(); setModal(null); notify('Payment allocated') },
  })
  function notify(message: string) { setToast(message); window.setTimeout(() => setToast(''), 2800) }

  const invoiceRows = invoices.data ?? []
  const paymentRows = payments.data ?? []
  const customerRows = customers.data ?? []
  const summary = useMemo(() => ({
    outstanding: invoiceRows.reduce((sum, row) => sum + toPaise(row.outstanding_amount), 0n),
    overdue: invoiceRows.filter((row) => row.status === 'overdue').reduce((sum, row) => sum + toPaise(row.outstanding_amount), 0n),
    unapplied: paymentRows.reduce((sum, row) => sum + toPaise(row.unapplied_amount), 0n),
    openCount: invoiceRows.filter((row) => Number(row.outstanding_amount) > 0).length,
  }), [invoiceRows, paymentRows])
  const exposure = useMemo(() => {
    const byCustomer = new Map<string, bigint>()
    invoiceRows.forEach((row) => byCustomer.set(row.customer_name, (byCustomer.get(row.customer_name) ?? 0n) + toPaise(row.outstanding_amount)))
    return [...byCustomer.entries()].filter(([, paise]) => paise > 0n).map(([name, paise]) => ({ name, paise, amount: Number(paise) / 100 })).sort((a, b) => a.paise > b.paise ? -1 : a.paise < b.paise ? 1 : 0).slice(0, 5)
  }, [invoiceRows])
  const trend = useMemo(() => {
    const days = new Map<string, bigint>()
    invoiceRows.forEach((row) => { days.set(row.due_date, (days.get(row.due_date) ?? 0n) + toPaise(row.outstanding_amount)) })
    return [...days.entries()].sort(([a], [b]) => a.localeCompare(b)).slice(0, 8).map(([day, paise]) => ({ day: dateLabel(day), paise: String(paise), amount: Number(paise) / 100 }))
  }, [invoiceRows])
  const busy = org.isLoading || customers.isLoading || invoices.isLoading || payments.isLoading || balance.isLoading
  const loadError = org.error ?? customers.error ?? invoices.error ?? payments.error ?? balance.error

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">N</span><span>NYAYA<span className="brand-ledger"> LEDGER</span></span></div>
        <div className="workspace-label">WORKSPACE</div>
        <div className="org-switch"><span className="org-avatar">{(org.data?.name ?? 'N').charAt(0).toUpperCase()}</span><span className="org-name">{org.data?.name ?? 'Loading workspace'}<small>{org.data?.role ?? 'Finance team'}</small></span><span className="switch-chevron">⌄</span></div>
        <nav className="side-nav" aria-label="Main navigation">
          <a className="nav-item active" href="#overview"><span className="nav-icon">◫</span>Overview</a>
          <a className="nav-item" href="#invoices"><span className="nav-icon">▤</span>Invoices <span className="nav-count">{summary.openCount}</span></a>
          <a className="nav-item" href="#payments"><span className="nav-icon">⇄</span>Payments</a>
          <a className="nav-item" href="#ledger"><span className="nav-icon">◎</span>Ledger & audit</a>
        </nav>
        <div className="sidebar-bottom">
          <div className="tenant-note"><span className="tenant-shield">◇</span><div><strong>Private workspace</strong><small>Records isolated by organization</small></div></div>
          <button className="profile-button" onClick={onSignOut}><span className="profile-avatar">{session.user.full_name.charAt(0).toUpperCase()}</span><span className="profile-name">{session.user.full_name}<small>Sign out securely</small></span><span className="profile-more">···</span></button>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar"><div className="breadcrumbs">Workspace <span>/</span> <strong>Overview</strong></div><div className="top-actions"><span className="live-indicator"><i />{org.isSuccess ? 'API CONNECTED' : 'CONNECTING'}</span><span className="top-separator" /><span className="help-chip" title="This demo uses fictional records; support workspace tools are not implemented yet." aria-label="Demo information">?</span><span className="top-avatar" aria-hidden="true">{session.user.full_name.charAt(0).toUpperCase()}</span></div></header>
        <div className="page-content">
          <div className="page-heading"><div><div className="eyebrow">FINANCIAL PICTURE <span className="heading-date">· {new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</span></div><h1>Good to see you, {session.user.full_name.split(' ')[0]}.</h1><p>Here’s where your receivables and receipts stand today.</p></div><div className="heading-actions"><button className="button button-secondary" onClick={() => setModal('customer')}>＋ Customer</button><button className="button button-secondary" onClick={() => setModal('payment')}>＋ Record payment</button><button className="button button-primary" onClick={() => setModal('invoice')}>＋ New invoice</button></div></div>
          {loadError && <div className="alert-error" role="alert"><strong>Couldn’t load workspace data.</strong> {loadError instanceof Error ? loadError.message : 'Check that the API is running.'} <button onClick={() => refresh()}>Try again</button></div>}
          {busy && <div className="loading-bar" aria-label="Loading financial records"><span /></div>}

          <section className="metric-grid" aria-label="Receivables summary">
            <Metric label="Outstanding receivables" value={moneyPaise(summary.outstanding)} note={`${summary.openCount} invoices with a balance`} trend="Current balance" accent="navy" loading={busy} />
            <Metric label="Overdue amount" value={moneyPaise(summary.overdue)} note={summary.overdue > 0n ? 'Needs a closer look' : 'No overdue balance recorded'} trend="Past due" accent="amber" loading={busy} />
            <Metric label="Unapplied receipts" value={moneyPaise(summary.unapplied)} note="Cash waiting for an invoice match" trend="To reconcile" accent="teal" loading={busy} />
            <Metric label="Ledger integrity" value={balance.data?.balanced ? 'Balanced' : busy ? 'Checking' : 'Review needed'} note={balance.data?.balanced ? `Dr ${money(balance.data.total_debits)} · Cr ${money(balance.data.total_credits)}` : 'Debit and credit totals'} trend="Double-entry check" accent={balance.data?.balanced ? 'green' : 'red'} loading={busy} />
          </section>

          <section className="chart-grid">
            <article className="panel chart-panel"><div className="panel-heading"><div><h2>Receivables by due date</h2><p>Outstanding invoice balance · INR</p></div><span className="chart-chip">LIVE RECORDS</span></div>
              {trend.length ? <div className="chart-canvas"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend} margin={{ top: 14, right: 8, left: -18, bottom: 0 }}><defs><linearGradient id="areaTeal" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#3ba99c" stopOpacity={0.2} /><stop offset="100%" stopColor="#3ba99c" stopOpacity={0.01} /></linearGradient></defs><CartesianGrid stroke="#e9edf1" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="day" axisLine={false} tickLine={false} tick={{ fill: '#7a8796', fontSize: 11 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: '#7a8796', fontSize: 11 }} tickFormatter={(value: number) => value >= 100000 ? `₹${(value / 100000).toFixed(0)}L` : `₹${Math.round(value / 1000)}k`} /><Tooltip formatter={(value) => [money(Number(value)), 'Outstanding']} contentStyle={{ border: '1px solid #e6ebef', borderRadius: 12, boxShadow: '0 8px 24px #14253b14' }} /><Area type="monotone" dataKey="amount" stroke="#359b90" strokeWidth={2.5} fill="url(#areaTeal)" activeDot={{ r: 5, fill: '#359b90' }} /></AreaChart></ResponsiveContainer></div> : <EmptyChart title="No receivables to plot" detail="Create an invoice to see balances by due date." />}
            </article>
            <article className="panel exposure-panel"><div className="panel-heading"><div><h2>Customer exposure</h2><p>Open balance by buyer</p></div><span className="round-icon">↗</span></div>
              {exposure.length ? <><div className="exposure-total">{moneyPaise(summary.outstanding)}<small>Total receivables</small></div><div className="pie-wrap"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={exposure} dataKey="amount" nameKey="name" innerRadius={51} outerRadius={73} paddingAngle={3} stroke="none">{exposure.map((_, index) => <Cell key={index} fill={['#2c8f87', '#496b8a', '#a5bac3', '#c3a474', '#8e9eaf'][index % 5]} />)}</Pie><Tooltip formatter={(value) => money(Number(value))} /></PieChart></ResponsiveContainer><div className="pie-center"><strong>{exposure.length}</strong><span>buyers</span></div></div><div className="legend-list">{exposure.map((item, index) => <div className="legend-row" key={item.name}><span className="legend-name"><i style={{ background: ['#2c8f87', '#496b8a', '#a5bac3', '#c3a474', '#8e9eaf'][index % 5] }} />{item.name}</span><strong>{moneyPaise(item.paise)}</strong></div>)}</div></> : <EmptyChart title="No buyer exposure yet" detail="Customer balances will appear here." />}
            </article>
          </section>

          <section className="panel table-panel" id="invoices"><div className="panel-heading table-heading"><div><h2>Open invoices</h2><p>Receivables ranked by due date</p></div><button className="text-link" onClick={() => setModal('invoice')}>Create invoice <span>↗</span></button></div>
            <div className="table-scroll"><table><thead><tr><th>INVOICE</th><th>CUSTOMER</th><th>ISSUED</th><th>DUE DATE</th><th>AMOUNT</th><th>OUTSTANDING</th><th>STATUS</th><th /></tr></thead><tbody>
              {invoiceRows.length ? invoiceRows.map((row) => <tr key={row.id}><td><strong className="invoice-ref">{row.invoice_number}</strong><small className="cell-sub">{row.currency}</small></td><td>{row.customer_name}</td><td>{dateLabel(row.issue_date)}</td><td>{dateLabel(row.due_date)}</td><td>{money(row.total_amount)}</td><td><strong>{money(row.outstanding_amount)}</strong></td><td><StatusPill status={row.status} /></td><td><span className="muted-cell">—</span></td></tr>) : <tr><td colSpan={8}><div className="empty-table"><span>▤</span><strong>{busy ? 'Loading invoices…' : 'No invoices recorded'}</strong><small>New invoices will appear here with their live outstanding balance.</small><button className="button button-secondary" onClick={() => setModal('invoice')}>＋ Create first invoice</button></div></td></tr>}
            </tbody></table></div>
          </section>

          <section className="panel table-panel payment-panel" id="payments"><div className="panel-heading table-heading"><div><h2>Recent receipts</h2><p>Customer payments and unapplied amounts</p></div><button className="text-link" onClick={() => setModal('payment')}>Record payment <span>↗</span></button></div>
            <div className="table-scroll"><table><thead><tr><th>RECEIVED</th><th>CUSTOMER</th><th>REFERENCE</th><th>AMOUNT</th><th>ALLOCATED</th><th>UNAPPLIED</th><th /></tr></thead><tbody>
              {paymentRows.length ? paymentRows.slice(0, 8).map((row) => <tr key={row.id}><td>{dateLabel(row.received_date)}</td><td>{row.customer_name}</td><td className="muted-cell">{row.reference || 'No reference'}</td><td><strong>{money(row.amount)}</strong></td><td>{money(row.allocated_amount)}</td><td><span className={toPaise(row.unapplied_amount) > 0n ? 'unapplied-value' : ''}>{money(row.unapplied_amount)}</span></td><td>{toPaise(row.unapplied_amount) > 0n && <button className="table-action" onClick={() => setModal({ allocation: row })}>Allocate</button>}</td></tr>) : <tr><td colSpan={7}><div className="empty-table compact"><span>⇄</span><strong>{busy ? 'Loading receipts…' : 'No receipts recorded'}</strong><small>Record a customer payment to see available cash and allocations.</small><button className="button button-secondary" onClick={() => setModal('payment')}>＋ Record payment</button></div></td></tr>}
            </tbody></table></div>
          </section>

          <section className="ledger-strip" id="ledger"><div className="ledger-check"><span className={balance.data?.balanced ? 'ledger-check-icon ok' : 'ledger-check-icon'}>{balance.data?.balanced ? '✓' : '!'}</span><div><strong>Double-entry ledger {balance.data?.balanced ? 'is balanced' : 'needs review'}</strong><small>Journal totals use recorded invoices, receipts, allocations and reversals.</small></div></div><div className="ledger-sums"><div><small>Total debits</small><strong>{balance.data ? money(balance.data.total_debits) : '—'}</strong></div><span className="equals">=</span><div><small>Total credits</small><strong>{balance.data ? money(balance.data.total_credits) : '—'}</strong></div></div><div className="ledger-note">Audit trail <span>·</span> available through API</div></section>
          <footer className="page-footer"><span>NYAYA LEDGER <i>·</i> FINANCIAL INTELLIGENCE</span><span>Fictional business data only · Decision support, not legal or banking advice</span></footer>
        </div>
      </main>
      {modal && <RecordModal modal={modal} customers={customerRows} invoices={invoiceRows} onClose={() => setModal(null)} onCustomer={(value) => customerMutation.mutate(value)} onInvoice={(value, key) => invoiceMutation.mutate({ payload: value, key })} onPayment={(value, key) => paymentMutation.mutate({ payload: value, key })} onAllocation={(payment, value, key) => allocationMutation.mutate({ payment, payload: value, key })} pending={customerMutation.isPending || invoiceMutation.isPending || paymentMutation.isPending || allocationMutation.isPending} error={[customerMutation.error, invoiceMutation.error, paymentMutation.error, allocationMutation.error].find(Boolean)?.message ?? ''} />}
      {toast && <div className="toast" role="status"><span>✓</span>{toast}</div>}
    </div>
  )
}

function Metric({ label, value, note, trend, accent, loading }: { label: string; value: string; note: string; trend: string; accent: string; loading: boolean }) {
  return <article className={`metric-card metric-${accent}`}><div className="metric-top"><span>{label}</span><span className="metric-menu">···</span></div><strong className="metric-value">{loading ? <i className="skeleton" /> : value}</strong><div className="metric-bottom"><span>{note}</span><small>{trend}</small></div><span className="metric-accent" /></article>
}

function StatusPill({ status }: { status: string }) {
  const labels: Record<string, string> = { partially_paid: 'Partial', partially_settled: 'Partial', settled: 'Settled' }
  const label = labels[status] ?? status.charAt(0).toUpperCase() + status.slice(1)
  return <span className={`status-pill status-${status}`}>{status === 'paid' ? '✓ ' : ''}{label}</span>
}

function EmptyChart({ title, detail }: { title: string; detail: string }) {
  return <div className="empty-chart"><span>◌</span><strong>{title}</strong><small>{detail}</small></div>
}

function RecordModal({ modal, customers, invoices, onClose, onCustomer, onInvoice, onPayment, onAllocation, pending, error }: {
  modal: Exclude<Modal, null>; customers: Customer[]; invoices: Invoice[]; onClose: () => void
  onCustomer: (value: z.infer<typeof customerSchema>) => void
  onInvoice: (value: z.infer<typeof invoiceSchema>, key: string) => void
  onPayment: (value: z.infer<typeof paymentSchema>, key: string) => void
  onAllocation: (payment: Payment, value: z.infer<typeof allocationSchema>, key: string) => void
  pending: boolean; error: string
}) {
  const [idempotencyKey] = useState(() => crypto.randomUUID())
  const kind = typeof modal === 'object' ? 'allocation' : modal
  const customerForm = useForm<z.infer<typeof customerSchema>>({ resolver: zodResolver(customerSchema), defaultValues: { name: '', gstin: '' } })
  const invoiceForm = useForm<z.infer<typeof invoiceSchema>>({ resolver: zodResolver(invoiceSchema), defaultValues: { customer_id: '', invoice_number: '', issue_date: new Date().toISOString().slice(0, 10), due_date: '', total_amount: '' } })
  const paymentForm = useForm<z.infer<typeof paymentSchema>>({ resolver: zodResolver(paymentSchema), defaultValues: { customer_id: '', received_date: new Date().toISOString().slice(0, 10), amount: '', reference: '' } })
  const allocationForm = useForm<z.infer<typeof allocationSchema>>({ resolver: zodResolver(allocationSchema), defaultValues: { invoice_id: '', amount: modal !== null && typeof modal === 'object' ? modal.allocation.unapplied_amount : '' } })
  const title = kind === 'customer' ? 'Add a customer' : kind === 'invoice' ? 'Create an invoice' : kind === 'payment' ? 'Record a payment' : 'Allocate receipt'
  const subtitle = kind === 'invoice' ? 'Posting creates the receivable and a balanced journal entry.' : kind === 'payment' ? 'Receipt stays unapplied until you match it to an invoice.' : kind === 'allocation' ? 'Choose an open invoice for this customer. The amount cannot exceed either balance.' : 'Add a buyer or account that owes your organization.'
  const openInvoices = kind === 'allocation' && typeof modal === 'object' ? invoices.filter((row) => row.customer_id === modal.allocation.customer_id && Number(row.outstanding_amount) > 0) : invoices.filter((row) => Number(row.outstanding_amount) > 0)
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="modal-title"><div className="modal-header"><div><div className="eyebrow">LEDGER ENTRY</div><h2 id="modal-title">{title}</h2><p>{subtitle}</p></div><button className="modal-close" onClick={onClose} aria-label="Close dialog">×</button></div>
    {kind === 'customer' && <form className="form-stack modal-form" onSubmit={customerForm.handleSubmit(onCustomer)}><Field label="Customer or buyer name" error={customerForm.formState.errors.name?.message}><input autoFocus placeholder="Bharat Industrial Supply" {...customerForm.register('name')} /></Field><Field label="GSTIN (optional)" error={customerForm.formState.errors.gstin?.message}><input maxLength={15} placeholder="15-character GSTIN" {...customerForm.register('gstin')} /></Field><ModalActions onClose={onClose} pending={pending} /></form>}
    {kind === 'invoice' && <form className="form-stack modal-form" onSubmit={invoiceForm.handleSubmit((value) => onInvoice(value, idempotencyKey))}><Field label="Customer" error={invoiceForm.formState.errors.customer_id?.message}><select autoFocus {...invoiceForm.register('customer_id')}><option value="">Choose a customer</option>{customers.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></Field><div className="field-row"><Field label="Invoice number" error={invoiceForm.formState.errors.invoice_number?.message}><input placeholder="INV-2026-001" {...invoiceForm.register('invoice_number')} /></Field><Field label="Total amount · INR" error={invoiceForm.formState.errors.total_amount?.message}><input inputMode="decimal" placeholder="125000.00" {...invoiceForm.register('total_amount')} /></Field></div><div className="field-row"><Field label="Issue date" error={invoiceForm.formState.errors.issue_date?.message}><input type="date" {...invoiceForm.register('issue_date')} /></Field><Field label="Due date" error={invoiceForm.formState.errors.due_date?.message}><input type="date" {...invoiceForm.register('due_date')} /></Field></div><ModalActions onClose={onClose} pending={pending} /></form>}
    {kind === 'payment' && <form className="form-stack modal-form" onSubmit={paymentForm.handleSubmit((value) => onPayment(value, idempotencyKey))}><Field label="Customer" error={paymentForm.formState.errors.customer_id?.message}><select autoFocus {...paymentForm.register('customer_id')}><option value="">Choose a customer</option>{customers.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></Field><div className="field-row"><Field label="Amount received · INR" error={paymentForm.formState.errors.amount?.message}><input inputMode="decimal" placeholder="45000.00" {...paymentForm.register('amount')} /></Field><Field label="Received date" error={paymentForm.formState.errors.received_date?.message}><input type="date" {...paymentForm.register('received_date')} /></Field></div><Field label="Bank or transfer reference (optional)" error={paymentForm.formState.errors.reference?.message}><input placeholder="NEFT reference" {...paymentForm.register('reference')} /></Field><ModalActions onClose={onClose} pending={pending} /></form>}
    {kind === 'allocation' && typeof modal === 'object' && <form className="form-stack modal-form" onSubmit={allocationForm.handleSubmit((value) => onAllocation(modal.allocation, value, idempotencyKey))}><div className="allocation-context"><span className="context-icon">⇄</span><div><strong>{modal.allocation.customer_name}</strong><small>{money(modal.allocation.unapplied_amount)} currently unapplied</small></div></div><Field label="Open invoice" error={allocationForm.formState.errors.invoice_id?.message}><select autoFocus {...allocationForm.register('invoice_id')}><option value="">Choose an invoice</option>{openInvoices.map((row) => <option key={row.id} value={row.id}>{row.invoice_number} · {money(row.outstanding_amount)} due</option>)}</select></Field><Field label="Amount to allocate · INR" error={allocationForm.formState.errors.amount?.message}><input inputMode="decimal" placeholder="25000.00" {...allocationForm.register('amount')} /></Field><ModalActions onClose={onClose} pending={pending} /></form>}
    {error && <p className="form-error modal-error" role="alert">{error}</p>}
  </section></div>
}

function ModalActions({ onClose, pending }: { onClose: () => void; pending: boolean }) {
  return <div className="modal-actions"><button type="button" className="button button-secondary" onClick={onClose}>Cancel</button><button type="submit" className="button button-primary" disabled={pending}>{pending ? 'Saving…' : 'Save to ledger'}</button></div>
}

export default App
