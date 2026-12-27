export interface User {
  id: number
  username: string
}

export interface Token {
  access_token: string
  token_type: string
}

export interface Job {
  id: number
  name: string
  task_type: string
  payload: Record<string, unknown>
  status: string
  priority: number
  retries: number
  max_retries: number
  result: Record<string, unknown> | null
  created_at: string
}

export interface Workflow {
  id: number
  name: string
  status: string
  total_jobs: number
  completed_jobs: number
  failed_jobs: number
  progress: number
}