export type Row = Record<string, string | number | null>
export type Latest = Record<string, { value: number; timestamp: string }>
export type Quality = {
  rows: number; duplicates: number; missing_intervals: number; cadence_minutes: number;
  start: string; latest: string; missing_percent: Record<string, number>;
  anomalies: Record<string, number>; audit: string[];
}
export type Dataset = { id: string; source: string; quality: Quality }
export type Market = { rows: Row[]; total: number; source: string; quality: Quality; units: Record<string, string>; latest: Latest }
export type Explanation = {
  method: string; unit: string; baseline: number; group_effects?: Row[];
  global: {feature: string; mean_abs: number; group: string}[];
  summary: {timestamp: string; prediction: number; contributions: Record<string, number>;
    feature_values: Record<string, number>}[];
}
export type Result = {
  explanations?: Record<string, Explanation>; errors_by_group?: Record<string, Row[]>;
  ensemble_weights?: Record<string, number>; research_mode?: string; artifact?: string;
  tuning?: Record<string, {selected_trial: number; parameters: Row; trials: {trial: number; cv_mae: number}[]}>;
  evaluation_periods?: Record<string, unknown>; training_configuration?: Record<string, unknown>;
  dataset_version?: Row; feature_metadata?: Record<string, Row>;
  comparison?: Row[]; recommended_model?: string; selection_rule?: string; mae_by_local_hour?: Row;
  rows?: Row[]; future?: Row[]; curve?: Row[]; trades?: Row[]; metrics?: Row; baseline_metrics?: Row;
  risk?: Record<string, string | number | string[] | null>; feature_importance?: Row; execution?: Row;
  stress?: Row; threshold_sensitivity?: Row; evaluation_type?: string; monthly_pnl?: Row; side_pnl?: Row; synthetic_mean?: Row; baseline_mean?: Row; robustness?: Row;
  markdown?: string; pnl_eur?: number; starting_capital?: number; hypothesis?: string; evidence?: Record<string, Row>; failures?: string[];
}
export type Run = {id: string; state: string; kind: string; dataset_id: string; created_at: string; config?: Row; events?: string[]; optimization_progress?: Row; result?: Result; error?: string}
const base = import.meta.env.VITE_API_URL ?? ''
export const publicDemo = import.meta.env.VITE_PUBLIC_DEMO === "true"
export let token = publicDemo ? "" : localStorage.getItem('eq-token') ?? ''
export function setToken(value: string) {
  token = value
  if (value) localStorage.setItem('eq-token', value)
  else localStorage.removeItem('eq-token')
}
export async function api<T>(path: string, body?: unknown, form?: FormData, method?: string): Promise<T> {
  const headers = new Headers()
  if (token) headers.set('Authorization', 'Bearer ' + token)
  if (body) headers.set('Content-Type', 'application/json')
  const response = await fetch(base + '/api' + path, {
    method: method ?? (body || form ? 'POST' : 'GET'), headers,
    body: form ?? (body ? JSON.stringify(body) : undefined),
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}))
    throw new Error(typeof payload.detail === 'string' ? payload.detail :
      Array.isArray(payload.detail) ? payload.detail.map((item: {msg: string}) => item.msg).join('. ') :
      `Request failed (HTTP ${response.status})`)
  }
  const contentType = response.headers.get('content-type') ?? ''
  return (contentType.includes('application/pdf') ? response.blob() :
    contentType.includes('application/json') ? response.json() : response.text()) as Promise<T>
}
export const number = (value: unknown, digits = 2) => typeof value === 'number'
  ? Intl.NumberFormat('en-GB', { maximumFractionDigits: digits }).format(value) : '—'
export const date = (value?: string) => value ? value.slice(0, 10) : '—'
