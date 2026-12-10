import { Link } from 'react-router'
import { getAssignments, getSegments } from '../api.js'
import ErrorMessage from '../ErrorMessage.jsx'
import { formatRole, formatRoute, formatTime } from '../format.js'
import { useLoad } from '../hooks.js'

const loadFlights = async () => {
  const [segments, assignments] = await Promise.all([getSegments(), getAssignments()])
  return segments.map((segment) => ({
    ...segment,
    crew: assignments.filter((assignment) => assignment.segment_id === segment.segment_id),
  }))
}

export default function Flights() {
  const { data: flights, error } = useLoad(loadFlights)

  return (
    <>
      <h1>Flights</h1>
      <p className="hint">All times are Miami time. Open a flight to assign or replace crew.</p>
      <ErrorMessage>{error}</ErrorMessage>
      {flights && (
        <div className="card table">
          <table>
            <thead>
              <tr>
                <th>Flight</th>
                <th>Route</th>
                <th>Departs</th>
                <th>Arrives</th>
                <th>Assigned crew</th>
              </tr>
            </thead>
            <tbody>
              {flights.map((flight) => (
                <tr key={flight.segment_id}>
                  <td>
                    <Link to={`/flights/${encodeURIComponent(flight.segment_id)}`}>
                      {flight.flight_number}
                    </Link>
                  </td>
                  <td>{formatRoute(flight)}</td>
                  <td>{formatTime(flight.departure_time)}</td>
                  <td>{formatTime(flight.arrival_time)}</td>
                  <td>
                    {flight.crew.length === 0 && <span className="hint">No crew assigned</span>}
                    {flight.crew.map((assignment) => (
                      <div key={assignment.assignment_id}>
                        {assignment.crew_name}{' '}
                        <span className="hint">{formatRole(assignment.crew_role)}</span>
                      </div>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
