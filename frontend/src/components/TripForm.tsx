import { useState, type FormEvent } from 'react'
import { tomorrowMorning } from '../format'
import type { Interval, TripInput } from '../types'
import PlaceInput from './PlaceInput'

const INTERVALS: Interval[] = [10, 25, 50]

interface Props {
  loading: boolean
  hasPlan: boolean
  onSubmit: (trip: TripInput) => void
}

export default function TripForm({ loading, hasPlan, onSubmit }: Props) {
  const [trip, setTrip] = useState<TripInput>(() => ({
    origin: 'Cheyenne, WY',
    destination: 'Omaha, NE',
    departure: tomorrowMorning(),
    load_lb: 42_000,
    interval_miles: 25,
  }))

  const set = <K extends keyof TripInput>(key: K, value: TripInput[K]) => setTrip({ ...trip, [key]: value })

  function submit(event: FormEvent) {
    event.preventDefault()
    onSubmit(trip)
  }

  function changeInterval(interval_miles: Interval) {
    set('interval_miles', interval_miles)
    // The forecasts are already saved on the server, so this comes back almost at once.
    if (hasPlan) onSubmit({ ...trip, interval_miles })
  }

  return (
    <form className="trip-form" onSubmit={submit}>
      <PlaceInput label="From" value={trip.origin} onChange={(v) => set('origin', v)} />
      <PlaceInput label="To" value={trip.destination} onChange={(v) => set('destination', v)} />
      <label className="field">
        <span>Leaving (local time at origin)</span>
        <input type="datetime-local" value={trip.departure} onChange={(e) => set('departure', e.target.value)} required />
      </label>
      <label className="field">
        <span>Load (lb)</span>
        <input
          type="number"
          min={0}
          max={80_000}
          step={500}
          value={Number.isNaN(trip.load_lb) ? '' : trip.load_lb}
          onChange={(e) => set('load_lb', e.target.valueAsNumber)}
          required
        />
      </label>
      <fieldset className="field">
        <legend>Check the weather every</legend>
        <div className="segmented">
          {INTERVALS.map((miles) => (
            <button key={miles} type="button" aria-pressed={trip.interval_miles === miles} onClick={() => changeInterval(miles)}>
              {miles} mi
            </button>
          ))}
        </div>
      </fieldset>
      <button className="primary" disabled={loading}>
        {loading ? 'Checking the weather…' : 'Compare routes'}
      </button>
    </form>
  )
}
