from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
from engine import load_graph, hotzones, dijkstra

app = Flask(__name__)
STATIC = Path(__file__).resolve().parent / "static"

nodes, adj = load_graph()

def nearest(lat, lon):
    return min(nodes, key=lambda n: (nodes[n][0] - lat)**2 + (nodes[n][1] - lon) ** 2)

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

@app.get("/health")
def health():
    _, steps, _ = dijkstra(42460102, 11345746202, nodes, adj)
    return ("ok", 200) if steps else ("no route", 500)

if __name__ == "__main__":
    app.run(debug=True, port=8080)