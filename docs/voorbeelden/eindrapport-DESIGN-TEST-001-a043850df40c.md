# Stedenbouwkundige verkenning — DESIGN-TEST-001

> **TESTDATA — niet geschikt voor gebruik richting gemeente.** Alle inhoud is synthetisch en dient alleen om de werking te tonen.

*Indicatieve verkenning. Geen vergunningadvies, juridische toets of besluit. Alleen een mens kan via de HumanApprovalService een besluit vastleggen.*

| Project | DESIGN-TEST-001 |
|---|---|
| Status | Wacht op uw besluit |
| Gegevensstatus | TESTDATA (synthetisch, geen echte locatie) |
| Gemaakt op | 08-12-2026 13:40 UTC |
| Rapportversie | A01-EINDRAPPORT-2 |
| Vingerafdruk | a043850df40c76e6 |

## 1. Samenvatting

- Oordeel gemeentelijke reviewer (A07): voldoende met aandachtspunten.
- Open bevindingen: 0 kritiek, 2 groot, 0 klein, 0 info.
- Openstaande onderzoeksvragen: 13; onzekerheden: 1.
- Ontwerprondes: 1; verouderde reviews: 0.

| Hoofdstuk | Status |
|---|---|
| Locatie en bronnen | compleet |
| Planologische kaders | compleet |
| Milieu- en omgevingsthema's | compleet |
| Ontwikkelscenario's | compleet |
| Landschap en mobiliteit | compleet |
| Toetsing door vakspecialisten en gemeentelijke reviewer | compleet |
| Risico's, onzekerheden en onderzoeksvragen | compleet |

## 2. Locatie en bronnen

Wat er nu op en rond de locatie ligt, volgens de geregistreerde bronnen (A02).

- **BRONFEIT** — Synthetische projectgrens (bron: fixture/boundary; bronstatus TESTDATA) `A02/v1/boundary`
- **BRONFEIT** — Immutable synthetische watergang (bron: fixture/boundary; bronstatus TESTDATA) `A02/v1/existing`
- **BRONFEIT** — Synthetische bronzone 1 (bron: fixture/boundary; bronstatus TESTDATA) `A02/v1/zone1`
- **BRONFEIT** — Synthetische bronzone 2 (bron: fixture/boundary; bronstatus TESTDATA) `A02/v1/zone2`
- **BRONFEIT** — Synthetische bronzone 3 (bron: fixture/boundary; bronstatus TESTDATA) `A02/v1/zone3`

## 3. Planologische kaders

Randvoorwaarden en uitgangspunten uit omgevingsplan en beleid (A06).

- **RANDVOORWAARDE** — watergang: TESTDATA: behoud watergang en vrije strook x=0..30; geen bouwobjecten daar. `A06/v1`
- **STUREND** — groen: TESTDATA: verbind centrale openbare ruimte met oostelijke groenzone. `A06/v1`
- **ONZEKER** — programma: TESTDATA: toegestane functiemenging onbekend; dit is geen toestemming. `A06/v1`

## 4. Milieu- en omgevingsthema's

Eerste toets op geluid, water, natuur, bodem en andere omgevingsthema's (A08).

- **RISICO** — Indicatief geluidrisico aan noordrand. Ruimtelijk gevolg: Verplaats bouwvelden zuidwaarts en houd noordelijke buffer vrij `A08_GATE/v1/F1`
- **ONDERZOEKSVRAAG** — Natura 2000: TESTDATA Natura 2000: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — agrarische hinder: TESTDATA agrarische hinder: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — beschermde soorten: TESTDATA beschermde soorten: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — bodem: TESTDATA bodem: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — externe veiligheid: TESTDATA externe veiligheid: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **RISICO** — geluid: TESTDATA: noordrand kent indicatief geluidrisico; houd afstand. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — geur: TESTDATA geur: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — klimaatrisico's: TESTDATA klimaatrisico's: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — luchtkwaliteit: TESTDATA luchtkwaliteit: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — milieuzonering: TESTDATA milieuzonering: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — natuurstructuren: TESTDATA natuurstructuren: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — stikstof: TESTDATA stikstof: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — water/bodem: TESTDATA water/bodem: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`

## 5. Ontwikkelscenario's

Maximaal twee indicatieve scenario's (A03). Oppervlakten zijn berekend uit de geometrie; dichtheid, bouwhoogte, woninggrootte en parkeernorm zijn aannames. Geen bouwrecht of vergunbaarheid.

**Kerncijfers (AFLEIDING uit aannames)**

| Kerncijfer | Compact | Lineair |
|---|---|---|
| Plangebied (m²) | 90.000 | 90.000 |
| Bouwvelden (m²) | 23.800 | 14.000 |
| Overig gebied (m²) | 66.200 | 76.000 |
| Woningen | 95 | 35 |
| Bruto dichtheid (won/ha) | 10,6 | 3,9 |
| BVO (m²) | 32.130 | 9.800 |
| FSI | 0,36 | 0,11 |
| GSI | 0,45 | 0,35 |
| Parkeerplaatsen (pp) | 143 | 70 |

### Scenario Compact (uitgewerkt)

*Rekenbasis: Uitgewerkt ontwerp na verwerking van A04/A05/A08 (A03_INTEGRATION/v1)*

- **AANNAME** — Strategie: Compact centraal woonveld met brede oostelijke groenruimte `A03_HYPOTHESIS/v1/variant/1`
- **AANNAME** — Uitgewerkt na integratie: Compacte variant: zuidwaarts verschoven, oostelijke groenstrook en zuidelijke toegang vrijgehouden `A03_INTEGRATION/v1/integrated`
- **AANNAME** — Uitgewerkt na integratie: Centrale ontmoetingsruimte naast landschappelijke verbinding `A03_INTEGRATION/v1/central`
- **AANNAME** — Netto woningdichtheid bouwveld: 40 woningen/ha (aanname per bouwveld) `A03_HYPOTHESIS/v1/variant/1`
- **AANNAME** — Bebouwingspercentage bouwveld (footprint): 45 % (aanname scenario) `A03_HYPOTHESIS/v1/variant/1`
- **AANNAME** — Gemiddeld aantal bouwlagen: 3 lagen (aanname scenario) `A03_HYPOTHESIS/v1/variant/1`
- **AANNAME** — Gebruiksoppervlakte (GBO) per woning: 90 m² (aanname scenario) `A03_HYPOTHESIS/v1/variant/1`
- **AANNAME** — Parkeernorm: 1,5 pp/woning (aanname scenario) `A03_HYPOTHESIS/v1/variant/1`
- **AANNAME** — Ruimtebeslag per parkeerplaats incl. rijbaan: 25 m² (aanname scenario) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Plangebied (bruto): 90.000 m² (Oppervlakte plangebiedgrens) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Bouwvelden (netto uitgeefbaar): 23.800 m² (Oppervlakte bouwvelden binnen plangebied) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Aandeel bouwvelden in plangebied: 26,4 % (bouwvelden ÷ plangebied) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Overig gebied (openbare ruimte, groen, water, wegen): 66.200 m² (plangebied − bouwvelden) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Woningen (indicatief): 95 woningen (per bouwveld: oppervlakte (ha) × dichtheid, naar beneden afgerond) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Bruto woningdichtheid: 10,6 woningen/ha (woningen ÷ plangebied (ha)) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Bebouwd oppervlak (footprint): 10.710 m² (bouwvelden × bebouwingspercentage) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — GSI (bebouwd ÷ bouwveld): 0,45 (footprint ÷ bouwvelden) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Bruto vloeroppervlak (BVO): 32.130 m² (footprint × bouwlagen) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — FSI (BVO ÷ plangebied): 0,36 (BVO ÷ plangebied) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Benodigd woonprogramma (GBO): 8.550 m² (woningen × GBO per woning) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Parkeerplaatsen (indicatief): 143 pp (woningen × parkeernorm, naar boven afgerond) `A03_HYPOTHESIS/v1/variant/1`
- **AFLEIDING** — Ruimtebeslag parkeren: 3.575 m² (parkeerplaatsen × m² per plaats) `A03_HYPOTHESIS/v1/variant/1`

### Scenario Lineair

*Rekenbasis: Eerste hypothese (A03_HYPOTHESIS/v1)*

- **AANNAME** — Strategie: Langgerekte oostelijke bebouwing met centrale open ruimte `A03_HYPOTHESIS/v1/variant/2`
- **AANNAME** — Eerste hypothese: Langgerekt oostelijk veld, lagere dichtheid `A03_HYPOTHESIS/v1/linear`
- **AANNAME** — Netto woningdichtheid bouwveld: 25 woningen/ha (aanname per bouwveld) `A03_HYPOTHESIS/v1/variant/2`
- **AANNAME** — Bebouwingspercentage bouwveld (footprint): 35 % (aanname scenario) `A03_HYPOTHESIS/v1/variant/2`
- **AANNAME** — Gemiddeld aantal bouwlagen: 2 lagen (aanname scenario) `A03_HYPOTHESIS/v1/variant/2`
- **AANNAME** — Gebruiksoppervlakte (GBO) per woning: 120 m² (aanname scenario) `A03_HYPOTHESIS/v1/variant/2`
- **AANNAME** — Parkeernorm: 2,0 pp/woning (aanname scenario) `A03_HYPOTHESIS/v1/variant/2`
- **AANNAME** — Ruimtebeslag per parkeerplaats incl. rijbaan: 25 m² (aanname scenario) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Plangebied (bruto): 90.000 m² (Oppervlakte plangebiedgrens) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Bouwvelden (netto uitgeefbaar): 14.000 m² (Oppervlakte bouwvelden binnen plangebied) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Aandeel bouwvelden in plangebied: 15,6 % (bouwvelden ÷ plangebied) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Overig gebied (openbare ruimte, groen, water, wegen): 76.000 m² (plangebied − bouwvelden) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Woningen (indicatief): 35 woningen (per bouwveld: oppervlakte (ha) × dichtheid, naar beneden afgerond) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Bruto woningdichtheid: 3,9 woningen/ha (woningen ÷ plangebied (ha)) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Bebouwd oppervlak (footprint): 4.900 m² (bouwvelden × bebouwingspercentage) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — GSI (bebouwd ÷ bouwveld): 0,35 (footprint ÷ bouwvelden) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Bruto vloeroppervlak (BVO): 9.800 m² (footprint × bouwlagen) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — FSI (BVO ÷ plangebied): 0,11 (BVO ÷ plangebied) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Benodigd woonprogramma (GBO): 4.200 m² (woningen × GBO per woning) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Parkeerplaatsen (indicatief): 70 pp (woningen × parkeernorm, naar boven afgerond) `A03_HYPOTHESIS/v1/variant/2`
- **AFLEIDING** — Ruimtebeslag parkeren: 1.750 m² (parkeerplaatsen × m² per plaats) `A03_HYPOTHESIS/v1/variant/2`

### Onderzoeksvragen bij de scenario's

- **ONDERZOEKSVRAAG** — Toets dichtheid, bouwhoogte en parkeernorm aan het gemeentelijk beleid en het omgevingsplan.
- **ONDERZOEKSVRAAG** — Bevestig de plangebiedgrens en de niet-bebouwbare zones met actuele bronnen.


## 6. Landschap en mobiliteit

Groenstructuur, ontsluiting en parkeren (A04 en A05).

- **AANNAME** — Landschapsarchitect: Groen-blauwe drager verbindt de zuidrand met het oosten `A04/v1/green`
- **STUREND** — Groenverbinding ontbreekt in compacte hypothese. Ruimtelijk gevolg: Reserveer ooststrook x=240..280 voor landschappelijke verbinding (opgelost) `A04/v1/F1`
- **AANNAME** — Mobiliteitsontwerper: Zuidelijke toegang; parkeeroplossing vereist latere uitwerking `A05/v1/access`
- **STUREND** — Toegang doorsnijdt centraal veld in hypothese. Ruimtelijk gevolg: Houd zuidstrook y=30..50 vrij voor toegang (opgelost) `A05/v1/F1`

## 7. Toetsing door vakspecialisten en gemeentelijke reviewer

Oordelen van de reviewende rollen over het uitgewerkte ontwerp. Een oordeel is geen besluit.

- **OORDEEL** — Landschapsarchitect: voldoende met aandachtspunten. Integratie houdt de oostelijke groenstrook vrij en behoudt de voorgestelde landschappelijke drager; detailuitwerking volgt. `A04_REVIEW/v1`
- **OORDEEL** — Mobiliteitsontwerper: voldoende met aandachtspunten. Integratie houdt de zuidelijke toegang vrij; parkeren en verkeerskundige capaciteit zijn niet doorgerekend. `A05_REVIEW/v1`
- **OORDEEL** — Omgevingsthema's: voldoende met aandachtspunten. Bouwveld ligt zuidelijker, maar indicatieve geluidrisico's en alle formele onderzoeksvragen blijven open. `A08_REVIEW/v1`
- **OORDEEL** — Gemeentelijke Reviewer: voldoende met aandachtspunten. Indieningsreview TESTDATA: ruimtelijke verwerking traceerbaar; beleid, milieuonderzoek en parkeeronderbouwing ontbreken nog. Geen vergunningoordeel. `A07/v1`
- **ONDERZOEKSVRAAG** — Formele milieu- en parkeeronderbouwing ontbreekt voor indiening. Ruimtelijk gevolg: Bouwgrenzen en ontsluiting blijven indicatief tot onderbouwing beschikbaar is `A07/v1/F1`

## 8. Risico's, onzekerheden en onderzoeksvragen

Alles wat nog openstaat en vóór een besluit of indiening aandacht vraagt.

- **RISICO** — [groot] Indicatief geluidrisico aan noordrand `A08_GATE/v1/F1`
- **ONDERZOEKSVRAAG** — [groot] Formele milieu- en parkeeronderbouwing ontbreekt voor indiening `A07/v1/F1`
- **ONZEKER** — programma: TESTDATA: toegestane functiemenging onbekend; dit is geen toestemming. `A06/v1`
- **ONDERZOEKSVRAAG** — Natura 2000: TESTDATA Natura 2000: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — agrarische hinder: TESTDATA agrarische hinder: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — beschermde soorten: TESTDATA beschermde soorten: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — bodem: TESTDATA bodem: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — externe veiligheid: TESTDATA externe veiligheid: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — geur: TESTDATA geur: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — klimaatrisico's: TESTDATA klimaatrisico's: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — luchtkwaliteit: TESTDATA luchtkwaliteit: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — milieuzonering: TESTDATA milieuzonering: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — natuurstructuren: TESTDATA natuurstructuren: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — stikstof: TESTDATA stikstof: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`
- **ONDERZOEKSVRAAG** — water/bodem: TESTDATA water/bodem: geen formeel onderzoek uitgevoerd; specialistisch onderzoek vereist, geen toestemming. `A08_GATE/v1`

## 9. Besluitvorming

- Stand: Wacht op uw besluit.
- Voorgelegde vraag: Welke TESTDATA-variant en welke resterende risico's en onderzoeksvragen wilt u expliciet beoordelen? Geen uitvoerings- of onderzoeksgoedkeuring is verleend.
- Varianten ter keuze: Compact, Lineair.
- Er is nog geen menselijk besluit vastgelegd. Dit rapport is géén goedkeuring.

## 10. Verantwoording

Betekenis van de labels:

- **BRONFEIT**: Vastgesteld in een bron (met bronverwijzing)
- **AFLEIDING**: Berekend of afgeleid uit bronnen en aannames
- **AANNAME**: Uitgangspunt dat nog niet is bevestigd
- **RANDVOORWAARDE**: Harde voorwaarde waaraan een plan moet voldoen
- **STUREND**: Sturend uitgangspunt, geen harde eis
- **ONZEKER**: Onbekend of onvoldoende onderbouwd
- **RISICO**: Mogelijk knelpunt dat nader onderzoek vraagt
- **ONDERZOEKSVRAAG**: Formeel onderzoek is nog nodig
- **OORDEEL**: Oordeel van een reviewende rol (geen besluit)

Gebruikte revisies (13), auditgebeurtenissen: 31.

- A01_PACKAGE: `A01_PACKAGE/v1`
- A01_START: `A01_START/v1`
- A02: `A02/v1`
- A03_HYPOTHESIS: `A03_HYPOTHESIS/v1`
- A03_INTEGRATION: `A03_INTEGRATION/v1`
- A04: `A04/v1`
- A04_REVIEW: `A04_REVIEW/v1`
- A05: `A05/v1`
- A05_REVIEW: `A05_REVIEW/v1`
- A06: `A06/v1`
- A07: `A07/v1`
- A08_GATE: `A08_GATE/v1`
- A08_REVIEW: `A08_REVIEW/v1`
