import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import WorkflowPanel from './WorkflowPanel'
import {
  Activity, CheckCircle, Clock, XCircle,
  Layers, LogOut, Plus, RefreshCw
} from 'lucide-react'

import { api } from './api'
import type { Job, Workflow } from './types'

interface DashboardProps {
  token: string
  onLogout: () => void
}

export default function Dashboard({
  token,
  onLogout
}: DashboardProps) {
  const [jobs, setJobs] = useState<Job[]>([])
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [error, setError] = useState('')
  const [name, setName] = useState('')
  const [taskType, setTaskType] = useState('sum')
  const [payload, setPayload] = useState('{"numbers":[1,2,3]}')
  const [priority, setPriority] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [showForm, setShowForm] = useState(false)

  async function refresh() {
    try {
      const [jobData, workflowData] = await Promise.all([
        api<Job[]>('/jobs', {}, token),
        api<Workflow[]>('/workflows', {}, token)
      ])

      setJobs(jobData)
      setWorkflows(workflowData)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Refresh failed')
    }
  }

  useEffect(() => {
    let active = true

    async function load() {
      try {
        const [jobData, workflowData] = await Promise.all([
          api<Job[]>('/jobs', {}, token),
          api<Workflow[]>('/workflows', {}, token)
        ])

        if (active) {
          setJobs(jobData)
          setWorkflows(workflowData)
          setError('')
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Refresh failed')
        }
      }
    }

    void load()
    const timer = setInterval(load, 3000)

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [token])

  async function submitJob(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError('')

    try {
      await api<Job>('/jobs', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          name,
          task_type: taskType,
          payload: JSON.parse(payload),
          priority
        })
      }, token)

      setName('')
      setShowForm(false)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Submission failed')
    } finally {
      setSubmitting(false)
    }
  }

  const completed = jobs.filter(j => j.status === 'completed').length
  const running = jobs.filter(j => j.status === 'running').length
  const pending = jobs.filter(
    j => j.status === 'pending' || j.status === 'blocked'
  ).length
  const failed = jobs.filter(j => j.status === 'failed').length

  const stats = [
    { label: 'Recent jobs', value: jobs.length, icon: Activity },
    { label: 'Completed', value: completed, icon: CheckCircle },
    { label: 'Running', value: running, icon: Activity },
    { label: 'Waiting', value: pending, icon: Clock },
    { label: 'Failed', value: failed, icon: XCircle },
    { label: 'Workflows', value: workflows.length, icon: Layers }
  ]

  return (
    <div className="dashboard">
      <header className="dashboard-header">
        <div>
          <h1>TaskFlow</h1>
          <p>Distributed Task Scheduling Platform</p>
        </div>

        <button className="secondary-button" onClick={onLogout}>
          <LogOut size={16} /> Sign out
        </button>
      </header>

      <main className="dashboard-content">
        <h2>Overview</h2>
        <p className="muted">Automatically refreshes every 3 seconds</p>

        <div className="stats-grid">
          {stats.map(({ label, value, icon: Icon }) => (
            <div className="stat-card" key={label}>
              <Icon size={22} />
              <span>{label}</span>
              <strong>{value}</strong>
            </div>
          ))}
        </div>

        {error && <p className="error">{error}</p>}

        <section className="panel">
          <div className="panel-header">
            <h2>Jobs</h2>

            <div className="actions">
              <button onClick={refresh}>
                <RefreshCw size={16} /> Refresh
              </button>

              <button onClick={() => setShowForm(!showForm)}>
                <Plus size={16} /> New job
              </button>
            </div>
          </div>

          {showForm && (
            <form className="job-form" onSubmit={submitJob}>
              <label>Job name</label>
              <input
                value={name}
                onChange={e => setName(e.target.value)}
                required
              />

              <label>Task type</label>
              <select
                value={taskType}
                onChange={e => {
                  setTaskType(e.target.value)
                  setPayload(
                    e.target.value === 'sum'
                      ? '{"numbers":[1,2,3]}'
                      : '{"seconds":5}'
                  )
                }}
              >
                <option value="sum">Sum</option>
                <option value="sleep">Sleep</option>
              </select>

              <label>Payload (JSON)</label>
              <textarea
                value={payload}
                onChange={e => setPayload(e.target.value)}
                rows={4}
                required
              />

              <label>Priority</label>
              <input
                type="number"
                value={priority}
                onChange={e => setPriority(Number(e.target.value))}
              />

              <button disabled={submitting}>
                {submitting ? 'Submitting...' : 'Submit job'}
              </button>
            </form>
          )}

          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Priority</th>
                  <th>Retries</th>
                  <th>Result</th>
                </tr>
              </thead>

              <tbody>
                {jobs.map(job => (
                  <tr key={job.id}>
                    <td>#{job.id}</td>
                    <td>{job.name}</td>
                    <td>{job.task_type}</td>
                    <td>
                      <span className={`status ${job.status}`}>
                        {job.status}
                      </span>
                    </td>
                    <td>{job.priority}</td>
                    <td>{job.retries}/{job.max_retries}</td>
                    <td>
                      {job.result ? JSON.stringify(job.result) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {jobs.length === 0 && (
              <p className="empty-state">No jobs submitted yet.</p>
            )}
          </div>
        </section>

                <WorkflowPanel
          token={token}
          workflows={workflows}
          onCreated={refresh}
        />
      </main>
    </div>
  )
}