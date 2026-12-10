import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import { formatTime } from '../format'
import type { Layer } from '../map/heatmap'
import { RouteMap } from '../map/RouteMap'
import { RISKS } from '../risk'
import type { Checkpoint, Plan, Route } from '../types'

const LAYERS: { id: Layer | null; name: string }[] = [
  { id: 'risk', name: 'Risk' },
  { id: 'wind', name: 'Wind' },
  { id: 'rain', name: 'Rain' },
  { id: 'snow', name: 'Snow' },
  { id: null, name: 'Off' },
]
const PLAY_HOURS_PER_SECOND = 5

export interface MapHandle {
  openCheckpoint(checkpoint: Checkpoint): void
}

interface Props {
  plan: Plan | null
  selected: Route | null
  onSelect: (id: number) => void
  ref: Ref<MapHandle>
}

export default function MapPanel({ plan, selected, onSelect, ref }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<RouteMap | null>(null)
  // The hour lives here and not in App, so dragging the slider re-renders only this panel.
  const [hour, setHour] = useState(0)
  const [layer, setLayer] = useState<Layer | null>('risk')
  const [isPlayPressed, setPlaying] = useState(false)
  const lastHour = plan?.heatmap.hours ?? 0
  const playing = isPlayPressed && hour < lastHour // stops by itself at the end

  useEffect(() => {
    const created = new RouteMap(container.current!)
    setMap(created)
    return () => created.destroy()
  }, [])

  useEffect(() => {
    map?.onSelectRoute(onSelect)
  }, [map, onSelect])

  useEffect(() => {
    if (map && plan) void map.showPlan(plan)
  }, [map, plan])

  useEffect(() => {
    if (map && selected) void map.selectRoute(selected)
  }, [map, selected])

  useEffect(() => {
    if (!map || !selected) return
    // At most one drawing per frame, however fast the slider moves.
    const frame = requestAnimationFrame(() => void map.showMoment(selected, layer, hour))
    return () => cancelAnimationFrame(frame)
  }, [map, selected, layer, hour])

  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    let frame = requestAnimationFrame(function step(now) {
      const elapsed = (now - last) / 1000
      last = now
      setHour((h) => Math.min(lastHour, h + elapsed * PLAY_HOURS_PER_SECOND))
      frame = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(frame)
  }, [playing, lastHour])

  useImperativeHandle(ref, () => ({
    openCheckpoint: (checkpoint) => selected && map?.openCheckpoint(selected, checkpoint, true),
  }), [map, selected])

  function togglePlay() {
    if (!playing && hour >= lastHour) setHour(0)
    setPlaying(!playing)
  }

  return (
    <section className="map-panel" aria-label="Map">
      <div ref={container} className="map" />
      {plan && (
        <div className="forecast">
          <div className="forecast-row">
            <div className="segmented" role="group" aria-label="Weather layer">
              {LAYERS.map(({ id, name }) => (
                <button key={name} aria-pressed={layer === id} onClick={() => setLayer(id)}>
                  {name}
                </button>
              ))}
            </div>
            <ul className="legend" aria-label="Risk colors">
              {RISKS.map(({ name, color }) => (
                <li key={name}>
                  <i style={{ background: color }} />
                  {name}
                </li>
              ))}
            </ul>
          </div>
          <div className="forecast-row">
            <button className="play" onClick={togglePlay} aria-label={playing ? 'Pause' : 'Play the forecast'}>
              {playing ? '❚❚' : '▶'}
            </button>
            <input
              type="range"
              min={0}
              max={lastHour}
              step="any"
              value={hour}
              aria-label="Hours after departure"
              aria-valuetext={`${Math.round(hour)} hours after departure`}
              onKeyDown={(e) => {
                const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key]
                if (!step) return
                e.preventDefault()
                setPlaying(false)
                setHour((h) => Math.min(lastHour, Math.max(0, Math.round(h) + step)))
              }}
              onChange={(e) => {
                setPlaying(false)
                setHour(Number(e.target.value))
              }}
            />
            <output className="moment">
              <strong>+{Math.round(hour)} h</strong>
              {formatTime(plan.departure_unix + Math.round(hour) * 3600, plan.timezone)}
            </output>
          </div>
        </div>
      )}
    </section>
  )
}
