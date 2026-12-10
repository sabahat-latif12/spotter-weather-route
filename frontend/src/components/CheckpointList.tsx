import { describeWeather, formatTime } from '../format'
import { riskName } from '../risk'
import type { Checkpoint, Route } from '../types'

interface Props {
  route: Route
  onOpen: (checkpoint: Checkpoint) => void
}

export default function CheckpointList({ route, onOpen }: Props) {
  return (
    <details className="checkpoints">
      <summary>
        {route.name}: {route.checkpoints.length} checkpoints
      </summary>
      <ol>
        {route.checkpoints.map((c) => (
          <li key={c.mile}>
            <button onClick={() => onOpen(c)}>
              <span className="mile">mi {Math.round(c.mile).toLocaleString('en-US')}</span>
              <span>
                {formatTime(c.eta, c.timezone)}
                <small>{describeWeather(c)}</small>
              </span>
              <span className={`badge risk-${c.risk}`}>{riskName(c.risk)}</span>
            </button>
          </li>
        ))}
      </ol>
    </details>
  )
}
