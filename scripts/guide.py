"""Turn tft.ninja's per-comp detail data into a short Danish guide.

Everything here is derived from match data: boards per level, items,
components, variants and pivots. The difficulty rating is our own
heuristic and always ships with the reasons behind it.
"""

REROLL_LEVEL = {1: 5, 2: 6, 3: 7}
DMG = {"ad": "fysisk skade (AD)", "ap": "magisk skade (AP)"}


def _pct(x):
    return f"{round(x * 100)} %"


def build_guide(detail, comp, champs_by_id, icons):
    fam = detail.get("family") or {}
    cat = detail.get("catalog") or {}
    units_cat = cat.get("units") or {}
    items_cat = cat.get("items") or {}

    for iid, it in items_cat.items():
        if it.get("name") and it.get("icon"):
            icons.setdefault(it["name"], it["icon"])

    def uname(uid):
        ch = champs_by_id.get(uid)
        if ch:
            return ch["name"]
        return (units_cat.get(uid) or {}).get("name", uid)

    def ucost(uid):
        ch = champs_by_id.get(uid)
        return ch["cost"] if ch else (units_cat.get(uid) or {}).get("cost")

    def iname(iid):
        return (items_cat.get(iid) or {}).get("name", iid)

    shapes = sorted(fam.get("boardShapes") or [], key=lambda b: b.get("unitCount", 0))
    main = max(shapes, key=lambda b: b.get("share", 0)) if shapes else None
    reroll = fam.get("rerollUnitId")
    carry_id = fam.get("carryId") or reroll
    final_units = (main or {}).get("units") or [u.get("id") for u in comp.get("units", []) if u.get("id")]
    expensive = [u for u in final_units if (ucost(u) or 0) >= 5]

    # ---- play style ----
    if reroll:
        lvl = REROLL_LEVEL.get(ucost(reroll) or 4, 8)
        style = f"Reroll (level {lvl})"
        plan = f"Slow roll på level {lvl}: hold over 50 guld og brug kun renten på at rulle efter 3-stjernet {uname(reroll)}."
    elif main and main.get("unitCount", 0) >= 9 and expensive:
        style = "Fast 8 → 9"
        lvl = None
        plan = "Spar op og gå hurtigt til level 8 (ca. stage 4-1), stabilisér, og gå så til level 9 efter dine 5-costs."
    else:
        style = "Fast 8"
        lvl = None
        plan = "Spil stærkt tidligt, gå til level 8 omkring stage 4-1 og rul derefter efter dine carries."

    # ---- boards per level ----
    boards = []
    for b in shapes:
        if b.get("share", 0) < 0.03:
            continue
        boards.append(dict(level=b.get("unitCount"), units=[uname(u) for u in b.get("units", [])],
                           avp=b.get("avgPlacement"), share=b.get("share")))

    # ---- items ----
    components = []
    for c in (fam.get("componentsToCollect") or [])[:6]:
        components.append(dict(name=iname(c.get("componentId")), count=c.get("count"),
                               forItems=[iname(i) for i in c.get("forItems", [])]))
    first = fam.get("topItemRecipe")
    first_item = dict(unit=uname(first["unitId"]), item=iname(first["item"]),
                      components=[iname(c) for c in first.get("components", [])]) if first else None

    carries = []
    for p in sorted(fam.get("picks") or [], key=lambda p: p.get("priority") or 9)[:3]:
        table = p.get("itemTable") or {}
        core = [dict(name=iname(i["id"]), delta=i.get("delta")) for i in table.get("core", [])[:3]]
        opt = [dict(name=iname(i["id"]), delta=i.get("delta")) for i in table.get("optional", [])[:4]]
        if not core and not opt:
            opt = [dict(name=iname(i["id"]), delta=None) for i in p.get("items", [])[:3]]
        carries.append(dict(unit=uname(p["unitId"]), role=p.get("role"), damage=p.get("damage"),
                            needs=p.get("needs"), core=core, optional=opt))

    artifacts = []
    for a in fam.get("artifacts") or []:
        best = max(a.get("items") or [], key=lambda i: i.get("delta") or 0, default=None)
        if best and (best.get("delta") or 0) >= 0.15:
            artifacts.append(dict(unit=uname(a["unitId"]), item=iname(best["id"]), delta=best["delta"]))
    artifacts = sorted(artifacts, key=lambda a: -a["delta"])[:2]

    lead = next((v for v in fam.get("variants") or [] if v.get("lead")), None)
    lead_avp = (lead or {}).get("avgPlacement") or comp.get("avp") or 4.5
    variants = []
    for v in fam.get("variants") or []:
        if v.get("lead") or not (v.get("add") or v.get("drop")):
            continue
        if (v.get("avgPlacement") or 9) <= lead_avp + 0.6 and (v.get("games") or 0) >= 2000:
            variants.append(dict(add=[uname(u) for u in v.get("add", [])],
                                 drop=[uname(u) for u in v.get("drop", [])],
                                 avp=v.get("avgPlacement"), games=v.get("games")))
    variants = sorted(variants, key=lambda v: v["avp"])[:3]
    pivots = [dict(slug=p.get("slug"), name=p.get("name"), shared=len(p.get("shared") or []))
              for p in (fam.get("pivots") or [])[:3]]
    stuck = fam.get("stuckAt8")

    # ---- difficulty (own heuristic, with reasons) ----
    score, reasons = 0, []
    if reroll:
        reasons.append(f"Reroll: du ved præcis hvilken champion du leder efter ({uname(reroll)}).")
    elif style.endswith("9"):
        score += 2
        reasons.append("Skal nå level 9 og finde dyre 5-costs, så økonomien skal være god.")
    else:
        score += 1
        reasons.append("Skal nå level 8 med en sund økonomi.")
    unlocks = [uname(u) for u in final_units if (champs_by_id.get(u) or {}).get("unlock")]
    if len(unlocks) >= 4:
        score += 1
        reasons.append("Kræver at du låser op: " + ", ".join(unlocks) + ".")
    if any((ucost(u) or 0) >= 7 for u in final_units):
        score += 1
        reasons.append("Slutboardet indeholder en 7-cost, som er svær at få fat i.")
    play = float(str(comp.get("play") or "0").rstrip("%") or 0)
    if play >= 6:
        score += 1
        reasons.append(f"Populær ({str(comp.get('play')).replace('.', ',')} af alle boards), så du deler ofte units med andre.")
    core_need = [c for car in carries[:1] for c in car["core"] if (c.get("delta") or 0) <= -0.4]
    if core_need:
        score += 1
        reasons.append(f"Afhænger meget af {core_need[0]['name']} på {carries[0]['unit']}.")
    eighth = fam.get("eighthRate") or 0
    if eighth >= 0.12:
        score += 1
        reasons.append(f"Risikabel: ender på 8. pladsen i {_pct(eighth)} af spillene.")
    level = 1 if score <= 1 else 2 if score <= 2 else 3
    difficulty = dict(level=level, label={1: "Let", 2: "Mellem", 3: "Svær"}[level], reasons=reasons)

    # ---- tips ----
    tips = [plan]
    if carries and carries[0].get("damage") in DMG:
        tips.append(f"{carries[0]['unit']} gør {DMG[carries[0]['damage']]}: tag komponenter der passer til det fra karrusellen.")
    if first_item:
        tips.append(f"Byg {first_item['item']} ({' + '.join(first_item['components'])}) først og giv den til {first_item['unit']}.")
    if core_need:
        tips.append(f"{core_need[0]['name']} er det vigtigste item: uden det klarer comp'en sig markant dårligere.")
    if stuck and stuck.get("share", 0) >= 0.2 and len(boards) > 1:
        avg8 = f"{stuck['avgPlacement']:.2f}".replace(".", ",")
        tips.append(f"Bliv ikke hængende på level 8: de boards snitter {avg8}, mens fulde boards klarer sig langt bedre.")
    if unlocks:
        tips.append("Husk at låse op: " + ", ".join(
            f"{n} ({(next((c for c in champs_by_id.values() if c['name'] == n), {}) or {}).get('unlock', '')})" for n in unlocks[:4]) + ".")
    if artifacts:
        a = artifacts[0]
        tips.append(f"Får du tilbudt {a['item']}, er det et stærkt valg på {a['unit']}.")
    if "High-roll" in (comp.get("tags") or []):
        tips.append("High-roll-comp: den vinder meget, når den rammer, men er afhængig af at finde de rigtige units i tide.")
    if play >= 6:
        tips.append("Hold øje med de andre spilleres boards: spiller 2 eller flere den samme comp, så skift til en pivot.")
    if eighth >= 0.12:
        tips.append("Mist ikke for meget liv tidligt: comp'en har svært ved at komme tilbage, hvis den ikke rammer.")

    return dict(style=style, rerollUnit=uname(reroll) if reroll else None, rerollLevel=lvl,
                carry=uname(carry_id) if carry_id else None, difficulty=difficulty, tips=tips,
                boards=boards, components=components, firstItem=first_item, carries=carries,
                artifacts=artifacts, variants=variants, pivots=pivots, eighth=eighth,
                stuck8=dict(share=stuck.get("share"), avp=stuck.get("avgPlacement")) if stuck else None)
