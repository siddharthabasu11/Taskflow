import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import {
  ReactFlow,
  Background,
  Controls,
  MarkerType,
  Position
} from '@xyflow/react'

import type { Node, Edge } from '@xyflow/react'
import '@xyflow/react/style.css'

import { api } from './api'
import type { Job, Workflow } from './types'

interface WorkflowDetail extends Workflow {
  jobs: Job[]
  dependencies: {
    job_id: number
    depends_on_id: number
  }[]
}

interface Props {
  token: string
  workflows: Workflow[]
  onCreated: () => Promise<void>
}

const example = [
  {
    key: 'A',
    name: 'Initialize',
    task_type: 'sleep',
    payload: { seconds: 5 },
    dependencies: []
  },
  {
    key: 'B',
    name: 'Process data',
    task_type: 'sleep',
    payload: { seconds: 10 },
    dependencies: ['A']
  },
  {
    key: 'C',
    name: 'Calculate sum',
    task_type: 'sum',
    payload: { numbers: [10, 20, 30] },
    dependencies: ['A']
  },
  {
    key: 'D',
    name: 'Finalize',
    task_type: 'sum',
    payload: { numbers: [100, 200] },
    dependencies: ['B', 'C']
  }
]

const colors: Record<string, string> = {
  completed: '#14532d',
  running: '#1e3a8a',
  pending: '#713f12',
  blocked: '#475569',
  failed: '#7f1d1d'
}

function buildGraph(workflow: WorkflowDetail) {
  const depths = new Map<number, number>()

  function depth(id: number): number {
    const cached = depths.get(id)

    if (cached !== undefined) return cached

    const parents = workflow.dependencies
      .filter(d => d.job_id === id)
      .map(d => d.depends_on_id)

    const value = parents.length
      ? 1 + Math.max(...parents.map(depth))
      : 0

    depths.set(id, value)
    return value
  }

  const rows = new Map<number, number>()

  const nodes: Node[] = workflow.jobs.map(job => {
    const level = depth(job.id)
    const row = rows.get(level) ?? 0

    rows.set(level, row + 1)

    return {
      id: String(job.id),
      position: {
        x: level * 240,
        y: row * 120
      },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      data: {
        label: `${job.name}\n${job.status}`
      },
      style: {
        background: colors[job.status] ?? '#334155',
        color: '#ffffff',
        border: '1px solid #64748b',
        borderRadius: 10,
        width: 180,
        padding: 16,
        whiteSpace: 'pre-line'
      }
    }
  })

  const edges: Edge[] = workflow.dependencies.map(dep => ({
    id: `${dep.depends_on_id}-${dep.job_id}`,
    source: String(dep.depends_on_id),
    target: String(dep.job_id),
    type: 'smoothstep',
    markerEnd: {
      type: MarkerType.ArrowClosed
    }
  }))

  return { nodes, edges }
}

export default function WorkflowPanel({
  token,
  workflows,
  onCreated
}: Props) {
  const [name, setName] = useState('Example workflow')
  const [definition, setDefinition] = useState(
    JSON.stringify(example, null, 2)
  )
  const [selected, setSelected] = useState<number | null>(null)
  const [detail, setDetail] = useState<WorkflowDetail | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (selected === null) return

    let active = true

    async function load() {
      try {
        const data = await api<WorkflowDetail>(
          `/workflows/${selected}`, {}, token
        )

        if (active) setDetail(data)
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : 'Loading failed'
          )
        }
      }
    }

    void load()

    const timer = setInterval(load, 3000)

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [selected, token])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      const response = await api<{ id: number }>(
        '/workflows',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            name,
            jobs: JSON.parse(definition)
          })
        },
        token
      )

      setDetail(null)
      setSelected(response.id)
      setShowForm(false)

      await onCreated()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Submission failed'
      )
    } finally {
      setSubmitting(false)
    }
  }

  const graph = detail ? buildGraph(detail) : null

  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Workflows</h2>

        <button onClick={() => setShowForm(!showForm)}>
          + New workflow
        </button>
      </div>

      {error && <p className="error">{error}</p>}

      {showForm && (
        <form className="job-form" onSubmit={submit}>
          <label>Workflow name</label>

          <input
            value={name}
            onChange={e => setName(e.target.value)}
            required
          />

          <label>Workflow definition (JSON)</label>

          <textarea
            rows={18}
            value={definition}
            onChange={e => setDefinition(e.target.value)}
            required
          />

          <button disabled={submitting}>
            {submitting ? 'Submitting...' : 'Create workflow'}
          </button>
        </form>
      )}

      {workflows.length === 0 && (
        <p className="empty-state">No workflows submitted yet.</p>
      )}

      {workflows.map(workflow => (
        <div className="workflow-row" key={workflow.id}>
          <div className="panel-header">
            <strong>{workflow.name}</strong>

            <span className={`status ${workflow.status}`}>
              {workflow.status}
            </span>

            <button onClick={() => {
              setDetail(null)
              setSelected(workflow.id)
              setError('')
            }}>
              View DAG
            </button>
          </div>

          <progress value={workflow.progress} max={100} />

          <p className="muted">
            {workflow.completed_jobs}/{workflow.total_jobs} completed
            {' · '}{workflow.failed_jobs} failed
          </p>
        </div>
      ))}

      {detail && graph && (
        <div>
          <h3>{detail.name} — Dependency Graph</h3>

          <div style={{
            height: 400,
            width: '100%',
            background: '#0f172a',
            borderRadius: 12,
            overflow: 'hidden'
          }}>
            <ReactFlow
              key={detail.id}
              nodes={graph.nodes}
              edges={graph.edges}
              nodesDraggable={false}
              nodesConnectable={false}
              fitView
            >
              <Background />
              <Controls />
            </ReactFlow>
          </div>
        </div>
      )}
    </section>
  )
}