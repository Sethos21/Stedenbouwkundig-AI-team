# A01 Regisseur — bronnendossier omgevingsvisie en omgevingsplan

Besluit Seth (8 december 2026): alleen DSO plus aanvulling door de gebruiker.

## Wat de regisseur doet

1. **Ophalen (op eigen pc, live):** adres → officieel BAG-punt (PDOK Locatieserver) →
   alle DSO-documenten op dat punt (A06 `DSODiscoveryService`, Ontsluiten v2 `_zoek`).
   Resultaat: `runtime/bronnen/<adres>-<peildatum>.json` (`BVC_A01_BRONVERZAMELING_V1`),
   met ruwe respons, hashes en herkomst.
2. **Ordenen (offline):** `bronnendossier` deelt elk document in op het officiele DSO-veld
   `type`: omgevingsvisie, omgevingsplan, oud bestemmingsplan (IMRO), voorbereiding,
   verordening, programma, overig. Status: vastgesteld, ontwerp, toekomstig, historisch.
3. **Doorgeven:** per agent een pakket met documentverwijzingen (A03, A04, A05, A06, A08,
   Rapportmaker). Ontvangen is lezen; er wordt niets juridisch geinterpreteerd.
4. **Vragen stellen:** ontbreekt het omgevingsplan of de omgevingsvisie, zijn er meerdere
   visies, ontwerpen, oude plannen of voorbereidingsbesluiten, of liggen documenten van
   meerdere gemeenten op het punt, dan komt er een vraag. Altijd gevraagd: gemeentelijk
   beleid buiten het DSO (parkeernota, welstandsnota, woonvisie) en vooroverleg.

## Gebruik

```powershell
# 1. Live verzamelen (DSO_API_KEY staat al in je omgeving)
./scripts/regisseur_verzamel.ps1 -Adres "Mastenbroekweg 1 7942JZ Meppel" -Peildatum 2026-12-08 -BeschikbaarOp 2026-12-08T12:00:00+01:00 -Live

# 2. Dossier lezen
python bvc_ai.py bronnendossier runtime/bronnen/<bestand>.json

# 3. Antwoordbestand maken, invullen en opnieuw draaien
python bvc_ai.py bronnendossier runtime/bronnen/<bestand>.json --format vragen > runtime/bronnen/antwoorden.json
python bvc_ai.py bronnendossier runtime/bronnen/<bestand>.json --antwoorden runtime/bronnen/antwoorden.json
```

In het antwoordbestand vul je per vraag `antwoord` (tekst), `bestanden` (PDF-paden,
relatief aan het antwoordbestand) en/of `links` (alleen https) in. Laat vragen die je
nog niet kunt beantwoorden weg. Optioneel `titel` per antwoord.

## Grenzen

- Geen andere netwerkbronnen. Links van jou worden vastgelegd, niet opgehaald of gecontroleerd.
- PDF's: alleen bestandsnaam, grootte en SHA-256 worden vastgelegd, geen volledig pad.
- Gewijzigde verzameling (hash, ruwe respons, zoekpunt, adres-evidence) → fail closed.
- Antwoorden horen via `basis_hash` bij precies een dossier.
- Status blijft `CONCEPT_WACHT_OP_MENS`; geen APPROVED/REJECTED. Besluiten via HumanApprovalService.
- Een puntzoekvraag is geen analyse van het hele plangebied.
