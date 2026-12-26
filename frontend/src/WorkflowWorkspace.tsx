import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  Activity, AlertCircle, CheckCircle2, Clock3, Play, Plus,
  RefreshCw, Save, ShieldCheck, Trash2, Workflow
} from 'lucide-react'
import './Workflow.css'

type Dataset = {
  file_id: number
  filename: string
  file_type: string
  status: string
  owner_id: number
  created_at: string | null
}

type Notice = (kind: 'success' | 'error' | 'info', text: string) => void

type TaskType =
  | 'ingestion'
  | 'interpretation'
  | 'representation'
  | 'quality'
  | 'cleaning'
  | 'integration'
  | 'analytics'

type NodeDraft = {
  node_id: string
  name: string
  task_type: TaskType
  source_file_id: number
  integration_source_ids: number[]
  operation: 'join' | 'concatenate' | 'merge'
  depends_on: string[]
}

type WorkflowDefinition = {
  id: number
  name: string
  description?: string
  version?: number
  is_active?: boolean
  definition?: { nodes?: Array<Record<string, unknown>> }
}

type Props = {
  token: string
  datasets: Dataset[]
  canRun: boolean
  notify: Notice
}

const API = '/api/v1/workflows'

const taskTypes: { value: TaskType; label: string; description: string }[] = [
  { value: 'ingestion', label: 'Ingestion', description: 'Validate an existing uploaded source.' },
  { value: 'interpretation', label: 'Interpretation', description: 'Interpret the source data.' },
  { value: 'representation', label: 'Representation', description: 'Create universal data representation.' },
  { value: 'quality', label: 'Data Quality', description: 'Analyze data quality.' },
  { value: 'cleaning', label: 'Data Cleaning', description: 'Clean the selected source.' },
  { value: 'integration', label: 'Data Integration', description: 'Join, merge or concatenate sources.' },
  { value: 'analytics', label: 'Analytics', description: 'Generate analytical results.' },
]

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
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
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.message || `Request failed (${response.status})`)
  }
  return data as T
}

function makeNode(index: number, type: TaskType = 'quality'): NodeDraft {
  return {
    node_id: `node_${Date.now()}_${index}`,
    name: `${taskTypes.find(item => item.value === type)?.label ?? 'Task'} ${index}`,
    task_type: type,
    source_file_id: 0,
    integration_source_ids: [],
    operation: 'join',
    depends_on: [],
  }
}

function statusClass(value?: string) {
  const status = (value || 'unknown').toLowerCase()
  if (['completed', 'success', 'succeeded'].includes(status)) return 'wf-status-success'
  if (['failed', 'error'].includes(status)) return 'wf-status-error'
  if (['running', 'pending', 'queued'].includes(status)) return 'wf-status-running'
  return 'wf-status-neutral'
}

export default function WorkflowWorkspace({ token, datasets, canRun, notify }: Props) {
  const [name, setName] = useState('My Data Workflow')
  const [description, setDescription] = useState('')
  const [nodes, setNodes] = useState<NodeDraft[]>([makeNode(1)])
  const [definitions, setDefinitions] = useState<WorkflowDefinition[]>([])
  const [selectedWorkflow, setSelectedWorkflow] = useState<number | null>(null)
  const [validation, setValidation] = useState<Record<string, unknown> | null>(null)
  const [run, setRun] = useState<Record<string, unknown> | null>(null)
  const [tasks, setTasks] = useState<Array<Record<string, unknown>>>([])
  const [events, setEvents] = useState<Array<Record<string, unknown>>>([])
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(false)

  const loadDefinitions = useCallback(async () => {
    setLoading(true)
    try {
      const data = await request<{ items?: WorkflowDefinition[] } | WorkflowDefinition[]>('/definitions', token)
      const items = Array.isArray(data) ? data : data.items ?? []
      setDefinitions(items)
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Could not load workflows.')
    } finally {
      setLoading(false)
    }
  }, [token, notify])

  useEffect(() => {
    void loadDefinitions()
  }, [loadDefinitions])

  const updateNode = (id: string, patch: Partial<NodeDraft>) => {
    setNodes(current => current.map(node => node.node_id === id ? { ...node, ...patch } : node))
    setValidation(null)
  }

  const addNode = () => {
    setNodes(current => [...current, makeNode(current.length + 1)])
    setValidation(null)
  }

  const removeNode = (id: string) => {
    setNodes(current => current
      .filter(node => node.node_id !== id)
      .map(node => ({ ...node, depends_on: node.depends_on.filter(dep => dep !== id) })))
    setValidation(null)
  }

  const buildPayload = () => ({
    name: name.trim(),
    description: description.trim() || null,
    nodes: nodes.map(node => ({
      node_id: node.node_id,
      name: node.name.trim(),
      task_type: node.task_type,
      configuration: node.task_type === 'integration'
        ? {
            sources: node.integration_source_ids.map(source_file_id => ({ source_file_id })),
            operation: node.operation,
            integration_configuration: {},
          }
        : node.source_file_id > 0
          ? { source_file_id: node.source_file_id }
          : {},
      depends_on: node.depends_on,
    })),
  })

  const validateWorkflow = async () => {
    if (!canRun) {
      notify('error', 'Your account does not have workflow execution permission.')
      return
    }
    if (!name.trim() || nodes.length === 0) {
      notify('error', 'Enter a workflow name and add at least one task.')
      return
    }
    if (nodes.some(node => !node.name.trim())) {
      notify('error', 'Every workflow task needs a name.')
      return
    }
    if (nodes.some(node => node.task_type === 'integration' && node.integration_source_ids.length < 2)) {
      notify('error', 'Integration tasks require at least two source datasets.')
      return
    }

    setBusy(true)
    try {
      const data = await request<Record<string, unknown>>('/validate', token, {
        method: 'POST',
        body: JSON.stringify(buildPayload()),
      })
      setValidation(data)
      notify(data.valid ? 'success' : 'error', String(data.message || (data.valid ? 'Workflow is valid.' : 'Workflow validation failed.')))
    } catch (error) {
      setValidation(null)
      notify('error', error instanceof Error ? error.message : 'Validation failed.')
    } finally {
      setBusy(false)
    }
  }

  const saveWorkflow = async (event?: FormEvent) => {
    event?.preventDefault()
    if (!canRun) {
      notify('error', 'You do not have permission to save and run workflows.')
      return
    }
    if (!validation?.valid) {
      notify('info', 'Validate the workflow before saving it.')
      return
    }

    setBusy(true)
    try {
      const data = await request<WorkflowDefinition>('/definitions', token, {
        method: 'POST',
        body: JSON.stringify(buildPayload()),
      })
      setSelectedWorkflow(data.id)
      await loadDefinitions()
      notify('success', `Workflow saved successfully (ID: ${data.id}).`)
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Could not save workflow.')
    } finally {
      setBusy(false)
    }
  }

  const loadWorkflow = async (id: number) => {
    setBusy(true)
    try {
      const data = await request<WorkflowDefinition>(`/definitions/${id}`, token)
      setSelectedWorkflow(id)
      setName(data.name || 'My Data Workflow')
      setDescription(data.description || '')

      const rawNodes = data.definition?.nodes
      if (Array.isArray(rawNodes) && rawNodes.length) {
        setNodes(rawNodes.map((raw, index) => {
          const config = (raw.configuration || {}) as Record<string, unknown>
          const sources = Array.isArray(config.sources)
            ? config.sources.map((item) => Number((item as Record<string, unknown>).source_file_id)).filter(Number.isFinite)
            : []
          return {
            node_id: String(raw.node_id || `node_${index}`),
            name: String(raw.name || `Task ${index + 1}`),
            task_type: String(raw.task_type || 'quality') as TaskType,
            source_file_id: Number(config.source_file_id || 0),
            integration_source_ids: sources,
            operation: (config.operation || 'join') as NodeDraft['operation'],
            depends_on: Array.isArray(raw.depends_on) ? raw.depends_on.map(String) : [],
          }
        }))
      }
      setValidation(null)
      setRun(null)
      setTasks([])
      setEvents([])
      setResult(null)
      notify('success', 'Workflow loaded.')
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Could not load workflow.')
    } finally {
      setBusy(false)
    }
  }

  const refreshRun = async (runId: string) => {
    const [runData, taskData, eventData] = await Promise.all([
      request<Record<string, unknown>>(`/runs/${runId}`, token),
      request<{ items?: Array<Record<string, unknown>> } | Array<Record<string, unknown>>>(`/runs/${runId}/tasks`, token),
      request<{ items?: Array<Record<string, unknown>> } | Array<Record<string, unknown>>>(`/runs/${runId}/events`, token),
    ])
    setRun(runData)
    setTasks(Array.isArray(taskData) ? taskData : taskData.items ?? [])
    setEvents(Array.isArray(eventData) ? eventData : eventData.items ?? [])

    if (['completed', 'failed'].includes(String(runData.status))) {
      try {
        setResult(await request<Record<string, unknown>>(`/runs/${runId}/result`, token))
      } catch {
        setResult(null)
      }
    }
  }

  const executeWorkflow = async () => {
    if (!canRun) {
      notify('error', 'You do not have permission to execute workflows.')
      return
    }
    if (!selectedWorkflow) {
      notify('info', 'Save the workflow before executing it.')
      return
    }

    setBusy(true)
    setRun(null)
    setTasks([])
    setEvents([])
    setResult(null)

    try {
      const created = await request<Record<string, unknown>>(`/definitions/${selectedWorkflow}/runs`, token, {
        method: 'POST',
        body: JSON.stringify({ input_data: {} }),
      })
      const runId = String(created.id ?? '')
      if (!runId || runId === 'undefined' || runId === 'null') throw new Error('The server did not return a valid run ID.')

      setRun(created)
      const executed = await request<Record<string, unknown>>(`/runs/${runId}/execute`, token, {
        method: 'POST',
      })
      await refreshRun(runId)
      notify(String(executed.status || '') === 'failed' ? 'error' : 'success',
        String(executed.message || `Workflow execution finished. Run ID: ${runId}`))
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Workflow execution failed.')
      if (typeof run?.id === 'string') {
        await refreshRun(run.id as string).catch(() => undefined)
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="workflow-page">
      <header className="wf-header">
        <div>
          <div className="wf-eyebrow"><Workflow size={15} /> AUTOMATION STUDIO</div>
          <h1>Workflow Builder</h1>
          <p>Connect data operations into a reusable, validated execution pipeline.</p>
        </div>
        <button className="wf-button wf-secondary" onClick={() => void loadDefinitions()} disabled={loading || busy}>
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      <div className="wf-layout">
        <main className="wf-main">
          <section className="wf-panel">
            <div className="wf-section-heading">
              <div>
                <span className="wf-kicker">DESIGN</span>
                <h2>Workflow definition</h2>
              </div>
              <span className="wf-count">{nodes.length} tasks</span>
            </div>

            <label className="wf-label">Workflow name</label>
            <input className="wf-input" value={name} onChange={event => { setName(event.target.value); setValidation(null) }} placeholder="e.g. Customer data preparation" />

            <label className="wf-label">Description</label>
            <textarea className="wf-input wf-textarea" value={description} onChange={event => setDescription(event.target.value)} placeholder="What should this workflow accomplish?" />

            <div className="wf-node-list">
              {nodes.map((node, index) => (
                <article className="wf-node" key={node.node_id}>
                  <div className="wf-node-top">
                    <div className="wf-node-number">{String(index + 1).padStart(2, '0')}</div>
                    <div className="wf-node-title">
                      <strong>{node.name || 'Untitled task'}</strong>
                      <span>{taskTypes.find(item => item.value === node.task_type)?.description}</span>
                    </div>
                    <button className="wf-icon-button" title="Remove task" onClick={() => removeNode(node.node_id)} disabled={nodes.length === 1}>
                      <Trash2 size={16} />
                    </button>
                  </div>

                  <div className="wf-fields">
                    <div>
                      <label className="wf-label">Task name</label>
                      <input className="wf-input" value={node.name} onChange={event => updateNode(node.node_id, { name: event.target.value })} />
                    </div>
                    <div>
                      <label className="wf-label">Operation</label>
                      <select className="wf-input" value={node.task_type} onChange={event => updateNode(node.node_id, { task_type: event.target.value as TaskType })}>
                        {taskTypes.map(type => <option key={type.value} value={type.value}>{type.label}</option>)}
                      </select>
                    </div>
                  </div>

                  {node.task_type === 'integration' ? (
                    <>
                      <label className="wf-label">Integration sources (select at least two)</label>
                      <select
                        className="wf-input wf-multi"
                        multiple
                        value={node.integration_source_ids.map(String)}
                        onChange={event => updateNode(node.node_id, {
                          integration_source_ids: Array.from(event.target.selectedOptions).map(option => Number(option.value)),
                        })}
                      >
                        {datasets.map(dataset => <option key={dataset.file_id} value={dataset.file_id}>{dataset.filename} (ID: {dataset.file_id})</option>)}
                      </select>
                      <label className="wf-label">Integration method</label>
                      <select className="wf-input" value={node.operation} onChange={event => updateNode(node.node_id, { operation: event.target.value as NodeDraft['operation'] })}>
                        <option value="join">Join</option>
                        <option value="merge">Merge</option>
                        <option value="concatenate">Concatenate</option>
                      </select>
                    </>
                  ) : (
                    <div>
                      <label className="wf-label">Source dataset</label>
                      <select className="wf-input" value={node.source_file_id || ''} onChange={event => updateNode(node.node_id, { source_file_id: Number(event.target.value) || 0 })}>
                        <option value="">Select an existing dataset</option>
                        {datasets.map(dataset => <option key={dataset.file_id} value={dataset.file_id}>{dataset.filename} (ID: {dataset.file_id})</option>)}
                      </select>
                      {node.task_type === 'ingestion' && <p className="wf-hint">This task validates an already uploaded source; it does not upload a new file.</p>}
                    </div>
                  )}

                  <div>
                    <label className="wf-label">Depends on</label>
                    <select
                      className="wf-input wf-multi"
                      multiple
                      value={node.depends_on}
                      onChange={event => updateNode(node.node_id, {
                        depends_on: Array.from(event.target.selectedOptions).map(option => option.value),
                      })}
                    >
                      {nodes.filter(other => other.node_id !== node.node_id).map(other => (
                        <option key={other.node_id} value={other.node_id}>{other.name}</option>
                      ))}
                    </select>
                    <p className="wf-hint">Hold Ctrl to select multiple dependencies. The backend checks cycles and dependency validity.</p>
                  </div>
                </article>
              ))}
            </div>

            <button className="wf-button wf-add" onClick={addNode} disabled={busy}>
              <Plus size={16} /> Add task
            </button>

            <div className="wf-actions">
              <button className="wf-button wf-secondary" onClick={() => void validateWorkflow()} disabled={busy || !canRun}>
                <ShieldCheck size={16} /> Validate
              </button>
              <button className="wf-button wf-primary" onClick={() => void saveWorkflow()} disabled={busy || !canRun || !validation?.valid}>
                <Save size={16} /> Save workflow
              </button>
              <button className="wf-button wf-run" onClick={() => void executeWorkflow()} disabled={busy || !canRun || !selectedWorkflow}>
                <Play size={16} /> Execute
              </button>
            </div>

            {validation && (
              <div className={`wf-feedback ${validation.valid ? 'is-valid' : 'is-invalid'}`}>
                {validation.valid ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />}
                <div>
                  <strong>{validation.valid ? 'Workflow validation passed' : 'Workflow validation failed'}</strong>
                  <p>{String(validation.message || '')}</p>
                  {Array.isArray(validation.execution_order) && <small>Execution order: {validation.execution_order.join(' → ')}</small>}
                </div>
              </div>
            )}
            {!canRun && <p className="wf-permission"><ShieldCheck size={16} /> Your current role may not have permission to execute workflows.</p>}
          </section>

          <section className="wf-panel">
            <div className="wf-section-heading">
              <div>
                <span className="wf-kicker">EXECUTION</span>
                <h2>Run monitor</h2>
              </div>
              {run?.status != null && <span className={`wf-status ${statusClass(String(run.status))}`}>{String(run.status)}</span>}
            </div>

            {!run ? (
              <div className="wf-empty"><Activity size={25} /><strong>No workflow run selected</strong><span>Save and execute a workflow to inspect its run, tasks and events.</span></div>
            ) : (
              <>
                <div className="wf-run-meta">
                  <span>Run ID <strong>{String(run.id ?? '—')}</strong></span>
                  <span>Workflow ID <strong>{String(run.workflow_id ?? selectedWorkflow ?? '—')}</strong></span>
                  <span>Status <strong>{String(run.status ?? '—')}</strong></span>
                </div>
                <h3 className="wf-subheading">Task execution</h3>
                {tasks.length === 0 ? <p className="wf-hint">No task records returned.</p> : tasks.map((task, index) => (
                  <div className="wf-task-row" key={String(task.id ?? index)}>
                    <div><strong>{String(task.task_name ?? task.node_id ?? `Task ${index + 1}`)}</strong><small>{String(task.task_type ?? '')}</small></div>
                    <span className={`wf-status ${statusClass(String(task.status))}`}>{String(task.status ?? 'unknown')}</span>
                  </div>
                ))}
                <h3 className="wf-subheading">Run events</h3>
                {events.length === 0 ? <p className="wf-hint">No events returned.</p> : events.map((event, index) => (
                  <div className="wf-event" key={String(event.id ?? index)}>
                    <Clock3 size={14} />
                    <span>{String(event.message ?? event.event_type ?? 'Workflow event')}</span>
                    <small>{event.timestamp ? new Date(String(event.timestamp)).toLocaleString() : ''}</small>
                  </div>
                ))}
                {result && (
                  <>
                    <h3 className="wf-subheading">Execution result</h3>
                    <pre className="wf-result">{JSON.stringify(result.result ?? result, null, 2)}</pre>
                  </>
                )}
              </>
            )}
          </section>
        </main>

        <aside className="wf-sidebar">
          <section className="wf-panel">
            <div className="wf-section-heading">
              <div><span className="wf-kicker">LIBRARY</span><h2>Saved workflows</h2></div>
              <span className="wf-count">{definitions.length}</span>
            </div>
            {loading ? <p className="wf-hint">Loading workflows...</p> : definitions.length === 0 ? (
              <div className="wf-empty wf-empty-small">No saved workflows yet.</div>
            ) : definitions.map(definition => (
              <button
                className={`wf-library-item ${selectedWorkflow === definition.id ? 'selected' : ''}`}
                key={definition.id}
                onClick={() => void loadWorkflow(definition.id)}
                disabled={busy}
              >
                <span className="wf-library-icon"><Workflow size={17} /></span>
                <span className="wf-library-text"><strong>{definition.name}</strong><small>Version {definition.version ?? 1} · ID {definition.id}</small></span>
                <span className={`wf-status ${definition.is_active === false ? 'wf-status-neutral' : 'wf-status-success'}`}>{definition.is_active === false ? 'Inactive' : 'Active'}</span>
              </button>
            ))}
          </section>

          <section className="wf-panel wf-info-panel">
            <ShieldCheck size={21} />
            <strong>Execution model</strong>
            <p>Runs execute synchronously through the backend API. Keep this page open until the execution request finishes.</p>
            <p>Dataset access and workflow permissions are enforced by the backend.</p>
          </section>
          <div className="wf-dataset-count">{datasets.length} available dataset{datasets.length === 1 ? '' : 's'}</div>
        </aside>
      </div>
    </div>
  )
}
