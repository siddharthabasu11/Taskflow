import { useState } from 'react'
import Login from './Login'
import Dashboard from './Dashboard'
import './App.css'

export default function App() {
  const [token, setToken] = useState<string | null>(null)

  if (!token) {
    return <Login onLogin={setToken} />
  }

  return (
    <Dashboard
      token={token}
      onLogout={() => setToken(null)}
    />
  )
}