import { useEffect, useState } from 'react'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000'

function App() {
  const [status, setStatus] = useState<'checking' | 'ok' | 'error'>('checking')

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((res) => res.json())
      .then((data) => setStatus(data.status === 'ok' ? 'ok' : 'error'))
      .catch(() => setStatus('error'))
  }, [])

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem' }}>
      <h1>Wildlife Trail Explorer</h1>
      <p>
        Backend status:{' '}
        {status === 'checking' && 'checking...'}
        {status === 'ok' && '✅ connected'}
        {status === 'error' && '❌ could not reach backend (is it running on :8000?)'}
      </p>
    </div>
  )
}

export default App
