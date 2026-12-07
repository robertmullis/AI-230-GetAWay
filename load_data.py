# fetch_brooklyn.py — run once, commit the CSVs it writes
import csv, math, os
import osmnx as ox
ox.settings.log_console = True

os.makedirs("data", exist_ok=True)

G = ox.graph_from_place("Brooklyn, New York, USA", network_type="drive")
G = ox.truncate.largest_component(G, strongly=True)
G = ox.routing.add_edge_speeds(G)
G = ox.routing.add_edge_travel_times(G)
G = ox.bearing.add_edge_bearings(G)

with open("data/nodes.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["id", "lat", "lon"])
    for n, d in G.nodes(data=True):
        w.writerow([n, d["y"], d["x"]])

# keep only the fastest edge between each (u, v) pair
best = {}
for u, v, d in G.edges(data=True):
    if (u, v) not in best or d["travel_time"] < best[(u, v)]["travel_time"]:
        best[(u, v)] = d

with open("data/edges.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["u", "v", "seconds", "bearing", "name"])
    for (u, v), d in best.items():
        b = d.get("bearing", float("nan"))
        if b is None or math.isnan(b):
            continue  # skip self-loops (no bearing)
        name = d.get("name", "")
        if isinstance(name, list): name = name[0]
        w.writerow([u, v, round(d["travel_time"], 1), round(b, 1), name])