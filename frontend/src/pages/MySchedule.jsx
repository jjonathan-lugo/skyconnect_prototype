import { useCallback } from 'react'
import { acknowledgeAlert, getAlerts, getCrewSchedule } from '../api.js'
import ErrorMessage from '../ErrorMessage.jsx'
import { formatRoute, formatTime } from '../format.js'
import { useAction, useLoad } from '../hooks.js'

export default function MySchedule({ crewId }) {
  const schedule = useLoad(useCallback(() => getCrewSchedule(crewId), [crewId]))
  const alerts = useLoad(getAlerts)

  return (
    <>
      <h1>My alerts</h1>
      <ErrorMessage>{alerts.error}</ErrorMessage>
      {alerts.data && (
        <section className="card">
          {alerts.data.length === 0 && <p className="hint">No alerts.</p>}
          <ul>
            {alerts.data.map((alert) => (
              <Alert key={alert.alert_id} alert={alert} onSaved={alerts.reload} />
            ))}
          </ul>
        </section>
      )}

      <h1>My schedule</h1>
      <p className="hint">All times are Miami time.</p>
      <ErrorMessage>{schedule.error}</ErrorMessage>
      {schedule.data?.length === 0 && <p>You have no assigned flights.</p>}
      {schedule.data?.length > 0 && (
        <div className="card table">
          <table>
            <thead>
              <tr>
                <th>Flight</th>
                <th>Route</th>
                <th>Departs</th>
                <th>Arrives</th>
              </tr>
            </thead>
            <tbody>
              {schedule.data.map((flight) => (
                <tr key={flight.assignment_id}>
                  <td>{flight.flight_number}</td>
                  <td>{formatRoute(flight)}</td>
                  <td>{formatTime(flight.departure_time)}</td>
                  <td>{formatTime(flight.arrival_time)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

function Alert({ alert, onSaved }) {
  const { run, error, busy } = useAction(() => acknowledgeAlert(alert.alert_id))

  async function handleAcknowledge() {
    if (await run()) onSaved()
  }

  return (
    <li>
      <div className="row">
        <span>{alert.message}</span>
        {alert.acknowledged ? (
          <span className="hint">Acknowledged</span>
        ) : (
          <button type="button" onClick={handleAcknowledge} disabled={busy}>
            Acknowledge
          </button>
        )}
      </div>
      <ErrorMessage>{error}</ErrorMessage>
    </li>
  )
}
