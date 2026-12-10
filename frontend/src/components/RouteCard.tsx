import { formatDuration, formatMiles, formatTime } from '../format'
import { RISKS, riskName } from '../risk'
import type { Risk, Route } from '../types'

interface Props {
  route: Route
  recommended: boolean
  selected: boolean
  onSelect: () => void
}

export default function RouteCard({ route, recommended, selected, onSelect }: Props) {
  const risky = route.risk_miles
    .map((miles, risk) => ({ miles, risk: risk as Risk }))
    .filter(({ miles, risk }) => miles > 0 && risk > 0)
    .reverse()

  return (
    <button className="route-card" aria-pressed={selected} onClick={onSelect}>
      <span className="route-title">
        <strong>{route.name}</strong>
        {recommended && <span className="recommended">Recommended</span>}
        <span className={`badge risk-${route.worst_risk}`}>
          {route.worst_risk > 0 && 'Worst: '}
          {riskName(route.worst_risk)}
        </span>
      </span>
      <span className="route-facts">
        {formatDuration(route.duration_hours)} · {formatMiles(route.distance_miles)} · arrives{' '}
        {formatTime(route.arrival, route.arrival_timezone)}
      </span>
      <span className="risk-bar" aria-hidden="true">
        {route.risk_miles.map((miles, risk) => miles > 0 && <i key={risk} style={{ flexGrow: miles, background: RISKS[risk].color }} />)}
      </span>
      <span className="route-risks">
        {risky.length
          ? risky.map(({ miles, risk }) => `${formatMiles(miles)} ${riskName(risk)}`).join(' · ')
          : 'Low risk the whole way'}
        <span className="average">Average risk {route.average_risk.toFixed(1)} of 4</span>
      </span>
    </button>
  )
}
