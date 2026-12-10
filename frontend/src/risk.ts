import type { Risk } from './types'

export const RISKS: { name: string; color: string; ink: string }[] = [
  { name: 'Low', color: '#3a9d6a', ink: '#fff' },
  { name: 'Moderate', color: '#f0c419', ink: '#2b2400' },
  { name: 'High', color: '#ef8321', ink: '#2b1400' },
  { name: 'Severe', color: '#d4322c', ink: '#fff' },
  { name: 'No Travel', color: '#5d1a70', ink: '#fff' },
]

export const riskName = (risk: Risk) => RISKS[risk].name
export const riskColor = (risk: Risk) => RISKS[risk].color
