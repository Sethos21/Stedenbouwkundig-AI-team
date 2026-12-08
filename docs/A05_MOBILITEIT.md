# A05 Mobiliteit V1 — mobiliteitstoets van scenario's

Lokale, deterministische en alleen-lezende toets: `MobilityAssessmentService(store)` in
`src/bvc_ai/application/mobility_assessment.py`. Geen netwerk, geen taalmodel, geen
Store-writes, geen statusovergang en geen Human Approval. De Ontwerplus-workflowstap
`A05` (mock) blijft ongewijzigd; deze toets leest wat de workflow al heeft vastgelegd.
Runtime-activatie van A05 als agent in de workflow (`active` in `config/agents.json`)
is bewust niet gewijzigd en vraagt een apart besluit.

## Wat de toets doet

Per scenario (iedere A03-variant, en na integratie ook de verwerkte versie):

- **Parkeren:** woningen × gewogen parkeernorm uit de woningmix (naar boven afgerond),
  ruimtebeslag op maaiveld en het aandeel van het bouwveld. Boven de signaalwaarde volgt
  een aandachtspunt (gebundeld/gebouwd parkeren of mobiliteitsconcept onderzoeken).
- **Ontsluiting:** indicatieve autoritten per etmaal (woningen × kencijfer), aantal
  ingetekende toegangen, signaal voor een tweede (calamiteiten)ontsluiting boven het
  ingevoerde woningaantal, en overlap tussen toegang en bouwveld.
- **Bereikbaarheid:** hemelsbrede afstand van het midden van het bouwveld tot de
  dichtstbijzijnde OV-halte, hoofdfietsroute en dagelijkse voorzieningen. Ontbreken
  gegevens, dan wordt dat een vraag; er wordt niets aangevuld.

Algemeen: onbevestigde status van de parkeernorm, ontbrekende ontsluiting en een toegang
die de plangrens niet raakt worden als onzekerheid of vraag gemeld. Daarnaast een vaste
lijst vragen voor het gesprek met de gemeente.

Ieder punt krijgt een label dat aansluit op de Rapportmaker (A01): AFLEIDING, AANNAME,
ONZEKER, RISICO of ONDERZOEKSVRAAG, met ernst INFO/MINOR/MAJOR en een verwijzing naar de
basis (invoerveld, object of berekening).

## Invoer (`BVC_A05_MOBILITY_INPUT_V1`)

Voorbeeld: `examples/a05-mobility-test-001.json` (volledig fictief). Velden:

- `parking`: bron, juridische status (EFFECTIVE/DRAFT/UNKNOWN), inclusief bezoekers ja/nee,
  woningmix met aandeel en norm per woning, m² per plaats, signaalwaarde ruimtebeslag.
- `access`: ritten per woning per etmaal met bron, maximum woningen met één ontsluiting met bron.
- `reachability`: punten (`OV_HALTE`, `FIETSROUTE`, `VOORZIENINGEN`) met naam en coördinaten
  in hetzelfde stelsel als de taakgeometrie, en signaalafstanden per soort.

Onbekende velden, een woningmix die niet optelt tot 1, negatieve of niet-numerieke waarden
en andere bronstatus dan TESTDATA worden geweigerd (fail closed). Met `--hash` pint de
aanroeper de invoer; een afwijkende invoer wordt dan geweigerd. `verify()` herberekent
een oud resultaat tegen de huidige taak en invoer.

## Gebruik

```powershell
.\bvc-ai.ps1 --data runtime/milestone-2b mobiliteit DESIGN-TEST-001 --formaat md
.\bvc-ai.ps1 --data runtime/milestone-2b mobiliteit DESIGN-TEST-001 --invoer examples/a05-mobility-test-001.json --hash <sha256>
```

## Grenzen en vervolg

- Geen verkeersmodel, kruispunt- of capaciteitsberekening; afstanden zijn hemelsbreed.
- Echte parkeernormen komen uit de gemeentelijke parkeernota (vaak gebaseerd op CROW-kencijfers,
  die onder licentie vallen). Die moeten per project als invoer worden aangeleverd.
- Mogelijke latere bronnen (vragen elk een apart besluit van Seth, zie AGENTS.md):
  Nationaal Wegenbestand via PDOK (wegen en wegbeheerder), OV-haltes uit open
  NDOV/GTFS-data, verkeersgegevens van NDW. Geen sleutels in de repository.
