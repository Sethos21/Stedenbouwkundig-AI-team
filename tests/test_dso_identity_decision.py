"""Besluit Seth 8 december 2026: officiele uriIdentificatie-regel. Offline, TESTDATA."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from dso_fixtures import discovery_page
from test_dso_discovery import AVAILABLE, DAY, POINT, response
from bvc_ai.adapters.dso_contract import uri_identificatie
from bvc_ai.adapters.dso_diagnostics import report
from bvc_ai.adapters.dso_discovery import build_request as discovery_request, parse_response
from bvc_ai.adapters.ow_document import build_request

# Voorbeeld letterlijk uit de functionele documentatie Presenteren v8 (16 april 2025).
OFFICIAL_EXAMPLE = ('/akn/nl/act/gm0037/2019/3520-example', '_akn_nl_act_gm0037_2019_3520_example')


def page_with(*identities):
    data = discovery_page()
    template = data['_embedded']['documenten'][0]
    docs = []
    for identity in identities:
        doc = deepcopy(template)
        doc['identificatie'] = identity
        doc['uriIdentificatie'] = uri_identificatie(identity)
        doc['omgevingsdocumentMetadata']['expressionId'] = identity + '/nld@2026-01-01;1'
        docs.append(doc)
    data['_embedded']['documenten'] = docs
    data['page']['totalElements'] = len(docs)
    return data


class IdentityDecisionTests(unittest.TestCase):
    def setUp(self):
        for name in ('socket.socket', 'socket.create_connection', 'socket.getaddrinfo'):
            guard = patch(name, side_effect=AssertionError('OFFLINE DSO TEST'))
            guard.start()
            self.addCleanup(guard.stop)
        self.request = discovery_request(POINT, DAY, AVAILABLE)

    def test_official_example(self):
        self.assertEqual(uri_identificatie(OFFICIAL_EXAMPLE[0]), OFFICIAL_EXAMPLE[1])

    def test_every_non_alphanumeric_character_becomes_underscore(self):
        self.assertEqual(uri_identificatie('/akn/nl/act/gm0119/2024/omgevingsplan.v2-a@b'),
                         '_akn_nl_act_gm0119_2024_omgevingsplan_v2_a_b')
        for bad in ('', None, 12):
            with self.assertRaises(ValueError) as caught:
                uri_identificatie(bad)
            self.assertEqual(report(caught.exception)['validation_error_code'], 'DOCUMENT_IDENTITY')

    def test_discovery_accepts_hyphen_identity_and_keeps_literal_source(self):
        docs = parse_response(response(page_with(OFFICIAL_EXAMPLE[0])), self.request)
        self.assertEqual(docs[0]['identificatie'], OFFICIAL_EXAMPLE[0])
        self.assertEqual(docs[0]['uriIdentificatie'], OFFICIAL_EXAMPLE[1])

    def test_discovery_rejects_slash_only_form(self):
        data = page_with(OFFICIAL_EXAMPLE[0])
        data['_embedded']['documenten'][0]['uriIdentificatie'] = OFFICIAL_EXAMPLE[0].replace('/', '_')
        with self.assertRaises(ValueError) as caught:
            parse_response(response(data), self.request)
        self.assertEqual(report(caught.exception)['validation_error_code'], 'DOCUMENT_IDENTITY')

    def test_collision_on_presenteren_path_fails_closed_in_both_orders(self):
        a, b = '/akn/nl/act/gm0000/2026/test-deel', '/akn/nl/act/gm0000/2026/test.deel'
        for order in ((a, b), (b, a)):
            data = page_with(*order)
            # Bron levert verschillende uriIdentificaties; het afgeleide pad botst toch.
            data['_embedded']['documenten'][1]['uriIdentificatie'] += '_X'
            with self.assertRaises(ValueError) as caught:
                parse_response(response(data), self.request)
            self.assertEqual(report(caught.exception)['validation_error_code'], 'DOCUMENT_IDENTITY')

    def test_presenteren_request_uses_official_path(self):
        request = build_request(uri_identificatie(OFFICIAL_EXAMPLE[0]), 'metadata', DAY, AVAILABLE)
        self.assertIn('/regelingen/' + OFFICIAL_EXAMPLE[1] + '?', request.url)
        self.assertNotIn('-', urlsplit(request.url).path.rsplit('/', 1)[-1])


if __name__ == '__main__':
    unittest.main()
