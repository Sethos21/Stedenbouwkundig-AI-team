"""A01 Regisseur: bronnendossier omgevingsvisie/omgevingsplan per locatie.

Besluit Seth (8 december 2026): de regisseur gebruikt uitsluitend de al
toegestane DSO Ontsluiten-zoekfunctie (A06) en wat Seth zelf aanlevert via de
vragenlijst. Geen andere netwerkbronnen. Links van de gebruiker worden alleen
vastgelegd en nooit opgehaald. Deze module doet zelf geen netwerkverkeer: zij
leest een eerder vastgelegde verzameling (adres-evidence + DSO-discovery).

Geen juridische interpretatie, geen keuze namens de mens, geen APPROVED of
REJECTED. Antwoorden van Seth zijn invoer, geen Human Approval.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from bvc_ai.adapters.dso_contract import digest

VERZAMELING_FORMAT = 'BVC_A01_BRONVERZAMELING_V1'
DOSSIER_FORMAT = 'BVC_A01_BRONNENDOSSIER_V1'
ANTWOORDEN_FORMAT = 'BVC_A01_ANTWOORDEN_V1'
DISCOVERY_FORMAT = 'BVC_A06_DSO_DISCOVERY_V1'
MAX_BESTAND_BYTES = 200 * 1024 * 1024

# Indeling op het officiele DSO-veld "type" (enum uit het vastgelegde contract).
CATEGORIEEN = {
    'omgevingsvisie': {'Omgevingsvisie', 'structuurvisie', 'gemeentelijke visie; overig'},
    'omgevingsplan': {'Omgevingsplan', 'Omgevingsplanregels Projectbesluit'},
    'bestemmingsplan_oud': {
        'bestemmingsplan', 'gemeentelijk plan; bestemmingsplan artikel 10', 'uitwerkingsplan',
        'wijzigingsplan', 'gemeentelijk plan; uitwerkingsplan artikel 11',
        'gemeentelijk plan; wijzigingsplan artikel 11', 'beheersverordening', 'inpassingsplan',
        'projectbesluit', 'Projectbesluit', 'exploitatieplan'},
    'voorbereiding': {
        'voorbereidingsbesluit', 'gemeentelijk plan; voorbereidingsbesluit', 'Voorbeschermingsregels',
        'Voorbeschermingsregels Omgevingsplan', 'Voorbeschermingsregels Omgevingsverordening',
        'reactieve aanwijzing', 'Reactieve interventie', 'Instructie'},
    'verordening': {'Omgevingsverordening', 'provinciale verordening', 'Waterschapsverordening',
                    'Aanwijzingsbesluit N2000', 'aanwijzingsbesluit'},
    'programma': {'Programma'},
}
CATEGORIE_LABEL = {
    'omgevingsvisie': 'Omgevingsvisie', 'omgevingsplan': 'Omgevingsplan',
    'bestemmingsplan_oud': 'Oud bestemmingsplan (Wro/IMRO)', 'voorbereiding': 'Voorbereiding/voorbescherming',
    'verordening': 'Verordening', 'programma': 'Programma', 'overig': 'Overig', 'beleidsregel': 'Gemeentelijk beleid',
    'overleg': 'Overleg met gemeente'}
# Welke agent welk soort document ontvangt. Ontvangen = lezen, niet interpreteren namens de mens.
DOORGEVEN = {
    'omgevingsvisie': ('A03', 'A04', 'A05', 'A06', 'RAPPORTMAKER'),
    'omgevingsplan': ('A03', 'A06', 'A08', 'RAPPORTMAKER'),
    'bestemmingsplan_oud': ('A06', 'RAPPORTMAKER'),
    'voorbereiding': ('A06', 'RAPPORTMAKER'),
    'verordening': ('A04', 'A06', 'A08'),
    'programma': ('A04', 'A05', 'A06'),
    'overig': ('A06',),
    'beleidsregel': ('A03', 'A05', 'A06', 'RAPPORTMAKER'),
    'overleg': ('RAPPORTMAKER',),
}
AGENTS = ('A03', 'A04', 'A05', 'A06', 'A08', 'RAPPORTMAKER')
BEPERKINGEN = [
    'ALLEEN_DSO_EN_AANVULLING_GEBRUIKER',
    'DOCUMENTKANDIDATEN_GEEN_JURIDISCHE_INTERPRETATIE',
    'PUNTZOEKVRAAG_NIET_HELE_PLANGEBIED',
    'LINKS_GEBRUIKER_NIET_OPGEHAALD_OF_GEVERIFIEERD',
    'ANTWOORDEN_ZIJN_GEEN_HUMAN_APPROVAL',
]


def categorie(doc):
    for naam, types in CATEGORIEEN.items():
        if doc.get('type') in types:
            return naam
    return 'overig'


def _status(doc):
    ow = doc.get('omgevingsdocumentMetadata')
    if ow is not None:
        if ow.get('isOntwerp'):
            return 'ONTWERP'
        if ow.get('isToekomstig'):
            return 'TOEKOMSTIG'
        return 'VASTGESTELD'
    imro = doc['imroDocumentMetadata']
    if imro.get('isHistorisch'):
        return 'HISTORISCH'
    plan = imro['planstatusInfo']['planstatus']
    if plan in ('concept', 'voorontwerp', 'ontwerp'):
        return 'ONTWERP'
    return 'VASTGESTELD'


def _links(doc):
    ow = doc.get('omgevingsdocumentMetadata')
    if ow is not None:
        return [ow['publicatieUrl']]
    return [b['href'] for b in doc['imroDocumentMetadata'].get('bekendmakingen', [])]


def _verify_discovery(discovery):
    if not isinstance(discovery, dict) or discovery.get('format') != DISCOVERY_FORMAT:
        raise ValueError('A06 DSO-discovery (BVC_A06_DSO_DISCOVERY_V1) vereist')
    body = {k: v for k, v in discovery.items() if k != 'discovery_hash'}
    if digest(body) != discovery.get('discovery_hash'):
        raise ValueError('discovery_hash klopt niet: verzameling gewijzigd')
    raw = discovery['raw_response_utf8'].encode('utf-8')
    if hashlib.sha256(raw).hexdigest() != discovery['provenance']['raw_response_sha256']:
        raise ValueError('Ruwe DSO-respons wijkt af van vastgelegde hash')
    parsed = json.loads(raw)['_embedded']['documenten']
    if sorted(parsed, key=lambda d: (d['identificatie'], d['versie'])) != discovery['documents']:
        raise ValueError('Documentenlijst wijkt af van ruwe DSO-respons')


def _verify_locatie(verzameling, discovery):
    locatie = verzameling.get('locatie')
    if not isinstance(locatie, dict):
        raise ValueError('Locatie ontbreekt')
    punt = discovery['provenance']['request_body']['geometrie']['coordinates']
    if list(locatie.get('punt_rd', [])) != list(punt):
        raise ValueError('Zoekpunt DSO wijkt af van vastgelegde locatie')
    adres = verzameling.get('adres_evidence')
    if adres is not None:
        # Alleen de al toegestane PDOK Locatieserver; replay zonder netwerk.
        from bvc_ai.adapters.pdok_location import replay_address
        resolved = replay_address(adres)
        if [round(c, 3) for c in resolved.coordinates] != list(punt):
            raise ValueError('Adrespunt wijkt af van DSO-zoekpunt')
        if locatie.get('adres') != resolved.official_address:
            raise ValueError('Adres wijkt af van officiele adres-evidence')
    return deepcopy(locatie)


def _dso_document(doc, raw_sha):
    item = dict(
        ref='DSO:' + doc['identificatie'] + '@' + str(doc['versie']),
        herkomst='DSO_ONTSLUITEN_V2', categorie=categorie(doc), type=doc['type'],
        titel=doc['titel'], identificatie=doc['identificatie'], versie=doc['versie'],
        familie='OW' if 'omgevingsdocumentMetadata' in doc else 'IMRO',
        bevoegd_gezag=deepcopy(doc['aangeleverdDoorEen']), status=_status(doc),
        geldig_vanaf=doc.get('geldigVanaf'), geldig_tot=doc.get('geldigTot'),
        officiele_links=_links(doc), document_sha256=digest(doc), raw_response_sha256=raw_sha)
    return item


def _vraag(id_, cat, vraag, waarom, gewenst='bestand of link'):
    return dict(id=id_, onderwerp=CATEGORIE_LABEL[cat], categorie=cat, vraag=vraag, waarom=waarom,
                gewenst=gewenst, voor_agents=list(DOORGEVEN[cat]), status='OPEN')


def _vragen(documenten):
    def gem(cat, status='VASTGESTELD'):
        return [d for d in documenten if d['categorie'] == cat and d['status'] == status
                and d['bevoegd_gezag']['bestuurslaag'] == 'GEMEENTE']
    vragen = []
    if not documenten:
        vragen.append(_vraag('V-GEEN-DOCUMENTEN', 'overig',
                             'Het DSO gaf op dit punt geen enkel document. Klopt de locatie, of wil je de plannen zelf aanleveren?',
                             'Zonder documenten kan geen agent planologisch werken.', 'tekst'))
    if not gem('omgevingsplan'):
        vragen.append(_vraag('V-GEEN-OMGEVINGSPLAN', 'omgevingsplan',
                             'Er is geen vastgesteld gemeentelijk omgevingsplan gevonden. Heb je een link of PDF van het geldende omgevingsplan?',
                             'A06 en A03 hebben de regels voor deze plek nodig.'))
    visies = gem('omgevingsvisie')
    if not visies:
        vragen.append(_vraag('V-GEEN-OMGEVINGSVISIE', 'omgevingsvisie',
                             'Er is geen gemeentelijke omgevingsvisie in het DSO gevonden. Heeft de gemeente er een (eventueel nog als structuurvisie)? Lever een link of PDF aan.',
                             'De visie bepaalt de richting voor A03, A04, A05 en het eindrapport.'))
    elif len(visies) > 1:
        vragen.append(_vraag('V-MEERDERE-OMGEVINGSVISIES', 'omgevingsvisie',
                             'Er zijn meerdere gemeentelijke visies gevonden: ' + '; '.join(v['titel'] for v in visies)
                             + '. Welke is leidend voor dit project?', 'De regisseur kiest nooit zelf.', 'tekst'))
    ontwerpen = [d for d in documenten if d['status'] == 'ONTWERP']
    if ontwerpen:
        vragen.append(_vraag('V-ONTWERPEN', 'voorbereiding',
                             'Er liggen ontwerpdocumenten: ' + '; '.join(d['titel'] for d in ontwerpen)
                             + '. Moeten de agents die meenemen als toekomstig beleid?', 'Ontwerpen zijn nog niet geldend.', 'tekst'))
    if gem('bestemmingsplan_oud') or gem('bestemmingsplan_oud', 'HISTORISCH'):
        vragen.append(_vraag('V-OUDE-PLANNEN', 'bestemmingsplan_oud',
                             'Er gelden nog oude bestemmingsplannen (tijdelijk deel omgevingsplan). Weet je van lopende wijzigingen of een omgevingsplan-wijziging voor deze plek?',
                             'Oude plannen worden stap voor stap vervangen.', 'tekst'))
    if any(d['categorie'] == 'voorbereiding' and d['status'] != 'ONTWERP' for d in documenten):
        vragen.append(_vraag('V-VOORBEREIDING', 'voorbereiding',
                             'Er geldt een voorbereidingsbesluit of voorbeschermingsregel. Weet je wat de gemeente hier voorbereidt?',
                             'Dit kan nieuwe ontwikkelingen tijdelijk beperken.', 'tekst'))
    codes = sorted({d['bevoegd_gezag']['code'] for d in documenten if d['bevoegd_gezag']['bestuurslaag'] == 'GEMEENTE'})
    if len(codes) > 1:
        vragen.append(_vraag('V-MEERDERE-GEMEENTEN', 'overig',
                             'Documenten van meer dan een gemeente gevonden (' + ', '.join(codes) + '). Ligt de locatie op een gemeentegrens?',
                             'Dossier moet bij een bevoegd gezag horen.', 'tekst'))
    # Staat niet in het DSO: altijd vragen.
    vragen.append(_vraag('V-BELEIDSREGELS', 'beleidsregel',
                         'Lever het gemeentelijk beleid aan dat niet in het DSO staat: parkeernota/parkeernormen, welstandsnota of beeldkwaliteitsplan, woonvisie en eventuele groennorm.',
                         'Deze stukken staan meestal alleen op de gemeentesite; de regisseur haalt geen gemeentesites op.'))
    vragen.append(_vraag('V-OVERLEG', 'overleg',
                         'Is er al vooroverleg met de gemeente geweest? Noem contactpersoon, datum en gemaakte afspraken.',
                         'Nodig voor het hoofdstuk proces in het eindrapport.', 'tekst'))
    return vragen


def _https(url):
    if not isinstance(url, str) or not re.fullmatch(r'https://[^\s<>"]{3,2000}', url):
        raise ValueError('Alleen https-links toegestaan')
    return url


def _bestand(pad, basis):
    path = (basis / pad).resolve() if not Path(pad).is_absolute() else Path(pad).resolve()
    if not path.is_file():
        raise ValueError(f'Bestand niet gevonden: {Path(pad).name}')
    if path.stat().st_size > MAX_BESTAND_BYTES:
        raise ValueError('Bestand te groot')
    h = hashlib.sha256()
    with path.open('rb') as f:
        for blok in iter(lambda: f.read(1 << 20), b''):
            h.update(blok)
    # Alleen bestandsnaam vastleggen, geen persoonlijk pad.
    return dict(bestandsnaam=path.name, bytes=path.stat().st_size, sha256=h.hexdigest())


def _verwerk_antwoorden(antwoorden, vragen, documenten, basis):
    if antwoorden is None:
        return []
    if not isinstance(antwoorden, dict) or antwoorden.get('format') != ANTWOORDEN_FORMAT:
        raise ValueError('Antwoordbestand BVC_A01_ANTWOORDEN_V1 vereist')
    per_id = {v['id']: v for v in vragen}
    verwerkt, gezien = [], set()
    for a in antwoorden.get('antwoorden', []):
        vid = a.get('vraag_id')
        if vid not in per_id or vid in gezien:
            raise ValueError(f'Onbekende of dubbele vraag: {vid}')
        gezien.add(vid)
        vraag = per_id[vid]
        tekst = a.get('antwoord', '')
        if not isinstance(tekst, str) or len(tekst) > 5000:
            raise ValueError('Antwoordtekst ongeldig')
        bestanden = [_bestand(p, basis) for p in a.get('bestanden', [])]
        links = [_https(u) for u in a.get('links', [])]
        if not (tekst.strip() or bestanden or links):
            raise ValueError(f'Leeg antwoord op {vid}')
        vraag['status'] = 'BEANTWOORD'
        vraag['antwoord'] = dict(tekst=tekst, bestanden=bestanden, links=links)
        for b in bestanden:
            documenten.append(dict(ref='GEBRUIKER:' + b['sha256'][:16], herkomst='AANGELEVERD_DOOR_GEBRUIKER',
                                   categorie=vraag['categorie'], titel=a.get('titel') or b['bestandsnaam'],
                                   status='ONGEVERIFIEERD', bestand=b, bij_vraag=vid))
        for u in links:
            documenten.append(dict(ref='LINK:' + hashlib.sha256(u.encode()).hexdigest()[:16],
                                   herkomst='LINK_VAN_GEBRUIKER_NIET_OPGEHAALD', categorie=vraag['categorie'],
                                   titel=a.get('titel') or u, status='ONGEVERIFIEERD', link=u, bij_vraag=vid))
        verwerkt.append(vid)
    return verwerkt


class BronnenDossierService:
    """Read-only: verzameling + antwoorden -> dossier, vragenlijst en agentpakketten."""

    def build(self, verzameling, antwoorden=None, *, basis=Path('.')):
        if not isinstance(verzameling, dict) or verzameling.get('format') != VERZAMELING_FORMAT:
            raise ValueError('Bronverzameling BVC_A01_BRONVERZAMELING_V1 vereist')
        discovery = verzameling['dso_discovery']
        _verify_discovery(discovery)
        locatie = _verify_locatie(verzameling, discovery)
        raw_sha = discovery['provenance']['raw_response_sha256']
        documenten = [_dso_document(d, raw_sha) for d in discovery['documents']]
        vragen = _vragen(documenten)
        basis_hash = digest(dict(discovery_hash=discovery['discovery_hash'], locatie=locatie,
                                 documenten=documenten, vragen=vragen))
        if antwoorden is not None and isinstance(antwoorden, dict) and antwoorden.get('basis_hash') != basis_hash:
            raise ValueError('Antwoorden horen bij een ander dossier (basis_hash wijkt af)')
        beantwoord = _verwerk_antwoorden(antwoorden, vragen, documenten, Path(basis))
        pakketten = {a: [d['ref'] for d in documenten if a in DOORGEVEN[d['categorie']]] for a in AGENTS}
        dossier = dict(
            format=DOSSIER_FORMAT, agent='A01', status='CONCEPT_WACHT_OP_MENS',
            locatie=locatie, peildatum=discovery['provenance']['query_parameters']['geldigOp'],
            beschikbaar_op=discovery['provenance']['query_parameters']['beschikbaarOp'],
            bron=dict(discovery_hash=discovery['discovery_hash'], raw_response_sha256=raw_sha,
                      source_status=discovery['source_status'], endpoint=discovery['provenance']['endpoint'],
                      opgehaald=discovery['provenance']['retrieval_finished_at'],
                      testdata=discovery['source_status'] == 'TESTDATA'),
            basis_hash=basis_hash, documenten=documenten, vragen=vragen, beantwoorde_vragen=beantwoord,
            open_vragen=sum(v['status'] == 'OPEN' for v in vragen),
            pakketten=pakketten, beperkingen=list(BEPERKINGEN))
        dossier['dossier_hash'] = digest(dossier)
        return dossier


def antwoorden_sjabloon(dossier):
    return dict(format=ANTWOORDEN_FORMAT, basis_hash=dossier['basis_hash'],
                antwoorden=[dict(vraag_id=v['id'], vraag=v['vraag'], antwoord='', bestanden=[], links=[])
                            for v in dossier['vragen'] if v['status'] == 'OPEN'])


def markdown(dossier):
    loc = dossier['locatie']
    r = [f"# Bronnendossier {loc.get('adres') or loc.get('naam', 'locatie')}", '']
    if dossier['bron']['testdata']:
        r += ['**TESTDATA: geen echte brondata.**', '']
    r += [f"Peildatum: {dossier['peildatum']}. Bron: DSO (opgehaald {dossier['bron']['opgehaald']}).",
          f"Dossier-hash: `{dossier['dossier_hash']}`. Status: {dossier['status']}.", '', '## Gevonden documenten', '']
    for cat in list(CATEGORIEEN) + ['overig', 'beleidsregel', 'overleg']:
        docs = [d for d in dossier['documenten'] if d['categorie'] == cat]
        if not docs:
            continue
        r.append(f"### {CATEGORIE_LABEL[cat]}")
        for d in docs:
            wie = d.get('bevoegd_gezag', {}).get('naam', 'aangeleverd door jou')
            link = (d.get('officiele_links') or [d.get('link')])[0] if (d.get('officiele_links') or d.get('link')) else ''
            r.append(f"- {d['titel']} ({wie}, {d['status']})" + (f" {link}" if link else ''))
        r.append('')
    r += ['## Vragen aan jou', '']
    for v in dossier['vragen']:
        mark = 'x' if v['status'] == 'BEANTWOORD' else ' '
        r.append(f"- [{mark}] **{v['id']}** {v['vraag']} _(nodig voor {', '.join(v['voor_agents'])}; {v['waarom']})_")
    r += ['', '## Doorgegeven aan agents', '']
    for a, refs in dossier['pakketten'].items():
        r.append(f"- {a}: {len(refs)} document(en)")
    r += ['', 'Dit dossier is geen juridische toets en geen goedkeuring. Besluiten lopen via HumanApprovalService.']
    return '\n'.join(r) + '\n'
