# TFT Meta Tour

En hjemmeside med den aktuelle Teamfight Tactics-meta:

- **Tier list** over de stærkeste comps (S, A, B …) med board, items, item-rækkefølge og en kode til Team Planner.
- **Guide til hver comp**: sværhedsgrad med begrundelser, tips, board på hvert level, komponenter at samle, item-prioritet, varianter og pivots.
- **Billeder** af alle champions fra Riots officielle Data Dragon.
- **Champions & items**: de bedste 3 items til alle champions i det nyeste set, plus flere builds at vælge imellem.

## Min profil (League of Legends + TFT)

Siden **Min profil** viser match history, rank, winrate pr. rolle og champion, matchups og personlige
anbefalinger for Riot-kontoen i `config/player.json`. Data hentes hver nat af `scripts/player.py` fra Riots
officielle API og gemmes i `data/player.json`. Kampe caches i `data/cache/`, så der kun hentes nye kampe.

Det kræver en API-nøgle fra [developer.riotgames.com](https://developer.riotgames.com), lagt ind som
repository secret med navnet `RIOT_API_KEY`. Vil du kun opdatere profilen, så kør workflowet manuelt og
sæt flueben i **Opdatér kun Min profil**.

## Sådan holder siden sig opdateret

`.github/workflows/update.yml` kører hver nat. Den kører `scripts/update.py`, som henter data fra
[tft.ninja](https://tft.ninja), gemmer det i `data/meta.json` og udgiver siden igen via GitHub Pages.
Scriptet finder selv det nyeste set, så siden skifter automatisk, når et nyt set udkommer.

Hvis kilden er nede, bliver de gamle data liggende, så siden virker stadig.

Du kan også starte en opdatering manuelt: **Actions → Opdatér meta og udgiv siden → Run workflow**.

## Køre lokalt

```bash
python3 scripts/update.py
python3 -m http.server 8000
```

Åbn derefter http://localhost:8000.

Fan-lavet side, ikke tilknyttet Riot Games.
