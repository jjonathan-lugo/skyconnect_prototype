import { useState } from 'react'
import { logIn } from '../api.js'
import ErrorMessage from '../ErrorMessage.jsx'
import { useAction } from '../hooks.js'

export default function Login({ onLogIn }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const { run, error, busy } = useAction(async () => onLogIn(await logIn(username, password)))

  function handleSubmit(event) {
    event.preventDefault()
    run()
  }

  return (
    <main className="login">
      <h1>SkyConnect</h1>
      <form className="card" onSubmit={handleSubmit}>
        <label>
          Username
          <input
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        <ErrorMessage>{error}</ErrorMessage>
        <button disabled={busy}>Log in</button>
      </form>
    </main>
  )
}
