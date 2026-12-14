# Get-A-Way · Algorithms

AI 230 · Introduction to Algorithms · Final project

**Run it:** `pip install -r requirements.txt && python src/app.py`, then open <http://localhost:8080>

To see the search on its own, without the web page: `python src/engine.py` prints the same trip in all three steering modes.

## The shape of it

1. **My world:** Brooklyn's streets, from OpenStreetMap.
2. **Dots and lines:** every intersection is a dot (12,146) and every one-way stretch of road between two intersections is a line (30,197). Each line stores its driving time in seconds, its compass direction, and its street name.
3. **An answer people want:** "Head northwest on East 105th Street, turn left onto Flatlands Avenue, …, 17 min 25 s." The answer avoids the police and never makes a turn your car can't make.

## Menu pieces used

| Piece | Where | What it does here |
|---|---|---|
| **Cheapest trip (Dijkstra)** · graph piece | `dijkstra()` in [src/engine.py](src/engine.py) | Finds the fastest route. Roads take different amounts of time, so this needs Dijkstra, not BFS. |
| **A heap / priority queue** | `heapq` inside `dijkstra()` | Always hands the search the cheapest unfinished spot next |
| **A hash table** | `dict`s everywhere: `adj`, `dist`, `prev`, `hot` | Instant lookup of a node's roads, its best time so far, how we got there, and whether it's in a police zone |

The graph search is my own code. No routing library is used. `heapq` and `dict` are Python's built-in heap and hash table.

## How the search works

The starting point is ordinary Dijkstra with a heap. Four changes make it fit a getaway driver.

### 1. The state is "intersection + direction I arrived from"

Plain Dijkstra keeps one best time per intersection. That breaks when turns are banned: with no left turns, the direction you arrive from decides which exits you're allowed to take. So the fastest arrival at a corner might be useless, while a slower arrival from another direction is the one that leads somewhere.

So each state is `(intersection, heading)`, where the heading is the arriving road's direction rounded to one of 8 compass points (N, NE, E, …). One intersection can hold up to 8 arrivals, and the search keeps the best time for each. It's still Dijkstra, just over a bigger graph of up to about 8 × 12,146 states.

### 2. Turns come from road directions

Each road has a compass bearing (0° = north, 90° = east). The change in heading between the road you're on and the next one is

```python
delta = (out_bearing - in_bearing + 540) % 360 - 180     # always -180 .. 180
```

Negative is a left and positive is a right. Under 45° counts as straight, which covers curves. 150° or more is a U-turn. The `+ 540 … - 180` part handles the wrap-around at north, so 350° to 10° comes out as a 20° change, not 340°.

### 3. Rules and penalties change the edge weights

| Rule | Effect on the road's cost |
|---|---|
| Normal road | its driving time in seconds |
| Any left or right turn | +5 s |
| U-turn | +60 s (stops the search faking a right turn with a left and a quick U-turn) |
| Road into a police zone, "Risk it" mode | driving time × 25 |
| Road into a police zone, "Never" mode | skipped entirely |
| Banned turn in "No Left Turns" / "No Right Turns" | skipped entirely (a U-turn counts as a left) |


### 4. Rebuilding the answer

`prev` remembers, for each state, the state before it and the road taken. Once the destination comes off the heap, the code walks `prev` backwards to the start and reverses the list. `directions()` then merges roads on the same street into one step and labels each step straight, left, right or U-turn.

### Smaller pieces

- **Police zones:** `hotzones()` checks every intersection against each box the user draws, and builds a hash table of the ones inside.
- **Nearest intersection:** a click or typed address is snapped to the closest of the 12,146 intersections with a straight scan (`nearest()` in `app.py`).
- **Islands (preprocessing):** before saving the data, `load_map.py` kept only the largest strongly connected component, so every intersection can reach every other.

## The three questions

**Which algorithm does the heavy lifting, and why that one?**
Dijkstra with a heap. Roads take different amounts of time (0.2 s to over 3 minutes), so BFS's "fewest hops" would pick routes with fewer intersections rather than the fastest ones.

**What happens if the data gets ten times bigger?**
About ten times slower, slightly more. Dijkstra with a heap does work proportional to the roads, times a small log factor for the heap. Today a route takes about 15 to 20 ms on my laptop, so ten times the data would be roughly 0.2 s per route, which is still fine. Finding the nearest intersection and marking police zones are straight scans, so they'd also be about ten times slower.

**What input would trip it up?**
- **Steering bans in a dead end:** with no left turns, about 3% of random trips have no legal route at all (for example, a start on a dead-end street where the only way out is a U-turn). The app says so instead of guessing.
- **Police zones that wall off the destination:** in "Never" mode the app reports "boxed in"; in "Risk it" mode it drives through.
- **The 8-heading shortcut:** in rare cases (3 of 200 trips) the route is slightly longer than the true best.
- **Ambiguous places:** typed searches are limited to Brooklyn, so "Empire State Building" matches a post office on Empire Boulevard. Clicks on the water snap to the nearest street.
