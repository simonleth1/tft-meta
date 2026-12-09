"""Small Riot API client (standard library only) with rate-limit handling."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


class RiotError(Exception):
    def __init__(self, status, msg):
        super().__init__(f"{status}: {msg}")
        self.status = status


class Riot:
    def __init__(self, key, platform="euw1", region="europe"):
        self.key = key
        self.platform = platform
        self.region = region
        self.calls = 0

    def _get(self, host, path, params=None, tries=6):
        url = f"https://{host}.api.riotgames.com{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        for attempt in range(tries):
            req = urllib.request.Request(url, headers={"X-Riot-Token": self.key, "User-Agent": "tft-meta-site"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    self.calls += 1
                    time.sleep(1.25)  # stays under 100 requests / 2 minutes on a development key
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    wait = int(e.headers.get("Retry-After") or 30)
                    print(f"  rate limited, waiting {wait}s", file=sys.stderr)
                    time.sleep(wait + 1)
                    continue
                if e.code in (500, 502, 503, 504):
                    time.sleep(5 * (attempt + 1))
                    continue
                raise RiotError(e.code, e.reason)
            except (urllib.error.URLError, TimeoutError) as e:
                time.sleep(5 * (attempt + 1))
                last = e
        raise RiotError(0, f"gave up on {path}")

    def platform_get(self, path, params=None):
        return self._get(self.platform, path, params)

    def region_get(self, path, params=None):
        return self._get(self.region, path, params)

    # --- endpoints ---
    def account(self, game_name, tag):
        return self.region_get(f"/riot/account/v1/accounts/by-riot-id/{urllib.parse.quote(game_name)}/{urllib.parse.quote(tag)}")

    def lol_summoner(self, puuid):
        return self.platform_get(f"/lol/summoner/v4/summoners/by-puuid/{puuid}")

    def lol_league(self, puuid):
        return self.platform_get(f"/lol/league/v4/entries/by-puuid/{puuid}")

    def lol_mastery(self, puuid):
        return self.platform_get(f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}")

    def lol_match_ids(self, puuid, count):
        return self.region_get(f"/lol/match/v5/matches/by-puuid/{puuid}/ids", {"start": 0, "count": count})

    def lol_match(self, mid):
        return self.region_get(f"/lol/match/v5/matches/{mid}")

    def tft_summoner(self, puuid):
        return self.platform_get(f"/tft/summoner/v1/summoners/by-puuid/{puuid}")

    def tft_league(self, puuid):
        return self.platform_get(f"/tft/league/v1/by-puuid/{puuid}")

    def tft_match_ids(self, puuid, count):
        return self.region_get(f"/tft/match/v1/matches/by-puuid/{puuid}/ids", {"start": 0, "count": count})

    def tft_match(self, mid):
        return self.region_get(f"/tft/match/v1/matches/{mid}")


def get_key():
    key = os.environ.get("RIOT_API_KEY", "").strip()
    if not key:
        sys.exit("RIOT_API_KEY is not set; skipping player update.")
    return key
