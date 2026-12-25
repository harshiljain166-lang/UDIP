import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ArrowDownToLine, ArrowRight, CheckCircle2, Clock3, Database,
  GitMerge, History, LoaderCircle, Play, RefreshCw, Rows3,
  ShieldCheck, Table2, Workflow, XCircle
} from 'lucide-react'
import './DataIntegration.css'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')

type Dataset = {
  file_id: number
  filename: string
  file_type: string
  status: string
  owner_id: number
  created_at: string | null
}

type Notice = (kind: 'success' | 'error' | 'info', text: string) => void

type Job = {
  id: string
  operation: string
  status: string
  configuration?: Record<string, unknown>
  error_message?: string | null
  result_id?: string | null
  created_at?: string | null
  completed_at?: string | null
}

type Result = {
  id: string
  job_id: string
  artifact_format: string
  row_count: number
  column_count: number
  schema: Array<{ name: string; data_type: string; nullable?: boolean }>
  details?: Record<string, unknown>
  created_at?: string | null
}

type Lineage = {
  source_file_id: number
  source_filename: string
  source_format: string
  input_row_count: number
  output_row_count: number
  transformation_details?: Record<string, unknown>
}

type Props = {
  token: string
  datasets: Dataset[]
  canRun: boolean
  notify: Notice
  userId: number
}

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const body = await response.json()
      message = body.detail || body.message || message
    } catch {
      // Keep the HTTP status message.
    }
    throw new Error(message)
  }

  return response.json() as Promise<T>
}

function formatDate(value?: string | null) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

function statusClass(status: string) {
  if (status === 'completed') return 'di-status completed'
  if (status === 'failed') return 'di-status failed'
  if (status === 'running') return 'di-status running'
  return 'di-status queued'
}

export default function DataIntegrationWorkspace({ token, datasets, canRun, notify, userId }: Props) {
  const supportedDatasets = useMemo(
    () => datasets.filter(item =>
      item.status === 'uploaded' &&
      ['csv', 'xlsx', 'json'].includes(item.file_type.toLowerCase().replace('.', ''))
    ),
    [datasets],
  )

  const [operation, setOperation] = useState<'join' | 'concatenate'>('join')
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [joinHow, setJoinHow] = useState('inner')
  const [leftKey, setLeftKey] = useState('')
  const [rightKey, setRightKey] = useState('')
  const [schemaPolicy, setSchemaPolicy] = useState('union')
  const [deduplicate, setDeduplicate] = useState(false)
  const [outputName, setOutputName] = useState('integrated_dataset')
  const [busy, setBusy] = useState(false)
  const [jobs, setJobs] = useState<Job[]>([])
  const [selectedJob, setSelectedJob] = useState<Job | null>(null)
  const [result, setResult] = useState<Result | null>(null)
  const [lineage, setLineage] = useState<Lineage[]>([])
  const [loadingHistory, setLoadingHistory] = useState(false)

  const selectedDatasets = useMemo(
    () => selectedIds.map(id => supportedDatasets.find(item => item.file_id === id))
      .filter((item): item is Dataset => Boolean(item)),
    [selectedIds, supportedDatasets],
  )

  const loadJobs = useCallback(async () => {
    if (!token) return
    setLoadingHistory(true)
    try {
      const response = await request<{ count: number; jobs: Job[] }>(
        '/api/v1/data-integration/jobs?limit=50',
        token,
      )
      setJobs(response.jobs ?? [])
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Could not load integration jobs.')
    } finally {
      setLoadingHistory(false)
    }
  }, [token, notify])

  useEffect(() => {
    void loadJobs()
  }, [loadJobs])

  useEffect(() => {
    setSelectedIds(current =>
      current.filter(id => supportedDatasets.some(dataset => dataset.file_id === id)),
    )
  }, [supportedDatasets])

  const toggleDataset = (id: number) => {
    setSelectedIds(current => {
      if (current.includes(id)) return current.filter(item => item !== id)
      if (current.length >= 50) {
        notify('info', 'A maximum of 50 datasets can be selected.')
        return current
      }
      return [...current, id]
    })
  }

  const openJob = async (job: Job) => {
    setSelectedJob(job)
    setResult(null)
    setLineage([])
    if (job.status !== 'completed') return

    try {
      const data = await request<Result>(
        `/api/v1/data-integration/jobs/${job.id}/result`,
        token,
      )
      setResult(data)
      const lineageResponse = await request<{ lineage: Lineage[] }>(
        `/api/v1/data-integration/lineage/${data.id}`,
        token,
      )
      setLineage(lineageResponse.lineage ?? [])
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Could not load job result.')
    }
  }

  const runIntegration = async () => {
    if (!canRun) {
      notify('error', 'Your account does not have permission to run data integration.')
      return
    }
    if (selectedIds.length < 2) {
      notify('error', 'Select at least two supported datasets.')
      return
    }
    if (!outputName.trim()) {
      notify('error', 'Enter an output dataset name.')
      return
    }
    if (operation === 'join' && (!leftKey.trim() || !rightKey.trim())) {
      notify('error', 'Enter the matching column name for both datasets.')
      return
    }

    const aliases = selectedDatasets.map((_, index) => `source_${index + 1}`)
    const stage = operation === 'join'
      ? {
          name: 'join_sources',
          operation: 'join',
          left: aliases[0],
          right: aliases[1],
          left_on: leftKey.trim(),
          right_on: rightKey.trim(),
          how: joinHow,
          output: outputName.trim(),
        }
      : {
          name: 'concatenate_sources',
          operation: 'concatenate',
          datasets: aliases,
          schema_policy: schemaPolicy,
          deduplicate,
          source_column: 'source_dataset',
          output: outputName.trim(),
        }

    const payload = {
      owner_id: userId,
      operation,
      sources: selectedDatasets.map((dataset, index) => ({
        source_file_id: dataset.file_id,
        alias: aliases[index],
      })),
      configuration: {
        stages: [stage],
        final_dataset: outputName.trim(),
      },
    }

    setBusy(true)
    setResult(null)
    setLineage([])
    setSelectedJob(null)

    try {
      const created = await request<{ job_id: string; status: string; operation: string }>(
        '/api/v1/data-integration/jobs',
        token,
        { method: 'POST', body: JSON.stringify(payload) },
      )

      const executed = await request<{ status: string; result: Result }>(
        `/api/v1/data-integration/jobs/${created.job_id}/execute`,
        token,
        { method: 'POST' },
      )

      setSelectedJob({
        id: created.job_id,
        operation,
        status: executed.status,
        result_id: executed.result.id,
      })
      setResult(executed.result)

      const lineageResponse = await request<{ lineage: Lineage[] }>(
        `/api/v1/data-integration/lineage/${executed.result.id}`,
        token,
      )
      setLineage(lineageResponse.lineage ?? [])
      notify('success', 'Integration completed. Your output is ready.')
      await loadJobs()
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Integration failed.')
      await loadJobs()
    } finally {
      setBusy(false)
    }
  }

  const downloadResult = async () => {
    if (!result) return
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/data-integration/results/${result.id}/download`,
        { headers: { Authorization: `Bearer ${token}` } },
      )
      if (!response.ok) {
        let message = `Download failed (${response.status})`
        try {
          const body = await response.json()
          message = body.detail || message
        } catch {
          // Keep status message.
        }
        throw new Error(message)
      }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `udip_${outputName.trim() || 'integrated_dataset'}.csv`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
      notify('success', 'Integrated CSV download started.')
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Download failed.')
    }
  }

  return (
    <section className="di-workspace">
      <div className="di-hero">
        <div className="di-hero-icon"><Workflow size={23} /></div>
        <div className="di-hero-copy">
          <span className="di-eyebrow">DATA ENGINEERING / WORKSPACE</span>
          <h2>Data Integration</h2>
          <p>Combine datasets, align schemas and create traceable integrated outputs.</p>
        </div>
        <div className="di-hero-meta">
          <span><ShieldCheck size={15} /> Governed execution</span>
          <span><Database size={15} /> {supportedDatasets.length} available sources</span>
        </div>
      </div>

      <div className="di-summary-grid">
        <div className="di-summary-card">
          <span>Available datasets</span>
          <strong>{supportedDatasets.length}</strong>
          <small>CSV · XLSX · JSON</small>
        </div>
        <div className="di-summary-card">
          <span>Integration jobs</span>
          <strong>{jobs.length}</strong>
          <small>Recent job history</small>
        </div>
        <div className="di-summary-card">
          <span>Selected sources</span>
          <strong>{selectedIds.length}</strong>
          <small>Minimum 2 required</small>
        </div>
      </div>

      <div className="di-main-grid">
        <div className="di-panel">
          <div className="di-panel-heading">
            <div>
              <span className="di-eyebrow">STEP 01</span>
              <h3>Choose source datasets</h3>
              <p>Select the uploaded datasets that will participate in this integration.</p>
            </div>
            <span className="di-count">{selectedIds.length} selected</span>
          </div>

          {supportedDatasets.length === 0 ? (
            <div className="di-empty">
              <Database size={27} />
              <strong>No supported datasets available</strong>
              <span>Upload CSV, XLSX or JSON files in Data Sources first.</span>
            </div>
          ) : (
            <div className="di-source-list">
              {supportedDatasets.map(dataset => {
                const checked = selectedIds.includes(dataset.file_id)
                return (
                  <label className={`di-source-row ${checked ? 'selected' : ''}`} key={dataset.file_id}>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleDataset(dataset.file_id)}
                    />
                    <span className="di-source-icon"><Table2 size={17} /></span>
                    <span className="di-source-info">
                      <strong>{dataset.filename}</strong>
                      <small>Source #{dataset.file_id} · {dataset.file_type.toUpperCase()}</small>
                    </span>
                    <span className="di-source-check">{checked ? <CheckCircle2 size={18} /> : null}</span>
                  </label>
                )
              })}
            </div>
          )}
        </div>

        <div className="di-panel">
          <div className="di-panel-heading">
            <div>
              <span className="di-eyebrow">STEP 02</span>
              <h3>Configure transformation</h3>
              <p>Choose how the selected datasets should be combined.</p>
            </div>
            <GitMerge size={21} className="di-muted-icon" />
          </div>

          <div className="di-operation-switch">
            <button
              type="button"
              className={operation === 'join' ? 'active' : ''}
              onClick={() => setOperation('join')}
            >
              <GitMerge size={16} /> Join
            </button>
            <button
              type="button"
              className={operation === 'concatenate' ? 'active' : ''}
              onClick={() => setOperation('concatenate')}
            >
              <Rows3 size={16} /> Concatenate
            </button>
          </div>

          {operation === 'join' ? (
            <div className="di-fields">
              <label className="di-field">
                <span>Join type</span>
                <select value={joinHow} onChange={event => setJoinHow(event.target.value)}>
                  <option value="inner">Inner — matching rows only</option>
                  <option value="left">Left — keep all left rows</option>
                  <option value="right">Right — keep all right rows</option>
                  <option value="outer">Outer — keep all rows</option>
                </select>
              </label>
              <div className="di-key-grid">
                <label className="di-field">
                  <span>Left matching column</span>
                  <input value={leftKey} onChange={event => setLeftKey(event.target.value)} placeholder="e.g. customer_id" />
                </label>
                <label className="di-field">
                  <span>Right matching column</span>
                  <input value={rightKey} onChange={event => setRightKey(event.target.value)} placeholder="e.g. customer_id" />
                </label>
              </div>
              <div className="di-hint">
                Join currently uses the first two selected datasets. Column names must match the actual source schema.
              </div>
            </div>
          ) : (
            <div className="di-fields">
              <label className="di-field">
                <span>Schema alignment policy</span>
                <select value={schemaPolicy} onChange={event => setSchemaPolicy(event.target.value)}>
                  <option value="union">Union — retain all columns</option>
                  <option value="intersection">Intersection — common columns only</option>
                  <option value="strict">Strict — require identical schemas</option>
                </select>
              </label>
              <label className="di-check-option">
                <input type="checkbox" checked={deduplicate} onChange={event => setDeduplicate(event.target.checked)} />
                <span><strong>Remove duplicate rows</strong><small>Deduplicate the combined dataset.</small></span>
              </label>
              <div className="di-hint">
                All selected datasets will be concatenated in selection order. A source tracking column will be added.
              </div>
            </div>
          )}

          <label className="di-field di-output-field">
            <span>Output dataset name</span>
            <input value={outputName} onChange={event => setOutputName(event.target.value)} maxLength={100} placeholder="integrated_dataset" />
          </label>

          <div className="di-run-footer">
            <span>{selectedIds.length < 2 ? 'Select at least two datasets to continue.' : `${selectedIds.length} source datasets ready`}</span>
            <button type="button" className="di-run-button" onClick={() => void runIntegration()} disabled={busy || !canRun || selectedIds.length < 2}>
              {busy ? <LoaderCircle size={17} className="di-spin" /> : <Play size={16} />}
              {busy ? 'Executing...' : 'Run integration'}
              {!busy && <ArrowRight size={16} />}
            </button>
          </div>
          {!canRun && <p className="di-permission-note">Your current role does not have integration execution permission.</p>}
        </div>
      </div>

      {result && (
        <div className="di-panel di-result-panel">
          <div className="di-panel-heading">
            <div>
              <span className="di-eyebrow">EXECUTION OUTPUT</span>
              <h3>Integration result</h3>
              <p>Your integrated dataset has been generated successfully.</p>
            </div>
            <span className="di-status completed"><CheckCircle2 size={14} /> Completed</span>
          </div>
          <div className="di-result-metrics">
            <div><span>Output rows</span><strong>{result.row_count.toLocaleString()}</strong></div>
            <div><span>Output columns</span><strong>{result.column_count.toLocaleString()}</strong></div>
            <div><span>Format</span><strong>{result.artifact_format.toUpperCase()}</strong></div>
          </div>
          <div className="di-result-toolbar">
            <div><strong>Output schema</strong><small>{result.schema?.length ?? 0} columns detected</small></div>
            <button type="button" className="di-download-button" onClick={() => void downloadResult()}>
              <ArrowDownToLine size={16} /> Download CSV
            </button>
          </div>
          <div className="di-schema-table-wrap">
            <table className="di-schema-table">
              <thead><tr><th>Column</th><th>Data type</th><th>Nullable</th></tr></thead>
              <tbody>
                {(result.schema ?? []).map((column, index) => (
                  <tr key={`${column.name}-${index}`}>
                    <td>{column.name}</td><td>{column.data_type}</td><td>{column.nullable ? 'Yes' : 'No'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="di-lineage">
            <div className="di-lineage-heading"><Workflow size={17} /><strong>Data lineage</strong><span>{lineage.length} source records</span></div>
            {lineage.map(item => (
              <div className="di-lineage-row" key={item.source_file_id}>
                <Database size={16} />
                <div><strong>{item.source_filename}</strong><small>Source #{item.source_file_id} · {item.source_format.toUpperCase()}</small></div>
                <span>{item.input_row_count.toLocaleString()} input rows</span>
                <ArrowRight size={14} />
                <span>{item.output_row_count.toLocaleString()} output rows</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="di-panel di-history-panel">
        <div className="di-panel-heading">
          <div>
            <span className="di-eyebrow">EXECUTION LOG</span>
            <h3>Integration job history</h3>
            <p>Review previous jobs and inspect their outputs.</p>
          </div>
          <button type="button" className="di-refresh-button" onClick={() => void loadJobs()} disabled={loadingHistory}>
            {loadingHistory ? <LoaderCircle size={16} className="di-spin" /> : <RefreshCw size={16} />}
            Refresh
          </button>
        </div>
        {jobs.length === 0 ? (
          <div className="di-empty compact"><History size={24} /><strong>No integration jobs yet</strong><span>Your completed and failed jobs will appear here.</span></div>
        ) : (
          <div className="di-job-list">
            {jobs.map(job => (
              <button type="button" className={`di-job-row ${selectedJob?.id === job.id ? 'active' : ''}`} key={job.id} onClick={() => void openJob(job)}>
                <span className="di-job-icon"><Workflow size={17} /></span>
                <span className="di-job-info"><strong>{job.operation.toUpperCase()} · {job.id.slice(0, 8)}</strong><small>{formatDate(job.created_at)}</small></span>
                <span className={statusClass(job.status)}>
                  {job.status === 'completed' ? <CheckCircle2 size={13} /> : job.status === 'failed' ? <XCircle size={13} /> : <Clock3 size={13} />}
                  {job.status}
                </span>
                <ArrowRight size={16} className="di-job-arrow" />
              </button>
            ))}
          </div>
        )}
        {selectedJob?.error_message && <div className="di-job-error">{selectedJob.error_message}</div>}
      </div>
    </section>
  )
}
