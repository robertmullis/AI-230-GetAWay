import os
import json
import threading
import time
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
from engine import load_graph, hotzones, dijkstra

app = Flask(__name__)
STATIC = Path(__file__).resolve().parent / "static"

nodes, adj = load_graph()

def nearest(lat, lon):
    return min(nodes, key=lambda n: (nodes[n][0] - lat)**2 + (nodes[n][1] - lon) ** 2)

# ---------- address lookup (OpenStreetMap Nominatim) ----------
NOMINATIM = "https://nominatim.openstreetmap.org/search"
BROOKLYN_BOX = "-74.06,40.74,-73.83,40.56"     # left, top, right, bottom
_lookup_lock = threading.Lock()
_last_lookup = [0.0]

@lru_cache(maxsize=512)                         # repeat searches never hit Nominatim again
def geocode(query):
    params = urllib.parse.urlencode({
        "q": query, "format": "jsonv2", "limit": 1,
        "viewbox": BROOKLYN_BOX, "bounded": 1, "countrycodes": "us",
    })
    req = urllib.request.Request(f"{NOMINATIM}?{params}",
                                 headers={"User-Agent": "Get-A-Way/1.0 (class project)"})
    with _lookup_lock:                          # Nominatim's rule: at most 1 request per second
        wait = 1.0 - (time.time() - _last_lookup[0])
        if wait > 0:
            time.sleep(wait)
        _last_lookup[0] = time.time()
    with urllib.request.urlopen(req, timeout=5) as r:
        results = json.load(r)
    if not results:
        return None
    top = results[0]
    return float(top["lat"]), float(top["lon"]), top.get("display_name", "")

@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")

@app.post("/route")
def route():
    body = request.get_json(silent=True) or {}
    try:
        start = [float(x) for x in body["start"]]
        end = [float(x) for x in body["end"]]
        zones = [tuple(float(x) for x in z) for z in body.get("zones", [])]
        impairment = body.get("impairment")
        if impairment not in (None, "left", "right"):
            raise ValueError
        avoid = body.get("avoid", False)
        if not isinstance(avoid, bool):
            raise ValueError
        if len(start) != 2 or len(end) != 2 or any(len(z) != 4 for z in zones):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return jsonify(error="send start [lat,lon], end [lat,lon], zones [[lat1,lon1,lat2,lon2], ...], "
                             "impairment null/\"left\"/\"right\", avoid true/false"), 400

    src = nearest(*start)
    dest = nearest(*end)
    hot = hotzones(nodes, zones)

    # with full avoidance, a start or stash spot inside a zone can never be reached
    if avoid and src in hot:
        return jsonify(error="your start is inside a cop zone"), 422
    if avoid and dest in hot:
        return jsonify(error="your stash spot is inside a cop zone"), 422

    score, steps, points = dijkstra(src, dest, nodes, adj, hot, impairment, avoid)

    if not points:
        msg = "the cops have you boxed in" if avoid and hot else "no legal route with that steering"
        return jsonify(error=msg), 404

    return jsonify(
        steps=[{"action": s["action"], "instruction": s["instruction"], "seconds": s["seconds"]}
               for s in steps],
        points=points,
        drive_seconds=round(sum(s["seconds"] for s in steps), 1),
        hot_nodes=len(hot),
    )

@app.post("/heat")
def heat():
    # how many intersections the drawn zones cover (for the wanted level)
    body = request.get_json(silent=True) or {}
    try:
        zones = [tuple(float(x) for x in z) for z in body.get("zones", [])]
        if any(len(z) != 4 for z in zones):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify(error="send zones [[lat1,lon1,lat2,lon2], ...]"), 400

    hot = hotzones(nodes, zones)
    return jsonify(hot_nodes=len(hot), total_nodes=len(nodes),
                   all_covered=len(hot) == len(nodes))

@app.get("/geocode")
def lookup():
    # type a place -> its location, plus the nearest intersection in the graph
    q = (request.args.get("q") or "").strip()
    if not q or len(q) > 200:
        return jsonify(error="type a place or address in Brooklyn"), 400
    try:
        hit = geocode(q.lower())
    except Exception:
        return jsonify(error="address lookup is unavailable right now"), 502
    if hit is None:
        return jsonify(error=f"couldn't find \"{q}\" in Brooklyn"), 404

    lat, lon, name = hit
    node = nearest(lat, lon)
    return jsonify(name=name, lat=lat, lon=lon,
                   node=node, node_lat=nodes[node][0], node_lon=nodes[node][1])

@app.get("/health")
def health():
    time.sleep(float(os.environ.get("HEALTH_DELAY", "0")))   # for demoing the SLOW alarm
    _, steps, _ = dijkstra(42460102, 11345746202, nodes, adj)
    return ("ok", 200) if steps else ("no route", 500)

if __name__ == "__main__":
    app.run(debug=True, port=8080)