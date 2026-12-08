"""A01 Regisseur bronnendossier: offline, alleen synthetische TESTDATA."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from dso_fixtures import discovery_page, imro_document
from bvc_ai.adapters.dso_contract import CONTRACT_VERSION, canonical
from bvc_ai.adapters.source_transport import HttpResponse, ResponseOrigin
from bvc_ai.application.dso_discovery import DSODiscoveryService
from bvc_ai.application.regisseur_bronnen import (
    ANTWOORDEN_FORMAT, VERZAMELING_FORMAT, BronnenDossierService, antwoorden_sjabloon, categorie, markdown,
)
from bvc_ai.cli.main import main

POINT = [155000.123, 463000.456]


def visie_document():
    doc = deepcopy(discovery_page()['_embedded']['documenten'][0])
    doc.update(identificatie='/akn/nl/act/gm0000/2025/visie', uriIdentificatie='_akn_nl_act_gm0000_2025_visie',
               titel='TESTDATA omgevingsvisie', type='Omgevingsvisie')
    doc['omgevingsdocumentMetadata']['expressionId'] = '/akn/nl/act/gm0000/2025/visie/nld@2025-01-01;1'
    return doc


def verzameling(docs=None):
    page = discovery_page()
    if docs is not None:
        page['_embedded']['documenten'] = docs
        page['page'].update(totalElements=len(docs), totalPages=1 if docs else 0)
    transport = Mock()
    transport.post.return_value = HttpResponse(
        200, (('Content-Type', 'application/hal+json'), ('API-Version', CONTRACT_VERSION)),
        canonical(page).encode(), ResponseOrigin.TESTDATA)
    discovery = DSODiscoveryService(transport, clock=lambda: '2026-12-08T10:00:00Z').discover_point(
        POINT, peildatum='2026-12-08', beschikbaar_op='2026-12-08T10:00:00+01:00')
    return dict(format=VERZAMELING_FORMAT, locatie=dict(naam='TESTDATA locatie', punt_rd=POINT),
                dso_discovery=discovery)


class RegisseurBronnenTests(unittest.TestCase):
    def setUp(self):
        for name in ('socket.socket', 'socket.create_connection', 'socket.getaddrinfo'):
            guard = patch(name, side_effect=AssertionError('OFFLINE TEST'))
            guard.start()
            self.addCleanup(guard.stop)
        self.service = BronnenDossierService()

    def ids(self, dossier):
        return {v['id'] for v in dossier['vragen'] if v['status'] == 'OPEN'}

    def test_omgevingsplan_gevonden_visie_ontbreekt_dus_vraag(self):
        d = self.service.build(verzameling())
        self.assertEqual(d['documenten'][0]['categorie'], 'omgevingsplan')
        self.assertTrue(d['bron']['testdata'])
        self.assertIn('V-GEEN-OMGEVINGSVISIE', self.ids(d))
        self.assertNotIn('V-GEEN-OMGEVINGSPLAN', self.ids(d))
        self.assertIn('V-BELEIDSREGELS', self.ids(d))
        self.assertEqual(d['pakketten']['A03'], [d['documenten'][0]['ref']])
        self.assertEqual(d['pakketten']['A05'], [])
        self.assertEqual(d['status'], 'CONCEPT_WACHT_OP_MENS')
        self.assertNotIn('APPROVED', json.dumps(d))

    def test_visie_en_oud_plan_en_ontwerp(self):
        ontwerp = visie_document()
        ontwerp.update(identificatie='/akn/nl/act/gm0000/2026/visie2', uriIdentificatie='_akn_nl_act_gm0000_2026_visie2')
        ontwerp['omgevingsdocumentMetadata'].update(isOntwerp=True, expressionId='/akn/nl/act/gm0000/2026/visie2/nld@2026-01-01;1')
        docs = discovery_page()['_embedded']['documenten'] + [visie_document(), ontwerp, imro_document()]
        d = self.service.build(verzameling(docs))
        cats = sorted(x['categorie'] for x in d['documenten'])
        self.assertEqual(cats, ['bestemmingsplan_oud', 'omgevingsplan', 'omgevingsvisie', 'omgevingsvisie'])
        open_ = self.ids(d)
        self.assertNotIn('V-GEEN-OMGEVINGSVISIE', open_)
        self.assertIn('V-ONTWERPEN', open_)
        self.assertIn('V-OUDE-PLANNEN', open_)
        self.assertEqual(len(d['pakketten']['A05']), 2)

    def test_geen_documenten(self):
        d = self.service.build(verzameling([]))
        self.assertTrue({'V-GEEN-DOCUMENTEN', 'V-GEEN-OMGEVINGSPLAN', 'V-GEEN-OMGEVINGSVISIE'} <= self.ids(d))

    def test_onbekend_type_wordt_overig(self):
        self.assertEqual(categorie(dict(type='iets nieuws')), 'overig')

    def test_gewijzigde_verzameling_fail_closed(self):
        v = verzameling()
        v['dso_discovery']['documents'][0]['titel'] = 'gewijzigd'
        with self.assertRaisesRegex(ValueError, 'discovery_hash'):
            self.service.build(v)
        v = verzameling()
        v['locatie']['punt_rd'] = [1.0, 2.0]
        with self.assertRaisesRegex(ValueError, 'Zoekpunt'):
            self.service.build(v)

    def test_antwoorden_met_pdf_en_link(self):
        v = verzameling()
        basis = self.service.build(v)
        sjabloon = antwoorden_sjabloon(basis)
        self.assertEqual(sjabloon['format'], ANTWOORDEN_FORMAT)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'visie.pdf').write_bytes(b'%PDF TESTDATA')
            for a in sjabloon['antwoorden']:
                if a['vraag_id'] == 'V-GEEN-OMGEVINGSVISIE':
                    a.update(bestanden=['visie.pdf'], links=['https://example.invalid/visie'])
            sjabloon['antwoorden'] = [a for a in sjabloon['antwoorden'] if a['bestanden']]
            d = self.service.build(v, sjabloon, basis=tmp)
        self.assertEqual(d['beantwoorde_vragen'], ['V-GEEN-OMGEVINGSVISIE'])
        extra = [x for x in d['documenten'] if x.get('bij_vraag')]
        self.assertEqual({x['herkomst'] for x in extra}, {'AANGELEVERD_DOOR_GEBRUIKER', 'LINK_VAN_GEBRUIKER_NIET_OPGEHAALD'})
        pdf = [x for x in extra if 'bestand' in x][0]['bestand']
        self.assertEqual(pdf['bestandsnaam'], 'visie.pdf')
        self.assertNotIn(tmp, json.dumps(d))
        self.assertEqual(len(d['pakketten']['A05']), 2)
        self.assertEqual(d['basis_hash'], basis['basis_hash'])

    def test_antwoorden_weigeren(self):
        v = verzameling()
        sjabloon = antwoorden_sjabloon(self.service.build(v))
        for fout, regex in ((dict(basis_hash='x'), 'ander dossier'),
                            (dict(antwoorden=[dict(vraag_id='V-ONBEKEND', antwoord='a')]), 'Onbekende'),
                            (dict(antwoorden=[dict(vraag_id='V-OVERLEG', antwoord='')]), 'Leeg'),
                            (dict(antwoorden=[dict(vraag_id='V-OVERLEG', links=['http://x.nl'])]), 'https')):
            with self.subTest(regex):
                with self.assertRaisesRegex(ValueError, regex):
                    self.service.build(v, dict(sjabloon, **fout))

    def test_markdown_en_cli(self):
        v = verzameling()
        md = markdown(self.service.build(v))
        self.assertIn('TESTDATA', md)
        self.assertIn('V-GEEN-OMGEVINGSVISIE', md)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'v.json')
            path.write_text(json.dumps(v), encoding='utf-8')
            for fmt in ('md', 'json', 'vragen'):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(['bronnendossier', str(path), '--format', fmt]), 0)
                self.assertTrue(out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(['bronnendossier', str(Path(tmp, 'ontbreekt.json'))]), 2)


class VerzamelScriptTests(unittest.TestCase):
    def test_zonder_live_geen_netwerk(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'regisseur_verzamel', Path(__file__).resolve().parents[1] / 'scripts/regisseur_verzamel.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch('socket.create_connection', side_effect=AssertionError('netwerk')):
            out = io.StringIO()
            with redirect_stdout(out):
                code = module.main(['--adres', 'Teststraat 1 1234AB Teststad', '--peildatum', '2026-12-08',
                                    '--beschikbaar-op', '2026-12-08T10:00:00+01:00'])
        self.assertEqual(code, 1)
        self.assertIn('FAILED_CLOSED', out.getvalue())


if __name__ == '__main__':
    unittest.main()
