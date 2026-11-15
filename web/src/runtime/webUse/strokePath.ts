import { samplePath, type Point } from './act'
import { WebUseActionError } from './errors'

type Pair = [number, number]
type Segment = { to: Pair } | { to: Pair; control1: Pair; control2: Pair }
export type StrokePath = Pair[] | { start: Pair; segments: Segment[] }

export function strokeStart(path: StrokePath) {
  return Array.isArray(path) ? path[0] : path.start
}

const midpoint = (a: Point, b: Point): Point => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
const limit = 768

/** Flatten in CSS pixels. Comparing with evenly spaced chord controls also catches collinear backtracking. */
function flattenCubic(a: Point, b: Point, c: Point, d: Point, add: (point: Point) => void) {
  const error = Math.max(
    Math.hypot(b.x - (2 * a.x + d.x) / 3, b.y - (2 * a.y + d.y) / 3),
    Math.hypot(c.x - (a.x + 2 * d.x) / 3, c.y - (a.y + 2 * d.y) / 3),
  )
  if (error <= .6) {
    add(d)
    return
  }
  const ab = midpoint(a, b), bc = midpoint(b, c), cd = midpoint(c, d)
  const abc = midpoint(ab, bc), bcd = midpoint(bc, cd), middle = midpoint(abc, bcd)
  flattenCubic(a, ab, abc, middle, add)
  flattenCubic(middle, bcd, cd, d, add)
}

export function sampleStroke(path: StrokePath, point: (x: number, y: number) => Point) {
  const points = [point(...strokeStart(path))]
  function add(next: Point) {
    const last = points[points.length - 1]
    if (last.x === next.x && last.y === next.y) return
    if (points.length >= limit) {
      throw new WebUseActionError('stroke_too_complex', '单笔曲线路径过密，请减少曲线段或缩短轨迹后重试')
    }
    points.push(next)
  }
  if (Array.isArray(path)) {
    for (const coord of path.slice(1)) add(point(...coord))
  } else {
    for (const segment of path.segments) {
      const end = point(...segment.to)
      if ('control1' in segment) {
        flattenCubic(points[points.length - 1], point(...segment.control1), point(...segment.control2), end, add)
      } else add(end)
    }
  }
  if (points.length < 2) throw Error('笔画至少需要两个不同的落点')
  return samplePath(points, 4, limit)
}
