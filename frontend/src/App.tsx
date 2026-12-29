import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  Activity, ArrowUpRight, Bell, CheckCircle2, ChevronDown,
  Database, FileSpreadsheet, FileUp, LayoutDashboard, Layers3,
  LockKeyhole, Menu, Search, ShieldCheck, Sparkles,
  Workflow, X, RefreshCw, LogOut, UploadCloud, BarChart3,
  AlertCircle, LoaderCircle
} from 'lucide-react'
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis
} from 'recharts'
import './App.css'
import DataIntegrationWorkspace from './DataIntegrationWorkspace'
import WorkflowWorkspace from './WorkflowWorkspace'
import DataCleaningWorkspace from './DataCleaningWorkspace'
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')
const TOKEN_KEY = 'udip_access_token'

type User = {
  id: number
  username: string
  email?: string
  roles: string[]
}

type Dataset = {
  file_id: number
  filename: string
  file_type: string
  status: string
  owner_id: number
  created_at: string | null
}

type Notice = {
  kind: 'success' | 'error' | 'info'
  text: string
}

const navigation = [
  { title: 'OVERVIEW', items: [{ name: 'Dashboard', icon: LayoutDashboard }, { name: 'Data Sources', icon: Database }, { name: 'Representations', icon: Layers3 }] },
  { title: 'DATA OPERATIONS', items: [{ name: 'Data Quality', icon: CheckCircle2 }, { name: 'Data Cleaning', icon: Sparkles }, { name: 'Data Integration', icon: Workflow }, { name: 'Workflow', icon: Workflow }, { name: 'Analytics', icon: Activity }] },
  { title: 'GOVERNANCE', items: [{ name: 'Security & Access', icon: LockKeyhole }, { name: 'Data Governance', icon: ShieldCheck }] },
]

const chartData = [
  { day: 'Mon', value: 24 }, { day: 'Tue', value: 38 },
  { day: 'Wed', value: 31 }, { day: 'Thu', value: 55 },
  { day: 'Fri', value: 43 }, { day: 'Sat', value: 68 },
  { day: 'Sun', value: 59 },
]

const modules = [
  { name: 'Data Ingestion', description: 'Upload and register datasets', icon: FileUp, tone: 'lavender', target: 'Data Sources' },
  { name: 'Data Quality', description: 'Inspect quality and validation', icon: CheckCircle2, tone: 'sage', target: 'Data Quality' },
  { name: 'Data Cleaning', description: 'Prepare and clean datasets', icon: Sparkles, tone: 'blue', target: 'Data Cleaning' },
  { name: 'Data Analytics', description: 'Explore processed data', icon: Activity, tone: 'sand', target: 'Analytics' },
]

async function apiRequest<T>(
  path: string,
  token?: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers)

  if (token) headers.set('Authorization', `Bearer ${token}`)

  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  })

  const payload = await response.json().catch(() => ({}))

  if (!response.ok) {
    const detail = payload?.detail
    const message = typeof detail === 'string'
      ? detail
      : detail?.message ?? `Request failed (${response.status})`
    throw new Error(message)
  }

  return payload as T
}


function humanize(value: string) {
  return value.replace(/[_-]+/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}

function displayValue(value: unknown): string {
  if (value === null || value === undefined) return '\u2014'
  if (typeof value === 'number') return Number.isInteger(value) ? value.toLocaleString('en-IN') : value.toLocaleString('en-IN', { maximumFractionDigits: 3 })
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return `${value.length} items`
  if (typeof value === 'object') return `${Object.keys(value as object).length} fields`
  return String(value)
}

function DataObjectView({ data, title }: { data: any; title: string }) {
  if (data === null || data === undefined) return null
  const entries = Array.isArray(data)
    ? data.map((value, index) => [String(index + 1), value] as [string, any])
    : typeof data === 'object'
      ? Object.entries(data)
      : [['Value', data] as [string, any]]
  if (!entries.length) return <div className="report-empty">No {title.toLowerCase()} returned by the API.</div>
  return <section className="report-section">
    <div className="report-section-heading"><h4>{title}</h4><span>{entries.length} {Array.isArray(data) ? 'records' : 'fields'}</span></div>
    <div className="report-detail-grid">
      {entries.map(([key, value]) => <article className="report-detail" key={key}>
        <span>{humanize(key)}</span>
        {value !== null && typeof value === 'object'
          ? <details><summary>{displayValue(value)} <ChevronDown size={13} /></summary><pre>{JSON.stringify(value, null, 2)}</pre></details>
          : <strong>{displayValue(value)}</strong>}
      </article>)}
    </div>
  </section>
}

function ReportMetric({ label, value, tone = 'lavender' }: { label: string; value: unknown; tone?: string }) {
  return <article className="report-metric"><span>{label}</span><strong className={tone}>{displayValue(value)}</strong></article>
}

function QualityReportView({ report }: { report: any }) {
  const metrics = report?.metrics ?? {}
  const issues = Array.isArray(report?.issues) ? report.issues : []
  const profiles = Array.isArray(report?.column_profiles) ? report.column_profiles : []
  const statisticalProfiles = Array.isArray(report?.analysis_metadata?.statistical_column_profiles)
    ? report.analysis_metadata.statistical_column_profiles : []
  const statisticalByName = new Map(
    statisticalProfiles.map((profile: any) => [profile.column_name, profile])
  )
  const recommendations = Array.isArray(report?.recommendations) ? report.recommendations : []
  const score = Number(metrics.overall_score)

  const formatPercent = (value: unknown) => {
    if (value === null || value === undefined || value === '') return '\u2014'
    const number = Number(value)
    return Number.isFinite(number) ? `${number.toFixed(1)}%` : '?'
  }

  const formatNumber = (value: unknown) => {
    if (value === null || value === undefined || value === '') return '\u2014'
    const number = Number(value)
    return Number.isFinite(number) ? number.toLocaleString(undefined, { maximumFractionDigits: 4 }) : displayValue(value)
  }

  const ProfileMetric = ({ label, value }: { label: string; value: unknown }) =>
    <div><span>{label}</span><strong>{formatNumber(value)}</strong></div>

  return <div className="report-shell">
    <div className="report-title-row">
      <div>
        <span className="report-kicker">DATA QUALITY / DATA PROFILING</span>
        <h3>{report.filename ?? 'Quality assessment'}</h3>
        <p>Dataset structure, completeness and statistical column profiles.</p>
      </div>
      <span className={`report-status ${String(report.status ?? '').toLowerCase()}`}>
        {report.status ?? 'Report ready'}
      </span>
    </div>

    <div className="report-metric-grid">
      <ReportMetric label="Overall quality score" value={Number.isFinite(score) ? `${score.toFixed(1)}%` : 'Not provided'} tone="score" />
      <ReportMetric label="Total rows" value={formatNumber(metrics.total_rows)} />
      <ReportMetric label="Total columns" value={formatNumber(metrics.total_columns)} />
      <ReportMetric label="Total cells" value={formatNumber(metrics.total_cells)} />
      <ReportMetric label="Missing cells" value={formatNumber(metrics.missing_cells)} tone={Number(metrics.missing_cells) > 0 ? 'warning' : 'good'} />
      <ReportMetric label="Duplicate rows" value={formatNumber(metrics.duplicate_rows)} tone={Number(metrics.duplicate_rows) > 0 ? 'warning' : 'good'} />
      <ReportMetric label="Completeness" value={formatPercent(metrics.completeness_percentage)} tone="good" />
      <ReportMetric label="Profiled columns" value={`${profiles.length} / ${metrics.total_columns ?? profiles.length}`} />
    </div>

    <section className="report-section">
      <div className="report-section-heading">
        <div>
          <h4>Column-level data profile</h4>
          <p className="profile-subtitle">Explore completeness, uniqueness and detailed statistical properties.</p>
        </div>
        <span>{profiles.length} columns</span>
      </div>

      {profiles.length > 0 ? <div className="profile-table-wrap">
        <table className="report-table profile-table">
          <thead>
            <tr>
              <th>Column</th><th>Data type</th><th>Non-null</th>
              <th>Missing</th><th>Unique values</th><th>Uniqueness</th><th>Profile</th>
            </tr>
          </thead>
          <tbody>
            {profiles.map((column: any, index: number) => {
              const missing = Math.min(100, Math.max(0, Number(column.missing_percentage) || 0))

              const stats: any = statisticalByName.get(column.column_name) ?? {}
              const profileType = stats.profile_type ?? 'general'
              const topValues = Array.isArray(stats.top_values) ? stats.top_values : []
              const percentiles = stats.percentiles && typeof stats.percentiles === 'object'
                ? Object.entries(stats.percentiles) : []

              return <tr key={`${column.column_name ?? 'column'}-${index}`}>
                <td><strong>{column.column_name ?? `Column ${index + 1}`}</strong></td>
                <td><span className="profile-type">{stats.data_type ?? column.detected_data_type ?? 'unknown'}</span></td>
                <td>{formatNumber(stats.non_null_count ?? column.non_null_count)}</td>
                <td>
                  <div className="profile-missing-cell">
                    <span>{formatPercent(stats.missing_percentage ?? column.missing_percentage)}</span>
                    <div className="profile-bar"><span style={{ width: `${missing}%` }} /></div>
                  </div>
                </td>
                <td>{formatNumber(stats.unique_count ?? column.unique_count)}</td>
                <td>{formatPercent(stats.uniqueness_percentage ?? column.uniqueness_percentage)}</td>
                <td>
                  <details className="profile-expand">
                    <summary>View details</summary>
                    <div className="profile-detail-panel">
                      <span className="profile-detail-heading">{profileType} profile</span>
                      <div className="profile-detail-grid">
                        <ProfileMetric label="Total rows" value={stats.total_count ?? column.total_rows} />
                        <ProfileMetric label="Non-null values" value={stats.non_null_count ?? column.non_null_count} />
                        <ProfileMetric label="Missing count" value={stats.missing_count ?? column.missing_count} />
                        <ProfileMetric label="Missing %" value={formatPercent(stats.missing_percentage ?? column.missing_percentage)} />
                        <ProfileMetric label="Unique values" value={stats.unique_count ?? column.unique_count} />
                        <ProfileMetric label="Uniqueness %" value={formatPercent(stats.uniqueness_percentage ?? column.uniqueness_percentage)} />
                      </div>

                      {profileType === 'numeric' && <>
                        <span className="profile-detail-heading">Numeric statistics</span>
                        <div className="profile-detail-grid">
                          <ProfileMetric label="Minimum" value={stats.minimum} />
                          <ProfileMetric label="Maximum" value={stats.maximum} />
                          <ProfileMetric label="Range" value={stats.range} />
                          <ProfileMetric label="Mean" value={stats.mean} />
                          <ProfileMetric label="Median" value={stats.median} />
                          <ProfileMetric label="Mode frequency" value={stats.mode_frequency} />
                          <ProfileMetric label="Std. deviation" value={stats.standard_deviation} />
                          <ProfileMetric label="Variance" value={stats.variance} />
                          <ProfileMetric label="Skewness" value={stats.skewness} />
                          <ProfileMetric label="Kurtosis" value={stats.kurtosis} />
                          <ProfileMetric label="Valid numeric values" value={stats.valid_numeric_count} />
                        </div>
                        {percentiles.length > 0 && <div className="profile-percentiles">
                          <span className="profile-detail-heading">Percentiles</span>
                          <div className="profile-percentile-grid">
                            {percentiles.map(([key, value]) =>
                              <div key={key}><span>P{key}</span><strong>{formatNumber(value)}</strong></div>
                            )}
                          </div>
                        </div>}
                      </>}

                      {profileType === 'categorical' && <>
                        <span className="profile-detail-heading">Category distribution</span>
                        <div className="profile-detail-grid">
                          <ProfileMetric label="Category count" value={stats.category_count} />
                          <ProfileMetric label="Cardinality" value={stats.cardinality} />
                          <ProfileMetric label="Mode frequency" value={stats.mode_frequency} />
                          <ProfileMetric label="High cardinality" value={stats.high_cardinality ? 'Yes' : 'No'} />
                        </div>
                        {topValues.length > 0 && <div className="profile-category-list">
                          {topValues.map((item: any, itemIndex: number) => {
                            const percentage = Math.min(100, Math.max(0, Number(item.percentage) || 0))
                            return <div className="profile-category-item" key={`${String(item.value)}-${itemIndex}`}>
                              <div><strong>{displayValue(item.value)}</strong><span>{formatNumber(item.count)} Â· {formatPercent(item.percentage)}</span></div>
                              <div className="profile-bar"><span style={{ width: `${percentage}%` }} /></div>
                            </div>
                          })}
                        </div>}
                      </>}

                      {profileType === 'boolean' && <>
                        <span className="profile-detail-heading">Boolean distribution</span>
                        <div className="profile-detail-grid">
                          <ProfileMetric label="True count" value={stats.true_count} />
                          <ProfileMetric label="False count" value={stats.false_count} />
                          <ProfileMetric label="True %" value={formatPercent(stats.true_percentage)} />
                          <ProfileMetric label="False %" value={formatPercent(stats.false_percentage)} />
                        </div>
                        <div className="profile-distribution">
                          <span style={{ width: `${Math.min(100, Math.max(0, Number(stats.true_percentage) || 0))}%` }} />
                        </div>
                      </>}

                      {profileType === 'datetime' && <>
                        <span className="profile-detail-heading">Date range</span>
                        <div className="profile-detail-grid">
                          <ProfileMetric label="Earliest" value={stats.minimum} />
                          <ProfileMetric label="Latest" value={stats.maximum} />
                          <ProfileMetric label="Range (days)" value={stats.date_range_days} />
                        </div>
                      </>}

                      {Array.isArray(stats.mode) && stats.mode.length > 0 &&
                        <div className="profile-mode"><span>Mode values</span><strong>{stats.mode.map((value: unknown) => displayValue(value)).join(', ')}</strong></div>
                      }

                      {(column.constant_column || column.null_values_detected || stats.high_cardinality) &&
                        <div className="profile-flags">
                          {column.constant_column && <span>Constant column</span>}
                          {column.null_values_detected && <span>Contains null values</span>}
                          {stats.high_cardinality && <span>High cardinality</span>}
                        </div>
                      }
                    </div>
                  </details>
                </td>
              </tr>
            })}
          </tbody>
        </table>
      </div> : <div className="report-empty">No column profiles were returned by the backend.</div>}
    </section>

    <div className="report-two-col">
      <DataObjectView title="Quality metrics" data={metrics} />
      <DataObjectView title="Recommendations" data={recommendations} />
    </div>

    <section className="report-section">
      <div className="report-section-heading">
        <h4>Detected issues</h4><span>{issues.length} items</span>
      </div>
      {issues.length
        ? <div className="report-issue-list">
            {issues.map((issue: any, index: number) =>
              <article className="report-issue" key={issue.issue_id ?? index}>
                <AlertCircle size={16} />
                <div>
                  <strong>{issue?.title ?? issue?.type ?? issue?.code ?? `Issue ${index + 1}`}</strong>
                  <p>{issue?.description ?? issue?.message ?? displayValue(issue)}</p>
                  {Array.isArray(issue?.affected_columns) && issue.affected_columns.length > 0 &&
                    <p>Affected columns: {issue.affected_columns.join(', ')}</p>}
                </div>
                <span>{issue?.severity ?? 'Review'}</span>
              </article>
            )}
          </div>
        : <div className="report-empty"><CheckCircle2 size={18} /> No issues were returned in this quality report.</div>
      }
    </section>

    <details className="report-raw">
      <summary>Engine information</summary>
      <div className="profile-engine-info">
        <span>Engine: {report?.analysis_metadata?.engine ?? 'UDIP'}</span>
        <span>Engine version: {report?.analysis_metadata?.engine_version ?? '?'}</span>
        <span>Profiling version: {report?.analysis_metadata?.statistical_profiling_version ?? '?'}</span>
        <span>Profiling columns: {statisticalProfiles.length}</span>
        <span>Engines executed: {(report?.analysis_metadata?.engines_executed ?? []).join(', ')}</span>
      </div>
    </details>
  </div>
}
function AnalyticsReportView({ report }: { report: any }) {
  const results = report?.results ?? {}
  const columnStats = results.column_statistics ?? results.columns ?? results.statistics ?? {}
  const correlations = results.correlations ?? results.correlation_matrix
  const insights = results.insights ?? results.recommendations
  const exclusions = new Set(['correlations', 'correlation_matrix', 'insights', 'recommendations', 'outliers', 'categorical_analysis'])
  const mainSections = Object.entries(results).filter(([key]) => !exclusions.has(key))
  return <div className="report-shell">
    <div className="report-title-row"><div><span className="report-kicker">ANALYTICS / DATA PROFILE</span><h3>Dataset analytics report</h3><p>Descriptive statistics and structural analysis from the backend.</p></div><span className={`report-status ${String(report.status ?? '').toLowerCase()}`}>{report.status ?? 'Report ready'}</span></div>
    <div className="report-metric-grid">
      <ReportMetric label="Rows analyzed" value={report.row_count ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} />
      <ReportMetric label="Columns analyzed" value={report.column_count ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} />
      <ReportMetric label="Completed sections" value={report.sections_completed?.length ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} />
      <ReportMetric label="Analysis status" value={report.status ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} tone="good" />
    </div>
    {columnStats && typeof columnStats === 'object' && <section className="report-section"><div className="report-section-heading"><h4>Column statistics</h4><span>{Object.keys(columnStats).length} columns / groups</span></div>
      <div className="report-table-wrap"><table className="report-table"><thead><tr><th>Column / metric</th><th>Profile</th></tr></thead><tbody>{Object.entries(columnStats).map(([key, value]) => <tr key={key}><td><strong>{humanize(key)}</strong></td><td>{typeof value === 'object' && value !== null ? <div className="stat-chip-list">{Object.entries(value).map(([stat, val]) => <span key={stat}><small>{humanize(stat)}</small><b>{displayValue(val)}</b></span>)}</div> : displayValue(value)}</td></tr>)}</tbody></table></div>
    </section>}
    {correlations && <DataObjectView title="Relationships & correlations" data={correlations} />}
    {insights && <DataObjectView title="Insights & recommendations" data={insights} />}
    {results.outliers && <DataObjectView title="Outlier analysis" data={results.outliers} />}
    {results.categorical_analysis && <DataObjectView title="Categorical analysis" data={results.categorical_analysis} />}
    {mainSections.length > 0 && <details className="report-raw"><summary>Additional analysis details</summary><pre>{JSON.stringify(Object.fromEntries(mainSections), null, 2)}</pre></details>}
    {!Object.keys(results).length && <div className="report-empty">The API returned no analytics result sections.</div>}
  </div>
}

function RepresentationReportView({ result }: { result: any }) {
  const quality = result?.quality ?? {}
  const tables = Array.isArray(result?.tables) ? result.tables : []
  return <div className="report-shell">
    <div className="report-title-row"><div><span className="report-kicker">UDRE / UNIVERSAL DATA REPRESENTATION</span><h3>Representation overview</h3><p>Normalized data artifact and source structure.</p></div><span className={`report-status ${result?.artifact_saved ? 'completed' : ''}`}>{result?.artifact_saved ? 'Artifact saved' : 'Created'}</span></div>
    <div className="report-metric-grid">
      <ReportMetric label="Rows" value={quality.total_rows ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} />
      <ReportMetric label="Columns" value={quality.total_columns ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} />
      <ReportMetric label="Completeness" value={quality.completeness != null ? `${quality.completeness}%` : 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} tone="score" />
      <ReportMetric label="Missing values" value={quality.missing_values ?? 'ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â'} tone={Number(quality.missing_values) > 0 ? 'warning' : 'good'} />
    </div>
    <div className="report-two-col">
      <DataObjectView title="Representation metadata" data={{ representation_id: result?.representation_id, file_id: result?.file_id, content_type: result?.content_type, artifact_saved: result?.artifact_saved, schema_available: result?.schema_available, source_format_supported: result?.source_format_supported }} />
      <DataObjectView title="Source quality summary" data={quality} />
    </div>
    <section className="report-section"><div className="report-section-heading"><h4>Represented tables</h4><span>{tables.length} tables</span></div>
      {tables.length ? <div className="report-table-wrap"><table className="report-table"><thead><tr><th>Table</th><th>Rows</th><th>Columns</th></tr></thead><tbody>{tables.map((table: any, index: number) => <tr key={table.name ?? index}><td><strong>{table.name ?? `Table ${index + 1}`}</strong></td><td>{displayValue(table.row_count ?? table.total_rows)}</td><td>{displayValue(table.column_count ?? table.total_columns)}</td></tr>)}</tbody></table></div> : <div className="report-empty">No table metadata was returned.</div>}
    </section>
    <details className="report-raw"><summary>Full representation payload</summary><pre>{JSON.stringify(result, null, 2)}</pre></details>
  </div>
}

function App() {
  const [active, setActive] = useState('Dashboard')
  const [apiOnline, setApiOnline] = useState(false)
  const [checking, setChecking] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? '')
  const [user, setUser] = useState<User | null>(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [loginBusy, setLoginBusy] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)

  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [datasetTotal, setDatasetTotal] = useState(0)
  const [datasetsLoading, setDatasetsLoading] = useState(false)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [uploadBusy, setUploadBusy] = useState(false)
  const [operationBusy, setOperationBusy] = useState<number | null>(null)
  const [qualityReport, setQualityReport] = useState<any>(null)
  const [analyticsReport, setAnalyticsReport] = useState<any>(null)
  const [representationResult, setRepresentationResult] = useState<any>(null)

  const roles = user?.roles ?? []
  const canWrite = roles.includes('admin') || roles.includes('data_steward')
  const canAnalyze = roles.includes('admin') || roles.includes('data_steward') ||
    roles.includes('analyst')
  const canRepresent = canAnalyze

  const notify = useCallback((kind: Notice['kind'], text: string) => {
    setNotice({ kind, text })
  }, [])

  const checkBackend = useCallback(async () => {
    setChecking(true)
    try {
      const response = await fetch(`${API_BASE_URL}/health`)
      setApiOnline(response.ok)
    } catch {
      setApiOnline(false)
    } finally {
      setChecking(false)
    }
  }, [])

  const loadDatasets = useCallback(async (accessToken: string) => {
    setDatasetsLoading(true)
    try {
      const result = await apiRequest<{
        total: number
        sources: Dataset[]
      }>('/api/v1/ingestion/sources?limit=100&offset=0', accessToken)

      setDatasets(result.sources ?? [])
      setDatasetTotal(result.total ?? 0)
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Could not load datasets.')
    } finally {
      setDatasetsLoading(false)
    }
  }, [])

  const verifySession = useCallback(async (accessToken: string) => {
    try {
      const result = await apiRequest<User>('/api/v1/security/me', accessToken)
      setUser(result)
      await loadDatasets(accessToken)
    } catch {
      sessionStorage.removeItem(TOKEN_KEY)
      setToken('')
      setUser(null)
    } finally {
      setAuthLoading(false)
    }
  }, [loadDatasets])

  useEffect(() => {
    void checkBackend()
    const timer = window.setInterval(() => void checkBackend(), 30000)
    return () => window.clearInterval(timer)
  }, [checkBackend])

  useEffect(() => {
    if (token) {
      void verifySession(token)
    } else {
      setAuthLoading(false)
    }
  }, [token, verifySession])

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoginBusy(true)
    setNotice(null)

    try {
      const result = await apiRequest<{
        access_token: string
        user: User
      }>('/api/v1/security/login', undefined, {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      })

      sessionStorage.setItem(TOKEN_KEY, result.access_token)
      setToken(result.access_token)
      setUser(result.user)
      setPassword('')
      notify('success', `Signed in as ${result.user.username}.`)
      await loadDatasets(result.access_token)
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Login failed.')
    } finally {
      setLoginBusy(false)
    }
  }

  function logout() {
    sessionStorage.removeItem(TOKEN_KEY)
    setToken('')
    setUser(null)
    setDatasets([])
    setDatasetTotal(0)
    setSelectedFile(null)
    setQualityReport(null)
    setAnalyticsReport(null)
    setRepresentationResult(null)
    setActive('Dashboard')
    notify('info', 'You have been signed out.')
  }

  async function handleUpload() {
    if (!selectedFile || !token) return

    setUploadBusy(true)
    setNotice(null)

    try {
      const body = new FormData()
      body.append('file', selectedFile)

      const result = await apiRequest<{
        message: string
        data: { file_id: number; filename: string; file_type: string; file_size_bytes: number; sha256: string; status: string }
      }>('/api/v1/ingestion/upload', token, {
        method: 'POST',
        body,
      })

      notify('success', `${result.data.filename} uploaded successfully. Dataset ID: ${result.data.file_id}`)
      setSelectedFile(null)

      const input = document.getElementById('udip-file-input') as HTMLInputElement | null
      if (input) input.value = ''

      await loadDatasets(token)
      setActive('Data Sources')
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Upload failed.')
    } finally {
      setUploadBusy(false)
    }
  }

  async function runQuality(fileId: number) {
    if (!token) return
    setOperationBusy(fileId)
    setQualityReport(null)

    try {
      const result = await apiRequest<any>(
        `/api/v1/data-quality/analyze/${fileId}`,
        token,
        { method: 'POST' },
      )
      setQualityReport(result.report)
      setActive('Data Quality')
      notify('success', 'Data quality analysis completed.')
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Quality analysis failed.')
    } finally {
      setOperationBusy(null)
    }
  }

  async function runAnalytics(fileId: number) {
    if (!token) return
    setOperationBusy(fileId)
    setAnalyticsReport(null)

    try {
      const result = await apiRequest<any>(
        '/api/v1/analytics/reports',
        token,
        {
          method: 'POST',
          body: JSON.stringify({ source_file_id: fileId }),
        },
      )
      setAnalyticsReport(result)
      setActive('Analytics')
      notify('success', 'Analytics report generated.')
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Analytics failed.')
    } finally {
      setOperationBusy(null)
    }
  }

  async function createRepresentation(fileId: number) {
    if (!token) return
    setOperationBusy(fileId)
    setRepresentationResult(null)

    try {
      const result = await apiRequest<any>(
        `/api/v1/representations/from-file/${fileId}`,
        token,
        { method: 'POST' },
      )
      setRepresentationResult(result)
      setActive('Representations')
      notify('success', 'Universal representation created.')
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Representation creation failed.')
    } finally {
      setOperationBusy(null)
    }
  }

  const filteredNavigation = navigation.map(group => ({
    ...group,
    items: group.items.filter(item => item.name.toLowerCase().includes(search.toLowerCase())),
  })).filter(group => group.items.length > 0)

  if (authLoading) {
    return <div className="auth-screen"><div className="auth-card"><LoaderCircle className="spin" /><p>Verifying UDIP session...</p></div></div>
  }

  if (!user || !token) {
    return (
      <div className="auth-screen">
        <form className="auth-card" onSubmit={handleLogin}>
          <div className="auth-brand">
            <div className="brand-mark"><Layers3 size={22} /></div>
            <div><div className="brand-name">UDIP<span>.</span></div><div className="brand-subtitle">UNIVERSAL DATA INTELLIGENCE</div></div>
          </div>
          <div className="auth-heading">
            <div className="eyebrow"><span /> SECURE WORKSPACE</div>
            <h1>Welcome back.</h1>
            <p>Sign in to access your data intelligence workspace.</p>
          </div>
          {notice && <div className={`notice ${notice.kind}`}>{notice.text}</div>}
          <label className="auth-label">Username
            <input autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required maxLength={100} placeholder="Enter your username" />
          </label>
          <label className="auth-label">Password
            <input type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required maxLength={256} placeholder="Enter your password" />
          </label>
          <button className="primary-button auth-submit" disabled={loginBusy}>
            {loginBusy ? <LoaderCircle size={15} className="spin" /> : <LockKeyhole size={15} />}
            {loginBusy ? 'Signing in...' : 'Sign in securely'}
          </button>
          <div className="auth-foot"><ShieldCheck size={14} /> Protected by UDIP role-based access control.</div>
          <div className="auth-api">{apiOnline ? 'API reachable' : 'API not connected'} ? <button type="button" onClick={() => void checkBackend()}>Check connection</button></div>
        </form>
      </div>
    )
  }

  return (
    <div className="app-shell">
      {menuOpen && <button className="mobile-overlay" aria-label="Close menu" onClick={() => setMenuOpen(false)} />}
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><Layers3 size={21} /></div>
          <div><div className="brand-name">UDIP<span>.</span></div><div className="brand-subtitle">UNIVERSAL DATA INTELLIGENCE</div></div>
          <button className="icon-button sidebar-close" onClick={() => setMenuOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>

        <div className="workspace">
          <div className="workspace-avatar">U</div>
          <div className="workspace-copy"><strong>UDIP Workspace</strong><span>{user.username}</span></div>
          <ChevronDown size={15} />
        </div>

        <div className="search-box">
          <Search size={15} />
          <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search modules..." />
          <span>Ctrl K</span>
        </div>

        <nav className="navigation">
          {filteredNavigation.map(group => (
            <div className="nav-group" key={group.title}>
              <div className="nav-label">{group.title}</div>
              {group.items.map(item => {
                const Icon = item.icon
                return <button key={item.name} className={`nav-item ${active === item.name ? 'active' : ''}`} onClick={() => { setActive(item.name); setMenuOpen(false) }}><Icon size={17} /><span>{item.name}</span>{item.name === 'Dashboard' && <i />}</button>
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card"><div className="help-icon"><Sparkles size={17} /></div><div><strong>Need assistance?</strong><span>Explore platform guidance</span></div><ArrowUpRight size={14} /></div>
          <div className="profile">
            <div className="profile-avatar">{user.username.slice(0, 2).toUpperCase()}</div>
            <div className="profile-copy"><strong>{user.username}</strong><span>{roles.join(', ')}</span></div>
            <button className="icon-button" title="Sign out" onClick={logout}><LogOut size={16} /></button>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button mobile-menu" onClick={() => setMenuOpen(true)} aria-label="Open menu"><Menu size={19} /></button>
            <div className="breadcrumb">Workspace <span>/</span> <strong>{active}</strong></div>
          </div>
          <div className="topbar-right">
            <button className={`connection ${apiOnline ? 'online' : 'offline'}`} onClick={() => void checkBackend()}><i />{checking ? 'Checking API' : apiOnline ? 'API Connected' : 'API Disconnected'}<RefreshCw size={12} /></button>
            <button className="icon-button notification" aria-label="Notifications"><Bell size={18} /><i /></button>
            <div className="top-divider" />
            <div className="profile-avatar small">{user.username.slice(0, 2).toUpperCase()}</div>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome">
            <div><div className="eyebrow"><span /> INTELLIGENCE WORKSPACE</div><h1>{active === 'Dashboard' ? `Good to see you, ${user.username}.` : active}</h1><p>Your unified environment for data operations and intelligence.</p></div>
            <div className="date-label">{new Date().toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' })}</div>
          </section>

          {notice && <div className={`notice ${notice.kind}`}><span>{notice.kind === 'error' ? <AlertCircle size={15} /> : <CheckCircle2 size={15} />}</span>{notice.text}<button onClick={() => setNotice(null)} aria-label="Dismiss"><X size={14} /></button></div>}

          {active === 'Dashboard' && <>
            <section className="hero">
              <div className="hero-copy">
                <div className="hero-kicker"><Sparkles size={13} /> YOUR DATA. ONE INTELLIGENT PLATFORM.</div>
                <h2>Turn complex data into<br /><em>meaningful intelligence.</em></h2>
                <p>Ingest, understand, transform and analyze your data through one connected workspace.</p>
                <button className="primary-button" onClick={() => setActive('Data Sources')}>Explore data workspace <ArrowUpRight size={15} /></button>
              </div>
              <div className="hero-art"><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="art-core"><Layers3 size={42} /></div><div className="art-node node-one"><Database size={17} /></div><div className="art-node node-two"><Activity size={17} /></div><div className="art-node node-three"><ShieldCheck size={17} /></div></div>
            </section>

            <div className="section-heading"><div><h2>Platform overview</h2><p>Live data from your authenticated workspace</p></div><span className="preview-tag">LIVE WORKSPACE</span></div>

            <section className="metrics">
              <article className="metric"><div className="metric-top"><div className="metric-icon lavender"><Database size={18} /></div><span>DATA LAYER</span></div><strong>{datasetTotal}</strong><p>Accessible data sources</p><small>From your UDIP account</small></article>
              <article className="metric"><div className="metric-top"><div className="metric-icon sage"><Layers3 size={18} /></div><span>PROCESSING</span></div><strong>5</strong><p>Core platform layers</p><small>Ingestion to intelligence</small></article>
              <article className="metric"><div className="metric-top"><div className="metric-icon blue"><Workflow size={18} /></div><span>ORCHESTRATION</span></div><strong>Active</strong><p>Workflow engine</p><small>API-backed operations</small></article>
              <article className="metric"><div className="metric-top"><div className="metric-icon sand"><ShieldCheck size={18} /></div><span>GOVERNANCE</span></div><strong>Enabled</strong><p>Security framework</p><small>Role: {roles.join(', ')}</small></article>
            </section>

            <section className="dashboard-grid">
              <article className="panel chart-panel">
                <div className="panel-heading"><div><h3>Workspace activity</h3><p>Illustrative activity trend</p></div><span className="chart-period">SAMPLE DATA <ChevronDown size={12} /></span></div>
                <div className="chart-legend"><i /> Illustrative index</div>
                <div className="chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData} margin={{ top: 10, right: 5, left: -20, bottom: 0 }}><defs><linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#9b89c6" stopOpacity={0.22} /><stop offset="100%" stopColor="#9b89c6" stopOpacity={0.01} /></linearGradient></defs><CartesianGrid stroke="#f0edf2" vertical={false} /><XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: '#aaa5b1', fontSize: 10 }} /><YAxis tickLine={false} axisLine={false} tick={{ fill: '#aaa5b1', fontSize: 10 }} /><Tooltip contentStyle={{ border: '1px solid #eeeaf1', borderRadius: 9, fontSize: 11 }} /><Area type="monotone" dataKey="value" stroke="#9683bd" strokeWidth={2.5} fill="url(#activityFill)" /></AreaChart></ResponsiveContainer></div>
              </article>

              <article className="panel health-panel">
                <div className="panel-heading"><div><h3>System status</h3><p>Backend connectivity</p></div><span className={`health-tag ${apiOnline ? 'online' : 'offline'}`}>{apiOnline ? 'Operational' : 'Not connected'}</span></div>
                <div className="health-main"><div className={`health-symbol ${apiOnline ? 'online' : ''}`}><Activity size={23} /></div><div><strong>{apiOnline ? 'Backend is reachable' : 'Waiting for backend'}</strong><span>{apiOnline ? 'UDIP API health check successful.' : 'Check that the UDIP backend service is running.'}</span></div></div>
                <div className="health-row"><span>API endpoint</span><code>{API_BASE_URL || 'Same-origin / Vite proxy'}</code></div>
                <div className="health-row"><span>Health route</span><code>/health</code></div>
                <div className="health-row"><span>Session</span><strong>Authenticated</strong></div>
                <button className="secondary-button full-button" onClick={() => void checkBackend()}><RefreshCw size={14} /> Check connection</button>
              </article>
            </section>

            <section className="lower-grid">
              <article className="panel">
                <div className="panel-heading"><div><h3>Platform modules</h3><p>Core capabilities of UDIP</p></div><span className="module-count">04</span></div>
                <div className="module-list">{modules.map(module => { const Icon = module.icon; return <button className="module-item" key={module.name} onClick={() => setActive(module.target)}><div className={`module-icon ${module.tone}`}><Icon size={17} /></div><div><strong>{module.name}</strong><small>{module.description}</small></div><ArrowUpRight size={15} /></button> })}</div>
              </article>
              <article className="panel upload-panel">
                <div className="panel-heading"><div><h3>Bring in your data</h3><p>Upload to your authenticated workspace</p></div><FileSpreadsheet size={19} /></div>
                {canWrite ? <>
                  <label className="upload-area"><input id="udip-file-input" type="file" accept=".csv,.xlsx,.xls,.json,.txt,.pdf" onChange={e => setSelectedFile(e.target.files?.[0] ?? null)} /><div className="upload-symbol"><FileUp size={22} /></div><strong>{selectedFile?.name ?? 'Choose a data file'}</strong><span>CSV, Excel, JSON, TXT or PDF</span><small>Server upload limit applies</small></label>
                  <button className="primary-button upload-submit" disabled={!selectedFile || uploadBusy} onClick={() => void handleUpload()}>{uploadBusy ? <LoaderCircle size={14} className="spin" /> : <UploadCloud size={14} />}{uploadBusy ? 'Uploading...' : 'Upload dataset'}</button>
                </> : <div className="permission-note"><LockKeyhole size={17} /> Your role has read access. A data steward or administrator can upload datasets.</div>}
                <div className="upload-note"><ShieldCheck size={14} /> Authenticated upload with server-side permission checks.</div>
              </article>
            </section>
          </>}

          {active === 'Data Sources' && <section className="panel data-panel">
            <div className="panel-heading"><div><h3>Registered datasets</h3><p>{datasetTotal} accessible datasets in your workspace</p></div><button className="secondary-button" onClick={() => void loadDatasets(token)}><RefreshCw size={13} /> Refresh</button></div>
            {canWrite && <div className="inline-upload">
              <label className="upload-area"><input type="file" accept=".csv,.xlsx,.xls,.json,.txt,.pdf" onChange={e => setSelectedFile(e.target.files?.[0] ?? null)} /><div className="upload-symbol"><FileUp size={20} /></div><strong>{selectedFile?.name ?? 'Choose a dataset to upload'}</strong><span>CSV, Excel, JSON, TXT or PDF</span></label>
              <button className="primary-button upload-submit" disabled={!selectedFile || uploadBusy} onClick={() => void handleUpload()}>{uploadBusy ? 'Uploading...' : 'Upload dataset'}</button>
            </div>}
            {datasetsLoading ? <div className="empty-state"><LoaderCircle className="spin" /> Loading datasets...</div> : datasets.length === 0 ? <div className="empty-state"><Database size={25} /><strong>No accessible datasets found</strong><span>Upload a dataset or ask an administrator to grant access.</span></div> :
              <div className="table-wrap"><table className="dataset-table"><thead><tr><th>Dataset</th><th>Type</th><th>Status</th><th>Created</th><th>Operations</th></tr></thead><tbody>
                {datasets.map(item => <tr key={item.file_id}><td><strong>{item.filename}</strong><small>ID #{item.file_id}</small></td><td>{item.file_type.toUpperCase()}</td><td><span className="status-pill">{item.status}</span></td><td>{item.created_at ? new Date(item.created_at).toLocaleDateString('en-IN') : '?'}</td><td><div className="table-actions">
                  {canRepresent && <button disabled={operationBusy === item.file_id} onClick={() => void createRepresentation(item.file_id)} title="Create representation"><Layers3 size={15} /></button>}
                  {canAnalyze && <button disabled={operationBusy === item.file_id} onClick={() => void runQuality(item.file_id)} title="Analyze quality"><CheckCircle2 size={15} /></button>}
                  {canAnalyze && <button disabled={operationBusy === item.file_id} onClick={() => void runAnalytics(item.file_id)} title="Generate analytics"><BarChart3 size={15} /></button>}
                  {operationBusy === item.file_id && <LoaderCircle size={14} className="spin" />}
                </div></td></tr>)}
              </tbody></table></div>}
          </section>}

          {active === 'Data Quality' && <section className="panel data-panel">
            <div className="panel-heading"><div><h3>Data quality analysis</h3><p>Run quality checks on an accessible dataset.</p></div><CheckCircle2 size={20} /></div>
            {!canAnalyze ? <div className="permission-note"><LockKeyhole size={17} /> Your role cannot run quality analysis.</div> : datasets.length === 0 ? <div className="empty-state">No accessible datasets. Load datasets first.</div> :
              <div className="operation-list">{datasets.map(item => <div className="operation-row" key={item.file_id}><div><strong>{item.filename}</strong><small>Dataset #{item.file_id} ? {item.file_type.toUpperCase()}</small></div><button className="secondary-button" disabled={operationBusy === item.file_id} onClick={() => void runQuality(item.file_id)}>{operationBusy === item.file_id ? 'Analyzing...' : 'Analyze quality'}</button></div>)}</div>}
            {qualityReport && <QualityReportView report={qualityReport} />}
          </section>}

          {active === 'Analytics' && <section className="panel data-panel">
            <div className="panel-heading"><div><h3>Dataset analytics</h3><p>Generate statistical and structural insights.</p></div><Activity size={20} /></div>
            {!canAnalyze ? <div className="permission-note"><LockKeyhole size={17} /> Your role cannot run analytics.</div> :
              <div className="operation-list">{datasets.map(item => <div className="operation-row" key={item.file_id}><div><strong>{item.filename}</strong><small>Dataset #{item.file_id}</small></div><button className="secondary-button" disabled={operationBusy === item.file_id} onClick={() => void runAnalytics(item.file_id)}>{operationBusy === item.file_id ? 'Analyzing...' : 'Generate report'}</button></div>)}</div>}
            {analyticsReport && <AnalyticsReportView report={analyticsReport} />}
          </section>}

          {active === 'Representations' && <section className="panel data-panel">
            <div className="panel-heading"><div><h3>Universal data representation</h3><p>Normalize a source dataset into UDRE.</p></div><Layers3 size={20} /></div>
            <div className="operation-list">{datasets.map(item => <div className="operation-row" key={item.file_id}><div><strong>{item.filename}</strong><small>Dataset #{item.file_id}</small></div><button className="secondary-button" disabled={!canRepresent || operationBusy === item.file_id} onClick={() => void createRepresentation(item.file_id)}>{operationBusy === item.file_id ? 'Processing...' : 'Create representation'}</button></div>)}</div>
            {representationResult && <RepresentationReportView result={representationResult} />}
          </section>}
          {active === 'Data Integration' && <DataIntegrationWorkspace token={token} datasets={datasets} canRun={canAnalyze} notify={notify} userId={user?.id ?? 0} />}
            {active === 'Workflow' && <WorkflowWorkspace token={token} datasets={datasets} canRun={canAnalyze} notify={notify} />}
            {active === 'Data Cleaning' && <DataCleaningWorkspace token={token} datasets={datasets} canRun={canAnalyze} notify={notify} />}
            {['Security & Access', 'Data Governance'].includes(active) && <section className="panel data-panel">
              <div className="panel-heading"><div><h3>{active}</h3><p>Workspace integration is pending.</p></div><ShieldCheck size={20} /></div>
              <div className="empty-state"><Workflow size={25} /><strong>Module integration pending</strong><span>Existing backend endpoints remain available in the API documentation.</span><button className="secondary-button" onClick={() => setActive('Data Sources')}>Return to datasets</button></div>
            </section>}

          <footer className="footer"><span>UDIP <b>Â·</b> Universal Data Intelligence Platform</span><span>Authenticated workspace <b>Â·</b> Version 0.1.0</span></footer>
        </div>
      </main>
    </div>
  )
}

export default App

