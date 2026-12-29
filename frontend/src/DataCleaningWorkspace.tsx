import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Download, LoaderCircle, RefreshCw, Sparkles } from 'lucide-react'
import './DataCleaning.css'

type Dataset = {
  file_id: number
  filename: string
  file_type: string
  status: string
}

type Notice = {
  kind: 'success' | 'error' | 'info'
  text: string
}

type Props = {
  token: string
  datasets: Dataset[]
  canRun: boolean
  notify: (kind: Notice['kind'], text: string) => void
}

type Job = {
  job_id: string
  source_file_id: number
  filename?: string
  status: string
  result_id?: string | null
  error_message?: string | null
  created_at?: string | null
  operations?: any[]
  issues?: any[]
}

type CleaningResult = {
  result_id?: string
  job_id?: string
  input_rows?: number
  output_rows?: number
  input_columns?: number
  output_columns?: number
  artifact_format?: string
  operations?: any[]
  issues?: any[]
  summary?: Record<string, any>
}

const API = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')

export default function DataCleaningWorkspace({ token, datasets, canRun, notify }: Props) {
  const [selected, setSelected] = useState('')
  const [missing, setMissing] = useState('none')
  const [duplicates, setDuplicates] = useState('none')
  const [outliers, setOutliers] = useState('none')
  const [caseMode, setCaseMode] = useState('none')
  const [trim, setTrim] = useState(true)
  const [busy, setBusy] = useState(false)
  const [jobs, setJobs] = useState<Job[]>([])
  const [result, setResult] = useState<CleaningResult | null>(null)
  const [activeJob, setActiveJob] = useState<Job | null>(null)
  const [lineage, setLineage] = useState<any>(null)

  const request = async (path: string, options: RequestInit = {}) => {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers,
      },
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      throw new Error(data.detail || data.message || `Request failed (${response.status})`)
    }
    return data
  }

  const loadJobs = useCallback(async () => {
    try {
      const data = await request('/api/v1/data-cleaning/jobs?limit=50')
      setJobs(data.jobs || [])
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Unable to load cleaning jobs.' )
    }
  }, [token])

  useEffect(() => {
    void loadJobs()
  }, [loadJobs])

  const runCleaning = async () => {
    if (!canRun) {
      notify('error', 'Your role does not have permission to run data cleaning.' )
      return
    }
    if (!selected) {
      notify('error', 'Please select a dataset first.' )
      return
    }

    setBusy(true)
    setResult(null)
    setLineage(null)

    try {
      const created = await request('/api/v1/data-cleaning/jobs', {
        method: 'POST',
        body: JSON.stringify({
          source_file_id: Number(selected),
          configuration: {
            missing_value_strategy: missing,
            duplicate_strategy: duplicates,
            outlier_strategy: outliers,
            trim_whitespace: trim,
            case_normalization: caseMode,
          },
        }),
      })

      const job: Job = created.job
      setActiveJob(job)

      const executed = await request(`/api/v1/data-cleaning/jobs/${job.job_id}/execute`, {
        method: 'POST',
      })

      const finalJob = { ...job, ...(executed.job || {}), status: executed.status || 'completed' }
      setActiveJob(finalJob)

      let finalResult: CleaningResult | null = executed.result || null

      if (finalJob.result_id || finalResult?.result_id) {
        const resultId = finalJob.result_id || finalResult?.result_id
        if (resultId) {
          finalResult = await request(`/api/v1/data-cleaning/results/${resultId}`)
          try {
            const lineageData = await request(`/api/v1/data-cleaning/lineage/${resultId}`)
            setLineage(lineageData.lineage_data || lineageData)
          } catch {
            setLineage(null)
          }
        }
      }

      setResult(finalResult)
      await loadJobs()
      notify('success', 'Data cleaning execution completed.' )
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Data cleaning failed.'
      setActiveJob(previous => previous ? { ...previous, status: 'failed', error_message: message } : null)
      notify('error', message )
      await loadJobs()
    } finally {
      setBusy(false)
    }
  }

  const downloadResult = async () => {
    if (!result?.result_id) return
    try {
      const response = await fetch(`${API}/api/v1/data-cleaning/results/${result.result_id}/download`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!response.ok) {
        const data = await response.json().catch(() => ({}))
        throw new Error(data.detail || 'Download failed.')
      }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `cleaned_dataset.${result.artifact_format || 'csv'}`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Download failed.' )
    }
  }

  const readable = (value: any) => {
    if (value === null || value === undefined) return '—'
    if (typeof value === 'object') return JSON.stringify(value)
    return String(value)
  }

  const supported = datasets.filter(item =>
    ['csv', 'xlsx', 'xls', 'json'].includes(item.file_type.toLowerCase()) &&
    ['uploaded', 'processed', 'completed'].includes(item.status.toLowerCase())
  )

  return (
    <section className="panel data-panel cleaning-workspace">
      <div className="panel-heading">
        <div>
          <h3><Sparkles size={19} /> Data Cleaning Workspace</h3>
          <p>Configure, execute and inspect your dataset cleaning pipeline.</p>
        </div>
        <button className="secondary-button" onClick={() => void loadJobs()} disabled={busy}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {!canRun && (
        <div className="cleaning-warning">
          <AlertCircle size={17} /> Your role has read-only access to data cleaning.
        </div>
      )}

      <div className="cleaning-config">
        <div className="cleaning-field cleaning-full">
          <label htmlFor="cleaning-dataset">Source dataset</label>
          <select id="cleaning-dataset" value={selected} onChange={event => setSelected(event.target.value)}>
            <option value="">Select an uploaded dataset</option>
            {supported.map(item => (
              <option key={item.file_id} value={item.file_id}>
                {item.filename} — #{item.file_id}
              </option>
            ))}
          </select>
          {supported.length === 0 && <small>No supported uploaded CSV, Excel or JSON datasets found.</small>}
        </div>

        <div className="cleaning-field">
          <label htmlFor="missing-strategy">Missing values</label>
          <select id="missing-strategy" value={missing} onChange={event => setMissing(event.target.value)}>
            <option value="none">Do nothing</option>
            <option value="drop_rows">Drop rows with missing values</option>
            <option value="fill_mean">Fill with mean</option>
            <option value="fill_median">Fill with median</option>
            <option value="fill_mode">Fill with mode</option>
          </select>
        </div>

        <div className="cleaning-field">
          <label htmlFor="duplicate-strategy">Duplicate records</label>
          <select id="duplicate-strategy" value={duplicates} onChange={event => setDuplicates(event.target.value)}>
            <option value="none">Do nothing</option>
            <option value="drop_exact">Remove exact duplicate rows</option>
          </select>
        </div>

        <div className="cleaning-field">
          <label htmlFor="outlier-strategy">Outliers</label>
          <select id="outlier-strategy" value={outliers} onChange={event => setOutliers(event.target.value)}>
            <option value="none">Do nothing</option>
            <option value="remove">Remove outliers</option>
            <option value="cap">Cap outliers</option>
          </select>
        </div>

        <div className="cleaning-field">
          <label htmlFor="case-mode">Text normalization</label>
          <select id="case-mode" value={caseMode} onChange={event => setCaseMode(event.target.value)}>
            <option value="none">Keep original case</option>
            <option value="lower">Lowercase</option>
            <option value="upper">Uppercase</option>
            <option value="title">Title case</option>
          </select>
        </div>

        <label className="cleaning-checkbox cleaning-full">
          <input type="checkbox" checked={trim} onChange={event => setTrim(event.target.checked)} />
          Trim leading and trailing whitespace
        </label>
      </div>

      <div className="cleaning-actions">
        <button className="primary-button" disabled={!canRun || !selected || busy} onClick={() => void runCleaning()}>
          {busy ? <><LoaderCircle className="cleaning-spin" size={16} /> Processing dataset...</> : <><Sparkles size={16} /> Run cleaning pipeline</>}
        </button>
      </div>

      {activeJob && (
        <div className="cleaning-result">
          <h4>Latest execution</h4>
          <div className="cleaning-status">
            <span>Job: {activeJob.job_id}</span>
            <strong className={activeJob.status === 'failed' ? 'cleaning-failed' : 'cleaning-completed'}>
              {activeJob.status}
            </strong>
          </div>
          {activeJob.error_message && <p className="cleaning-error">{activeJob.error_message}</p>}
        </div>
      )}

      {result && (
        <div className="cleaning-result">
          <div className="cleaning-result-heading">
            <h4><CheckCircle2 size={17} /> Cleaning report</h4>
            {result.result_id && (
              <button className="secondary-button" onClick={() => void downloadResult()}>
                <Download size={14} /> Download cleaned file
              </button>
            )}
          </div>

          <div className="cleaning-metrics">
            <div><small>Input rows</small><strong>{readable(result.input_rows)}</strong></div>
            <div><small>Output rows</small><strong>{readable(result.output_rows)}</strong></div>
            <div><small>Input columns</small><strong>{readable(result.input_columns)}</strong></div>
            <div><small>Output columns</small><strong>{readable(result.output_columns)}</strong></div>
          </div>

          {result.summary && (
            <div className="cleaning-detail">
              <h5>Execution summary</h5>
              <pre>{JSON.stringify(result.summary, null, 2)}</pre>
            </div>
          )}

          {result.operations && result.operations.length > 0 && (
            <div className="cleaning-detail">
              <h5>Operations ({result.operations.length})</h5>
              {result.operations.map((operation: any, index: number) => (
                <div className="cleaning-list-item" key={operation.operation_id || index}>
                  <strong>{operation.operation_type || `Operation ${index + 1}`}</strong>
                  <span>{operation.description || operation.status}</span>
                  {operation.affected_rows !== undefined && <small>Affected rows: {operation.affected_rows}</small>}
                </div>
              ))}
            </div>
          )}

          {result.issues && result.issues.length > 0 && (
            <div className="cleaning-detail">
              <h5>Detected issues ({result.issues.length})</h5>
              {result.issues.map((issue: any, index: number) => (
                <div className="cleaning-list-item" key={issue.issue_id || index}>
                  <strong>{issue.title || issue.code || 'Data issue'}</strong>
                  <span>{issue.description}</span>
                  {issue.recommendation && <small>Recommendation: {issue.recommendation}</small>}
                </div>
              ))}
            </div>
          )}

          {lineage && (
            <div className="cleaning-detail">
              <h5>Data lineage</h5>
              <pre>{JSON.stringify(lineage, null, 2)}</pre>
            </div>
          )}
        </div>
      )}

      <div className="cleaning-history">
        <h4>Cleaning job history</h4>
        {jobs.length === 0 ? (
          <p className="cleaning-muted">No cleaning jobs found yet.</p>
        ) : jobs.map(job => (
          <div className="cleaning-history-row" key={job.job_id}>
            <div>
              <strong>{job.filename || `Dataset #${job.source_file_id}`}</strong>
              <small>{job.job_id}</small>
            </div>
            <span className={job.status === 'failed' ? 'cleaning-failed' : 'cleaning-completed'}>{job.status}</span>
          </div>
        ))}
      </div>
    </section>
  )
}

