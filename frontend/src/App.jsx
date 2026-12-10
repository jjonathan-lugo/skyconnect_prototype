import { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes } from 'react-router'
import { getMe, logOut, setLoggedOutHandler } from './api.js'
import ErrorMessage from './ErrorMessage.jsx'
import { useAction } from './hooks.js'
import AuditLog from './pages/AuditLog.jsx'
import Flight from './pages/Flight.jsx'
import Flights from './pages/Flights.jsx'
import Login from './pages/Login.jsx'
import MySchedule from './pages/MySchedule.jsx'

export default function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    setLoggedOutHandler(() => setUser(null))
    getMe()
      .then(setUser)
      .catch((problem) => {
        if (problem.status !== 401) setError(problem.message)
      })
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <main>Loading...</main>
  if (error) {
    return (
      <main>
        <ErrorMessage>{error}</ErrorMessage>
      </main>
    )
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login onLogIn={setUser} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }

  // Each role only has its own pages. Any other address goes back to its first page.
  // The backend blocks the data as well, so this is for convenience, not security.
  return (
    <>
      <TopBar user={user} onLogOut={() => setUser(null)} />
      <main>
        {user.role === 'scheduler' ? (
          <Routes>
            <Route path="/flights" element={<Flights />} />
            <Route path="/flights/:segmentId" element={<Flight />} />
            <Route path="/audit-log" element={<AuditLog />} />
            <Route path="*" element={<Navigate to="/flights" replace />} />
          </Routes>
        ) : (
          <Routes>
            <Route path="/my-schedule" element={<MySchedule crewId={user.crew_id} />} />
            <Route path="*" element={<Navigate to="/my-schedule" replace />} />
          </Routes>
        )}
      </main>
    </>
  )
}

function TopBar({ user, onLogOut }) {
  const { run, error, busy } = useAction(logOut)

  async function handleLogOut() {
    if (await run()) onLogOut()
  }

  return (
    <header>
      <strong>SkyConnect</strong>
      <nav>
        {user.role === 'scheduler' ? (
          <>
            <NavLink to="/flights">Flights</NavLink>
            <NavLink to="/audit-log">Audit log</NavLink>
          </>
        ) : (
          <NavLink to="/my-schedule">My schedule</NavLink>
        )}
      </nav>
      <ErrorMessage>{error}</ErrorMessage>
      <span>{user.username}</span>
      <button type="button" className="secondary" onClick={handleLogOut} disabled={busy}>
        Log out
      </button>
    </header>
  )
}
