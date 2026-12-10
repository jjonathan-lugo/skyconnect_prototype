import { getAuditLog } from '../api.js'
import ErrorMessage from '../ErrorMessage.jsx'
import { formatTime } from '../format.js'
import { useLoad } from '../hooks.js'

export default function AuditLog() {
  const { data: entries, error } = useLoad(getAuditLog)

  return (
    <>
      <h1>Audit log</h1>
      <p className="hint">
        Newest first, in Miami time. A replacement adds two entries: one for each person.
      </p>
      <ErrorMessage>{error}</ErrorMessage>
      {entries?.length === 0 && <p>No changes yet.</p>}
      {entries?.length > 0 && (
        <div className="card table">
          <table>
            <thead>
              <tr>
                <th>When</th>
                <th>Changed by</th>
                <th>Flight</th>
                <th>Crew member</th>
                <th>Source</th>
                <th>Status now</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.audit_id}>
                  <td>{formatTime(entry.changed_at)}</td>
                  <td>{entry.changed_by}</td>
                  <td>{entry.flight_number}</td>
                  <td>{entry.crew_name}</td>
                  <td>{entry.source === 'suggested' ? 'Suggested' : 'Override'}</td>
                  <td>{entry.is_active ? 'Active' : 'Replaced'}</td>
                  <td>{entry.change_reason ?? <span className="hint">None needed</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
