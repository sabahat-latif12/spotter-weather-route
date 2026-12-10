import { useEffect, useId, useState } from 'react'
import { suggestPlaces } from '../api'

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
}

export default function PlaceInput({ label, value, onChange }: Props) {
  const id = useId()
  const [suggestions, setSuggestions] = useState<string[]>([])

  useEffect(() => {
    if (value.trim().length < 2) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      suggestPlaces(value, controller.signal)
        .then(setSuggestions)
        .catch(() => {}) // suggestions are a bonus; typing still works without them
    }, 150)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [value])

  return (
    <label className="field">
      <span>{label}</span>
      <input value={value} onChange={(e) => onChange(e.target.value)} list={id} placeholder="City, ST" autoComplete="off" required />
      <datalist id={id}>
        {suggestions.map((s) => (
          <option key={s} value={s} />
        ))}
      </datalist>
    </label>
  )
}
