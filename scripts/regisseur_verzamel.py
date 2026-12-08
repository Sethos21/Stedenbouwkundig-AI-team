"""A01 Regisseur: verzamel live DSO-documenten voor een adres (alleen op eigen pc).

Netwerk alleen na --live: PDOK Locatieserver (adres -> officieel BAG-punt) en
DSO Ontsluiten v2 _zoek (documenten op dat punt). Beide endpoints zijn vooraf
toegestaan in AGENTS.md. Sleutel uitsluitend uit DSO_API_KEY. Uitvoer is een
lokale BVC_A01_BRONVERZAMELING_V1 onder runtime/bronnen/; daarna offline:
  python bvc_ai.py bronnendossier runtime/bronnen/<bestand>.json
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from bvc_ai.adapters.dso_diagnostics import report
from bvc_ai.adapters.dso_live import DSOLivePostTransport
from bvc_ai.application.dso_discovery import DSODiscoveryService
from bvc_ai.application.regisseur_bronnen import VERZAMELING_FORMAT


def verzamel(adres, peildatum, beschikbaar_op, *, live=False):
    if live is not True:
        raise PermissionError('Expliciete live opt-in vereist (--live)')
    from bvc_ai.adapters.pdok_location import PDOKLocationTransport, resolve_address
    location, evidence = resolve_address(adres, PDOKLocationTransport(), live_opt_in=True)
    punt = [round(c, 3) for c in location.coordinates]
    discovery = DSODiscoveryService(DSOLivePostTransport(live_opt_in=True)).discover_point(
        punt, peildatum=peildatum, beschikbaar_op=beschikbaar_op)
    return dict(format=VERZAMELING_FORMAT,
                locatie=dict(adres=location.official_address, punt_rd=punt, crs='EPSG:28992',
                             bron='PDOK_LOCATIESERVER.centroide_rd (afgerond op mm)'),
                adres_evidence=evidence, dso_discovery=discovery)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adres', required=True, help='Straat huisnummer postcode plaats')
    parser.add_argument('--peildatum', required=True, help='YYYY-MM-DD')
    parser.add_argument('--beschikbaar-op', required=True, help='RFC3339 met tijdzone')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = verzamel(args.adres, args.peildatum, args.beschikbaar_op, live=args.live)
        text = json.dumps(result, ensure_ascii=False, indent=2)
        key = os.environ.get('DSO_API_KEY')
        if key and key in text:
            raise ValueError('Credential reflection')
        naam = re.sub(r'[^a-z0-9]+', '-', result['locatie']['adres'].lower()).strip('-')[:60]
        out = ROOT / 'runtime' / 'bronnen' / f'{naam}-{args.peildatum}.json'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
    except Exception as error:
        from bvc_ai.adapters.pdok_location import AddressResolutionError
        if hasattr(error, 'dso_diagnostic'):
            info = report(error)
        else:
            info = dict(error_type=type(error).__name__)
            if isinstance(error, (AddressResolutionError, PermissionError)):
                info['reden'] = str(error)
        print(json.dumps(dict(status='FAILED_CLOSED', details='SUPPRESSED', **info)))
        return 1
    print(json.dumps(dict(status='VERZAMELD', bestand=str(out.relative_to(ROOT)),
                          documenten=len(result['dso_discovery']['documents']),
                          discovery_hash=result['dso_discovery']['discovery_hash'])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
