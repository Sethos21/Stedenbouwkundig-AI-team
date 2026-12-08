# A04 Landschapstoets (eerste versie)

De Landschapsarchitect (A04) toetst de scenario's van een Ontwerplus-taak op drie thema's:

- **Groen en natuur**: is er groen vastgelegd, overlapt bebouwing het groen, hoeveel groen per woning?
- **Water in het landschap**: afstand tot bestaande watergangen, maximale toename verhard oppervlak, vragen over berging en keur.
- **Landschappelijke kwaliteit en inpassing**: ruimtebeslag, open ruimte, afstand tot de plangrens en de rand naar het landschap.

De eerste versie levert vooral **vragen en aandachtspunten**. A04 ontwerpt niets, verandert geen scenario en beslist niets.

## Gebruik

```powershell
.\bvc-ai.ps1 --data runtime/milestone-2b landschapstoets DESIGN-TEST-001
.\bvc-ai.ps1 --data runtime/milestone-2b landschapstoets DESIGN-TEST-001 --groennorm 75
```

Uitvoer (JSON en Markdown) komt in `runtime/landschapstoets/`, of in de map die u met `--uit` opgeeft (binnen de projectmap). De bestandsnaam bevat een vingerafdruk van de gebruikte revisies.

## Spelregels

- **Alleen-lezen.** Geen Store-writes, geen auditevent, geen statuswijziging, geen Human Approval. Een test borgt dit.
- **Iedere uitspraak heeft een soort** (afleiding, aanname, aandachtspunt, vraag, onbekend), een thema en een verwijzing naar de revisie of het object.
- **Geen ingebouwde normen.** Een groennorm wordt alleen getoetst als u die met `--groennorm` opgeeft. Anders vraagt A04 naar de norm van de gemeente. Vaste werkgrenzen in de code zijn alleen signalen (bouwveld > 60% van het plangebied, bouwveld < 10 m van de plangrens) en geen norm.
- **Alleen actuele revisies.** Stale uitkomsten tellen niet mee.
- **Geen netwerk.** Maten komen uit de geregistreerde geometrie (Shapely, al projectafhankelijkheid). Zonder metrisch coördinatenstelsel rekent A04 niet en meldt hij dat.
- Scenario's komen uit `A03_HYPOTHESIS`. Is er een uitgewerkte variant (`A03_INTEGRATION`), dan wordt die apart getoetst.

## Bronnen die later kunnen helpen

Niet gekoppeld. Koppelen vraagt een apart besluit (zie AGENTS.md): AHN-hoogtes, legger en keur van het waterschap, Klimaateffectatlas, BGT begroeiing en bomenregister, Natuurnetwerk Nederland / Natura 2000, cultuurhistorische waardenkaart. De rapportlijst noemt ze per thema.

## Beperkingen

- Getest op synthetische TESTDATA (DESIGN-TEST-001). Echte locaties volgen pas als de bronketen ontwerpobjecten in RD (EPSG:28992) aanlevert.
- Groen telt alleen objecten van type `LANDSCAPE_STRUCTURE` en `PUBLIC_SPACE`. Water herkent bestaande objecten aan hun omschrijving (water, sloot, vaart, …); dat is een aanname.
- `active` in `config/agents.json` blijft `false`: A04 doet niet mee aan de Milestone-1-runtime; de toets is een losse CLI-opdracht.
