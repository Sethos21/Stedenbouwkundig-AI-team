# A01 Rapportmaker — eindrapport

De Rapportmaker is een onderdeel van de Regisseur (A01). Hij zet de vastgelegde uitkomsten van het ontwerpteam om in één leesbaar eindrapport voor gesprekken met gemeente en andere instanties.

## Starten

```powershell
.\bvc-ai.ps1 demo design-test-001
.\bvc-ai.ps1 --data runtime/milestone-2b eindrapport DESIGN-TEST-001
```

Standaard verschijnen drie bestanden in `runtime/rapporten/`:

- `.md` — tekstversie, handig voor review op GitHub;
- `.html` — opgemaakte versie met kaartschets; via *Afdrukken → Opslaan als PDF* krijgt u een PDF;
- `.docx` — Word-versie om zelf aan te vullen.

Opties: `--uit <map binnen het project>` en `--formaat md,html,docx`. Een voorbeeld op TESTDATA staat in [docs/voorbeelden](voorbeelden/).

## Hoofdstukken

1. Samenvatting (stand, oordeel A07, open bevindingen, status per hoofdstuk)
2. Locatie en bronnen (A02)
3. Planologische kaders (A06)
4. Milieu- en omgevingsthema's (A08)
5. Ontwikkelscenario's (A03): kerncijfertabel, aannames en berekeningen per scenario, onderzoeksvragen. Zie [A03_STEDENBOUWKUNDIGE.md](A03_STEDENBOUWKUNDIGE.md)
6. Landschap en mobiliteit (A04, A05)
7. Toetsing door vakspecialisten en gemeentelijke reviewer (A04/A05/A08-review, A07)
8. Risico's, onzekerheden en onderzoeksvragen
9. Besluitvorming
10. Verantwoording (labels, gebruikte revisies, auditomvang, vingerafdruk)

Heeft een agent nog niets vastgelegd, dan staat het hoofdstuk op **nog niet onderzocht** of **onvolledig**. Er wordt dan niets ingevuld of verzonnen.

## Labels

Ieder punt krijgt één label, zodat de lezer altijd ziet wat voor uitspraak het is: BRONFEIT, AFLEIDING, AANNAME, RANDVOORWAARDE, STUREND, ONZEKER, RISICO, ONDERZOEKSVRAAG of OORDEEL. Iedere regel verwijst naar de revisie of bevinding waar hij vandaan komt.

## Grenzen

- Alleen-lezen: de Rapportmaker schrijft niets naar de Store, maakt geen auditregels en wijzigt geen status. Dit is in de tests vastgelegd.
- Alleen actuele revisies: verouderde (stale) uitkomsten komen niet in het rapport.
- Geen besluit: het rapport is geen Human Approval. Besluiten lopen uitsluitend via `approve`/`reject` in de CLI.
- TESTDATA wordt bovenaan in rood gemarkeerd als niet geschikt voor gebruik richting gemeente.
- Geen taalmodel: de tekst komt rechtstreeks uit de vastgelegde agentuitkomsten. Er is geen netwerkverbinding of externe dienst nodig.
- Ondersteunt nu de Ontwerplus-workflow (`DESIGN-TEST-001`). Het locatiedossier uit MVP-01a (PR #15) kan na merge als bron voor hoofdstuk 2 worden aangesloten.
