# Oplevering — A01 Regisseur: omgevingsvisie en omgevingsplan ophalen en vragen stellen

- Opdracht-ID: 2026-12-08T163000Z-a01-regisseur-bronnen
- Bronopdracht: Claude-projectthread "Bouw regisseur die online informatie verzamelt" (geen issue)
- Datum checkpoint (UTC): 2026-12-08T16:45:00Z
- Doel: A01 Regisseur haalt per locatie omgevingsvisie/omgevingsplan op via DSO, legt herkomst en hashes vast, geeft pakketten door aan agents en stelt Seth vragen over ontbrekende informatie.
- Opdrachtstatus: VOLTOOID (offline); live proef nog niet uitgevoerd
- Publicatiestatus: zie PR-ontvangstbewijs CODEX_OPLEVERING_V1.

## Uitgevoerd en besluiten

- Besluit Seth 8 december 2026 (keuzekaart in projectthread): alleen DSO + aanvulling door gebruiker. Vastgelegd in AGENTS.md.
- `BronnenDossierService` (A01, read-only, geen netwerk): verifieert discovery_hash, ruwe respons en zoekpunt (en adres-evidence via replay), deelt documenten in op DSO-`type`, maakt agentpakketten en vragenlijst, verwerkt antwoorden (PDF-hash, link alleen vastgelegd).
- CLI `bronnendossier <verzameling> [--antwoorden] [--format md|json|vragen]`.
- Live verzamelscript `scripts/regisseur_verzamel.(py|ps1)`: Locatieserver + DSO `_zoek`, alleen met `-Live` en `DSO_API_KEY`.
- Hergebruikt A06 (PR #25); geen duplicaat van de DSO-adapter. Geen agentactivatie, geen approval-logica.

## Gewijzigde bestanden

- `src/bvc_ai/application/regisseur_bronnen.py` — dossier, vragen, pakketten, markdown
- `src/bvc_ai/cli/main.py` — subcommando `bronnendossier`
- `scripts/regisseur_verzamel.py`, `scripts/regisseur_verzamel.ps1` — live verzamelen op eigen pc
- `tests/test_regisseur_bronnen.py` — 9 offline tests (synthetische TESTDATA)
- `docs/A01_REGISSEUR_BRONNEN.md` — werking en gebruik
- `AGENTS.md` — besluitregel A01 bronnendossier

## Tests en verificatiebewijs

| Controle / werkelijk commando | Geteste commit / scope | Resultaat en bewijs | Beperking |
|---|---|---|---|
| `python run_tests.py` (Linux, Python 3.13, Shapely 2.1.2) | W | 563 tests OK | Een eerdere run gaf 2 errors die bij herhaling niet terugkwamen (vermoedelijk timing in bestaande tests) |
| `test.ps1` | — | NIET UITGEVOERD | Geen Windows in de cloudomgeving |
| Live `regisseur_verzamel.ps1 -Live` | — | NIET UITGEVOERD | Cloud kan PDOK/DSO niet bereiken; moet op Seths pc |

## Aandachtspunten, open punten en hervatten

- Gestapeld op PR #25 (A06): die eerst mergen.
- Vragenlijst is regelgebaseerd; welke vragen nuttig zijn, blijkt uit de eerste live proef.
- Koppeling met Rapportmaker (PR #20) en agents A03–A08: pakketten bestaan, inlezen door die agents volgt later.

## Aanbevolen vervolgstap

Seth draait de live proef op een echt projectadres, bekijkt dossier en vragen, en geeft feedback. Daarna onafhankelijke review; geen merge of eigen approval.

## Git en publicatie

- Branch: claude/project-thread-dbtj3d
- Basiscommit: 79b7c2f5c6154c1a325bcc300fa11d922e88ffef
- Work-commit W: 67d76216702adfd486ab7459e32f63512d9ead48
- Report-commit R / bevestigde remote HEAD: in het PR-ontvangstbewijs.
- Ontvangstbewijs vinden: [vaste PR-ingang en verificatieprocedure](README.md#vind-de-nieuwste-gepubliceerde-oplevering).
- Publicatiebeperking: geen.
