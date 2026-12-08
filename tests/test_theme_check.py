"""A08 Thema-toets. Uitsluitend synthetische TESTDATA; socket/DNS is in elke test verboden."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from bvc_ai.adapters.pdok_themes import PDOKThemeTransport, theme_request, validate_theme_request
from bvc_ai.adapters.source_transport import GetRequest, HttpResponse, ResponseOrigin
from bvc_ai.application.theme_check import (
    TestdataThemeTransport, ThemeCheckService, render_markdown, report_items, verify_evidence,
)
from bvc_ai.cli.main import main
from bvc_ai.domain.theme_check import SOURCE_BY_KEY, SOURCES, THEMES, PlanScope

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((ROOT / "examples" / "thema-toets-testdata.json").read_text(encoding="utf-8"))
SCOPE = PlanScope.around(150000, 450000, 100, label="TESTDATA-locatie")
STAMP = "2026-12-08T00:00:00+00:00"


def no_network(*args, **kwargs):
    raise AssertionError("Netwerk is verboden in tests")


class LiveLikeTransport(TestdataThemeTransport):
    """Synthetische bytes met PROVIDER_RESPONSE-herkomst om de live-route te testen."""
    def get(self, request):
        r = super().get(request)
        return HttpResponse(r.status, r.headers, r.body, ResponseOrigin.PROVIDER_RESPONSE)


class FailingTransport:
    def get(self, request):
        raise OSError("verbinding geweigerd")


@patch("socket.socket", no_network)
@patch("socket.create_connection", no_network)
class ThemeCheckTests(unittest.TestCase):
    def run_testdata(self, responses=None, **kw):
        transport = TestdataThemeTransport(responses or FIXTURE["responses"])
        return ThemeCheckService(transport, mode="TESTDATA").run(SCOPE, generated_at=STAMP, **kw), transport

    def theme(self, result, name):
        return next(t for t in result["themes"] if t["theme"] == name)

    def test_testdata_run_covers_five_themes_with_signals(self):
        result, transport = self.run_testdata()
        self.assertEqual([t["theme"] for t in result["themes"]], list(THEMES))
        self.assertTrue(result["is_testdata"])
        self.assertEqual(len(transport.requests), len(SOURCES))
        signals = {t["theme"]: t["signal"] for t in result["themes"]}
        self.assertEqual(signals, {"water": "HOOG", "geluid": "HOOG", "natuur": "AANDACHT",
                                   "bodem": "AANDACHT", "erfgoed": "HOOG"})
        facts = [i for t in result["themes"] for i in t["items"] if i["kind"] == "BRONFEIT"]
        self.assertTrue(facts and all(i["text"].startswith("TESTDATA: ") for i in facts))
        n2000 = next(i for i in self.theme(result, "natuur")["items"] if i["kind"] == "BRONFEIT")
        self.assertIn("1500 m", n2000["text"])

    def test_bodem_never_claims_clean_soil(self):
        result, _ = self.run_testdata()
        bodem = self.theme(result, "bodem")
        self.assertEqual(bodem["coverage"], "ALLEEN_HANDMATIG")
        self.assertTrue(any(i["kind"] == "ONZEKER" for i in bodem["items"]))
        self.assertTrue(any("NEN 5740" in i["text"] for i in bodem["items"]))

    def test_fingerprint_is_stable_and_independent_of_time(self):
        a, _ = self.run_testdata()
        b = ThemeCheckService(TestdataThemeTransport(FIXTURE["responses"]), mode="TESTDATA").run(
            SCOPE, generated_at="2030-01-01T00:00:00+00:00")
        self.assertEqual(a["fingerprint"], b["fingerprint"])

    def test_failed_sources_fail_closed(self):
        result = ThemeCheckService(FailingTransport(), mode="TESTDATA").run(SCOPE, generated_at=STAMP)
        for name in ("water", "geluid", "natuur", "erfgoed"):
            theme = self.theme(result, name)
            self.assertEqual(theme["coverage"], "NIET_GETOETST")
            self.assertEqual(theme["signal"], "ONBEKEND")
            self.assertFalse(any(i["kind"] in ("AFLEIDING", "BRONFEIT") for i in theme["items"]))
            self.assertTrue(any(i["kind"] == "ONZEKER" for i in theme["items"]))
        self.assertTrue(all(s["status"] == "FOUT" for s in result["sources"]))

    def test_invalid_payloads_are_rejected(self):
        bad = dict(FIXTURE["responses"], N2000="{niet json", SPOOR={"type": "Feature"},
                   NWB_WEGEN='{"type":"FeatureCollection","features":[],"features":[]}')
        result, _ = self.run_testdata(bad)
        status = {s["key"]: s["status"] for s in result["sources"]}
        self.assertEqual((status["N2000"], status["SPOOR"], status["NWB_WEGEN"]), ("FOUT", "FOUT", "FOUT"))
        self.assertEqual(self.theme(result, "natuur")["coverage"], "NIET_GETOETST")
        self.assertEqual(self.theme(result, "geluid")["coverage"], "NIET_GETOETST")

    def test_testdata_response_is_refused_in_live_mode_and_vice_versa(self):
        with self.assertRaises(PermissionError):
            ThemeCheckService(TestdataThemeTransport(FIXTURE["responses"]), mode="LIVE").run(SCOPE)
        result = ThemeCheckService(TestdataThemeTransport(FIXTURE["responses"]), mode="LIVE").run(
            SCOPE, live_opt_in=True)
        self.assertTrue(all(s["status"] == "FOUT" for s in result["sources"]))
        result = ThemeCheckService(LiveLikeTransport(FIXTURE["responses"]), mode="TESTDATA").run(SCOPE)
        self.assertTrue(all(s["status"] == "FOUT" for s in result["sources"]))

    def test_live_like_run_has_no_testdata_label(self):
        result = ThemeCheckService(LiveLikeTransport(FIXTURE["responses"]), mode="LIVE").run(
            SCOPE, live_opt_in=True, generated_at=STAMP)
        self.assertFalse(result["is_testdata"])
        self.assertEqual(result["source_status"], "OPEN_BRON_ONGEVALIDEERD")
        self.assertFalse(any(i["text"].startswith("TESTDATA") for t in result["themes"] for i in t["items"]))

    def test_truncated_page_is_flagged(self):
        features = [{"type": "Feature", "id": f"w{i}", "properties": {"wegbehsrt": "G"},
                     "geometry": {"type": "Point", "coordinates": [150000, 450000]}} for i in range(100)]
        result, _ = self.run_testdata(dict(FIXTURE["responses"], NWB_WEGEN={"type": "FeatureCollection",
                                                                              "features": features}))
        self.assertTrue(next(s for s in result["sources"] if s["key"] == "NWB_WEGEN")["truncated"])
        self.assertTrue(any("eerste pagina" in i["text"] for i in self.theme(result, "geluid")["items"]))

    def test_evidence_hashes_are_written_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, _ = self.run_testdata(evidence_dir=tmp)
            self.assertEqual(verify_evidence(result, tmp), len(SOURCES))
            (Path(tmp) / "N2000.raw").write_bytes(b"gewijzigd")
            with self.assertRaises(ValueError):
                verify_evidence(result, tmp)

    def test_report_items_match_rapportmaker_kinds(self):
        result, _ = self.run_testdata()
        items = report_items(result)
        allowed = {"BRONFEIT", "AFLEIDING", "ONZEKER", "RISICO", "ONDERZOEKSVRAAG"}
        self.assertTrue(items and all(i["kind"] in allowed and i["ref"].startswith("A08:") for i in items))
        self.assertIn("TESTDATA", render_markdown(result))

    def test_plan_scope_is_bounded(self):
        for args in ((0, 0, 10, 10), (150000, 450000, 149000, 451000), (150000, 450000, 153000, 450100),
                     (150000, 450000, float("nan"), 450100)):
            with self.assertRaises(ValueError):
                PlanScope(*args)
        with self.assertRaises(ValueError):
            PlanScope.around(150000, 450000, 5000)


@patch("socket.socket", no_network)
@patch("socket.create_connection", no_network)
class ThemeTransportTests(unittest.TestCase):
    def test_unapproved_sources_are_refused_before_any_network(self):
        transport = PDOKThemeTransport(SCOPE)
        with patch("bvc_ai.domain.theme_check.LIVE_APPROVED_SOURCES", frozenset()):
            for source in SOURCES:
                with self.assertRaises(PermissionError):
                    transport.get(theme_request(source, SCOPE))

    def test_seth_released_exactly_the_seven_catalogue_sources(self):
        from bvc_ai.domain import theme_check
        self.assertEqual(theme_check.LIVE_APPROVED_SOURCES, frozenset(s.key for s in SOURCES))
        for source in SOURCES:
            self.assertEqual(validate_theme_request(theme_request(source, SCOPE), SCOPE), source)

    def test_released_transport_rejects_other_scope_without_network(self):
        transport = PDOKThemeTransport(SCOPE)
        with self.assertRaises(ValueError):
            transport.get(theme_request(SOURCE_BY_KEY["N2000"], PlanScope.around(160000, 460000, 100)))

    def test_only_exact_requests_pass_validation_when_approved(self):
        source = SOURCE_BY_KEY["N2000"]
        good = theme_request(source, SCOPE)
        with patch("bvc_ai.domain.theme_check.LIVE_APPROVED_SOURCES", frozenset({"N2000"})):
            self.assertEqual(validate_theme_request(good, SCOPE), source)
            other_scope = PlanScope.around(150500, 450000, 100)
            with self.assertRaises(ValueError):
                validate_theme_request(theme_request(source, other_scope), SCOPE)
            extra = good.parameters + (("filter", "x"),)
            with self.assertRaises(ValueError):
                validate_theme_request(GetRequest(good.url + "&filter=x", extra, good.headers,
                                                  good.timeout_seconds, good.max_response_bytes), SCOPE)
            with self.assertRaises(ValueError):
                validate_theme_request(GetRequest("https://example.org/items?bbox=1", (("bbox", "1"),),
                                                  good.headers), SCOPE)
            with self.assertRaises(PermissionError):
                validate_theme_request(theme_request(SOURCE_BY_KEY["SPOOR"], SCOPE), SCOPE)


class ThemeCliTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / ".tools" / "test-runs"
        base.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(dir=base))
        self.data = str(self.tmp.relative_to(ROOT))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @patch("socket.socket", no_network)
    def test_cli_testdata_writes_report_and_evidence(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--data", self.data, "thema-toets", "--testdata"]), 0)
        summary = json.loads(out.getvalue())
        folder = ROOT / summary["map"]
        self.assertTrue((folder / "thema-toets.md").exists())
        result = json.loads((folder / "thema-toets.json").read_text(encoding="utf-8"))
        self.assertEqual(verify_evidence(result, folder / "raw"), len(SOURCES))
        self.assertTrue(result["report_items"])
        self.assertFalse((self.tmp / "bvc_ai.sqlite3").exists())

    def test_cli_requires_explicit_mode_and_refuses_address_without_live(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--data", self.data, "thema-toets", "--rd", "150000", "450000"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--data", self.data, "thema-toets", "--testdata", "--adres", "x"]), 2)


if __name__ == "__main__":
    unittest.main()
