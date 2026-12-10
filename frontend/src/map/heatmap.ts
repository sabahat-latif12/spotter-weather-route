import { RISKS } from '../risk'
import type { Condition, HeatPoint, Plan } from '../types'

export type Layer = 'risk' | Condition

/**
 * Draws the forecast as a smooth color field.
 *
 * MapLibre's own heatmap layer shows how *many* points there are, so places with more points
 * would look worse. We want the actual values, blended between points. So for each pixel we work
 * out once which points are nearby and how much each counts. After that, drawing any moment is
 * one quick pass over the pixels, which is why dragging the slider needs no network and no waiting.
 */

const NEIGHBORS = 5
const MAX_PIXELS = 60_000
const MILES_PER_DEGREE = 69
const BANDS = RISKS.length

const mercator = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
const unmercator = (y: number) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90

export class Heatmap {
  readonly canvas = document.createElement('canvas')
  /** Corners for MapLibre: top left, top right, bottom right, bottom left. */
  readonly corners: [[number, number], [number, number], [number, number], [number, number]]

  private readonly context: CanvasRenderingContext2D
  private readonly image: ImageData
  private readonly points: HeatPoint[]
  private readonly thresholds: Plan['thresholds']
  private readonly lastHour: number
  private readonly neighbors: Int16Array // NEIGHBORS per pixel
  private readonly weights: Float32Array // how much each neighbor counts; they add up to 1
  private readonly fade: Float32Array // 1 near a point, 0 at the edge of the corridor

  constructor({ heatmap, thresholds }: Plan) {
    this.points = heatmap.points
    this.thresholds = thresholds
    this.lastHour = heatmap.hours
    const reach = Math.max(65, heatmap.spacing_miles * 1.6)
    const pad = reach / MILES_PER_DEGREE

    const lats = this.points.map((p) => p.lat)
    const lons = this.points.map((p) => p.lon)
    const west = Math.min(...lons) - pad * 1.5
    const east = Math.max(...lons) + pad * 1.5
    const south = Math.min(...lats) - pad
    const north = Math.max(...lats) + pad
    this.corners = [[west, north], [east, north], [east, south], [west, south]]

    // Rows are evenly spaced in the map's own projection, or the picture wouldn't line up with it.
    const [top, bottom] = [mercator(north), mercator(south)]
    const aspect = ((east - west) * Math.PI) / 180 / (top - bottom)
    const height = Math.max(1, Math.round(Math.sqrt(MAX_PIXELS / aspect)))
    const width = Math.max(1, Math.round(MAX_PIXELS / height))
    Object.assign(this.canvas, { width, height })
    this.context = this.canvas.getContext('2d')!
    this.image = this.context.createImageData(width, height)

    this.neighbors = new Int16Array(width * height * NEIGHBORS)
    this.weights = new Float32Array(width * height * NEIGHBORS)
    this.fade = new Float32Array(width * height)
    for (let row = 0; row < height; row++) {
      const lat = unmercator(top + ((bottom - top) * (row + 0.5)) / height)
      for (let column = 0; column < width; column++) {
        const lon = west + ((east - west) * (column + 0.5)) / width
        this.measure(row * width + column, lat, lon, reach)
      }
    }
  }

  private measure(pixel: number, lat: number, lon: number, reach: number) {
    const squash = Math.cos((lat * Math.PI) / 180)
    const nearest: { index: number; miles: number }[] = []
    for (let index = 0; index < this.points.length; index++) {
      const dy = (this.points[index].lat - lat) * MILES_PER_DEGREE
      if (dy > reach || dy < -reach) continue
      const dx = (this.points[index].lon - lon) * MILES_PER_DEGREE * squash
      const miles = Math.sqrt(dx * dx + dy * dy)
      if (miles > reach) continue
      let at = nearest.length
      while (at > 0 && nearest[at - 1].miles > miles) at--
      if (at < NEIGHBORS) {
        nearest.splice(at, 0, { index, miles })
        if (nearest.length > NEIGHBORS) nearest.pop()
      }
    }
    if (!nearest.length) return

    // Adding up the pull of several points gives the corridor a smooth edge.
    const pull = nearest.reduce((sum, { miles }) => sum + (1 - (miles / reach) ** 2) ** 3, 0)
    this.fade[pixel] = Math.min(1, pull * 0.8)

    // The closer a point is, the more it counts.
    const counts = nearest.map(({ miles }) => 1 / (miles * miles + 4))
    const total = counts.reduce((sum, c) => sum + c, 0)
    nearest.forEach(({ index }, n) => {
      this.neighbors[pixel * NEIGHBORS + n] = index
      this.weights[pixel * NEIGHBORS + n] = counts[n] / total
    })  }

  /** hour can be a fraction: 2.5 is halfway between the 2 and 3 hour forecasts. */
  draw(layer: Layer, hour: number) {
    const before = Math.min(Math.floor(hour), this.lastHour)
    const after = Math.min(before + 1, this.lastHour)
    const t = hour - before
    const values = new Float32Array(this.points.length)
    this.points.forEach((point, i) => {
      values[i] = point[layer][before] * (1 - t) + point[layer][after] * t
    })

    // Find the band after blending, so a pixel between 20 and 30 mph shows as 25 mph.
    const toBand = layer === 'risk' ? (v: number) => v + 0.5 : (v: number) => bandOf(v, this.thresholds[layer])
    const { data } = this.image
    for (let pixel = 0; pixel < this.fade.length; pixel++) {
      if (this.fade[pixel] === 0) continue
      let value = 0
      for (let k = pixel * NEIGHBORS; k < (pixel + 1) * NEIGHBORS; k++) {
        value += this.weights[k] * values[this.neighbors[k]]
      }
      const color = Math.min(COLOR_STEPS - 1, Math.round((toBand(value) / BANDS) * (COLOR_STEPS - 1))) * 4
      data[pixel * 4] = COLORS[color]
      data[pixel * 4 + 1] = COLORS[color + 1]
      data[pixel * 4 + 2] = COLORS[color + 2]
      data[pixel * 4 + 3] = COLORS[color + 3] * this.fade[pixel]
    }
    this.context.putImageData(this.image, 0, 0)
  }
}

/**
 * Where a value falls on a 0 to 5 scale: 0 to 1 is Low, 1 to 2 is Moderate, and so on.
 * Halfway through the Low range gives 0.5.
 */
export function bandOf(value: number, thresholds: number[]) {
  let floor = 0
  for (let band = 0; band < thresholds.length; band++) {
    if (value < thresholds[band]) return band + (value - floor) / (thresholds[band] - floor)
    floor = thresholds[band]
  }
  return thresholds.length + 0.5
}

/** A color for each step of the 0 to 5 scale: pure in the middle of a band, blended between them. */
const COLOR_STEPS = 256
const OPACITY = [0.3, 0.55, 0.65, 0.72, 0.78]
const COLORS = (() => {
  const colors = new Uint8ClampedArray(COLOR_STEPS * 4)
  const stops = RISKS.map(({ color }, i) => [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16)).concat(OPACITY[i] * 255))
  for (let step = 0; step < COLOR_STEPS; step++) {
    const band = Math.min(BANDS - 1, Math.max(0, (step / (COLOR_STEPS - 1)) * BANDS - 0.5))
    const low = Math.floor(band)
    const high = Math.min(BANDS - 1, low + 1)
    for (let channel = 0; channel < 4; channel++) {
      colors[step * 4 + channel] = stops[low][channel] + (stops[high][channel] - stops[low][channel]) * (band - low)
    }
  }
  return colors
})()
