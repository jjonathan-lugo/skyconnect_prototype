import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import {
  assignManually,
  assignSuggested,
  getAssignments,
  getCrew,
  getSegments,
  getSuggestions,
  replaceAssignment,
} from '../api.js'
import ErrorMessage from '../ErrorMessage.jsx'
import { formatRole, formatRoute, formatTime } from '../format.js'
import { useAction, useLoad } from '../hooks.js'

export default function Flight() {
  const { segmentId } = useParams()
  const [message, setMessage] = useState(null)

  const load = useCallback(async () => {
    const [suggestions, segments, assignments, crew] = await Promise.all([
      getSuggestions(segmentId),
      getSegments(),
      getAssignments(),
      getCrew(),
    ])
    return {
      suggestions,
      crew,
      flight: segments.find((segment) => segment.segment_id === segmentId),
      assigned: assignments.filter((assignment) => assignment.segment_id === segmentId),
    }
  }, [segmentId])
  const { data, error, reload } = useLoad(load)

  async function handleSaved(text) {
    await reload()
    setMessage(text)
  }

  if (!data) return error ? <ErrorMessage>{error}</ErrorMessage> : <p>Loading...</p>

  const { flight, assigned, suggestions, crew } = data
  // The menus include crew who will fail a check. The server decides and says why.
  const assignedIds = assigned.map((assignment) => assignment.crew_id)
  const otherCrew = crew.filter((person) => !assignedIds.includes(person.crew_id))

  return (
    <>
      <p>
        <Link to="/flights">← All flights</Link>
      </p>
      <h1>
        {flight.flight_number} <span className="hint">{formatRoute(flight)}</span>
      </h1>
      <p className="hint">
        {formatTime(flight.departure_time)} to {formatTime(flight.arrival_time)} (Miami time)
      </p>
      {message && (
        <p className="success" role="status">
          {message}
        </p>
      )}
      <ErrorMessage>{error}</ErrorMessage>

      <section className="card">
        <h2>Assigned crew</h2>
        {assigned.length === 0 && <p className="hint">No crew assigned yet.</p>}
        <ul>
          {assigned.map((assignment) => (
            <AssignedCrew
              key={assignment.assignment_id}
              assignment={assignment}
              otherCrew={otherCrew}
              onSaved={handleSaved}
            />
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Suggested crew</h2>
        <p className="hint">Crew who pass the rest check and can be assigned now.</p>
        {suggestions.length === 0 && <p>No crew can be assigned to this flight right now.</p>}
        <ul>
          {suggestions.map((person) => (
            <SuggestedCrew
              key={person.crew_id}
              person={person}
              flight={flight}
              onSaved={handleSaved}
            />
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Assign manually</h2>
        <p className="hint">Choosing someone yourself is an override, so a reason is required.</p>
        <OverrideForm
          crew={otherCrew}
          submitLabel="Assign"
          save={(crewId, reason) => assignManually(crewId, flight.segment_id, reason)}
          onSaved={(name) => handleSaved(`${name} is now assigned to ${flight.flight_number}.`)}
        />
      </section>
    </>
  )
}

function AssignedCrew({ assignment, otherCrew, onSaved }) {
  const [replacing, setReplacing] = useState(false)

  return (
    <li>
      <div className="row">
        <span>
          {assignment.crew_name}{' '}
          <span className="hint">{formatRole(assignment.crew_role)}</span>
        </span>
        <button
          type="button"
          className="secondary"
          aria-label={`${replacing ? 'Cancel replacing' : 'Replace'} ${assignment.crew_name}`}
          onClick={() => setReplacing(!replacing)}
        >
          {replacing ? 'Cancel' : 'Replace'}
        </button>
      </div>
      {replacing && (
        <OverrideForm
          crew={otherCrew}
          submitLabel="Save replacement"
          save={(crewId, reason) => replaceAssignment(assignment.assignment_id, crewId, reason)}
          onSaved={(name) => onSaved(`${name} replaced ${assignment.crew_name}.`)}
        />
      )}
    </li>
  )
}

function SuggestedCrew({ person, flight, onSaved }) {
  const { run, error, busy } = useAction(() => assignSuggested(person.crew_id, flight.segment_id))

  async function handleAssign() {
    if (await run()) onSaved(`${person.name} is now assigned to ${flight.flight_number}.`)
  }

  return (
    <li>
      <div className="row">
        <span>
          {person.name}{' '}
          <span className="hint">
            {formatRole(person.role)}, {person.reason}
          </span>
        </span>
        <button
          type="button"
          aria-label={`Assign ${person.name}`}
          onClick={handleAssign}
          disabled={busy}
        >
          Assign
        </button>
      </div>
      <ErrorMessage>{error}</ErrorMessage>
    </li>
  )
}

// Pick a crew member and give a reason. Used to assign manually and to replace someone.
function OverrideForm({ crew, submitLabel, save, onSaved }) {
  const [crewId, setCrewId] = useState('')
  const [reason, setReason] = useState('')
  const { run, error, busy } = useAction(save)

  async function handleSubmit(event) {
    event.preventDefault()
    const { name } = crew.find((person) => person.crew_id === crewId)
    if (await run(crewId, reason)) {
      setCrewId('')
      setReason('')
      onSaved(name)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label>
        Crew member
        <select value={crewId} onChange={(event) => setCrewId(event.target.value)} required>
          <option value="">Choose...</option>
          {crew.map((person) => (
            <option key={person.crew_id} value={person.crew_id}>
              {person.name} ({formatRole(person.role)})
            </option>
          ))}
        </select>
      </label>
      <label>
        Reason
        <input
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          maxLength={255}
          required
        />
      </label>
      <ErrorMessage>{error}</ErrorMessage>
      <button disabled={busy}>{submitLabel}</button>
    </form>
  )
}
