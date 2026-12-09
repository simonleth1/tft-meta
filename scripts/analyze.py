"""Turn the player's cached matches into stats and personal recommendations.

Everything is computed from the player's own games, plus the champion types
from Data Dragon (LoL) and the daily meta tier list (TFT).
"""
import re
from collections import Counter, defaultdict

ROLES = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"]
ROLE_DA = {"TOP": "Top", "JUNGLE": "Jungle", "MIDDLE": "Mid", "BOTTOM": "ADC", "UTILITY": "Support"}
# champion classes that usually fit a role (used only for "try something new")
ROLE_TAGS = {"TOP": {"Fighter", "Tank"}, "JUNGLE": {"Fighter", "Assassin", "Tank"},
             "MIDDLE": {"Mage", "Assassin"}, "BOTTOM": {"Marksman"}, "UTILITY": {"Support", "Mage", "Tank"}}
LOL_QUEUES = {1700: "Arena", 1710: "Arena", 1740: "Arena", 1750: "Arena", 480: "Swiftplay", 420: "Ranked Solo/Duo", 440: "Ranked Flex", 400: "Normal Draft", 430: "Normal Blind",
              490: "Quickplay", 450: "ARAM", 1700: "Arena", 1900: "URF", 900: "ARURF", 1300: "Nexus Blitz"}
TFT_QUEUES = {6100: "Revival", 1220: "Normal", 1100: "Ranked", 1090: "Normal", 1160: "Double Up", 1130: "Hyper Roll", 1210: "Choncc's Treasure"}
PRIOR = 5  # games of "average" form added to every champion, so 2-0 is not treated as 100 %


def _r(x, n=2):
    return None if x is None else round(x, n)


def _da(x):
    return str(x).replace(".", ",")


def _adj(wins, games, base):
    return (wins + PRIOR * base) / (games + PRIOR)


# ======================= League of Legends =======================
def _agg(ms):
    g = len(ms)
    if not g:
        return None
    w = sum(m["win"] for m in ms)
    k, d, a = (sum(m[x] for m in ms) for x in "kda")
    mins = sum((m.get("dur") or 0) for m in ms) / 60 or 1
    shares = [m["dmgShare"] for m in ms if m.get("dmgShare") is not None]
    kps = [m["kp"] for m in ms if m.get("kp") is not None]
    return dict(games=g, wins=w, wr=_r(w / g, 3), kda=_r((k + a) / max(d, 1)),
                k=_r(k / g, 1), d=_r(d / g, 1), a=_r(a / g, 1),
                csm=_r(sum(m["cs"] for m in ms) / mins, 1),
                dmg=_r(sum(shares) / len(shares), 3) if shares else None,
                kp=_r(sum(kps) / len(kps), 3) if kps else None,
                vision=_r(sum(m["vision"] for m in ms) / mins, 2))


def lol_report(matches, champs, mastery):
    by_key = {c["key"]: cid for cid, c in champs.items()}
    games = [m for m in matches if not m.get("remake")]
    if not games:
        return dict(games=0, roles=[], recent=[], champInfo={})
    overall = _agg(games)
    base = overall["wr"] or 0.5

    def info(name):
        c = champs.get(name) or {}
        return dict(name=c.get("name", name), img=c.get("img"), tags=c.get("tags", []))

    used = set()
    roles = []
    rift = [m for m in games if m.get("role") in ROLES]
    for role in ROLES:
        rm = [m for m in rift if m["role"] == role]
        if not rm:
            continue
        ra = _agg(rm)
        per = defaultdict(list)
        for m in rm:
            per[m["champ"]].append(m)
        rows = []
        for ch, ms in per.items():
            a = _agg(ms)
            a["champ"] = ch
            a["adj"] = _r(_adj(a["wins"], a["games"], base), 3)
            # performance vs. your own average in this role (KDA, damage share, kill participation)
            perf = 0
            if ra["kda"]:
                perf += (a["kda"] / ra["kda"] - 1) * 0.4
            if a["dmg"] and ra["dmg"]:
                perf += (a["dmg"] / ra["dmg"] - 1) * 0.4
            if a["kp"] and ra["kp"]:
                perf += (a["kp"] / ra["kp"] - 1) * 0.2
            a["perf"] = _r(max(-0.5, min(0.5, perf)), 3)
            a["score"] = _r(a["adj"] + 0.15 * a["perf"], 3)
            rows.append(a)
            used.add(ch)
        rows.sort(key=lambda r: (-r["score"], -r["games"]))

        more = [r for r in rows if r["score"] > base + 0.02 and r["games"] >= 2 and r["games"] <= max(4, ra["games"] * 0.25)][:3]
        best = [r for r in rows if r["games"] >= 3 and r["score"] >= base - 0.02][:3] or [r for r in rows if r["wr"] >= 0.5][:2]
        drop = [r for r in rows if r["games"] >= 4 and r["adj"] < base - 0.05][-3:]

        # try something new: same class as your best champions in this role, ranked by your mastery
        good_tags = Counter(t for r in best for t in (champs.get(r["champ"]) or {}).get("tags", [])[:1])
        want = set(t for t, _ in good_tags.most_common(2)) or ROLE_TAGS[role]
        played = set(per)
        tries = []
        for ms in mastery:
            cid = by_key.get(ms.get("championId"))
            if not cid or cid in played:
                continue
            tl = (champs.get(cid) or {}).get("tags", [])
            if tl and tl[0] in ROLE_TAGS[role] and set(tl) & want:
                tries.append(dict(champ=cid, points=ms.get("championPoints"), level=ms.get("championLevel")))
            if len(tries) >= 3:
                break

        opp = defaultdict(list)
        for m in rm:
            if m.get("opp"):
                opp[m["opp"]].append(m["win"])
        mu = [dict(champ=o, games=len(w), wr=_r(sum(w) / len(w), 3)) for o, w in opp.items() if len(w) >= 2]
        roles.append(dict(role=role, name=ROLE_DA[role], **ra, share=_r(len(rm) / len(rift), 3),
                          adj=_r(_adj(ra["wins"], ra["games"], base), 3),
                          champs=rows[:12], more=more, best=best, drop=drop, tries=tries,
                          hard=sorted([x for x in mu if x["wr"] < 0.5], key=lambda x: x["wr"])[:3],
                          easy=sorted([x for x in mu if x["wr"] > 0.5], key=lambda x: -x["wr"])[:3]))
        for t in tries:
            used.add(t["champ"])
        for x in mu:
            used.add(x["champ"])

    roles.sort(key=lambda r: -r["games"])
    best_role = max((r for r in roles if r["games"] >= 5), key=lambda r: r["adj"], default=None)
    main_role = roles[0] if roles else None

    recent = games[:20]
    streak = 0
    for m in games:
        if m["win"] == games[0]["win"]:
            streak += 1
        else:
            break
    queues = Counter(LOL_QUEUES.get(m["queue"], "Andet") for m in games)
    form = _agg(games[:20])

    tips = []
    if best_role and main_role and best_role["role"] != main_role["role"] and best_role["adj"] > main_role["adj"] + 0.04:
        tips.append(f"Du vinder mest som {best_role['name']} ({round(best_role['wr']*100)} % over {best_role['games']} spil), "
                    f"men spiller mest {main_role['name']}. Overvej at køe {best_role['name']} oftere.")
    for r in roles:
        if r["games"] >= 10 and r["wr"] < 0.45 and best_role and r["role"] != best_role["role"]:
            tips.append(f"{r['name']} går dårligt for dig ({round(r['wr']*100)} % over {r['games']} spil). "
                        f"Du vinder klart mere som {best_role['name']} ({round(best_role['wr']*100)} %).")
    for r in roles[:3]:
        if r["more"]:
            c = r["more"][0]
            tips.append(f"{r['name']}: spil mere {info(c['champ'])['name']}. "
                        f"{c['wins']}-{c['games']-c['wins']} indtil videre og bedre end dit snit i rollen.")
        if r["drop"]:
            c = r["drop"][0]
            tips.append(f"{r['name']}: {info(c['champ'])['name']} går dårligt ({c['wins']}-{c['games']-c['wins']}). "
                        f"Prøv dine bedre picks i stedet.")
    if form and overall and form["wr"] is not None and form["wr"] < overall["wr"] - 0.1:
        tips.append("Din form er dårligere end normalt i de seneste 20 spil. Overvej en pause eller at spille dine sikre mains.")
    if overall and overall["d"] and overall["d"] >= 7:
        tips.append(f"Du dør i gennemsnit {_da(overall['d'])} gange pr. spil. Færre dødsfald er tit den hurtigste vej til flere sejre.")

    champ_info = {c: info(c) for c in used | {m["champ"] for m in games[:20]}}
    return dict(games=len(games), overall=overall, form=form, streak=dict(n=streak, win=games[0]["win"]),
                queues=queues.most_common(), roles=roles,
                bestRole=best_role["role"] if best_role else None, mainRole=main_role["role"] if main_role else None,
                tips=tips[:6], champInfo=champ_info,
                masteryTop=[dict(champ=by_key.get(m["championId"]), points=m.get("championPoints"),
                                 level=m.get("championLevel")) for m in mastery[:8] if by_key.get(m["championId"])],
                recent=[dict(champ=m["champ"], role=ROLE_DA.get(m["role"], ""), win=m["win"],
                             k=m["k"], d=m["d"], a=m["a"], cs=m["cs"], dur=m["dur"], t=m["t"],
                             queue=LOL_QUEUES.get(m["queue"], "Andet"), opp=m.get("opp")) for m in recent])


# ======================= TFT =======================
def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _unit_key(cid):
    s = re.sub(r"^(tft\d+_|da_(\d+_)?)", "", (cid or "").lower())
    return re.sub(r"\d+$", "", _norm(s))


def _pretty(raw):
    s = re.sub(r"^(DA_(\d+_)?|TFT\d*_Item_|TFT\d+_|TFT_Item_|TFT_|Set\d+_)", "", raw or "")
    s = re.sub(r"\d+(?=_|$)", "", s)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return s.replace("_", " ").strip()


def tft_report(matches, meta):
    champs = meta.get("champions", [])
    lookup = {}
    for c in champs:
        lookup[_norm(c["name"])] = c
        if c.get("ddid"):
            lookup[_unit_key(c["ddid"])] = c
    item_names = {_norm(n): n for n in (meta.get("icons") or {})}

    def unit(cid):
        k = _unit_key(cid)
        return lookup.get(k) or next((c for kk, c in lookup.items() if kk and (k.startswith(kk) or kk.startswith(k))), None)

    def item(raw):
        k = _norm(re.sub(r"^(DA_(\d+_)?|TFT\d*_Item_|TFT_Item_|TFT\d+_)", "", raw or ""))
        return item_names.get(k) or _pretty(raw)

    cur_set = meta.get("set")
    games = [m for m in matches if m.get("place")]
    if not games:
        return dict(games=0)
    cur = [m for m in games if m.get("set") == cur_set] or games

    def agg(ms):
        g = len(ms)
        return dict(games=g, avg=_r(sum(m["place"] for m in ms) / g), top4=_r(sum(m["place"] <= 4 for m in ms) / g, 3),
                    wins=sum(m["place"] == 1 for m in ms)) if g else None

    overall = agg(games)
    base = overall["avg"]

    # match each of my boards to the closest meta comp
    comps = meta.get("comps", [])
    comp_units = {c["id"]: {_norm(u["name"]) for u in c["units"]} for c in comps}
    rows = []
    for m in games:
        names = []
        carries = []
        now = m.get("set") == cur_set
        for u in m["units"]:
            ch = unit(u["id"]) if now else lookup.get(_unit_key(u["id"]))
            nm = ch["name"] if ch else _pretty(u["id"])
            names.append(nm)
            if len(u.get("items") or []) >= 3:
                carries.append(nm)
        nset = {_norm(n) for n in names}
        best, ov = None, 0
        for cid, us in comp_units.items():
            o = len(nset & us)
            if o > ov:
                best, ov = cid, o
        rows.append(dict(m=m, names=names, carries=carries, comp=best if now and ov >= 5 else None, now=now))

    def adj_avg(ms):  # shrink toward your overall average so 1 game does not dominate
        return (sum(x["place"] for x in ms) + PRIOR * base) / (len(ms) + PRIOR)

    by_comp = defaultdict(list)
    for r in rows:
        if r["comp"]:
            by_comp[r["comp"]].append(r["m"])
    comp_stats = []
    for cid, ms in by_comp.items():
        c = next(x for x in comps if x["id"] == cid)
        a = agg(ms)
        a.update(id=cid, name=c["name"], tier=c["tier"], metaAvg=c.get("avp"),
                 style=(c.get("guide") or {}).get("style"),
                 difficulty=((c.get("guide") or {}).get("difficulty") or {}).get("label"),
                 adj=_r(adj_avg(ms)))
        comp_stats.append(a)
    comp_stats.sort(key=lambda x: (x["adj"], -x["games"]))

    by_style = defaultdict(list)
    for r in rows:
        if r["comp"]:
            st = (next(x for x in comps if x["id"] == r["comp"]).get("guide") or {}).get("style", "")
            by_style["Reroll" if st.startswith("Reroll") else st or "Ukendt"].append(r["m"])
    styles = sorted([dict(style=s, **agg(ms), adj=_r(adj_avg(ms))) for s, ms in by_style.items()], key=lambda x: x["adj"])

    carry_ms = defaultdict(list)
    unit_ms = defaultdict(list)
    for r in rows:
        for n in set(r["carries"]):
            carry_ms[n].append(r["m"])
        for n in set(r["names"]):
            unit_ms[n].append(r["m"])
    carries = sorted([dict(name=n, **agg(ms), adj=_r(adj_avg(ms))) for n, ms in carry_ms.items()],
                     key=lambda x: (x["adj"], -x["games"]))
    trait_ms = defaultdict(list)
    for m in games[:60]:
        for t in m["traits"]:
            if "Unique" in t["n"]:
                continue
            if t.get("s", 0) >= 2 or t.get("tier", 0) >= 2:
                trait_ms[_pretty(t["n"])].append(m)
    traits = sorted([dict(name=n, **agg(ms)) for n, ms in trait_ms.items()], key=lambda x: -x["games"])[:10]

    # ---- recommendations ----
    played = set(by_comp)
    good = [c for c in comp_stats if c["games"] >= 2 and c["adj"] <= base - 0.15]
    bad = [c for c in comp_stats if c["games"] >= 3 and c["adj"] >= base + 0.3]
    best_style = styles[0] if len(styles) > 1 and styles[0]["games"] >= 3 else None
    suggestions = []
    for c in sorted(comps, key=lambda c: ("SABCD".find(c["tier"][0]) if c["tier"] else 9, c.get("avp") or 9)):
        if c["id"] in played:
            continue
        st = (c.get("guide") or {}).get("style", "")
        why = []
        if best_style and (st.startswith(best_style["style"]) or st == best_style["style"]):
            why.append(f"du klarer dig bedst med {best_style['style']}")
        shared = [n for n in ({_norm(x['name']) for x in carries[:5] if x['adj'] <= base}) if n in comp_units[c["id"]]]
        if shared:
            why.append("bruger champions du allerede er god med")
        diff = ((c.get("guide") or {}).get("difficulty") or {}).get("label")
        if diff == "Let":
            why.append("let at spille")
        if c["tier"] in ("S", "S+", "A") and why:
            suggestions.append(dict(id=c["id"], name=c["name"], tier=c["tier"], why=why, difficulty=diff, style=st))
        if len(suggestions) >= 4:
            break

    tips = []
    if good:
        tips.append(f"Din bedste comp er {good[0]['name']} (snit {_da(good[0]['avg'])} over {good[0]['games']} spil). Spil den, når den er åben.")
    if bad:
        tips.append(f"{bad[0]['name']} går dårligt for dig (snit {_da(bad[0]['avg'])}). Vælg en anden comp, når du ikke rammer den tidligt.")
    if best_style:
        tips.append(f"Du klarer dig bedst med {best_style['style']}-comps (snit {_da(best_style['avg'])}).")
    eight = sum(m["place"] == 8 for m in games[:20])
    if eight >= 4:
        tips.append(f"Du er endt 8'er {eight} gange i dine seneste 20 spil. Spil mere sikkert: tag top 4 i stedet for at gå efter sejren hver gang.")
    levels = [m["level"] for m in games[:30] if m.get("level")]
    if levels and sum(levels) / len(levels) < 7.8:
        tips.append(f"Du ender i snit på level {_da(round(sum(levels)/len(levels), 1))}. De fleste stærke comps vil til level 8 eller højere.")
    now_rows = [r for r in rows if r["now"]]
    if len(now_rows) < 5:
        tips.append(f"Du har kun {len(now_rows)} kampe i sæt {cur_set}. Comp-anbefalingerne bliver mere præcise, jo flere du spiller.")
    unmatched = sum(1 for r in now_rows if not r["comp"])
    if len(now_rows) >= 5 and unmatched / len(now_rows) > 0.5:
        tips.append("Over halvdelen af dine boards ligner ikke en meta-comp. At følge en kendt comp giver tit bedre placeringer.")

    recent = []
    for r in rows[:20]:
        m = r["m"]
        c = next((x for x in comps if x["id"] == r["comp"]), None)
        recent.append(dict(place=m["place"], t=m["t"], set=m.get("set"), queue=TFT_QUEUES.get(m["queue"], "Andet"), level=m["level"],
                           comp=c["name"] if c else None, compId=r["comp"],
                           units=[dict(name=n, img=(lookup.get(_norm(n)) or {}).get("img"),
                                       cost=(lookup.get(_norm(n)) or {}).get("cost"),
                                       items=[item(i) for i in (u.get("items") or [])], star=u.get("star"))
                                  for n, u in zip(r["names"], m["units"])]))

    return dict(games=len(games), setGames=sum(1 for m in games if m.get("set") == cur_set), curSet=cur_set, overall=overall, form=agg(games[:20]),
                placements=[m["place"] for m in games[:30]], comps=comp_stats[:12], styles=styles,
                carries=carries[:10], traits=traits, suggestions=suggestions, tips=tips, recent=recent,
                queues=Counter(TFT_QUEUES.get(m["queue"], "Andet") for m in games).most_common())
