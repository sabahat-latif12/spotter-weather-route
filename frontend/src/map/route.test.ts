import { describe, expect, it } from 'vitest'
import type { Checkpoint, Risk, Route } from '../types'
import { positionAtMile, positionAtTime, riskStretches } from './route'

function makeRoute(risks: Risk[]): Route {
  const checkpoints = risks.map((risk, i) => ({ mile: i * 10, eta: 1000 + i * 600, risk }) as Checkpoint)
  const end = (risks.length - 1) * 10
  return {
    distance_miles: end,
    checkpoints,
    line: Array.from({ length: end + 1 }, (_, mile) => [mile, 0, mile]),
  } as unknown as Route
}

describe('positions', () => {
  const route = makeRoute([0, 0, 0])

  it('finds the spot between two points', () => {
    expect(positionAtMile(route.line, 12.5)).toEqual([12.5, 0])
  })
  it('moves the truck along with time', () => {
    expect(positionAtTime(route, 1300)).toEqual([5, 0])
  })
  it('keeps the truck at the ends before leaving and after arriving', () => {
    expect(positionAtTime(route, 0)).toEqual([0, 0])
    expect(positionAtTime(route, 99_999)).toEqual([20, 0])
  })
})

describe('riskStretches', () => {
  it('changes color halfway between checkpoints and covers the whole route', () => {
    const stretches = riskStretches(makeRoute([0, 0, 3, 0]))
    expect(stretches.map((s) => [s.risk, s.path[0][0], s.path.at(-1)![0]])).toEqual([
      [0, 0, 15],
      [3, 15, 25],
      [0, 25, 30],
    ])
  })
})
