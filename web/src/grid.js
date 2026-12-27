// Only for the area preview: the real computation is done by the server (engine/grid.py).
export const dist = (a, b) => Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]))
function sight(rows, a, b) {
  const n = dist(a, b)
  for (let i = 1; i < n; i++)
    if (rows[Math.round(a[1] + (b[1] - a[1]) * i / n)][Math.round(a[0] + (b[0] - a[0]) * i / n)] === '#') return false
  return true
}
export function cone(rows, o, t, len) {
  const vx = t[0] - o[0], vy = t[1] - o[1], norm = Math.hypot(vx, vy), out = []
  if (!norm) return [o]
  rows.forEach((row, y) => [...row].forEach((_, x) => {
    const dx = x - o[0], dy = y - o[1], d = dist(o, [x, y])
    if (d > 0 && d <= len && sight(rows, o, [x, y]) && (dx * vx + dy * vy) / (norm * Math.hypot(dx, dy)) >= .8) out.push([x, y])
  }))
  return out
}
