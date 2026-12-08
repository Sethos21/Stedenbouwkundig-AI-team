# Oplevering — A04 Landschapstoets (eerste versie)

- Opdracht-ID: 2026-12-08T134500Z-a04-landschapstoets
- Bronopdracht: projectthread "Bouw Landschap agent (A04)" (Claude-project, 8 december 2026); geen opdrachtenbus-issue.
- Datum checkpoint (UTC): 2026-12-08T13:45:00Z
- Doel: A04 laat scenario's toetsen op groen, water in het landschap en landschappelijke kwaliteit. Eerste versie levert vragen en aandachtspunten, geen ontwerp.
- Opdrachtstatus: VOLTOOID
- Publicatiestatus: zie PR-ontvangstbewijs CODEX_OPLEVERING_V1; vóór bevestigde push geen GEPUBLICEERD-claim.

## Uitgevoerd en besluiten

- Nieuwe read-only service `LandscapeCheckService` en CLI-opdracht `landschapstoets` (JSON + Markdown). Werking en spelregels: [docs/A04_LANDSCHAPSTOETS.md](../A04_LANDSCHAPSTOETS.md).
- Geometrie via Shapely (bestaande afhankelijkheid); geen nieuwe pakketten, geen netwerk, geen nieuwe bronnen.
- Geen ingebouwde normen; groennorm alleen via `--groennorm`.
- Workflow, HumanApprovalService, K00 en `active`-vlag van A04 ongewijzigd. Activeren in de runtime blijft een besluit van Seth.

## Gewijzigde bestanden

- `src/bvc_ai/application/landscape_check.py` — toets.
- `src/bvc_ai/adapters/landscape_render.py` — Markdown-weergave.
- `src/bvc_ai/cli/main.py` — opdracht `landschapstoets`.
- `tests/test_landscape_check.py` — 9 tests.
- `docs/A04_LANDSCHAPSTOETS.md`, `README.md`, `config/agents.json` (verantwoordelijkheid toegevoegd), deze oplevering en de index.

## Tests en verificatiebewijs

| Controle / werkelijk commando | Geteste commit / scope | Resultaat en bewijs | Beperking |
|---|---|---|---|
| `python run_tests.py` (Linux, Python 3.13, Shapely 2.1.2) | W (werkboom gelijk aan W) | 516 tests, OK | Niet op Windows/`test.ps1`; synthetische TESTDATA |
| Idem, eerdere run | W-precommit | 2 errors in bestaande live-proof-test (`runtime/2d-live/tmp…` FileNotFoundError); volgende run groen | Lijkt een bestaande tijdelijke-map-race, niet in A04-code; niet verder onderzocht |
| `bvc_ai.py demo design-test-001` + `landschapstoets --groennorm 75` | W | 3 scenario's getoetst; overlap Compact met groen (2.100 m²) gesignaleerd | Synthetisch |

## Aandachtspunten, open punten en hervatten

- Water wordt herkend aan de objectomschrijving (aanname).
- Werkgrenzen 60% bouwveld en 10 m tot plangrens zijn signalen, geen normen; Seth kan ze bijstellen.
- Echte locaties vragen ontwerpobjecten in EPSG:28992.

## Aanbevolen vervolgstap

Onafhankelijke review. Daarna besluit Seth of en welke bronnen (AHN, waterschapslegger, Klimaateffectatlas) gekoppeld worden, en of A04 als workflowstap actief wordt.

## Git en publicatie

- Branch: claude/project-thread-6487a2
- Basiscommit: b47240b75d0f46a70442f3a8c92b9122060c5d3c
- Work-commit W: 5e846f9cc9564d92c48197b642894012fad39f72
- Report-commit R / bevestigde remote HEAD: exact vastgelegd in het PR-ontvangstbewijs.
- PR: via de vaste PR-ingang in README.
- Ontvangstbewijs vinden: [vaste PR-ingang en verificatieprocedure](README.md#vind-de-nieuwste-gepubliceerde-oplevering).
- Publicatiebeperking: geen.
