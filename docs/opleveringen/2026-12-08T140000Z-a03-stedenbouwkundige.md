# Oplevering — A03 Stedenbouwkundige (ontwikkelscenario's)

- Opdracht-ID: 2026-12-08T140000Z-a03-stedenbouwkundige
- Bronopdracht: rechtstreeks verzoek van Seth in Claude-project "Stedenbouwkundig AI Team" (8 december 2026): agents per thread bouwen; A03 als tweede agent na de Rapportmaker. Geen opdrachtenbus-issue of Codex-claim.
- Datum checkpoint (UTC): 2026-12-08T14:00:00Z
- Doel: maximaal twee indicatieve ontwikkelscenario's met expliciete aannames en berekende oppervlakten, die hoofdstuk 5 van het eindrapport vullen (MVP-03 uit route A, PR #8).
- Opdrachtstatus: VOLTOOID
- Publicatiestatus: zie PR-ontvangstbewijs CODEX_OPLEVERING_V1; vóór bevestigde push geen GEPUBLICEERD-claim.

## Uitgevoerd en besluiten

- Deterministische rekenkern `domain/scenarios.py` (Shapely): plangebied, bouwvelden binnen plangebied (zonder dubbele overlap), overig gebied, woningen, bruto dichtheid, footprint, GSI, BVO, FSI, benodigd GBO, parkeerplaatsen en ruimtebeslag. Iedere waarde is AANNAME of AFLEIDING met formule; risico's (buiten plangebied, overlap, niet-bebouwbare zone, programma past niet, parkeerdruk) en vaste onderzoeksvragen.
- Ontwerplus-workflow: A03_HYPOTHESIS levert precies twee varianten met verplicht `assumptions`-blok binnen vaste grenzen; meer dan twee, ontbrekende of ongeldige aannames worden fail-closed geweigerd. Providers leveren alleen aannames; berekeningen gebeuren in vertrouwde code bij het lezen (`application/urban_scenarios.py`), zonder Store-write of statuswijziging.
- Rapportmaker hoofdstuk 5: kerncijfertabel (twee kolommen), per scenario aannames, afleidingen, risico's en rekenbasis (hypothese of uitgewerkt na integratie), plus onderzoeksvragen. Scenario-risico's ook in hoofdstuk 8. Markdown, HTML en Word. Rapportversie A01-EINDRAPPORT-2.
- Nieuwe CLI-opdracht `scenarios <invoer.json>` voor een losse berekening met bronstatus TESTDATA of GEBRUIKERSINVOER; officiële bronnen blijven via A02 lopen.
- `config/agents.json`: taken en verboden van A03 bijgewerkt; `active` blijft `false` omdat die vlag de Milestone-1 GIS-runtime betreft, waaraan A03 niet deelneemt. AGENTS.md: regel over A03-activering toegevoegd.
- Geen taalmodel, netwerk, externe API of nieuwe dependency. K00, HumanApprovalService en providercapabilities ongewijzigd.

## Gewijzigde bestanden

- `src/bvc_ai/domain/scenarios.py` (nieuw): rekenkern.
- `src/bvc_ai/application/urban_scenarios.py` (nieuw): overzicht uit taak en uit invoerbestand.
- `src/bvc_ai/domain/design_validation.py`: max. twee varianten, unieke namen, aannames verplicht en begrensd.
- `src/bvc_ai/domain/design.py`: `decision_variants` neemt aannames mee.
- `src/bvc_ai/agents/design_mock.py`: TESTDATA-aannames voor beide varianten.
- `src/bvc_ai/application/final_report.py`, `src/bvc_ai/adapters/report_render.py`: hoofdstuk 5 en kerncijfertabel.
- `src/bvc_ai/cli/main.py`: opdracht `scenarios`.
- `tests/test_urban_scenarios.py` (nieuw, 12 tests), `tests/test_final_report.py` (aangepaste verwachting hoofdstuk 5).
- `examples/a03-scenario-invoer-TESTDATA.json` (nieuw).
- `docs/A03_STEDENBOUWKUNDIGE.md` (nieuw), `docs/EINDRAPPORT.md`, `README.md`, `AGENTS.md`, `config/agents.json`.
- `docs/voorbeelden/eindrapport-DESIGN-TEST-001-a043850df40c.*`: voorbeeldrapport vervangen (nieuwe vingerafdruk).

## Tests en verificatiebewijs

| Controle / werkelijk commando | Geteste commit / scope | Resultaat en bewijs | Beperking |
|---|---|---|---|
| `python run_tests.py` (Linux, Python 3.13, Shapely 2.1.2) | W | 533 tests, OK | Niet op Windows/`test.ps1` uitgevoerd |
| `unittest test_urban_scenarios test_final_report test_design_workflow` | W | 68 tests, OK | Alleen TESTDATA |
| `bvc_ai.py scenarios examples/a03-scenario-invoer-TESTDATA.json` | W | Twee scenario's, kerncijfers zoals verwacht | Synthetische invoer |
| Word-voorbeeldrapport naar PDF met LibreOffice, pagina met hoofdstuk 5 bekeken | W | Tabel en scenario's leesbaar | Niet in Microsoft Word geopend |

## Aandachtspunten, open punten en hervatten

- Deze branch is gestapeld op `claude/project-thread-xv7jak` (Rapportmaker, PR #20). PR #20 eerst beoordelen en mergen; daarna kan deze PR naar master.
- Standaardaannames (dichtheid, bouwlagen, parkeernorm) zijn TESTDATA. Voor een echte locatie bepaalt de gebruiker ze; de precieze MVP-scenarioaannames zijn volgens PR #8 nog een open besluit.
- A06-condities zijn nog tekst zonder geometrie; daarom gelden alleen bestaande A02-objecten als niet-bebouwbaar. Geometrische randvoorwaarden volgen met A06 (PR #7, GEBLOKKEERD).
- In de workflow kan het uitgewerkte scenario naast een nog niet uitgewerkte hypothese staan; de rekenbasis staat per scenario vermeld.

## Aanbevolen vervolgstap

Onafhankelijke review en besluit van Seth over PR #20 en deze PR. Daarna: A08 thema-toets of koppeling van het MVP-01a-locatiedossier (PR #15) als plangebiedbron voor A03.

## Git en publicatie

- Branch: claude/project-thread-jruccn
- Basiscommit: 14c446bcc06e535d326dcea47875bb3e11ac535e (kop van PR #20)
- Work-commit W: f1a0e35fb7ac052dae1b7a70e04b670233de372c
- Report-commit R / bevestigde remote HEAD: exact vastgelegd in het PR-ontvangstbewijs.
- PR: via de vaste PR-ingang in README.
- Ontvangstbewijs vinden: [vaste PR-ingang en verificatieprocedure](README.md#vind-de-nieuwste-gepubliceerde-oplevering).
- Publicatiebeperking: geen.
