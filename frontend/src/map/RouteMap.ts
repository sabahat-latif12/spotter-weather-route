import type { Feature } from 'geojson'
import * as maplibregl from 'maplibre-gl'
import type { CanvasSource, ExpressionSpecification, GeoJSONSource } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { describeWeather, formatTime } from '../format'
import { RISKS, riskName } from '../risk'
import type { Checkpoint, Plan, Route } from '../types'
import { Heatmap, type Layer } from './heatmap'
import { labelPosition, positionAtTime, riskStretches } from './route'

maplibregl.setWorkerUrl(workerUrl) // Vite has to be told where MapLibre's background worker is

const STYLE = 'https://tiles.openfreemap.org/styles/positron'
const USA: [number, number, number, number] = [-125, 24, -66, 50]

const RISK_COLOR: ExpressionSpecification = ['to-color', ['at', ['get', 'risk'], ['literal', RISKS.map((r) => r.color)]]]

/** Everything MapLibre, kept in one place so the React side only says what to show. */
export class RouteMap {
  private readonly map: maplibregl.Map
  private readonly ready: Promise<void>
  private readonly popup = new maplibregl.Popup({ offset: 10, maxWidth: '260px' })
  private readonly truck: maplibregl.Marker
  private markers: maplibregl.Marker[] = []
  private heatmap?: Heatmap
  private plan?: Plan

  private selectHandler: (id: number) => void = () => {}

  constructor(container: HTMLElement) {
    this.map = new maplibregl.Map({ container, style: STYLE, bounds: USA, attributionControl: { compact: true } })
    this.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    this.ready = new Promise((resolve) => this.map.once('load', () => resolve(this.addLayers())))
    // The icon is inside a wrapper because MapLibre positions the outer element with a transform.
    const truck = element('div', 'truck')
    truck.append(element('span', '', '🚚'))
    this.truck = new maplibregl.Marker({ element: truck })
  }

  onSelectRoute(handler: (id: number) => void) {
    this.selectHandler = handler
  }

  destroy() {
    this.map.remove()
  }

  async showPlan(plan: Plan) {
    await this.ready
    const isSameTrip =
      this.plan?.origin.label === plan.origin.label && this.plan?.destination.label === plan.destination.label
    this.plan = plan
    this.popup.remove()

    this.heatmap = new Heatmap(plan)
    if (this.map.getLayer('heatmap')) this.map.removeLayer('heatmap')
    if (this.map.getSource('heatmap')) this.map.removeSource('heatmap')
    this.map.addSource('heatmap', {
      type: 'canvas',
      canvas: this.heatmap.canvas,
      coordinates: this.heatmap.corners,
      animate: false,
    })
    this.map.addLayer(
      { id: 'heatmap', type: 'raster', source: 'heatmap', paint: { 'raster-fade-duration': 0, 'raster-resampling': 'linear' } },
      'other-routes-casing',
    )

    this.setData('routes', plan.routes.map((r) => feature('LineString', r.line.map(([lon, lat]) => [lon, lat]), { id: r.id })))
    this.setData(
      'checkpoints',
      plan.routes.flatMap((r) =>
        r.checkpoints.map((c, index) => feature('Point', [c.lon, c.lat], { route: r.id, index, risk: c.risk })),
      ),
    )
    this.truck.remove()
    if (!isSameTrip) this.fit(plan)
  }

  async selectRoute(route: Route) {
    await this.ready
    if (!this.plan) return
    this.popup.remove()
    this.setData('stretches', riskStretches(route).map(({ risk, path }) => feature('LineString', path, { risk })))
    this.map.setFilter('other-routes', ['!=', ['get', 'id'], route.id])
    this.map.setFilter('other-routes-casing', ['!=', ['get', 'id'], route.id])
    const isSelected: ExpressionSpecification = ['==', ['get', 'route'], route.id]
    this.map.setPaintProperty('checkpoints', 'circle-opacity', ['case', isSelected, 1, 0.45])
    this.map.setPaintProperty('checkpoints', 'circle-stroke-opacity', ['case', isSelected, 1, 0.3])
    this.map.setLayoutProperty('checkpoints', 'circle-sort-key', ['case', isSelected, 1, 0])
    this.addMarkers(route)
  }

  async showMoment(route: Route, layer: Layer | null, hour: number) {
    await this.ready
    if (!this.plan || !this.heatmap) return
    this.map.setLayoutProperty('heatmap', 'visibility', layer ? 'visible' : 'none')
    if (layer) {
      this.heatmap.draw(layer, hour)
      // Playing for one frame is how MapLibre picks up a change to a canvas.
      const source = this.map.getSource('heatmap') as CanvasSource
      source.play()
      source.pause()
    }
    this.truck.setLngLat(positionAtTime(route, this.plan.departure_unix + hour * 3600)).addTo(this.map)
  }

  openCheckpoint(route: Route, checkpoint: Checkpoint, zoomIn = false) {
    const content = element('div', 'popup')
    content.append(
      element('strong', '', `${route.name}, mile ${Math.round(checkpoint.mile).toLocaleString('en-US')}`),
      element('p', '', `Arrive ${formatTime(checkpoint.eta, checkpoint.timezone)}`),
      element('p', '', describeWeather(checkpoint)),
    )
    const badge = element('span', `badge risk-${checkpoint.risk}`, riskName(checkpoint.risk))
    content.append(badge)
    if (checkpoint.cause) content.append(element('span', 'cause', ` because of ${checkpoint.cause}`))
    this.popup.setLngLat([checkpoint.lon, checkpoint.lat]).setDOMContent(content).addTo(this.map)
    if (zoomIn) this.map.easeTo({ center: [checkpoint.lon, checkpoint.lat], zoom: Math.max(this.map.getZoom(), 6.5) })
  }

  private addLayers() {
    const empty = { type: 'geojson' as const, data: { type: 'FeatureCollection' as const, features: [] } }
    for (const id of ['routes', 'stretches', 'checkpoints']) this.map.addSource(id, empty)

    const line = { 'line-cap': 'round' as const, 'line-join': 'round' as const }
    this.map.addLayer({ id: 'other-routes-casing', type: 'line', source: 'routes', layout: line, paint: { 'line-color': '#fff', 'line-width': 6 } })
    this.map.addLayer({ id: 'other-routes', type: 'line', source: 'routes', layout: line, paint: { 'line-color': '#75818d', 'line-width': 3 } })
    this.map.addLayer({ id: 'selected-casing', type: 'line', source: 'stretches', layout: line, paint: { 'line-color': '#17324d', 'line-width': 9 } })
    this.map.addLayer({ id: 'selected', type: 'line', source: 'stretches', layout: line, paint: { 'line-color': RISK_COLOR, 'line-width': 5 } })
    this.map.addLayer({
      id: 'checkpoints',
      type: 'circle',
      source: 'checkpoints',
      paint: {
        'circle-color': RISK_COLOR,
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 2.5, 6, 5, 9, 8],
        'circle-stroke-color': '#17324d',
        'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 3, 1, 7, 2],
      },
    })

    this.map.on('click', (event) => {
      const near = (layers: string[], pixels: number) => {
        const { x, y } = event.point
        return this.map.queryRenderedFeatures([[x - pixels, y - pixels], [x + pixels, y + pixels]], { layers })[0]
      }
      const dot = near(['checkpoints'], 5)
      if (dot) {
        const route = this.plan!.routes[dot.properties.route]
        this.selectHandler(route.id)
        // After the selection has been drawn, because selecting a route closes the popup.
        setTimeout(() => this.openCheckpoint(route, route.checkpoints[dot.properties.index]))
        return
      }
      const other = near(['other-routes'], 6)
      if (other) this.selectHandler(other.properties.id)
    })
    for (const id of ['checkpoints', 'other-routes']) {
      this.map.on('mouseenter', id, () => (this.map.getCanvas().style.cursor = 'pointer'))
      this.map.on('mouseleave', id, () => (this.map.getCanvas().style.cursor = ''))
    }
  }

  private addMarkers(selected: Route) {
    this.markers.forEach((m) => m.remove())
    const { routes, origin, destination } = this.plan!
    const labels = routes.map((route) => {
      const label = element('button', `route-label${route.id === selected.id ? ' is-selected' : ''}`, route.name)
      label.addEventListener('click', (event) => {
        event.stopPropagation()
        this.selectHandler(route.id)
      })
      const others = routes.filter((r) => r.id !== route.id)
      return new maplibregl.Marker({ element: label }).setLngLat(labelPosition(route, others))
    })
    const ends = [origin, destination].map((place) =>
      new maplibregl.Marker({ element: element('div', 'place-label', place.label), anchor: 'top', offset: [0, 9] }).setLngLat([place.lon, place.lat]),
    )
    this.markers = [...ends, ...labels]
    this.markers.forEach((m) => m.addTo(this.map))
  }

  private fit({ routes }: Plan) {
    const bounds = new maplibregl.LngLatBounds()
    routes.forEach((r) => r.line.forEach(([lon, lat]) => bounds.extend([lon, lat])))
    const isNarrow = this.map.getContainer().clientWidth < 600
    this.map.fitBounds(bounds, {
      padding: isNarrow ? { top: 40, right: 30, bottom: 190, left: 30 } : { top: 70, right: 70, bottom: 180, left: 70 },
      duration: 800,
    })
  }

  private setData(source: string, features: Feature[]) {
    ;(this.map.getSource(source) as GeoJSONSource).setData({ type: 'FeatureCollection', features })
  }
}

function feature(type: 'Point' | 'LineString', coordinates: number[] | number[][], properties: object) {
  return { type: 'Feature', geometry: { type, coordinates }, properties } as Feature
}

function element(tag: string, className = '', text = '') {
  const node = document.createElement(tag)
  node.className = className
  node.textContent = text
  return node
}
