import { useCallback, useEffect, useRef, useState } from 'react'
import { planTrip } from './api'
import CheckpointList from './components/CheckpointList'
import MapPanel, { type MapHandle } from './components/MapPanel'
import RouteCard from './components/RouteCard'
import TripForm from './components/TripForm'
import type { Plan, TripInput } from './types'

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null)
  const [selectedId, setSelectedId] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const request = useRef<AbortController>(null)
  const map = useRef<MapHandle>(null)

  const selectRoute = useCallback((id: number) => setSelectedId(id), [])

  useEffect(() => () => request.current?.abort(), [])

  async function submit(trip: TripInput) {
    request.current?.abort() // only the newest request matters
    const controller = new AbortController()
    request.current = controller
    setLoading(true)
    setError('')
    try {
      const result = await planTrip(trip, controller.signal)
      if (controller.signal.aborted) return
      setPlan(result)
      setSelectedId(0) // routes come best first
    } catch (e) {
      if (!controller.signal.aborted) setError((e as Error).message)
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  const selected = plan?.routes[selectedId] ?? null

  return (
    <div className="app">
      <aside className="panel">
        <header>
          <h1>Safe Haul</h1>
          <p>Pick the safest truck route for the weather you'll meet on the way.</p>
        </header>

        <TripForm loading={loading} hasPlan={plan !== null} onSubmit={submit} />

        {error && (
          <p className="notice is-error" role="alert">
            {error}
          </p>
        )}

        {loading && !plan && (
          <div aria-hidden="true">
            <div className="skeleton" />
            <div className="skeleton" />
            <div className="skeleton" />
          </div>
        )}

        {plan && selected && (
          <div className={loading ? 'results is-stale' : 'results'} aria-busy={loading}>
            {plan.no_safe_route && (
              <p className="notice is-error" role="alert">
                <strong>No safe route at this time.</strong> Every option crosses No Travel weather. Try leaving at a
                different time{plan.load_lb > 30_000 && ' or with a lighter load'}.
              </p>
            )}
            <p className="reason">
              <strong>{plan.no_safe_route ? 'Least bad option' : `Take ${plan.routes[0].name}`}.</strong> {plan.reason}
            </p>
            {plan.routes.map((route) => (
              <RouteCard
                key={route.id}
                route={route}
                recommended={route.id === 0 && !plan.no_safe_route}
                selected={route.id === selected.id}
                onSelect={() => selectRoute(route.id)}
              />
            ))}
            {plan.routes.length < 3 && (
              <p className="hint">There are only {plan.routes.length} sensible routes for this trip.</p>
            )}
            <CheckpointList route={selected} onOpen={(c) => map.current?.openCheckpoint(c)} />
          </div>
        )}
      </aside>
      <MapPanel ref={map} plan={plan} selected={selected} onSelect={selectRoute} />
    </div>
  )
}
