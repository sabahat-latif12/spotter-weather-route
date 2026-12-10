import type { Checkpoint } from './types'

export function formatTime(unix: number, timeZone: string) {
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZone,
    timeZoneName: 'short',
  }).format(unix * 1000)
}

export function formatDuration(hours: number) {
  const minutes = Math.round(hours * 60)
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (h === 0) return `${m} min`
  return m ? `${h} h ${m} min` : `${h} h`
}

export const formatMiles = (miles: number) => `${Math.round(miles).toLocaleString('en-US')} mi`

/** The weather at a checkpoint in a few words, e.g. "Wind 32 mph, snow 0.4 in/hr". */
export function describeWeather({ wind, rain, snow }: Pick<Checkpoint, 'wind' | 'rain' | 'snow'>) {
  const parts = [`Wind ${Math.round(wind)} mph`]
  if (rain > 0) parts.push(`rain ${rain} in/hr`)
  if (snow > 0) parts.push(`snow ${snow} in/hr`)
  return parts.join(', ')
}

/** 8 AM tomorrow, in the form a datetime-local input wants. */
export function tomorrowMorning(now = new Date()) {
  const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T08:00`
}
