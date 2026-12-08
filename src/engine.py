import heapq
import csv
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent/"data"

def load_graph():
    nodes = {}
    with open(DATA/"nodes.csv", newline="") as f:
        for node in csv.DictReader(f):
            nodes[int(node["id"])] = (float(node["lat"]), float(node["lon"]))

    adj = {n:[] for n in nodes}
    with open(DATA/"edges.csv", newline="") as f:
        for edge in csv.DictReader(f):
            adj[int(edge["u"])].append(
                (int(edge["v"]), float(edge["seconds"]), float(edge["bearing"]), edge["name"])
            )

    return nodes, adj

def hotzones(nodes, coords):
    hot = {}

    for lat1, lon1, lat2, lon2 in coords:
        lat1, lat2 = min(lat1, lat2), max(lat1, lat2)
        lon1, lon2 = min(lon1, lon2), max(lon1, lon2)

        for node in nodes:
            node_lat = nodes[node][0]
            node_lon = nodes[node][1]
            if (lat1 <= node_lat <= lat2) and (lon1 <= node_lon <= lon2):
                hot[node] = nodes[node]

    return hot

def dijkstra(src, dest, nodes, adj, hot=None):
    if hot is None:
        hot = {}

    pq = []
    dist = {node: float('inf') for node in nodes}

    prev = {node: (None, None) for node in nodes}

    dist[src] = 0

    heapq.heappush(pq, (0, src))

    while pq:
        d, u = heapq.heappop(pq)

        if d > dist[u]:
            continue

        if u == dest:
            path = []
            node = dest

            while node != src:
                parent_node, road = prev[node]
                path.append(road)
                node = parent_node
            path.reverse()

            steps = []
            for to_node, t, angle, name in path:
                if steps and steps[-1][0] == name:
                    steps[-1][1] += t
                    steps[-1][1] = round(steps[-1][1],1)
                    steps[-1][2] = to_node
                else:
                    steps.append([name, round(t,1), to_node,])

            points = [nodes[src]] + [nodes[road[0]] for road in path]

            return d, steps, points

        for x in adj[u]:
            v = x[0]
            weight = x[1]

            if v in hot:
                weight *= 10

            if u != src:
                angle_u = prev[u][1][2]
                angle_v = x[2]
                
                if angle_u <= 30 and angle_v >= 330:
                    angle_v = angle_v -360
                if angle_v <= 30 and angle_u >= 330:
                    angle_u = angle_u -360
                
                if abs(angle_u-angle_v) > 30:
                    weight += 5
            else:         
                if v in hot:
                    weight *= 10

            if dist[v] > d + weight:
                prev[v] = (u, x)
                dist[v] = d + weight
                heapq.heappush(pq, (dist[v], v))

    return float('inf'), [], []

if __name__ == "__main__":
    nodes, adj = load_graph()
    print(f"Nodes: {len(nodes)}")
    print(f"First Node: {next(iter(nodes))}")
    print(f"Adj: {next(iter(adj.items()))}")

    coords = [(40.640, -73.975, 40.655, -73.945)]
    hot = hotzones(nodes, coords)

    dist, path, points = dijkstra(42460102, 11345746202, nodes, adj, hot)
    print(round(dist,1))
    print(path)
    print(len(points), points[0], points[-1])
    