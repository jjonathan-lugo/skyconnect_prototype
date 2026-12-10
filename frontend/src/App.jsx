import { useEffect, useState } from 'react'

// Placeholder page: shows the result of GET /health.
export default function App() {
  const [health, setHealth] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function loadHealth() {
      try {
        const response = await fetch('/api/health')
        // A 503 still has a JSON body that says the database is disconnected.
        if (!response.ok && response.status !== 503) {
          throw new Error(`Unexpected status ${response.status}`)
        }
        setHealth(await response.json())
      } catch {
        setError('Could not reach the backend. Is "docker compose up" running?')
      }
    }
    loadHealth()
  }, [])

  return (
    <main>
      <h1>SkyConnect Prototype</h1>
      <h2>System health</h2>
      {error && <p role="alert">{error}</p>}
      {!error && !health && <p>Checking...</p>}
      {health && (
        <ul>
          <li>Backend: {health.status}</li>
          <li>Database: {health.database}</li>
        </ul>
      )}
    </main>
  )
}
