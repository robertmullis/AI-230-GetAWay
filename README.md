# Get-A-Way

**Run it locally:** `pip install -r requirements.txt && python src/app.py`, then open <http://localhost:8080>

**Live:** <https://getaway-ob3sz5clma-ue.a.run.app>

Get-A-Way is a navigation app for getaway drivers in Brooklyn. Pick a start and a stash spot (click the map or type an address), draw boxes where the police are posted, and choose whether your car is fine or can't turn left or right. It draws the fastest route that follows those rules and gives turn-by-turn directions.

One project, two classes:

| Class | What it covers | Read |
|---|---|---|
| **AI 230 · Introduction to Algorithms** | The road graph, the modified Dijkstra search, turn rules, hot zones | [ALGORITHMS.md](ALGORITHMS.md) |
| **Cloud Computing capstone** | Container, Terraform, CI/CD pipeline, monitoring and alerts, how to rebuild it | [CLOUD.md](CLOUD.md) |

## Repo layout

```
AI-230-GetAWay/
│
├── src/                          the app
│   ├── engine.py                 graph loading, hot zones, turn rules, the search (all hand-written)
│   ├── app.py                    Flask web server: /route, /geocode, /heat, /health
│   └── static/
│       ├── index.html            the map page (Leaflet)
│       └── brooklyn.geojson      Brooklyn's outline, for the map highlight
│
├── data/                         Brooklyn road graph
│   ├── nodes.csv                 12,146 intersections: id, lat, lon
│   └── edges.csv                 30,197 one-way roads: from, to, seconds, bearing, street name
│
├── terra/                        Terraform: all the Google Cloud infrastructure
│   ├── main.tf                   APIs, image registry, deploy account, Cloud Run service
│   ├── monitoring.tf             uptime check, email channel, DOWN and SLOW alerts
│   ├── variable.tf               inputs: project, region, alert email
│   ├── output.tf                 prints the live URL
│   └── terraform.tfvars.example  copy to terraform.tfvars and fill in
│
├── .github/workflows/
│   └── deploy.yml                the pipeline: test, build, push, deploy, smoke test
│
├── Dockerfile                    the container
├── requirements.txt              Python packages (Flask, gunicorn)
├── load_map.py                   one-time script that built data/ from OpenStreetMap (not needed to run)
│
├── README.md                     you are here
├── ALGORITHMS.md                 for AI 230
└── CLOUD.md                      for the Cloud capstone
```

Needs Python 3.10+ and an internet connection (for the map tiles and address search). Map data © OpenStreetMap contributors.
