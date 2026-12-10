import { useCallback, useEffect, useState } from 'react'

// Load data when a page opens. Call reload() after something changes.
// Pass the same function each time (a function from api.js, or one from useCallback).
export function useLoad(load) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  const reload = useCallback(async () => {
    try {
      setData(await load())
      setError(null)
    } catch (problem) {
      setError(problem.message)
    }
  }, [load])

  useEffect(() => {
    reload()
  }, [reload])

  return { data, error, reload }
}

// Run an action, such as a button click, and keep its error to show next to it.
// run() returns true if the action worked.
export function useAction(action) {
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function run(...args) {
    setBusy(true)
    setError(null)
    try {
      await action(...args)
      return true
    } catch (problem) {
      setError(problem.message)
      return false
    } finally {
      setBusy(false)
    }
  }

  return { run, error, busy }
}
