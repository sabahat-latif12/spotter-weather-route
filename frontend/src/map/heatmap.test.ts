import { expect, it } from 'vitest'
import { bandOf } from './heatmap'

it('puts each value in the same band as the risk rules', () => {
  const wind = [25, 35, 45, 55]
  const band = (mph: number) => Math.floor(bandOf(mph, wind))
  expect([0, 24.9, 25, 34.9, 35, 44.9, 45, 54.9, 55, 90].map(band)).toEqual([0, 0, 1, 1, 2, 2, 3, 3, 4, 4])
})
