import { publicDemo } from './api'
import React, { type FormEvent, type ReactNode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, date, number, setToken, token, type Dataset, type Market, type Row, type Run } from './api'
import { AttributionChart, Chart } from './Chart'
import './style.css'

const navigation = [
  ['/', 'Overview', 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'],
  ['/market', 'Market Intelligence', 'M3 18h18M4 15l5-5 4 3 7-8'],
  ['/data', 'Data Explorer', 'M4 5h16v14H4zM4 10h16M10 5v14'],
  ['/forecast', 'Forecasting Lab', 'M3 17l5-4 4 2 4-6 5-4M16 5h5v5'],
  ['/trading', 'Trading Research', 'M5 8h15m-4-4 4 4-4 4M19 16H4m4-4-4 4 4 4'],
  ['/backtest', 'Backtesting', 'M4 12a8 8 0 1 1 2 5M4 6v6h6m2-4v5l4 3'],
  ['/risk', 'Risk Analytics', 'M12 3l8 4v5c0 4-4 7-8 9-4-2-8-5-8-9V7zM12 8v5m0 3v1'],
  ['/scenario', 'Scenario Lab', 'M9 3h6m-5 0v7l-5 8c-.5 1 0 2 1 2h12c1 0 1.5-1 1-2l-5-8V3M8 15h8'],
  ['/agents', 'Agent Workspace', 'M12 2v4m-7 1h14v12H5zM8 12h2m4 0h2M2 11v5m20-5v5'],
  ['/assistant', 'Market Assistant', 'M4 4h16v12H9l-5 4zM8 9h8m-8 3h5'],
  ['/reports', 'Reports', 'M6 3h9l4 4v14H6zM9 12h7m-7 4h7'],
  ['/settings', 'Settings', 'M4 7h16M4 12h16M4 17h16M8 5v4m8 1v4m-5 1v4'],
]
const descriptions: Record<string, string> = {
  '/': 'Historical market observations and analytical activity for Germany–Luxembourg.',
  '/market': 'Explore delivery prices, system load, renewable generation and weather relationships.',
  '/data': 'Inspect dataset coverage, validation checks and source provenance.',
  '/forecast': 'Compare time-series models on chronologically held-out delivery intervals.',
  '/trading': 'Inspect trading hypotheses and test signals on simulated exposure.',
  '/backtest': 'Configure cash settlement and measure held-out strategy performance.',
  '/risk': 'Review simulated drawdown, exposure and historical tail estimates.',
  '/scenario': 'Stress historical patterns with explicitly labelled synthetic conditions.',
  '/agents': 'Run a tool-based analytical workflow and inspect its evidence.',
  '/assistant': 'Ask about market data and retrieve excerpts from source documentation.',
  '/reports': 'Review completed analyses and download evidence-linked results.',
  '/settings': 'Manage your account and inspect configured analytical integrations.',
}
const demo = 'de-lu-historical'
const Icon = ({ path }: { path: string }) => <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={path}/></svg>
const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 20_000 } } })
function Panel({ title, detail, children, className = '' }: { title: string; detail?: string; children: ReactNode; className?: string }) {
  return <section className={'panel ' + className}><div className="panel-title"><h2>{title}</h2>{detail && <span>{detail}</span>}</div>{children}</section>
}
function Status({ loading, error }: { loading?: boolean; error?: Error | null }) {
  return <>{loading && <p className="empty" role="status">Loading analysis…</p>}{error && <p className="error" role="alert">{error.message}</p>}</>
}
function Table({ rows, columns }: { rows: Row[]; columns?: string[] }) {
  const keys = columns ?? Object.keys(rows[0] ?? {})
  if (!rows.length) return <p className="empty">No records available.</p>
  return <div className="table-scroll"><table><thead><tr>{keys.map(key => <th key={key}>{key.replaceAll('_', ' ')}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={i}>{keys.map(key => <td key={key}>{row[key] == null ? '—' : typeof row[key] === 'number' ? number(row[key], 4) : row[key]}</td>)}</tr>)}</tbody></table></div>
}
function Values({ values }: { values: Record<string, unknown> }) {
  return <dl className="values">{Object.entries(values).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{typeof value === 'number' ? number(value, 4) : value == null ? 'Unavailable' : Array.isArray(value) ? value.join(' · ') : String(value)}</dd></div>)}</dl>
}
function histogram(rows: Row[], field: string) {
  const values = rows.flatMap(row => typeof row[field] === 'number' ? [row[field]] : [])
  if (!values.length) return []
  const min = values.reduce((a, b) => Math.min(a, b))
  const max = values.reduce((a, b) => Math.max(a, b))
  const step = (max - min) / 23 || 1
  const bins = Array.from({length: 24}, (_, i) => ({bin: number(min + i * step, 1), count: 0}))
  for (const value of values) bins[Math.min(23, Math.floor((value - min) / step))].count++
  return bins
}
type Eda = { correlations: Record<string, Row>; statistics: Record<string, Row>; hourly: Record<string, number>;
  weekly: Record<string, number>; monthly: Record<string, number>; extremes: Record<string, number>;
  rolling: Record<string, Record<string, number>>; decomposition?: Record<string, Record<string, number>>;
  acf?: number[]; pacf?: number[] }
function EdaCharts({ data, rows }: {data: Eda; rows: Row[]}) {
  const unpivot = (columns: Record<string, Record<string, number>>) => {
    const timestamps = Object.keys(Object.values(columns)[0] ?? {})
    return timestamps.map(timestamp => ({timestamp, ...Object.fromEntries(Object.entries(columns).map(([key, values]) => [key, values[timestamp] ?? null]))}))
  }
  return <>
    <div className="overview-grid"><Panel title="Price distribution"><Chart rows={histogram(rows,'price')} fields={['count']} x="bin" type="bar" label="Price frequency histogram" unit="Hours"/></Panel>
    <Panel title="Average price by local hour"><Chart rows={Object.entries(data.hourly).map(([hour, price]) => ({hour, price}))} fields={['price']} x="hour" type="bar" label="Average hourly price" unit="EUR/MWh"/></Panel></div>
    <Panel title="Rolling price statistics" detail="Trailing 24 intervals"><Chart rows={unpivot(data.rolling)} fields={['mean','std']} label="Rolling price mean and standard deviation" unit="EUR/MWh"/></Panel>
    {data.acf && <Panel title="Serial dependence"><Chart rows={data.acf.map((acf, lag) => ({lag, acf, pacf: data.pacf?.[lag] ?? null}))} fields={['acf','pacf']} x="lag" type="bar" label="Autocorrelation and partial autocorrelation"/></Panel>}
    {data.decomposition && <Panel title="Seasonal decomposition"><Chart rows={unpivot(data.decomposition)} fields={['trend','seasonal','residual']} label="Seasonal decomposition components" unit="EUR/MWh"/></Panel>}
    <div className="overview-grid"><Panel title="Largest absolute price events"><Table rows={Object.entries(data.extremes).map(([timestamp, price]) => ({timestamp: Number.isFinite(Number(timestamp)) ? new Date(Number(timestamp)).toISOString() : timestamp, price}))}/></Panel>
      <Panel title="Average price by local weekday"><Values values={data.weekly}/></Panel></div>
  </>
}
function MarketPage({ id, overview, runs, show }: { id: string; overview: boolean; runs: Run[]; show: (id: string) => void }) {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [period, setPeriod] = useState(168)
  const [offset, setOffset] = useState(0)
  const request = useQuery({ queryKey: ['market', id, start, end, overview], queryFn: () =>
    api<Market>(`/datasets/${id}/market?limit=${overview ? '720&tail=true' : 10000}${start ? '&start='+start : ''}${end ? '&end='+end : ''}`) })
  const page = useQuery({queryKey: ['market-table', id, start, end, offset], enabled: !overview,
    queryFn: () => api<Market>(`/datasets/${id}/market?limit=16&offset=${offset}${start ? '&start='+start : ''}${end ? '&end='+end : ''}`)})
  const completed = runs.find(run => run.dataset_id === id && run.kind === 'forecast' && run.state === 'complete')
  const summary = useQuery({queryKey: ['overview-forecast', completed?.id], enabled: overview && !!completed,
    queryFn: () => api<Run>('/runs/' + completed?.id)})
  const eda = useQuery({ queryKey: ['eda', id], enabled: !overview,
    queryFn: () => api<Eda>(`/datasets/${id}/eda`) })
  const data = request.data
  const rows = data?.rows ?? []
  const weather = useMutation({mutationFn: () => api<{rows: Row[]; data_type: string}>('/weather/forecast')})
  return <><Status loading={request.isPending} error={request.error}/>{data && <>
    {!overview && <div className="toolbar"><label>From <input type="date" value={start} onChange={e => { setStart(e.target.value); setOffset(0) }}/></label><label>Through <input type="date" value={end} onChange={e => { setEnd(e.target.value); setOffset(0) }}/></label><button disabled={publicDemo || weather.isPending} onClick={() => weather.mutate()}>Fetch current weather forecast</button></div>}
    <Status loading={weather.isPending} error={weather.error}/>
    {!overview && weather.data && <Panel title="Central Germany weather forecast" detail="Open-Meteo · fetched on request"><Chart rows={weather.data.rows} fields={['temperature']} label="Current Open-Meteo temperature forecast" unit="°C"/></Panel>}
    {overview && <div className="market-strip">
      {[['price', 'Day-ahead price'], ['demand', 'System load'], ['wind', 'Wind generation'], ['temperature', 'Weather reanalysis']].map(([field, title]) =>
        <div key={field}><span>{title}</span><strong>{number(data.latest[field]?.value, field === 'price' ? 2 : 1)}</strong><small>{data.units[field]}</small><time>{date(data.latest[field]?.timestamp)} UTC</time></div>)}
    </div>}
    <div className={overview ? 'overview-grid' : 'stack'}>
      <Panel title="Day-ahead electricity price" detail="EUR/MWh · UTC">
        {overview && <div className="range-switch" aria-label="Chart range">{[[72, '3 days'], [168, '7 days'], [720, '30 days']].map(([value, title]) =>
          <button className={period === value ? 'selected' : ''} key={value} onClick={() => setPeriod(Number(value))}>{title}</button>)}</div>}
        <Chart rows={overview ? rows.slice(-period) : rows} fields={['price']} label="Day-ahead electricity price" unit="EUR/MWh"/>
      </Panel>
      {overview && <Panel title="Data sources" detail="Historical mode">
        <div className="source-list"><article><b>Electricity market</b><span>{data.source}</span><time>{date(data.quality.latest)} UTC</time></article>
          <article><b>Weather</b><span>{data.latest.temperature ? 'Reanalysis · Central Germany' : 'Unavailable'}</span><time>{date(data.latest.temperature?.timestamp)} UTC</time></article>
          <article><b>Coverage</b><span>{number(data.quality.rows, 0)} delivery intervals</span><time>{data.quality.cadence_minutes}-minute cadence</time></article>
        </div>
      </Panel>}
    </div>
    <Panel title="Load and renewable generation" detail="MW · UTC"><Chart rows={overview ? rows.slice(-period) : rows} fields={['demand', 'wind', 'solar']} label="System load, wind and solar generation" unit="MW"/></Panel>
    {overview && summary.data?.result?.metrics && <Panel title="Latest model evaluation" detail={String(summary.data.config?.target ?? 'Forecast')}>
      <Table rows={[{model: summary.data.config?.model ?? 'selected', ...summary.data.result.metrics},
        {model: 'Seasonal naive', ...summary.data.result.baseline_metrics}]}/>
    </Panel>}
    {overview ? <div className="overview-grid bottom"><Panel title="Recent activity" detail="Current workspace">{runs.length ? <RunList runs={runs.slice(0, 5)} show={show}/> : <p className="empty">Run a model or analytical workflow to populate this view.</p>}</Panel>
      <Panel title="Data quality alerts"><Values values={{ missing_intervals: data.quality.missing_intervals, duplicate_rows: data.quality.duplicates, price_anomalies: data.quality.anomalies.price }}/></Panel></div> :
      <><Status loading={eda.isPending} error={eda.error}/>{eda.data && <>
        <div className="overview-grid"><Panel title="Wind and price"><Chart rows={rows.filter(row => row.wind != null && row.price != null)} fields={['price']} x="wind" type="scatter" label="Wind generation versus electricity price" unit="EUR/MWh"/></Panel>
          <Panel title="Temperature and load"><Chart rows={rows.filter(row => row.temperature != null && row.demand != null)} fields={['demand']} x="temperature" type="scatter" label="Temperature versus system load" unit="MW"/></Panel></div>
        <Panel title="Descriptive statistics" detail="Full dataset"><Table rows={Object.entries(eda.data.statistics).map(([statistic, values]) => ({statistic, ...values}))}/></Panel>
        <Panel title="Pearson correlations" detail="Full dataset"><Table rows={Object.entries(eda.data.correlations).map(([field, values]) => ({field, ...values}))}/></Panel><EdaCharts data={eda.data} rows={rows}/></>}
        <Panel title="Market observations" detail={`${number(data.total, 0)} delivery intervals`}><Status loading={page.isPending} error={page.error}/><Table rows={page.data?.rows ?? []}/><div className="toolbar"><button disabled={offset === 0} onClick={() => setOffset(offset - 16)}>Previous</button><button disabled={offset + 16 >= data.total} onClick={() => setOffset(offset + 16)}>Next</button></div></Panel></>}
  </>}</>
}
function RunList({ runs, show }: { runs: Run[]; show: (id: string) => void }) {
  return <div className="run-list">{runs.map(run => <button key={run.id} onClick={() => show(run.id)}>
    <span>{run.kind} {run.config?.model ? ' / ' + run.config.model : ''}</span><span>{run.state}</span></button>)}</div>
}
function DataPage({ dataset, all, select }: {dataset?: Dataset; all: Dataset[]; select: (id: string) => void}) {
  const qc = useQueryClient()
  const preview = useQuery({queryKey: ['dataset-preview', dataset?.id], enabled: !!dataset,
    queryFn: () => api<Market>(`/datasets/${dataset?.id}/market?limit=8`)})
  const [source, setSource] = useState('csv')
  const [remoteSource, setRemoteSource] = useState('open_meteo')
  const upload = useMutation({ mutationFn: (form: FormData) => api<{id: string}>(`/datasets/upload?source=${source}`, undefined, form),
    onSuccess: result => { qc.invalidateQueries({queryKey: ['datasets']}); select(result.id) } })
  const remote = useMutation({ mutationFn: (input: FormData) => api<{id: string}>('/datasets/import', Object.fromEntries(input)),
    onSuccess: result => { qc.invalidateQueries({queryKey: ['datasets']}); select(result.id) } })
  const merge = useMutation({mutationFn: (other_dataset_id: string) => api<{id: string}>(`/datasets/${dataset?.id}/merge`, {other_dataset_id}),
    onSuccess: result => { qc.invalidateQueries({queryKey: ['datasets']}); select(result.id) } })
  const r = useMutation({ mutationFn: () => api<Record<string, unknown> & {plot_data?: Row[]; arima_forecast?: Row[]; acf?: number[]; pacf?: number[]} >(`/datasets/${dataset?.id}/eda?runtime=r`) })
  return <><fieldset disabled={publicDemo}><div className="overview-grid"><Panel title="Upload observations"><form className="form" onSubmit={e => {e.preventDefault(); upload.mutate(new FormData(e.currentTarget))}}>
    <label>CSV format <select value={source} onChange={e => setSource(e.target.value)}><option value="csv">Normalized UTC CSV</option><option value="smard">SMARD day-ahead export</option></select></label>
    <label>CSV file <input type="file" name="file" accept=".csv" required/></label><button className="primary" disabled={upload.isPending}>Validate and import</button>
    <Status loading={upload.isPending} error={upload.error}/></form></Panel>
    <Panel title="Import from source"><form className="form" onSubmit={e => {e.preventDefault(); remote.mutate(new FormData(e.currentTarget))}}>
      <label>Source <select name="source" value={remoteSource} onChange={e => setRemoteSource(e.target.value)}><option value="open_meteo">Open-Meteo archive</option><option value="entsoe">ENTSO-E day-ahead prices</option></select></label>
      <label>Start <input type="date" name="start" required/></label><label>End <input type="date" name="end" required/></label><button className="primary" disabled={remote.isPending}>Import observations</button><Status loading={remote.isPending} error={remote.error}/>
    </form></Panel></div></fieldset>
    {dataset && all.some(item => item.id !== dataset.id) && <Panel title="Merge dataset versions" detail="Join on UTC delivery time">
      <form className="form" onSubmit={e => {e.preventDefault(); merge.mutate(String(new FormData(e.currentTarget).get('dataset')))}}><label>Second dataset <select name="dataset" required>
        <option value="">Choose dataset</option>{all.filter(item => item.id !== dataset.id).map(item => <option key={item.id} value={item.id}>{item.source}</option>)}</select></label>
        <button className="primary" disabled={publicDemo || merge.isPending}>Create merged dataset</button><Status error={merge.error} loading={merge.isPending}/></form></Panel>}
    {dataset && <><Panel title="Validation report" detail={dataset.source}><Values values={{ coverage_start: dataset.quality.start, coverage_end: dataset.quality.latest, duplicates: dataset.quality.duplicates, missing_intervals: dataset.quality.missing_intervals }}/><Table rows={Object.entries(dataset.quality.missing_percent).map(([field, missing_percent]) => ({field, missing_percent, anomalies: dataset.quality.anomalies[field]}))}/><ul className="audit">{dataset.quality.audit.map(item => <li key={item}>{item}</li>)}</ul></Panel>
      <Panel title="Observation preview" detail="First eight UTC intervals"><Status loading={preview.isPending} error={preview.error}/>
        {preview.data && <><Table rows={preview.data.rows}/><Values values={Object.fromEntries(Object.keys(dataset.quality.missing_percent).map(field => [field, preview.data?.units[field]]))}/></>}
      </Panel><Panel title="R statistical diagnostics"><div className="toolbar"><button onClick={() => r.mutate()} disabled={publicDemo || r.isPending}>Run stationarity and ARIMA diagnostics</button></div><Status loading={r.isPending} error={r.error}/>{r.data && <Values values={Object.fromEntries(Object.entries(r.data).filter(([, value]) => typeof value === 'number'))}/>}</Panel>{r.data?.plot_data && <Panel title="R diagnostics plot" detail="ggplot2 coordinates"><Chart rows={r.data.plot_data} fields={['y']} x="x" label="R time series visualization"/></Panel>}
        {r.data?.arima_forecast && <Panel title="R ARIMA projection" detail="80% and 95% model intervals"><Chart rows={r.data.arima_forecast} fields={['estimate','lower_80','upper_80','lower_95','upper_95']} x="horizon" label="R forecast and uncertainty intervals"/></Panel>}
        {r.data?.acf && <Panel title="R serial dependence"><Chart rows={r.data.acf.slice(1).map((acf, i) => ({lag: i + 1, acf, pacf: r.data?.pacf?.[i] ?? null}))} fields={['acf','pacf']} x="lag" type="bar" label="R autocorrelation and partial autocorrelation"/>
          <p className="body-text">ADF tests a unit root. KPSS tests stationarity. Ljung–Box tests for remaining autocorrelation in model residuals. Interpret p-values together with the plots and model assumptions.</p></Panel>}</>}
  </>
}
function SubmitAnalysis({ id, kind, runs, show }: { id: string; kind: string; runs: Run[]; show: (id: string) => void }) {
  const [forecastId, setForecastId] = useState('')
  const [modelChoice, setModelChoice] = useState('xgboost')
  const forecasts = runs.filter(run => run.kind === 'forecast' && run.state === 'complete' && run.dataset_id === id && run.config?.target === 'price')
  const strategies = useQuery({ queryKey: ['strategies'], queryFn: () => api<Record<string,string>>('/strategies'), enabled: kind === 'backtest' })
  const job = useMutation({ mutationFn: (body: unknown) => api<Run>(`/datasets/${id}/${kind}`, body), onSuccess: run => show(run.id) })
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string | number>
    for (const field of ['lead', 'horizon', 'trees', 'capital', 'quantity', 'exposure', 'cost', 'slippage', 'threshold', 'confidence', 'hours', 'seed', 'severity', 'trials']) {
      if (field in body) body[field] = Number(body[field])
    }
    if (kind === 'backtest') Object.assign(body, {enforce_gate: body.enforce_gate === 'on'})
    if (kind === 'scenario') Object.assign(body, {robustness: body.robustness === 'on'})
    if (kind === 'forecast') Object.assign(body, {extended: body.extended === 'on'})
    if (kind === 'workflow') Object.assign(body, {require_approval: body.require_approval === 'on'})
    if (body.start === '') delete body.start
    if (body.end === '') delete body.end
    job.mutate(body)
  }
  return <><Panel title={kind === 'workflow' ? 'Analytical objective' : kind === 'forecast' ? 'Model configuration' : kind === 'scenario' ? 'Scenario configuration' : 'Simulation configuration'}>
    {publicDemo ? <p>Open a precomputed result below. Training and execution are available locally.</p> : <form className="form" onSubmit={submit}>
    {kind === 'forecast' && <><label>Target <select name="target"><option value="price">Day-ahead price</option><option value="demand">Electricity demand</option><option value="wind">Wind generation</option><option value="solar">Solar generation</option></select></label>
      <label>Model <select name="model" value={modelChoice} onChange={e => setModelChoice(e.target.value)}><option value="optimize">Optimize and explain</option><option value="xgboost">XGBoost</option><option value="lightgbm">LightGBM</option><option value="sarima">SARIMA</option><option value="r_arima">R auto.ARIMA</option><option value="seasonal_naive">Seasonal naive</option><option value="persistence">Persistence</option><option value="moving_average">Moving average</option><option value="linear">Linear regression</option><option value="ridge">Ridge</option><option value="ensemble">Ridge and seasonal ensemble</option><option value="compare">Compare models</option></select></label>
      <Numeric name="lead" value={36} min={24} max={48}/><Numeric name="horizon" value={24} min={1} max={48}/>{modelChoice === 'optimize' ? <><Numeric key="optimization-trials" name="trials" value={6} min={3} max={12}/>
        <Numeric name="seed" value={42} min={0} max={4294967295}/>
        <p className="body-text wide">Three rolling origins per trial. The historical benchmark comparison is exploratory because its holdout has already been viewed.</p></> :
        <><Numeric key="fixed-trees" name="trees" value={100} min={10} max={400}/><label className="check"><input type="checkbox" name="extended"/>Use available residual load and extra lags</label></>}</>}
    {kind === 'backtest' && <><label>Completed price forecast <select name="forecast_id" value={forecastId} onChange={e => setForecastId(e.target.value)} required>
      <option value="">Select run</option>{forecasts.map(run => <option value={run.id} key={run.id}>{run.config?.model} · {run.id.slice(0, 8)}</option>)}</select></label>
      <label>Strategy <select name="strategy">{Object.keys(strategies.data ?? {}).map(key => <option key={key} value={key}>{key.replaceAll('_', ' ')}</option>)}</select></label>
      <label>From (UTC) <input name="start" type="date"/></label><label>Through (UTC) <input name="end" type="date"/></label>
      <Numeric name="capital" value={10000} min={1}/><Numeric name="quantity" value={1} min={.01} step={.01}/><Numeric name="exposure" value={5} min={.01} step={.01}/>
      <Numeric name="cost" value={.5} min={0} step={.01}/><Numeric name="slippage" value={.25} min={0} step={.01}/><Numeric name="threshold" value={2} min={0} step={.01}/><Numeric name="confidence" value={.95} min={.51} max={.99} step={.01}/><label className="check"><input type="checkbox" name="enforce_gate"/>Exclude decisions at or after day-ahead gate closure</label></>}
    {kind === 'scenario' && <><label>Shock <select name="kind">{['heat', 'cold', 'low_wind', 'wind_drop', 'demand_spike', 'renewable_variability', 'price_shock', 'missing', 'delayed', 'renewable_surplus', 'negative_prices', 'outage', 'combined'].map(name => <option value={name} key={name}>{name.replaceAll('_', ' ')}</option>)}</select></label><Numeric name="hours" value={72} min={24} max={336}/><Numeric name="seed" value={42} min={0}/><Numeric name="severity" value={1} min={.1} max={3} step={.1}/><label className="check"><input type="checkbox" name="robustness"/>Compare price forecast robustness (price shock only)</label></>}
    {kind === 'workflow' && <><label className="wide">Objective<textarea name="objective" minLength={3} maxLength={1000} required defaultValue="Evaluate the historical price forecast and trading risk."/></label><label className="check"><input type="checkbox" name="require_approval"/>Require approval before execution</label></>}
    <button className="primary" disabled={job.isPending}>{kind === 'forecast' ? (modelChoice === 'optimize' ? 'Optimize and evaluate' : 'Train and evaluate') : kind === 'backtest' ? 'Run backtest' : kind === 'workflow' ? 'Run workflow' : 'Generate scenario'}</button><Status error={job.error}/></form>}
    {kind === 'backtest' && !forecasts.length && <p className="empty">Train a price model in Forecasting Lab before running a backtest.</p>}
    </Panel>
    {kind === 'backtest' && strategies.data && <Panel title="Economic hypotheses"><Values values={strategies.data}/></Panel>}
    <Panel title="Saved analyses"><RunList runs={runs.filter(run => run.kind === kind && run.dataset_id === id)} show={show}/></Panel></>
}
function Numeric({ name, value, min, max, step = 1 }: {name: string; value: number; min: number; max?: number; step?: number}) {
  return <label>{name.replaceAll('_', ' ')} <input type="number" name={name} defaultValue={value} min={min} max={max} step={step} required/></label>
}
function OptimizedForecastDetails({result}: {result: NonNullable<Run['result']>}) {
  const models = Object.keys(result.explanations ?? {})
  const [model, setModel] = useState(result.explanations?.[result.recommended_model ?? ''] ? result.recommended_model! : models[0])
  const [position, setPosition] = useState(0)
  const [group, setGroup] = useState('hour')
  const explanation = result.explanations?.[model]
  if (!explanation) return null
  const point = explanation.summary[position]
  const features = explanation.global.slice(0, 12)
  const individual = Object.entries(point.contributions).map(([feature, value]) => ({feature, value}))
    .sort((a,b) => Math.abs(b.value) - Math.abs(a.value))
  const remaining = individual.slice(12).reduce((sum, row) => sum + row.value, 0)
  const top = individual.slice(0, 12)
  if (individual.length > 12) top.push({feature: 'Other features', value: remaining})
  const scatter = features.flatMap(({feature}) => {
    const inputs = explanation.summary.map(row => row.feature_values[feature])
    const min = Math.min(...inputs)
    const range = Math.max(...inputs) - min
    return explanation.summary.map((row, index) => ({feature, value: row.contributions[feature],
      input: inputs[index], relative: range ? (inputs[index] - min) / range : undefined}))
  })
  return <>
    <Panel title="Forecast error analysis" detail="Final holdout · Europe/Berlin">
      <div className="toolbar"><label>Group by <select value={group} onChange={event => setGroup(event.target.value)}>
        <option value="hour">Hour</option><option value="weekday">Weekday</option>
        <option value="season">Season</option><option value="regime">Market regime</option>
      </select></label></div>
      <Chart rows={result.errors_by_group?.[group] ?? []} x="period" fields={['mae','seasonal_naive_mae']} type="bar"
        label="Grouped model and seasonal naive MAE" unit={explanation.unit}/>
      <Table rows={result.errors_by_group?.[group] ?? []}/>
    </Panel>
    <Panel title="Forecast explanations" detail={explanation.method}>
      <div className="toolbar"><label>Explain model <select value={model}
        onChange={event => {setModel(event.target.value); setPosition(0)}}>
        {models.map(name => <option key={name} value={name}>{name}</option>)}
      </select></label></div>
      <p className="body-text">Contributions show how delayed prices, demand, wind, solar, residual load and calendar features shift this model's predictions. They describe predictive associations. Correlated inputs can share importance.</p>
      <Table rows={explanation.group_effects ?? []}/>
    </Panel>
    <Panel title="Global feature importance" detail="Mean absolute contribution">
      <AttributionChart rows={features.map(row => ({feature: row.feature, value: row.mean_abs}))}
        label="Global mean absolute feature contributions" unit={explanation.unit}/>
    </Panel>
    <Panel title="SHAP summary" detail="Blue indicates low input values · orange indicates high input values">
      <AttributionChart rows={scatter} label="Distribution of signed contributions by feature and observed feature value"
        unit={explanation.unit} summary/>
    </Panel>
    <Panel title="Individual prediction contributions">
      <div className="toolbar"><label>Held-out delivery <select value={position}
        onChange={event => setPosition(Number(event.target.value))}>
        {explanation.summary.map((row,index) => <option value={index} key={row.timestamp}>{row.timestamp}</option>)}
      </select></label></div>
      <Values values={{reference_prediction: explanation.baseline, model_prediction: point.prediction, unit: explanation.unit}}/>
      <AttributionChart rows={top} label="Signed additive contributions for the selected prediction" unit={explanation.unit}/>
      <Table rows={individual.map(row => ({feature: row.feature, group: result.feature_metadata?.[row.feature]?.group ?? '',
        observed_value: point.feature_values[row.feature], signed_contribution: row.value}))}/>
    </Panel>
    <Panel title="Optimization and reproducibility">
      <Values values={result.dataset_version ?? {}}/>
      <Table rows={Object.entries(result.tuning ?? {}).map(([name, stats]) => ({
        model: name, selected_trial: stats.selected_trial, default_rolling_mae: stats.trials[0].cv_mae,
        selected_rolling_mae: stats.trials[stats.selected_trial - 1].cv_mae,
      }))}/>
      <Values values={result.ensemble_weights ?? {}}/>
      <details className="body-text"><summary>Training configuration and evaluation periods</summary>
        <pre>{JSON.stringify({configuration: result.training_configuration, periods: result.evaluation_periods,
          artifact: result.artifact}, null, 2)}</pre></details>
    </Panel>
  </>
}

function RunDetails({ run, riskOnly }: { run?: Run; riskOnly?: boolean }) {
  const [error, setError] = useState<Error | null>(null)
  const qc = useQueryClient()
  const decision = useMutation({mutationFn: (approve: boolean) => api(`/runs/${run?.id}/approval`, {approve}),
    onSuccess: () => qc.invalidateQueries({queryKey: ['run', run?.id]})})
  const cancel = useMutation({mutationFn: () => api(`/runs/${run?.id}/cancel`, {}), onSuccess: () =>
    qc.invalidateQueries({queryKey: ['run', run?.id]})})
  if (!run) return null
  const result = run.result
  async function download(format: 'csv' | 'md' | 'pdf' | 'json') {
    if (!run) return
    try {
      const content = await api<unknown>(`/runs/${run.id}/report?format=${format}`)
      const url = URL.createObjectURL(content instanceof Blob ? content :
        new Blob([typeof content === 'string' ? content : JSON.stringify(content, null, 2)], {type: 'text/plain'}))
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `energyquant-${run.id}.${format}`
      anchor.click()
      setTimeout(() => URL.revokeObjectURL(url), 500)
    } catch (failure) { setError(failure as Error) }
  }
  return <><Panel title={run.kind.charAt(0).toUpperCase() + run.kind.slice(1) + ' result'} detail={run.state.toUpperCase()}>
    <Status error={run.error ? new Error(run.error) : error} loading={['queued','running'].includes(run.state)}/>
    {['queued','running'].includes(run.state) && <div className="toolbar"><button disabled={cancel.isPending} onClick={() => cancel.mutate()}>Cancel run</button><Status error={cancel.error}/></div>}
    {run.state === 'awaiting_approval' && <div className="toolbar"><button className="primary" disabled={decision.isPending} onClick={() => decision.mutate(true)}>Approve execution</button><button disabled={decision.isPending} onClick={() => decision.mutate(false)}>Decline</button><Status error={decision.error}/></div>}
    {run.optimization_progress && <div className="toolbar" role="status">
      {run.optimization_progress.total ? <>
        <progress aria-label="Optimization trials completed" value={Number(run.optimization_progress.completed)} max={Number(run.optimization_progress.total)}/>
        <span>{run.optimization_progress.completed} / {run.optimization_progress.total} trials complete</span>
      </> : <span>{run.optimization_progress.stage}</span>}
    </div>}
    {!!run.events?.length && <ol className="audit">{run.events.map((event, i) => <li key={i}>{event}</li>)}</ol>}
    {result?.markdown && <pre>{result.markdown}</pre>}
    {result && <div className="toolbar"><button onClick={() => download('md')}>Download Markdown</button><button onClick={() => download('pdf')}>Download PDF</button><button onClick={() => download('json')}>Download JSON</button><button onClick={() => download('csv')}>Download CSV</button></div>}
    </Panel>
    {result && <>
      {result.metrics && result.baseline_metrics && !riskOnly && <>
        <Panel title="Holdout metrics" detail="Same delivery intervals"><Table rows={result.comparison ?? [{model: run.config?.model ?? 'selected', ...result.metrics}, {model: 'Seasonal naive', ...result.baseline_metrics}]}/>
          {result.recommended_model && <p className="body-text">Recommended model {result.recommended_model}. {result.selection_rule}</p>}
          {result.research_mode && <p className="body-text">{result.research_mode}</p>}
          <p className="body-text">MASE scales MAE by the fit-period seasonal naive error. Interval coverage is the share of held-out deliveries inside the calibrated interval.</p></Panel>
        {result.explanations && <OptimizedForecastDetails key={run.id} result={result}/>}
        {result.mae_by_local_hour && <Panel title="Error by delivery hour" detail="Europe/Berlin"><Chart rows={Object.entries(result.mae_by_local_hour).map(([hour, mae]) => ({hour, mae}))} fields={['mae']} x="hour" type="bar" label="Mean absolute error by local hour"/></Panel>}
        <Panel title="Actual versus predicted"><Chart rows={result.rows ?? []} fields={['actual', 'prediction', 'lower', 'upper']} label="Actual prices, model predictions and empirical intervals"/></Panel>
        <Panel title="Holdout residuals"><Chart rows={result.rows ?? []} fields={['residual']} label="Forecast residuals"/></Panel>
        {!!result.future?.length && <Panel title="Forecast beyond dataset end" detail="Forecast values"><Chart rows={result.future} fields={['prediction','lower','upper']} label="Forecast and empirical uncertainty intervals"/></Panel>}
        {!!Object.keys(result.feature_importance ?? {}).length && <Panel title="Feature importance"><Values values={result.feature_importance ?? {}}/></Panel>}</>}
      {result.curve && <><Panel title="Simulated equity" detail="EUR"><Chart rows={result.curve} fields={['equity', 'benchmark']} label="Equity and long benchmark" unit="EUR"/></Panel>
        <Panel title="Drawdown"><Chart rows={result.curve.reduce<{peak: number; rows: Row[]}>((state, row) => {
          const equity = Number(row.equity)
          const peak = Math.max(state.peak, equity)
          state.rows.push({timestamp: row.timestamp, drawdown: 100 * (1 - equity / peak)})
          return {peak, rows: state.rows}
        }, {peak: Number(result.starting_capital ?? result.curve[0]?.equity ?? 1), rows: []}).rows} fields={['drawdown']} label="Percentage below peak equity" unit="%"/></Panel>
        <Panel title="Risk and stress tests"><Values values={{ simulated_pnl_eur: result.pnl_eur, ...result.risk, ...result.stress }}/></Panel>
        {!riskOnly && <div className="overview-grid"><Panel title="Monthly settlement"><Values values={result.monthly_pnl ?? {}}/></Panel>
          <Panel title="Settlement by side"><Values values={result.side_pnl ?? {}}/></Panel></div>}
        <Panel title="Execution assumptions" detail={result.evaluation_type}><p className="body-text">{result.hypothesis}</p><Values values={result.execution ?? {}}/></Panel>
        {!riskOnly && result.threshold_sensitivity && <Panel title="Threshold sensitivity" detail="Same holdout · EUR"><Values values={result.threshold_sensitivity}/></Panel>}
        {!riskOnly && <Panel title="Trade history" detail={`${result.trades?.length ?? 0} trades`}><Table rows={result.trades?.slice(-50).reverse() ?? []}/></Panel>}</>}
      {result.synthetic_mean && <><Panel title="Synthetic versus reference block means"><Table rows={[{mode: 'Historical block', ...result.baseline_mean}, {mode: 'Synthetic', ...result.synthetic_mean}]}/></Panel>
        <Panel title="Synthetic observations"><Table rows={(result.rows ?? []).slice(0, 24)}/></Panel></>}
      {result.robustness && <Panel title="Price forecast robustness" detail="Observed and synthetic holdouts"><Values values={result.robustness}/></Panel>}
      {result.evidence && <Panel title="Validated evidence" detail={result.failures?.length ? 'Validation failed' : 'Numerical checks passed'}><Table rows={Object.entries(result.evidence).map(([evidence_id, fields]) => ({evidence_id, ...fields}))}/></Panel>}
    </>}</>
}
function Evaluations() {
  const evaluation = useQuery({queryKey: ['evaluation'], enabled: false,
    queryFn: () => api<{cases: {case: string; type: string; passed: boolean}[]; metrics: Row}>('/evaluation')})
  return <Panel title="Evidence evaluation" detail="Fixed regression cases">
    <div className="toolbar"><button onClick={() => evaluation.refetch()} disabled={evaluation.isFetching}>Run evidence checks</button></div>
    <Status loading={evaluation.isFetching} error={evaluation.error}/>
    {evaluation.data && <><Values values={evaluation.data.metrics}/><Table rows={evaluation.data.cases.map(item => ({...item, passed: item.passed ? 'Pass' : 'Fail'}))}/></>}
  </Panel>
}
function AssistantPage({ id }: {id: string}) {
  const qc = useQueryClient()
  const [messages, setMessages] = useState<{question: string; answer: string; mode?: string; diagnostics?: Row; citations: {id: number; title: string; source?: string; excerpt: string; section?: string; retrieved?: string}[]}[]>([])
  const history = useQuery({queryKey: ['assistant-history', id], enabled: !!token,
    queryFn: () => api<typeof messages>(`/assistant/history?dataset_id=${id}`)})
  const documents = useQuery({queryKey: ['knowledge'], enabled: !!token,
    queryFn: () => api<{id: string; title: string; source: string; characters: number}[]>('/knowledge')})
  const refreshDocuments = () => qc.invalidateQueries({queryKey: ['knowledge']})
  const ingest = useMutation({mutationFn: (form: FormData) => api('/knowledge/upload', undefined, form), onSuccess: refreshDocuments})
  const remove = useMutation({mutationFn: (id: string) => api(`/knowledge/${id}`, undefined, undefined, 'DELETE'), onSuccess: refreshDocuments})
  const [deleteId, setDeleteId] = useState('')
  const ask = useMutation({mutationFn: (objective: string) => api<Omit<(typeof messages)[number], 'question'>>(`/assistant?dataset_id=${id}`, {objective, previous_question: token ? undefined : messages.at(-1)?.question}),
    onSuccess: (response, question) => {
      if (token) qc.invalidateQueries({queryKey: ['assistant-history', id]})
      else setMessages(previous => [...previous, {question, ...response}])
    }})
  return <><Panel title="Market questions"><form className="form" onSubmit={event => {event.preventDefault(); ask.mutate(String(new FormData(event.currentTarget).get('question')))}}
    ><label className="wide">Question <textarea name="question" required minLength={3} maxLength={publicDemo ? 500 : 1000} placeholder={publicDemo ? "What is residual load?" : "What is the latest available price?"}/></label><button className="primary" disabled={ask.isPending}>Search evidence</button></form>
    {publicDemo && <p>Ask about public market concepts. Questions may be sent to Groq. Avoid sharing personal information.</p>}<Status loading={ask.isPending} error={ask.error}/>
    {(token ? history.data ?? [] : [...messages].reverse()).map((message, i) => <article className="answer" key={i}><h3>{message.question}</h3>{message.mode && <small>{message.mode}</small>}<p>{message.answer.split(/(\[\d+\])/g).map((part, index) => {
      const id = /^\[(\d+)\]$/.exec(part)?.[1]
      const citation = id && message.citations.find(item => item.id === Number(id))
      return citation && citation.source ? <a key={index} href={citation.source} aria-label={citation.title}
        target="_blank" rel="noreferrer">{part}</a> : part
    })}</p>
      <ul>{message.citations.map(citation => <li key={citation.id}>[{citation.id}] {citation.source ? <a href={citation.source} target="_blank" rel="noreferrer">{citation.title}</a> : citation.title}
        <details><summary>{citation.section ?? 'Evidence excerpt'}{citation.retrieved && ` · retrieved ${citation.retrieved}`}</summary><p>{citation.excerpt}</p></details></li>)}</ul>{message.diagnostics && <details><summary>Retrieval diagnostics</summary><Values values={Object.fromEntries(Object.entries(message.diagnostics).filter(([, value]) => !Array.isArray(value)))}/></details>}</article>)}</Panel>
    {!publicDemo && <Panel title="Private knowledge documents" detail="PDF · Markdown · text"><form className="form" onSubmit={event => {event.preventDefault(); ingest.mutate(new FormData(event.currentTarget))}}>
      <label>Title <input name="title" minLength={3} maxLength={180} required/></label>
      <label>Source URL <input name="source" type="url" required/></label>
      <label>Document <input name="file" type="file" accept=".pdf,.md,.txt" required/></label>
      <button className="primary" disabled={ingest.isPending}>Index document</button><Status loading={ingest.isPending} error={ingest.error}/>
      {ingest.isSuccess && <span role="status">Document available for retrieval.</span>}</form>
      {token && <><Status loading={documents.isPending} error={documents.error ?? remove.error}/>
        <div className="run-list">{documents.data?.map(item => <div className="toolbar" key={item.id}>
          <a href={item.source} target="_blank" rel="noreferrer">{item.title}</a>
          {deleteId === item.id ? <><button onClick={() => {remove.mutate(item.id); setDeleteId('')}}>Confirm removal</button>
            <button onClick={() => setDeleteId('')}>Keep</button></> : <button onClick={() => setDeleteId(item.id)}>Remove</button>}
        </div>)}</div></>}
      </Panel>}{!publicDemo && <Evaluations/>}</>
}
function Settings({ onAuth }: {onAuth: () => void}) {
  const [mode, setMode] = useState('login')
  const data = useQuery({queryKey: ['settings'], queryFn: () => api<Record<string, unknown>>('/settings')})
  const auth = useMutation({mutationFn: (body: unknown) => api<{token: string}>('/auth/' + mode, body), onSuccess: result => {setToken(result.token); onAuth()}})
  return <><Panel title="Account">{publicDemo ? <p>Accounts are available in the local workspace.</p> : token ? <div className="toolbar"><span>Signed in</span><button onClick={() => {setToken(''); onAuth()}}>Sign out</button></div> :
    <form className="form" onSubmit={e => {e.preventDefault(); auth.mutate(Object.fromEntries(new FormData(e.currentTarget)))}}>
    <label>Action <select value={mode} onChange={e => setMode(e.target.value)}><option value="login">Sign in</option><option value="register">Register</option></select></label>
    <label>Email <input name="email" type="email" required/></label><label>Password <input name="password" type="password" minLength={12} maxLength={128} required/></label>
    <button className="primary">{mode === 'login' ? 'Sign in' : 'Create account'}</button><Status loading={auth.isPending} error={auth.error}/></form>}</Panel>
    <Panel title="Connection status"><Status loading={data.isPending} error={data.error}/>{data.data && <Values values={data.data}/>}</Panel></>
}
function App() {
  const location = useLocation()
  const [datasetId, select] = useState(demo)
  const [current, show] = useState('')
  const [sessionRuns, setSessionRuns] = useState<string[]>([])
  const [authVersion, setAuthVersion] = useState(0)
  const [mobile, setMobile] = useState(false)
  const datasetQuery = useQuery({ queryKey: ['datasets', authVersion], queryFn: () => api<Dataset[]>('/datasets') })
  const dataset = datasetQuery.data?.find(item => item.id === datasetId)
  const selected = useQuery({queryKey: ['run', current, authVersion], queryFn: () => api<Run>('/runs/' + current), enabled: !!current,
    refetchInterval: query => ['queued', 'running'].includes(query.state.data?.state ?? '') ? 1100 : false})
  const runList = useQuery({queryKey: ['runs', authVersion, sessionRuns, selected.data?.state], queryFn: async () => {
    const saved = await api<Run[]>('/runs')
    const known = new Set(saved.map(run => run.id))
    const local = await Promise.all(sessionRuns.filter(id => !known.has(id)).map(id => api<Run>('/runs/' + id).catch(() => null)))
    return [...local.filter((item): item is Run => !!item), ...saved]
  }})
  const runs = runList.data ?? []
  function openRun(id: string) {
    show(id)
    setSessionRuns(previous => previous.includes(id) ? previous : [id, ...previous])
  }
  const path = location.pathname
  const heading = navigation.find(([route]) => route === path)?.[1] ?? 'Overview'
  const activeRun = selected.data
  const showDetail = activeRun?.dataset_id === datasetId && ({
    '/forecast': 'forecast', '/backtest': 'backtest', '/trading': 'backtest', '/risk': 'backtest',
    '/scenario': 'scenario', '/agents': 'workflow', '/reports': activeRun?.kind,
  } as Record<string, string | undefined>)[path] === activeRun?.kind
  return <div className="shell"><aside className={mobile ? 'sidebar open' : 'sidebar'}>
    <NavLink className="brand" to="/" onClick={() => setMobile(false)}><i><Icon path="M13 2 5 13h6l-1 9 9-12h-6z"/></i><span>EnergyQuant <b>AI</b><small>MARKET RESEARCH</small></span></NavLink>
    <nav aria-label="Workspace">{navigation.map(([path, label, icon], i) => <React.Fragment key={path}>{[0,3,8,11].includes(i) && <span className="nav-group">{({0:'MARKET DATA',3:'RESEARCH',8:'INTELLIGENCE',11:'WORKSPACE'} as Record<number,string>)[i]}</span>}
      <NavLink to={path} end={path === '/'} onClick={() => setMobile(false)}><Icon path={icon}/>{label}</NavLink></React.Fragment>)}</nav>
    <div className="sidebar-foot"><span className="status-dot"/> Research workspace</div>
  </aside><div className="workspace"><header className="topbar"><button className="mobile-menu" onClick={() => setMobile(!mobile)} aria-expanded={mobile}>Menu</button>
    <span className="market-label"><span className="status-dot"/> DE–LU <em>Germany–Luxembourg</em></span>
    <label className="dataset-label">Dataset <select aria-label="Active dataset" value={datasetId} onChange={e => select(e.target.value)}>{!dataset && <option value={demo}>Historical sample</option>}
      {(datasetQuery.data ?? []).map(item => <option key={item.id} value={item.id}>{item.source}</option>)}</select></label></header>
    <main>{publicDemo && <div role="status" className="toolbar">Public demo · Synthetic data · Precomputed research results</div>}<Status error={datasetQuery.error}/><div className="page-heading"><div><h1>{heading}</h1><p>{descriptions[path]}</p></div>{dataset && <span className="coverage">{date(dataset.quality.start)} – {date(dataset.quality.latest)}</span>}</div>
      <Routes>
        <Route path="/" element={<MarketPage id={datasetId} overview runs={runs} show={id => {openRun(id); document.getElementById('analysis')?.scrollIntoView()}}/>}/>
        <Route path="/market" element={<MarketPage id={datasetId} overview={false} runs={runs} show={openRun}/>}/>
        <Route path="/data" element={<DataPage dataset={dataset} all={datasetQuery.data ?? []} select={select}/>}/>
        <Route path="/forecast" element={<SubmitAnalysis key="forecast" id={datasetId} kind="forecast" runs={runs} show={openRun}/>}/>
        <Route path="/trading" element={<SubmitAnalysis key="trading" id={datasetId} kind="backtest" runs={runs} show={openRun}/>}/>
        <Route path="/backtest" element={<SubmitAnalysis key="backtest" id={datasetId} kind="backtest" runs={runs} show={openRun}/>}/>
        <Route path="/scenario" element={<SubmitAnalysis key="scenario" id={datasetId} kind="scenario" runs={runs} show={openRun}/>}/>
        <Route path="/agents" element={<SubmitAnalysis key="workflow" id={datasetId} kind="workflow" runs={runs} show={openRun}/>}/>
        <Route path="/assistant" element={<AssistantPage key={datasetId + authVersion} id={datasetId}/>}/>
        <Route path="/risk" element={<Panel title="Select a completed backtest"><RunList runs={runs.filter(run => run.kind === 'backtest' && run.state === 'complete' && run.dataset_id === datasetId)} show={openRun}/>{!runs.some(run => run.kind === 'backtest' && run.state === 'complete' && run.dataset_id === datasetId) && <p className="empty">Complete a backtest to see estimated risk.</p>}</Panel>}/>
        <Route path="/reports" element={<Panel title="Analysis history"><RunList runs={runs} show={id => {const run = runs.find(item => item.id === id); if (run) select(run.dataset_id); openRun(id)}}/>{!runs.length && <p className="empty">No reports are available for this session.</p>}</Panel>}/>
        <Route path="/settings" element={<Settings onAuth={() => {client.removeQueries({queryKey: ['assistant-history']}); client.removeQueries({queryKey: ['knowledge']}); show(''); setSessionRuns([]); select(demo); setAuthVersion(i => i+1)}}/>}/>
        <Route path="*" element={<p className="empty">This workspace page does not exist.</p>}/>
      </Routes>
      <div id="analysis">{(showDetail || path === '/') && <RunDetails run={activeRun} riskOnly={path === '/risk'}/>}<Status error={selected.error}/></div>
    </main><footer>EnergyQuant AI <span>Deliveries shown in UTC</span></footer></div></div>
}
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter><App/></BrowserRouter></QueryClientProvider>)
