// All calls to the backend. Vite passes /api/* on to it (see vite.config.js).

const GENERIC_ERROR = 'Something went wrong. Please try again.'

let onLoggedOut = () => {}

// Called when the server says the login is missing or has expired.
export function setLoggedOutHandler(handler) {
  onLoggedOut = handler
}

// Errors thrown here always have a message that is safe to show on screen.
export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(method, path, body) {
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError('Could not reach the server. Please try again.')
  }

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 401) onLoggedOut()
    const message = typeof data?.detail === 'string' ? data.detail : GENERIC_ERROR
    throw new ApiError(message, response.status)
  }
  return data
}

const get = (path) => request('GET', path)
const post = (path, body) => request('POST', path, body)
const id = encodeURIComponent

// Login
export const logIn = (username, password) => post('/auth/login', { username, password })
export const logOut = () => post('/auth/logout')
export const getMe = () => get('/auth/me')

// Scheduler
export const getCrew = () => get('/crew')
export const getSegments = () => get('/segments')
export const getAssignments = () => get('/assignments')
export const getAuditLog = () => get('/audit-log')
export const getSuggestions = (segmentId) => get(`/segments/${id(segmentId)}/suggestions`)
export const assignSuggested = (crewId, segmentId) =>
  post('/assignments/suggested', { crew_id: crewId, segment_id: segmentId })
export const assignManually = (crewId, segmentId, reason) =>
  post('/assignments', { crew_id: crewId, segment_id: segmentId, reason })
export const replaceAssignment = (assignmentId, crewId, reason) =>
  post(`/assignments/${id(assignmentId)}/replace`, { crew_id: crewId, reason })

// Crew member
export const getCrewSchedule = (crewId) => get(`/crew/${id(crewId)}/assignments`)
export const getAlerts = () => get('/alerts')
export const acknowledgeAlert = (alertId) => post(`/alerts/${id(alertId)}/acknowledge`)
