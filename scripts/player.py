#!/usr/bin/env python3
"""Fetch the player's own LoL + TFT history from the Riot API and write data/player.json.

Needs the RIOT_API_KEY environment variable (a GitHub Actions secret).
Matches are cached in data/cache/ so each run only downloads new games.
If the key is missing or expired, the old data/player.json is kept.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from riot import Riot, RiotError, get_key  # noqa: E402
from analyze import lol_report, tft_report  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "config", "player.json")
CACHE = os.path.join(ROOT, "data", "cache")
OUT = os.path.join(ROOT, "data", "player.json")
DDRAGON = "https://ddragon.leagueoflegends.com"


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, data, indent=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":"))


def compact_lol(m, puuid):
    info = m["info"]
    me = next((p for p in info["participants"] if p["puuid"] == puuid), None)
    if not me:
        return None
    opp = next((p for p in info["participants"] if p["teamId"] != me["teamId"]
                and p.get("teamPosition") and p.get("teamPosition") == me.get("teamPosition")), None)
    ch = me.get("challenges") or {}
    return dict(
        id=m["metadata"]["matchId"], t=info.get("gameStartTimestamp") or info.get("gameCreation"),
        dur=info.get("gameDuration"), queue=info.get("queueId"), mode=info.get("gameMode"),
        champ=me.get("championName"), cid=me.get("championId"), role=me.get("teamPosition") or "",
        win=bool(me.get("win")), k=me.get("kills", 0), d=me.get("deaths", 0), a=me.get("assists", 0),
        cs=(me.get("totalMinionsKilled", 0) + me.get("neutralMinionsKilled", 0)),
        dmg=me.get("totalDamageDealtToChampions", 0), dmgShare=ch.get("teamDamagePercentage"),
        kp=ch.get("killParticipation"), vision=me.get("visionScore", 0), gold=me.get("goldEarned", 0),
        opp=opp.get("championName") if opp else None,
        items=[me.get(f"item{i}") for i in range(7) if me.get(f"item{i}")],
        remake=bool(me.get("gameEndedInEarlySurrender")))


def compact_tft(m, puuid):
    info = m["info"]
    me = next((p for p in info["participants"] if p["puuid"] == puuid), None)
    if not me:
        return None
    return dict(
        id=m["metadata"]["match_id"], t=info.get("game_datetime"), queue=info.get("queue_id"),
        set=info.get("tft_set_number"), place=me.get("placement"), level=me.get("level"),
        round=me.get("last_round"), gold=me.get("gold_left"),
        traits=[dict(n=t["name"], u=t.get("num_units"), s=t.get("style", 0), tier=t.get("tier_current", 0))
                for t in me.get("traits", []) if t.get("tier_current", 0) > 0],
        units=[dict(id=u.get("character_id"), star=u.get("tier"), items=u.get("itemNames") or [])
               for u in me.get("units", [])],
        augments=me.get("augments") or [])


def sync(api_ids, api_get, compactor, cache_path, puuid, count, label):
    cached = load(cache_path, [])
    have = {m["id"] for m in cached}
    try:
        ids = api_ids(puuid, count)
    except RiotError as e:
        print(f"  ! {label} match list: {e}", file=sys.stderr)
        return cached, False
    new = [i for i in ids if i not in have]
    print(f"  {label}: {len(new)} new matches")
    for mid in new:
        try:
            c = compactor(api_get(mid), puuid)
            if c:
                cached.append(c)
        except RiotError as e:
            print(f"  ! {label} {mid}: {e}", file=sys.stderr)
            if e.status in (401, 403):
                break
    cached.sort(key=lambda m: m.get("t") or 0, reverse=True)
    cached = cached[: max(count * 3, 300)]
    save(cache_path, cached)
    return cached, True


def lol_static():
    try:
        with urllib.request.urlopen(f"{DDRAGON}/api/versions.json", timeout=60) as r:
            ver = json.load(r)[0]
        with urllib.request.urlopen(f"{DDRAGON}/cdn/{ver}/data/en_US/champion.json", timeout=60) as r:
            champs = json.load(r)["data"]
    except Exception as e:
        print(f"  ! Data Dragon: {e}", file=sys.stderr)
        return None, {}
    info = {}
    for c in champs.values():
        info[c["id"]] = dict(key=int(c["key"]), name=c["name"], tags=c.get("tags", []),
                             img=f"{DDRAGON}/cdn/{ver}/img/champion/{c['image']['full']}")
    return ver, info


def main():
    cfg = load(CFG, {})
    key = get_key()
    api = Riot(key, cfg.get("platform", "euw1"), cfg.get("region", "europe"))
    old = load(OUT, {})
    try:
        acc = api.account(cfg["gameName"], cfg["tagLine"])
    except RiotError as e:
        msg = "API-nøglen er udløbet eller ugyldig" if e.status in (401, 403) else f"Riot API-fejl {e.status}"
        print(f"Account lookup failed: {e}", file=sys.stderr)
        if old:
            old["error"] = msg
            save(OUT, old, indent=1)
        sys.exit(f"{msg}; keeping old player data.")
    puuid = acc["puuid"]
    riot_id = f"{acc.get('gameName', cfg['gameName'])}#{acc.get('tagLine', cfg['tagLine'])}"
    print(f"Player {riot_id}")

    ver, champs = lol_static()
    meta = load(os.path.join(ROOT, "data", "meta.json"), {})

    # ---- League of Legends ----
    lol = dict(old.get("lol") or {})
    try:
        summ = api.lol_summoner(puuid)
        lol["level"] = summ.get("summonerLevel")
        if ver:
            lol["icon"] = f"{DDRAGON}/cdn/{ver}/img/profileicon/{summ.get('profileIconId')}.png"
        lol["ranks"] = api.lol_league(puuid)
        mastery = api.lol_mastery(puuid)[:40]
    except RiotError as e:
        print(f"  ! LoL profile: {e}", file=sys.stderr)
        mastery = None
    lol_matches, _ = sync(api.lol_match_ids, api.lol_match, compact_lol,
                          os.path.join(CACHE, "lol_matches.json"), puuid, cfg.get("lolMatches", 100), "LoL")
    if mastery is not None:
        lol["mastery"] = mastery
    lol.update(lol_report(lol_matches, champs, lol.get("mastery") or []))

    # ---- TFT ----
    tft = dict(old.get("tft") or {})
    try:
        tft["level"] = api.tft_summoner(puuid).get("summonerLevel")
        tft["ranks"] = api.tft_league(puuid)
    except RiotError as e:
        print(f"  ! TFT profile: {e}", file=sys.stderr)
    tft_matches, _ = sync(api.tft_match_ids, api.tft_match, compact_tft,
                          os.path.join(CACHE, "tft_matches.json"), puuid, cfg.get("tftMatches", 80), "TFT")
    tft.update(tft_report(tft_matches, meta))

    lol.pop("mastery_raw", None)
    data = dict(riotId=riot_id, region=cfg.get("platform", "euw1").upper(),
                updated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                error=None, lol=lol, tft=tft)
    save(OUT, data, indent=1)
    print(f"Wrote {OUT}: {len(lol_matches)} LoL + {len(tft_matches)} TFT matches, {api.calls} API calls")


if __name__ == "__main__":
    main()
