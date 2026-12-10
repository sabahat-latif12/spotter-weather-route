import type { Plan, TripInput } from './types'

async function readJson(response: Response) {
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) {
    throw new Error(body?.error ?? 'Something went wrong on our side. Please try again.')
  }
  return body
}

export async function planTrip(trip: TripInput, signal: AbortSignal): Promise<Plan> {
  const response = await fetch('/api/plan/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(trip),
    signal,
  }).catch((error) => {
    if (error.name === 'AbortError') throw error
    throw new Error("Can't reach the server. Check your connection and try again.")
  })
  return readJson(response)
}

export async function suggestPlaces(text: string, signal: AbortSignal): Promise<string[]> {
  return readJson(await fetch(`/api/places/?q=${encodeURIComponent(text)}`, { signal }))
}
