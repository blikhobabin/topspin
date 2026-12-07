#!/usr/bin/env python3
"""Print what the archive already has, as a compact JSON object for the scraper:
{"igor":{"ids":[...ids of the player's 15 latest tournaments...],"last":"YYYY-MM-DD"}, "alexey":{...}, "boris":{...}}
The site lists only a player's 10 latest tournaments, so 15 per player is enough to recognise every
tournament it can show, however rarely the player plays."""
import json, sys
arch = json.load(open(sys.argv[1], encoding="utf-8"))
out = {}
for r in arch["rating"]:
    o = out.setdefault(r["player"], {"ids": [], "last": ""})
    o["last"] = max(o["last"], r["date"])
by = {}
for t in arch["tours"]:
    by.setdefault(t["player"], []).append(t)
for player, ts in by.items():
    ts.sort(key=lambda t: t["date"], reverse=True)
    out.setdefault(player, {"ids": [], "last": ""})["ids"] = [t["id"] for t in ts[:15]]
print(json.dumps(out, separators=(",", ":")))

