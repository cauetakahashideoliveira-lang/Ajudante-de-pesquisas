"""Grafo de ruas do OpenStreetMap (JSON do Overpass com 'out geom') para distâncias a pé e desenho de mapas."""
import heapq, json, math

ANDAVEL = {"trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link",
           "unclassified", "residential", "living_street", "pedestrian"}


def hav(a, b):
    la1, lo1 = map(math.radians, a); la2, lo2 = map(math.radians, b)
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


class Grafo:
    def __init__(self, osm_path):
        d = json.load(open(osm_path))
        self.ways = [e for e in d["elements"] if e["type"] == "way"]
        self.rels = [e for e in d["elements"] if e["type"] == "relation"]
        self.coord = {}
        self.adj = {}
        for w in self.ways:
            hw = w["tags"].get("highway")
            if hw not in ANDAVEL:
                continue
            ns, gs = w["nodes"], w["geometry"]
            for n, g in zip(ns, gs):
                self.coord[n] = (g["lat"], g["lon"])
            for a, b in zip(ns, ns[1:]):
                dk = hav(self.coord[a], self.coord[b])
                self.adj.setdefault(a, []).append((b, dk))
                self.adj.setdefault(b, []).append((a, dk))
        # grade para achar o nó mais próximo
        self.grade = {}
        for n, (la, lo) in self.coord.items():
            self.grade.setdefault((int(la * 200), int(lo * 200)), []).append(n)

    def mais_proximo(self, lat, lng):
        ci, cj = int(lat * 200), int(lng * 200)
        best = None
        for r in range(1, 4):
            for i in range(ci - r, ci + r + 1):
                for j in range(cj - r, cj + r + 1):
                    for n in self.grade.get((i, j), []):
                        dd = hav((lat, lng), self.coord[n])
                        if best is None or dd < best[0]:
                            best = (dd, n)
            if best:
                return best[1], best[0]
        return None, None

    def dijkstra(self, s, alvos=None, limite=6.0):
        dist = {s: 0.0}; prev = {}
        pq = [(0.0, s)]
        falta = set(alvos) if alvos else None
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, 1e9) or d > limite:
                continue
            if falta is not None:
                falta.discard(u)
                if not falta:
                    break
            for v, w in self.adj.get(u, ()):
                nd = d + w
                if nd < dist.get(v, 1e9):
                    dist[v] = nd; prev[v] = u
                    heapq.heappush(pq, (nd, v))
        return dist, prev

    def caminho(self, prev, s, t):
        p = [t]
        while p[-1] != s:
            if p[-1] not in prev:
                return None
            p.append(prev[p[-1]])
        return [self.coord[n] for n in reversed(p)]
