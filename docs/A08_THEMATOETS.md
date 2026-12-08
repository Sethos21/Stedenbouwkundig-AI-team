# A08 Thema-toets (water, geluid, natuur, bodem, erfgoed)

De thema-toets kijkt voor één plangebied in open overheidsbronnen en zet per thema op een rij:
**bronfeiten**, **afleidingen**, **risico's**, **onzekerheden** en **onderzoeksvragen**. Dat is input
voor het hoofdstuk omgevingsthema's en het risicohoofdstuk van het eindrapport. Het is geen
vergunningadvies en geen besluit: alleen een mens beslist, via de HumanApprovalService.

## Gebruik

```powershell
# Synthetisch voorbeeld, geen netwerk
.\bvc-ai.ps1 thema-toets --testdata

# Live (pas na vrijgave van de bronnen, zie hieronder)
.\bvc-ai.ps1 thema-toets --live --rd 203450 503210 --halve-zijde 100 --label "Voorbeeldlocatie"
.\bvc-ai.ps1 thema-toets --live --bbox 203350 503110 203550 503310
.\bvc-ai.ps1 thema-toets --live --adres "Straat 1 1234 AB Plaats"
```

Uitvoer komt in `runtime/thema-toets/<tijd>-<modus>/`:

- `thema-toets.md`: leesbaar overzicht per thema, met bronnen en hashes.
- `thema-toets.json`: volledige uitkomst, plus `report_items` in het itemformaat van de Rapportmaker.
- `raw/<BRON>.raw`: de exacte bronantwoorden; `sha256` staat in de JSON (controle: `verify_evidence`).

## Bronnen

| Thema | Bron | PDOK-collectie | Zoekafstand rond plangebied |
|---|---|---|---|
| Natuur | Natura 2000 (RVO) | `rvo/natura2000/ogc/v1` · `natura2000` | 3.000 m |
| Erfgoed | Rijksmonumenten, beschermde gezichten (RCE) | `rce/beschermde-gebieden-cultuurhistorie/ogc/v1` · `rce_inspire_polygons`, `rce_inspire_points` | 100 m |
| Water | Waterkeringen (waterschappen, IMWA) | `hwh/waterschappen-keringen-imwa/ogc/v1` · `waterkering` | 100 m |
| Water | Beschermingszones (waterschappen, IMWA) | `hwh/waterschappen-zoneringen-imwa/ogc/v1` · `beschermingszone` | 0 m |
| Geluid | Nationaal Wegenbestand (RWS) | `rws/nationaal-wegenbestand-wegen/ogc/v1` · `wegvakken` | 250 m |
| Geluid | Spoorwegen (ProRail) | `prorail/spoorwegen/ogc/v1` · `spooras` | 300 m |
| Bodem | geen open landelijke API | — | handmatig: Bodemloket, bodemkwaliteitskaart |

Alle verzoeken zijn één vaste HTTPS GET naar `api.pdok.nl` met `bbox`, `bbox-crs`/`crs` EPSG:28992,
`f=json` en `limit=100`. Geen andere hosts, parameters, redirects of sleutels. Collectienamen zijn
op 8 december 2026 tegen de PDOK-collectielijsten gecontroleerd; attribuutnamen (behalve NWB
`wegbehsrt`) zijn nog niet live bevestigd en worden alleen optioneel gelezen.

### Vrijgave nodig (AGENTS.md)

Deze bronnen vallen buiten het eerder toegestane BAG/BGT/Locatieserver-profiel. Daarom is
`LIVE_APPROVED_SOURCES` in `src/bvc_ai/domain/theme_check.py` **leeg**. Zolang dat zo is, weigert de
live transport elk verzoek vóór er netwerkverkeer is, en meldt de toets per thema "niet getoetst".
Vrijgave is een besluit van Seth; daarna worden de sleutels in die set gezet en volgt een eerste
live controle (collecties, attribuutnamen, content-type).

## Regels (fail closed)

- Bron niet opgehaald, niet vrijgegeven of afwijkend antwoord: **ONZEKER** plus een onderzoeksvraag.
  Er wordt dan nooit "geen risico" geconcludeerd.
- Afstanden zijn gemeten tot de omhullende rechthoek van een bronobject: een ondergrens. Dat
  overschat eerder dan dat het een risico mist.
- Meer dan 100 objecten: alleen de eerste pagina is getoetst en dat staat er als ONZEKER bij.
- Per thema altijd de standaard onderzoeksvragen (watertoets, akoestisch onderzoek, quickscan
  flora en fauna, NEN 5740/5707, archeologie) en de handmatige controles zonder open API.
- TESTDATA-uitvoer begint ieder bronfeit met `TESTDATA:` en is nooit echte brondata.

## Koppeling met de Rapportmaker

`report_items(result)` levert items met `kind` (BRONFEIT, AFLEIDING, ONZEKER, RISICO,
ONDERZOEKSVRAAG), `text` en `ref` (`A08:<bron>#<hash>`), gelijk aan het formaat van de A01
Rapportmaker (draft-PR #20). Het inlezen van een opgeslagen thema-toets in het eindrapport
volgt nadat beide PR's zijn beoordeeld.
