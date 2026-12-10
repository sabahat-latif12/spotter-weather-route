import type { Risk, Route } from '../types'

type Position = [lon: number, lat: number]

/** Where you are after this many miles. */
export function positionAtMile(line: Route['line'], mile: number): Position {
  let low = 0
  let high = line.length - 1
  while (high - low > 1) {
    const middle = (low + high) >> 1
    if (line[middle][2] <= mile) low = middle
    else high = middle
  }
  const [a, b] = [line[low], line[high]]
  const t = b[2] > a[2] ? Math.min(1, Math.max(0, (mile - a[2]) / (b[2] - a[2]))) : 0
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
}

/** Where the truck is at a moment in time. It waits at the start before, and at the finish after. */
export function positionAtTime(route: Route, unix: number): Position {
  const { checkpoints } = route
  const next = checkpoints.findIndex((c) => c.eta >= unix)
  if (next === 0) return positionAtMile(route.line, 0)
  if (next === -1) return positionAtMile(route.line, route.distance_miles)
  const [a, b] = [checkpoints[next - 1], checkpoints[next]]
  const t = b.eta > a.eta ? (unix - a.eta) / (b.eta - a.eta) : 1
  return positionAtMile(route.line, a.mile + (b.mile - a.mile) * t)
}

/**
 * The route cut into pieces of equal risk, for coloring. The risk changes halfway between
 * checkpoints, the same way the server counts the miles.
 */
export function riskStretches(route: Route): { risk: Risk; path: Position[] }[] {
  const stretches: { risk: Risk; path: Position[] }[] = []
  const { checkpoints, line } = route
  let from = 0
  for (let i = 0; i < checkpoints.length; i++) {
    const isLast = i === checkpoints.length - 1
    if (!isLast && checkpoints[i + 1].risk === checkpoints[i].risk) continue
    const to = isLast ? route.distance_miles : (checkpoints[i].mile + checkpoints[i + 1].mile) / 2
    const inside = line.filter(([, , mile]) => mile > from && mile < to).map(([lon, lat]): Position => [lon, lat])
    stretches.push({
      risk: checkpoints[i].risk,
      path: [positionAtMile(line, from), ...inside, positionAtMile(line, to)],
    })
    from = to
  }
  return stretches
}

/** The spot on a route that is furthest from the other routes: the clearest place for its label. */
export function labelPosition(route: Route, others: Route[]): Position {
  const spots = (r: Route) =>
    Array.from({ length: 31 }, (_, i) => positionAtMile(r.line, (r.distance_miles * (i + 2)) / 34))
  const otherSpots = others.flatMap(spots)
  let best = positionAtMile(route.line, route.distance_miles / 2)
  let bestGap = -1
  for (const spot of spots(route)) {
    const gap = Math.min(...otherSpots.map((o) => Math.hypot(o[0] - spot[0], o[1] - spot[1])))
    if (gap > bestGap && Number.isFinite(gap)) [best, bestGap] = [spot, gap]
  }
  return best
}
