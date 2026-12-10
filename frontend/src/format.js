const ROLES = { pilot: 'Pilot', flight_attendant: 'Flight attendant' }

export const formatRole = (role) => ROLES[role] ?? role

// The server sends Miami time with no time zone. Reading and showing it as UTC keeps
// the browser from shifting it to the viewer's own time zone.
export const formatTime = (time) =>
  new Date(`${time}Z`).toLocaleString('en-US', {
    timeZone: 'UTC',
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  })

export const formatRoute = (flight) => `${flight.departure_airport} → ${flight.arrival_airport}`
