"""Geometria della griglia: 1 casella = 1,5 m. Funzioni pure, niente dadi."""
import heapq

FLOOR, WALL, OBSTACLE = '.', '#', 'o'
DIFFICULT = ('~', ',')
BLOCKING = (WALL, OBSTACLE)

def parse(spec):
    rows, party, foes = [], [], []
    for y, line in enumerate(spec['rows']):
        for x, ch in enumerate(line):
            if ch == 'P': party.append([x, y])
            if ch == 'F': foes.append([x, y])
        rows.append(line.replace('P', FLOOR).replace('F', FLOOR))
    return {'theme': spec['theme'], 'rows': rows, 'party': party, 'foes': foes}

def size(m): return len(m['rows'][0]), len(m['rows'])

def inside(m, p):
    w, h = size(m)
    return 0 <= p[0] < w and 0 <= p[1] < h

def tile(m, p): return m['rows'][p[1]][p[0]]

def open_(m, p): return inside(m, p) and tile(m, p) not in BLOCKING

def cost(m, p): return 2 if tile(m, p) in DIFFICULT else 1

def dist(a, b): return max(abs(a[0] - b[0]), abs(a[1] - b[1]))      # in diagonale costa 1, come nel 2024

def adjacent(a, b): return dist(a, b) == 1

def around(m, p):
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            q = (p[0] + dx, p[1] + dy)
            if (dx or dy) and open_(m, q): yield q

def paths(m, start, budget, blocked=(), occupied=()):
    """Tutte le caselle raggiungibili: {casella: (costo, percorso senza la partenza)}.
    blocked non si attraversa; occupied si attraversa ma non ci si ferma."""
    blocked, occupied = {tuple(p) for p in blocked}, {tuple(p) for p in occupied}
    start = tuple(start)
    best, queue = {start: (0, [])}, [(0, 0, start)]
    n = 0
    while queue:
        spent, _, p = heapq.heappop(queue)
        if spent > best[p][0]: continue
        for q in around(m, p):
            if q in blocked: continue
            c = spent + cost(m, q)
            if c > budget or (q in best and best[q][0] <= c): continue
            best[q] = (c, best[p][1] + [list(q)])
            n += 1
            heapq.heappush(queue, (c, n, q))
    return {p: v for p, v in best.items() if p != start and p not in occupied}

def line(a, b):
    """Caselle attraversate dalla linea tra a e b (estremi esclusi)."""
    n = dist(a, b)
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(1, n)]

def sight(m, a, b): return all(tile(m, p) != WALL for p in line(a, b))

def cone(m, origin, towards, length):
    """Caselle di un cono che parte da origin verso towards."""
    vx, vy = towards[0] - origin[0], towards[1] - origin[1]
    norm = (vx * vx + vy * vy) ** .5
    if not norm: return [tuple(origin)]                  # da dentro lo stomaco
    out = []
    w, h = size(m)
    for y in range(h):
        for x in range(w):
            dx, dy = x - origin[0], y - origin[1]
            d = max(abs(dx), abs(dy))
            if not 0 < d <= length or not sight(m, origin, (x, y)): continue
            if (dx * vx + dy * vy) / (norm * (dx * dx + dy * dy) ** .5) >= .8: out.append((x, y))
    return out
