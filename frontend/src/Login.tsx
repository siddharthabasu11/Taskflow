import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from './api'
import type { Token, User } from './types'

interface LoginProps {
  onLogin: (token: string) => void
}

export default function Login({ onLogin }: LoginProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [register, setRegister] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      if (register) {
        await api<User>('/auth/register', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ username, password }),
        })
      }

      const response = await api<Token>('/auth/login', {
        method: 'POST',
        body: new URLSearchParams({ username, password }),
      })

      onLogin(response.access_token)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Authentication failed'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={handleSubmit}>
        <h1>TaskFlow</h1>
        <p>Distributed Task Scheduling Platform</p>

        <h2>{register ? 'Create account' : 'Welcome back'}</h2>

        <label>Username</label>
        <input
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
          required
        />

        <label>Password</label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={register ? 'new-password' : 'current-password'}
          required
        />

        {error && <p className="error">{error}</p>}

        <button type="submit" disabled={loading}>
          {loading
            ? 'Please wait...'
            : register
              ? 'Create account'
              : 'Sign in'}
        </button>

        <button
          type="button"
          className="secondary-button"
          disabled={loading}
          onClick={() => {
            setRegister(!register)
            setError('')
          }}
        >
          {register
            ? 'Already have an account? Sign in'
            : 'Need an account? Register'}
        </button>
      </form>
    </div>
  )
}