#!/usr/bin/env python3
"""Merge a fresh topspin-club.ru snapshot into the accumulated archive.

usage: python3 merge.py ARCHIVE_IN_OR_- SNAPSHOT OUT
  ARCHIVE_IN: previous archive JSON (or '-' to start empty)
  SNAPSHOT:   output of topspin_scrape.py
  OUT:        merged archive JSON (never drops rows that were stored before)
"""
import json, sys

NAMES = {"igor": "Игорь", "alexey": "Алексей (папа)", "boris": "Борис TTW"}


def load(path):
    if path == "-":
        return {"players": [], "tours": [], "matches": [], "rating": [], "best": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def upsert(rows, new, keyf):
    idx = {keyf(r): i for i, r in enumerate(rows)}
    added = 0
    for r in new:
        k = keyf(r)
        if k in idx:
            old = rows[idx[k]]
            # keep any field the new row lacks (site may stop showing it)
            rows[idx[k]] = {**old, **{a: b for a, b in r.items() if b is not None}}
        else:
            idx[k] = len(rows)
            rows.append(r)
            added += 1
    return added


def main(arch_path, snap_path, out_path):
    arch = load(arch_path)
    with open(snap_path, encoding="utf-8") as f:
        snap = json.load(f)
    day = snap["scrapedAt"][:10]
    stats = {}
    for p in snap["players"]:
        who = p["key"]
        if not p.get("name") or p.get("rating") is None:
            raise SystemExit(f"snapshot for {who} looks empty; refusing to merge")
        person = {"player": who, "label": NAMES.get(who, who), "name": p["name"], "slug": p["slug"],
                  "url": "https://topspin-club.ru/players/" + p["slug"], "rating": p["rating"], "checked": day, "updated": snap["scrapedAt"]}
        upsert(arch["players"], [person], lambda r: r["player"])

        tours = [{"player": who, **t} for t in p["tours"]]
        matches = []
        for m in p["matches"]:
            m = {"player": who, **m}
            m["result"] = "W" if (m.get("for") or 0) > (m.get("against") or 0) else "L"
            matches.append(m)
        hist = {}
        for d, r in p["hist"]:
            hist[d] = r
        rating = [{"player": who, "date": d, "rating": r} for d, r in sorted(hist.items())]
        best = [{"player": who, **b} for b in p["best"]]

        stats[who] = {
            "tours": upsert(arch["tours"], tours, lambda r: (r["player"], r["id"])),
            "matches": upsert(arch["matches"], matches, lambda r: (r["player"], r.get("tourId"), r.get("date"), r.get("game"), r.get("oppId"))),
            "rating": upsert(arch["rating"], rating, lambda r: (r["player"], r["date"])),
            "best": upsert(arch["best"], best, lambda r: (r["player"], r["date"], r["opp"], r["score"])),
        }
    arch["tours"].sort(key=lambda r: (r["date"], r["player"]))
    arch["matches"].sort(key=lambda r: (r["date"], r["player"], r.get("game") or 0))
    arch["rating"].sort(key=lambda r: (r["date"], r["player"]))
    arch["best"].sort(key=lambda r: (r["player"], -(r.get("delta") or 0)))
    arch["updatedAt"] = snap["scrapedAt"]
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(arch, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({"added": stats, "totals": {k: len(arch[k]) for k in ("tours", "matches", "rating", "best")}}, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:4])
