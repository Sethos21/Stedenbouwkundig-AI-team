# A03 Stedenbouwkundige — ontwikkelscenario's

A03 stelt **maximaal twee indicatieve ontwikkelscenario's** op en laat per scenario oppervlakten, programma en parkeren berekenen. Het resultaat vult hoofdstuk 5 van het eindrapport (zie [EINDRAPPORT.md](EINDRAPPORT.md)).

## Wat A03 doet

Per scenario:

| Soort | Wat | Wie bepaalt het |
|---|---|---|
| AANNAME | Strategie, bouwvelden, netto woningdichtheid, bebouwingspercentage, bouwlagen, GBO per woning, parkeernorm, m² per parkeerplaats | A03 (provider) of de gebruiker via het invoerbestand |
| AFLEIDING | Plangebied, bouwvelden, overig gebied, aandeel bouwvelden, woningen, bruto dichtheid, footprint, GSI, BVO, FSI, benodigd GBO, parkeerplaatsen, ruimtebeslag parkeren | Uitsluitend de deterministische rekenkern (`domain/scenarios.py`) |
| RISICO | Bouwveld buiten plangebied, overlap tussen bouwvelden, bouwveld op niet-bebouwbare zone, programma past niet in bouwvolume, parkeerdruk op overig gebied | Rekenkern |
| ONDERZOEKSVRAAG | Toets aannames aan gemeentelijk beleid en omgevingsplan; bevestig plangebied en niet-bebouwbare zones | Rekenkern |

Iedere afleiding vermeldt zijn formule, bijvoorbeeld *woningen = oppervlakte bouwveld (ha) × dichtheid, naar beneden afgerond*. Bouwvelden tellen alleen mee voor zover ze binnen het plangebied liggen, en overlap wordt niet dubbel geteld.

## Twee manieren van gebruik

**1. In de Ontwerplus-workflow** (`demo design-test-001`). A03_HYPOTHESIS levert precies twee varianten, elk met een verplicht blok `assumptions`. Het plangebied is de A02-projectgrens; bestaande A02-objecten (bijvoorbeeld de watergang) gelden als niet-bebouwbaar. Na A03_INTEGRATION rekent het rapport voor die variant met het uitgewerkte bouwveld; de rekenbasis staat erbij.

**2. Los, met een invoerbestand** — handig voor een eerste verkenning van een echte locatie:

```powershell
.\bvc-ai.ps1 scenarios examples/a03-scenario-invoer-TESTDATA.json
```

Het bestand bevat `project_id`, `source_status` (`TESTDATA` of `GEBRUIKERSINVOER`), `crs`, `plangebied` (coördinaten in meters, bijvoorbeeld RD New), `niet_bebouwbaar` en één of twee `scenarios` met `bouwvelden` en `assumptions`. Zie het voorbeeldbestand. Officiële bronnen lopen niet via dit bestand maar via A02; de bronstatus blijft zichtbaar in de uitkomst.

## Grenzen van aannames

| Aanname | Toegestaan bereik |
|---|---|
| `bebouwingspercentage` | 1–100 % |
| `bouwlagen` | 1–20 (geheel getal) |
| `gbo_per_woning_m2` | 20–300 m² |
| `parkeernorm_per_woning` | 0–4 |
| `m2_per_parkeerplaats` | 10–40 m² |
| `density_per_ha` (per bouwveld) | 0–200 woningen/ha (workflow: 0–100) |

Daarbuiten weigert A03 (fail closed). Vuistregel in de rekenkern: GBO ≈ 80 % van BVO.

## Grenzen van de rol

- Maximaal twee scenario's; meer wordt geweigerd zonder dat er iets wordt opgeslagen.
- Een provider mag geen berekende waarden aanleveren (bijv. `capacity`); alleen aannames.
- Geen bouwrecht, vergunbaarheid of besluit. Het rapport en de CLI zijn alleen-lezen. Besluiten lopen uitsluitend via de HumanApprovalService.
- Geen taalmodel, netwerk of externe API nodig. K00 blijft ongewijzigd. A03 neemt niet deel aan de Milestone-1 GIS-runtime.
