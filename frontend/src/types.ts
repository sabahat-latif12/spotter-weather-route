/** 0 Low, 1 Moderate, 2 High, 3 Severe, 4 No Travel */
export type Risk = 0 | 1 | 2 | 3 | 4
export type Condition = 'wind' | 'rain' | 'snow'
export type Interval = 10 | 25 | 50

export interface TripInput {
  origin: string
  destination: string
  departure: string
  load_lb: number
  interval_miles: Interval
}

export interface Checkpoint {
  mile: number
  lat: number
  lon: number
  eta: number // unix seconds
  timezone: string
  wind: number
  rain: number
  snow: number
  risk: Risk
  cause: Condition | null
}

export interface Route {
  id: number
  name: string
  distance_miles: number
  duration_hours: number
  arrival: number
  arrival_timezone: string
  risk_miles: [number, number, number, number, number] // one per Risk
  average_risk: number
  worst_risk: Risk
  checkpoints: Checkpoint[]
  line: [lon: number, lat: number, mile: number][]
}

export interface HeatPoint {
  lat: number
  lon: number
  wind: number[] // one value per hour
  rain: number[]
  snow: number[]
  risk: Risk[]
}

export interface Place {
  label: string
  lat: number
  lon: number
}

export interface Plan {
  origin: Place
  destination: Place
  departure_unix: number
  timezone: string
  load_lb: number
  interval_miles: Interval
  routes: Route[] // best first
  reason: string
  no_safe_route: boolean
  thresholds: Record<Condition, number[]>
  heatmap: { hours: number; spacing_miles: number; points: HeatPoint[] }
}
