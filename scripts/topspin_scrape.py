#!/usr/bin/env python3
"""Incremental scraper for topspin-club.ru (Игорь, папа, Борис TTW).

Port of the browser script from the TT project (claude/topspin-scraper.md) so it can
run on GitHub Actions without Claude.

usage: python3 scripts/topspin_scrape.py KNOWN_JSON OUT
  KNOWN_JSON: output of scripts/known.py (ids of known tournaments, last rating date per player)
  OUT:        where to write the snapshot when there is something new

Prints one line and exits:
  NONE igor=<r> alexey=<r> boris=<r>  -> no new tournaments, OUT is not written (exit 0)
  NEW <n>                            -> OUT written with only the new data (exit 0)
  EMPTY                              -> site returned an empty page (exit 2)
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

from bs4 import BeautifulSoup

BASE = "https://topspin-club.ru"
PLAYERS = [
    {"key": "igor", "slug": "eltokkutmdbx"},
    {"key": "alexey", "slug": "qhpduqstqyud"},
    {"key": "boris", "slug": "kmekkwdbvzmj"},
]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def get(path):
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": UA, "Accept-Language": "ru"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # network hiccup: retry a couple of times
            last = e
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"{path} -> {last}")


def parse(html):
    return BeautifulSoup(html, "lxml")


def txt(el):
    if el is None:
        return ""
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def cell(block, cls):
    return txt(block.select_one("." + cls))


def num(s):
    """Like JS parseFloat: leading number of the string (comma as decimal point), else None."""
    m = re.match(r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", str(s).replace(",", "."))
    if not m:
        return None
    v = float(m.group(1))
    return int(v) if v.is_integer() else v


def opp(s):
    m = re.match(r"^(.*?)\s*\(([\d.\-]+)\)$", s)
    return {"name": m.group(1), "rating": float(m.group(2))} if m else {"name": s, "rating": None}


def clean(n):
    return re.sub(r"^Турнир\s+", "", n)


def has_class(el, cls):
    return cls in (el.get("class") or [])


def section(doc, name):
    np_ = next((x for x in doc.select(".namepage") if txt(x).startswith(name)), None)
    rows = []
    n = np_.find_next_sibling() if np_ else None
    while n is not None and not has_class(n, "namepage"):
        if n.name == "a" and has_class(n, "arblock") and n.get("href"):
            rows.append(n)
        n = n.find_next_sibling()
    return np_, rows


def last_part(href):
    return href.rstrip("/").split("/")[-1]


def main(known_path, out_path):
    with open(known_path, encoding="utf-8") as f:
        known = json.load(f)
    res = []
    for pl in PLAYERS:
        key, slug = pl["key"], pl["slug"]
        html = get("/players/" + slug)
        d = parse(html)
        k = known.get(key) or {"ids": [], "last": ""}
        _, trows = section(d, "Последние турниры")
        tours = []
        for b in trows:
            t = {"id": last_part(b["href"]), "date": cell(b, "plydate"), "name": clean(cell(b, "newtname")),
                 "players": num(cell(b, "plysone")), "delta": num(cell(b, "newtreit")), "place": num(cell(b, "plycity"))}
            if t["id"] not in k["ids"]:
                tours.append(t)
        title = d.title.get_text(strip=True) if d.title else ""
        p = {"key": key, "slug": slug, "name": title, "rating": num(txt(d.select_one(".pgsreit"))),
             "hist": [], "tours": tours, "matches": [], "best": []}
        res.append(p)
        if not tours:
            continue
        for t in tours:
            td = parse(get("/tournaments/" + t["id"]))
            rows = [a for a in td.select("a.arblock") if a.get("href")]
            me = next((a for a in rows if a["href"].endswith("/players/" + slug)), None)
            if me is not None:
                t["games"] = num(cell(me, "tplgames"))
                t["wins"] = num(cell(me, "tplwins"))
                t["losses"] = num(cell(me, "tpldef"))
            field = [v for v in (num(cell(a, "tplreit")) for a in rows) if v is not None]
            if field:
                t["fieldAvg"] = round(sum(field) / len(field) * 100) / 100
                t["fieldMax"] = max(field)
        m = re.search(r"arrayToDataTable\s*\(\s*\[([\s\S]*?)\]\s*\)", html)
        body = m.group(1) if m else ""
        p["hist"] = [[a, float(b)] for a, b in re.findall(r"\[\s*'(\d{4}-\d\d-\d\d)'\s*,\s*([\d.\-]+)\s*\]", body)
                     if a >= k["last"]]
        lnp, lrows = section(d, "Результаты последнего")
        head = txt(lnp.find_next_sibling()) if lnp is not None else ""
        lt = next((t for t in tours if head.startswith(t["date"]) and head.endswith(t["name"])), None)
        if lt is not None:
            for b in lrows:
                o = opp(cell(b, "wintwo"))
                try:
                    a, c = [int(x) for x in cell(b, "winwl").split(":")]
                except ValueError:
                    a = c = None
                href = b["href"]
                p["matches"].append({"tourId": lt["id"], "date": lt["date"], "tour": lt["name"], "stage": cell(b, "nrgroup"),
                                     "game": num(cell(b, "nrgame")), "opp": o["name"],
                                     "oppId": href.split("_and_")[1] if "_and_" in href else None,
                                     "oppRating": o["rating"], "for": a, "against": c, "delta": num(cell(b, "wintreit"))})
        _, brows = section(d, "Лучшие победы")
        for b in brows:
            o = opp(cell(b, "wintwo"))
            row = {"date": cell(b, "plydate"), "tour": clean(cell(b, "winname")), "score": cell(b, "winwl"),
                   "opp": o["name"], "oppRating": o["rating"], "delta": num(cell(b, "wintreit"))}
            if row["date"] >= k["last"]:
                p["best"].append(row)

    if any(not p["name"] or p["rating"] is None for p in res):
        print("EMPTY")
        sys.exit(2)
    new = sum(len(p["tours"]) for p in res)
    if not new:
        print("NONE " + " ".join(f"{p['key']}={p['rating']}" for p in res))
        return
    snap = {"scrapedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), "players": res}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False)
    print(f"NEW {new}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
