#!/usr/bin/env python3
"""Fetch the current TFT meta from tft.ninja and write data/meta.json.

Runs daily in GitHub Actions. Uses only the standard library.
If a page fails, the previous data for that champion/comp is kept,
and if the core pages fail entirely the old file is left untouched.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

BASE = "https://tft.ninja"
UA = "Mozilla/5.0 (compatible; tft-meta-site/1.0; daily personal update)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "meta.json")
DELAY = 1.5


def fetch(path, tries=4, min_size=20000):
    url = path if path.startswith("http") else BASE + path
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read().decode("utf-8", "ignore")
            if len(body) >= min_size and "<title>Error</title>" not in body:
                time.sleep(DELAY)
                return body
        except Exception as e:  # network errors, 5xx, timeouts
            print(f"  ! {url}: {e}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    return None


def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def num(s):
    s = s.strip().replace(",", "")
    mult = {"k": 1e3, "M": 1e6}
    try:
        return float(s[:-1]) * mult[s[-1]] if s and s[-1] in mult else float(s)
    except ValueError:
        return None


def load_old():
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ---------- roster ----------
def current_set(old):
    home = fetch("/", min_size=5000)
    sets = [int(x) for x in re.findall(r'href="/sets/(\d+)', home or "")]
    return max(sets) if sets else old.get("set")


def parse_roster(page, set_no):
    units = []
    stop = page.find('id="unlockable"')
    page = page[:stop] if stop > 0 else page
    parts = re.split(r'<h2 id="cost-(\d+)"', page)
    for i in range(1, len(parts), 2):
        cost = int(parts[i])
        for row in re.findall(r'<tr id="[^"]*" class="set-card"[^>]*>(.*?)</tr>', parts[i + 1], re.S):
            a = re.search(rf'href="/sets/{set_no}/units/([^"]+)"[^>]*>(.*?)</a>', row, re.S)
            if not a:
                continue
            traits = [clean(t) for t in re.findall(r'class="set-trait-link">(.*?)</a>', row, re.S)]
            role = re.search(r'data-label="Role">(.*?)</td>', row, re.S)
            unlock = re.search(r'class="set-unlock-line">(.*?)</span>', row, re.S)
            units.append(dict(
                slug=a.group(1), name=re.sub(r'^Unlockable:\s*', '', clean(a.group(2))), cost=cost, traits=traits,
                role=clean(role.group(1)) if role else "",
                unlock=clean(unlock.group(1)) if unlock else ""))
    return units


# ---------- champion builds ----------
def parse_unit(page, icons):
    out = {}
    m = re.search(r"averages ([\d.]+) across all ranks", html.unescape(page))
    out["avp"] = float(m.group(1)) if m else None
    m = re.search(r"Play Rate\s*</span>\s*<span[^>]*>([\d.]+%)", page) or \
        re.search(r">([\d.]+%)</[^>]+>\s*<[^>]+>\s*Play Rate", page)
    out["play"] = m.group(1) if m else None
    i = page.find('id="builds-body"')
    body = page[i:page.find("</tbody>", i)] if i > 0 else ""
    builds = []
    for row in re.findall(r"<tr>(.*?)</tr>", body, re.S):
        imgs = re.findall(r'<img src="([^"]+)" alt="([^"]+)" class="item-icon-sm"', row)
        tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(imgs) != 3 or len(tds) < 7:
            continue
        for src, alt in imgs:
            icons[html.unescape(alt)] = src
        games, avp = num(tds[1]), num(tds[3])
        if games is None or avp is None:
            continue
        builds.append(dict(items=[html.unescape(a) for _, a in imgs],
                           games=int(games), avp=avp, top4=tds[5], win=tds[6]))
    out["builds"] = builds
    return out


def pick_best(builds):
    if not builds:
        return None
    top = max(b["games"] for b in builds)
    ok = [b for b in builds if b["games"] >= max(300, 0.15 * top)] or builds
    return min(ok, key=lambda b: b["avp"])


# ---------- comps ----------
def parse_comps(page, icons):
    comps = []
    rows = re.split(r'<div class="comp-row" id="', page)[1:]
    for raw in rows:
        cid = raw[: raw.find('"')]
        head = raw[: raw.find('class="comp-expanded"')] if 'class="comp-expanded"' in raw else raw
        tier = re.search(r'comp-tier--([A-Z+]+)"', head)
        name = re.search(r'<h2 class="comp-name">(.*?)</h2>', head, re.S)
        if not (tier and name):
            continue
        stats = {}
        for cls, val in re.findall(r'comp-stat--(\w+)"><span class="comp-stat-value[^"]*">([^<]*)<', head):
            stats[cls] = val.strip()
        tags = [clean(t) for t in re.findall(r'<span class="comp-tag[^"]*"[^>]*>(.*?)</span>', head, re.S)]
        traits = [dict(name=html.unescape(n), count=int(c))
                  for n, c in re.findall(r'aria-label="([^"]+)"[^>]*></span><span class="trait-badge-count">(\d+)<', head)]
        code = re.search(r'data-code="([^"]+)"', head)
        units = []
        for w in re.findall(r'<div class="comp-unit-wrapper[^"]*">(.*?)</div>\s*(?=<div class="comp-unit-wrapper|</div>)', head, re.S):
            u = re.search(r'class="comp-unit-icon cost-(\d+)"[^>]*alt="([^"]+)"', w)
            if not u:
                continue
            items = []
            for src, alt in re.findall(r'class="comp-item-icon" src="([^"]+)" alt="([^"]+)"', w):
                alt = html.unescape(alt)
                icons[alt] = src
                items.append(alt)
            pr = re.search(r"comp-priority-(\d+)", w)
            units.append(dict(name=html.unescape(u.group(2)), cost=int(u.group(1)), items=items,
                              priority=int(pr.group(1)) if pr else None))
        comps.append(dict(id=cid, tier=tier.group(1), name=clean(name.group(1)), tags=tags,
                          avp=num(stats.get("avg", "") or ""), top4=stats.get("top4"),
                          win=stats.get("win"), play=stats.get("play"),
                          traits=traits, units=units, code=code.group(1) if code else None))
    return comps


def main():
    old = load_old()
    icons = dict(old.get("icons", {}))
    set_no = current_set(old)
    if not set_no:
        sys.exit("Could not find the current set; keeping old data.")
    roster_page = fetch(f"/sets/{set_no}/units")
    roster = parse_roster(roster_page or "", set_no)
    if len(roster) < 40:
        sys.exit(f"Roster looks wrong ({len(roster)} units); keeping old data.")
    print(f"Set {set_no}: {len(roster)} champions")

    same_set = old.get("set") == set_no
    old_champs = {c["slug"]: c for c in old.get("champions", [])} if same_set else {}
    slugmap = dict(old.get("buildSlugs", {})) if same_set else {}

    champions = []
    for u in roster:
        bslug = slugmap.get(u["slug"])
        if not bslug:
            detail = fetch(f"/sets/{set_no}/units/{u['slug']}", min_size=5000) or ""
            m = re.search(r'href="/units/([^"#?]+)"', detail)
            bslug = m.group(1) if m else u["slug"]
            slugmap[u["slug"]] = bslug
        page = fetch(f"/units/{bslug}")
        info = parse_unit(page, icons) if page else None
        prev = old_champs.get(u["slug"], {})
        if info and info["builds"]:
            best = pick_best(info["builds"])
            builds = sorted(info["builds"], key=lambda b: -b["games"])[:6]
            c = dict(u, avp=info["avp"], play=info["play"], best=best, builds=builds, stale=False)
        elif prev:
            c = dict(prev, **u, stale=True)
        else:
            c = dict(u, avp=None, play=None, best=None, builds=[], stale=True)
        print(f"  {u['name']:<22} {'ok' if not c['stale'] else 'kept old/none'}")
        champions.append(c)

    comps_page = fetch("/comps")
    comps = parse_comps(comps_page or "", icons)
    if len(comps) < 5:
        print("Comps page failed; keeping previous comps.", file=sys.stderr)
        comps = old.get("comps", []) if same_set else []
    patch = re.search(r"Patch (\d+\.\d+\w?)", comps_page or roster_page or "")

    fresh = sum(1 for c in champions if not c["stale"])
    if fresh < len(champions) * 0.5 and same_set:
        sys.exit(f"Only {fresh} champions refreshed; keeping old data.")

    data = dict(
        set=set_no,
        setName=old.get("setName", "") if same_set else "",
        patch=patch.group(1) if patch else old.get("patch"),
        updated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        source=BASE,
        champions=champions, comps=comps, icons=icons, buildSlugs=slugmap)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"Wrote {OUT}: {fresh}/{len(champions)} champions fresh, {len(comps)} comps")


if __name__ == "__main__":
    main()
