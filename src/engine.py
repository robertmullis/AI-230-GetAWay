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

def turn_type(in_bearing, out_bearing):
    # signed change in heading, -180..180: negative = left, positive = right
    delta = (out_bearing - in_bearing + 540) % 360 - 180
    if abs(delta) < 45:
        return "straight"       # includes gentle bends and curves
    if abs(delta) >= 150:
        return "u-turn"
    return "right" if delta > 0 else "left"

def turn_allowed(turn, impairment):
    # impairment: None, "left" (can't steer left) or "right" (can't steer right)
    # a U-turn is a hard left, so it's banned with lefts
    if impairment == "left":
        return turn not in ("left", "u-turn")
    if impairment == "right":
        return turn != "right"
    return True

def compass(bearing):
    return ["north", "northeast", "east", "southeast",
            "south", "southwest", "west", "northwest"][round(bearing / 45) % 8]

def directions(path):
    # path: list of roads (to_node, seconds, bearing, name) in driving order
    steps = []
    last_bearing = None
    for to_node, t, bearing, name in path:
        turn = "start" if last_bearing is None else turn_type(last_bearing, bearing)
        if steps and turn == "straight" and name == steps[-1]["street"]:
            steps[-1]["seconds"] += t           # same street, no turn: extend this step
            steps[-1]["end_node"] = to_node
        else:
            street = name or "an unnamed road"
            if turn == "start":
                text = f"Head {compass(bearing)} on {street}"
            elif turn == "straight":
                text = f"Continue straight onto {street}"
            elif turn == "u-turn":
                text = f"Make a U-turn onto {street}"
            else:
                text = f"Turn {turn} onto {street}"
            steps.append({"action": turn, "street": name, "instruction": text,
                          "seconds": t, "end_node": to_node})
        last_bearing = bearing
    for s in steps:
        s["seconds"] = round(s["seconds"], 1)
    return steps

def heading(bearing):
    # round a bearing to one of 8 compass directions: 0 = N, 1 = NE, ... 7 = NW
    return round(bearing / 45) % 8

def dijkstra(src, dest, nodes, adj, hot=None, impairment=None, avoid=False):
    # avoid=False: hot-zone roads cost 25x (used only if the detour is worse)
    # avoid=True:  hot-zone intersections are off limits entirely
    # Each state is (intersection, heading you arrived with), so one intersection can
    # hold up to 8 arrivals. Needed for turn bans: the direction you arrive from
    # decides which exits are legal, so a slower arrival can still be the useful one.
    if hot is None:
        hot = {}

    start = (src, -1)      # -1: haven't driven yet, so no heading
    pq = [(0, start)]
    dist = {start: 0}
    prev = {}              # state -> (previous state, road taken to get here)

    while pq:
        d, state = heapq.heappop(pq)

        if d > dist[state]:
            continue

        u = state[0]

        if u == dest:
            path = []

            while state != start:
                state, road = prev[state]
                path.append(road)
            path.reverse()

            points = [nodes[src]] + [nodes[road[0]] for road in path]

            return d, directions(path), points

        for x in adj[u]:
            v = x[0]
            weight = x[1]

            if v in hot:
                if avoid:
                    continue
                weight *= 25

            if state != start:
                turn = turn_type(prev[state][1][2], x[2])
                if not turn_allowed(turn, impairment):
                    continue
                if turn not in ["straight", "u-turn"]:
                    weight += 5
                if turn == "u-turn":
                    weight += 60

            nxt = (v, heading(x[2]))
            if d + weight < dist.get(nxt, float('inf')):
                prev[nxt] = (state, x)
                dist[nxt] = d + weight
                heapq.heappush(pq, (dist[nxt], nxt))

    return float('inf'), [], []

if __name__ == "__main__":
    nodes, adj = load_graph()
    print(f"Nodes: {len(nodes)}")
    print(f"First Node: {next(iter(nodes))}")
    print(f"Adj: {next(iter(adj.items()))}")

    coords = [(40.640, -73.975, 40.655, -73.945)]
    hot = hotzones(nodes, coords)

    for impairment in (None, "left", "right"):
        score, steps, points = dijkstra(42460102, 11345746202, nodes, adj, hot, impairment)
        drive = sum(s["seconds"] for s in steps)
        print(f"\n--- impairment={impairment}: drive {drive:.1f}s, score {score:.1f}, {len(points)} points")
        for s in steps:
            print(f"  {s['instruction']}  ({s['seconds']}s)")
    