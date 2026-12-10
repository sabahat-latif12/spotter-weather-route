import { expect, it } from 'vitest'
import { describeWeather, formatDuration, formatTime, tomorrowMorning } from './format'

it('formats durations', () => {
  expect([0.5, 2, 8.31].map(formatDuration)).toEqual(['30 min', '2 h', '8 h 19 min'])
})

it('shows arrival times in the time zone of the place', () => {
  expect(formatTime(1_800_000_000, 'America/Denver')).toContain('1:00')
  expect(formatTime(1_800_000_000, 'America/Chicago')).toContain('2:00')
})

it('only mentions rain and snow when there is some', () => {
  expect(describeWeather({ wind: 12.4, rain: 0, snow: 0 })).toBe('Wind 12 mph')
  expect(describeWeather({ wind: 30, rain: 0, snow: 0.6 })).toBe('Wind 30 mph, snow 0.6 in/hr')
})

it('handles the last day of the year', () => {
  expect(tomorrowMorning(new Date(2026, 11, 31, 23))).toBe('2027-01-01T08:00')
})
