import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from bvc_ai.agents.provider import DeterministicTestProvider
from bvc_ai.application.design_workflow import DesignWorkflow
from bvc_ai.application.mobility_assessment import (
    FORMAT, MobilityAssessmentService, input_hash, to_markdown, validate_input,
)
from bvc_ai.infrastructure.store import Store

ROOT = Path(__file__).resolve().parents[1]
TID = "DESIGN-TEST-001"
FIXTURE = json.loads((ROOT / "examples/a05-mobility-test-001.json").read_text(encoding="utf-8"))


class MobilityAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = ROOT / ".tools/test-runs"
        directory.mkdir(parents=True, exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(dir=directory)
        cls.store = Store(cls.temp.name)
        workflow = DesignWorkflow(cls.store, DeterministicTestProvider(), ROOT)
        workflow.create()
        workflow.run()
        cls.service = MobilityAssessmentService(cls.store)
        cls.result = cls.service.build(TID, deepcopy(FIXTURE))

    @classmethod
    def tearDownClass(cls):
        cls.store.close()
        cls.temp.cleanup()

    def scenario(self, name):
        return next(s for s in self.result["scenarios"] if s["name"].startswith(name))

    def test_format_and_boundaries(self):
        r = self.result
        self.assertEqual(r["format"], FORMAT)
        self.assertEqual(r["source_status"], "TESTDATA")
        self.assertIsNone(r["human_approval"])
        self.assertEqual(r["input_hash"], input_hash(FIXTURE))
        self.assertEqual([s["stage"] for s in r["scenarios"]], ["HYPOTHESE", "INTEGRATIE", "HYPOTHESE"])

    def test_read_only(self):
        before = (self.store.get(TID), self.store.events(TID))
        self.service.build(TID, deepcopy(FIXTURE))
        self.assertEqual(before, (self.store.get(TID), self.store.events(TID)))

    def test_parking_calculation(self):
        p = self.scenario("Compact (eerste").get("parking")
        self.assertEqual(p["homes"], 167)
        self.assertAlmostEqual(p["weighted_norm"], 1.66)
        self.assertEqual(p["places"], 278)  # 167 * 1.66 = 277.22 -> naar boven
        self.assertEqual(p["space_m2"], 278 * 25)

    def test_parking_space_signal(self):
        data = deepcopy(FIXTURE)
        data["parking"]["space_share_attention"] = 0.1
        result = self.service.build(TID, data)
        compact = next(s for s in result["scenarios"] if s["stage"] == "HYPOTHESE")
        self.assertTrue(any(p["kind"] == "RISICO" and p["theme"] == "parkeren" for p in compact["points"]))
        self.assertFalse(any(p["kind"] == "RISICO" and p["theme"] == "parkeren"
                             for p in self.scenario("Compact (eerste")["points"]))

    def test_second_access_and_overlap(self):
        texts = [p["text"] for p in self.scenario("Compact (eerste")["points"] if p["kind"] == "RISICO"]
        self.assertTrue(any("tweede (calamiteiten)ontsluiting" in t for t in texts))
        self.assertTrue(any("overlapt het bouwveld" in t for t in texts))
        integrated = [p["text"] for p in self.scenario("Compact (na")["points"] if p["kind"] == "RISICO"]
        self.assertFalse(any("ontsluiting" in t or "overlapt" in t for t in integrated))

    def test_general_points(self):
        texts = " ".join(p["text"] for p in self.result["general_points"])
        self.assertIn("niet bevestigd als geldend beleid", texts)
        self.assertIn("raakt de plangrens niet", texts)
        data = deepcopy(FIXTURE)
        data["parking"]["legal_status"] = "EFFECTIVE"
        result = self.service.build(TID, data)
        self.assertNotIn("geldend beleid", " ".join(p["text"] for p in result["general_points"]))

    def test_missing_data_becomes_question(self):
        data = deepcopy(FIXTURE)
        data["reachability"]["points"] = []
        result = self.service.build(TID, data)
        for sc in result["scenarios"]:
            questions = [p for p in sc["points"] if p["kind"] == "ONDERZOEKSVRAAG" and p["theme"] == "bereikbaarheid"]
            self.assertEqual(len(questions), 3)
            self.assertTrue(all(r["distance_m"] is None for r in sc["reachability"]))

    def test_distance_signal(self):
        lineair = self.scenario("Lineair")
        self.assertTrue(any(p["kind"] == "RISICO" and "OV-halte" in p["text"] for p in lineair["points"]))

    def test_invalid_input_fails_closed(self):
        cases = []
        bad = deepcopy(FIXTURE); bad["source_status"] = "LIVE"; cases.append(bad)
        bad = deepcopy(FIXTURE); bad["parking"]["housing_mix"][0]["share"] = 0.5; cases.append(bad)
        bad = deepcopy(FIXTURE); bad["parking"]["extra"] = 1; cases.append(bad)
        bad = deepcopy(FIXTURE); bad["access"]["trip_rate_per_home_per_day"] = -1; cases.append(bad)
        bad = deepcopy(FIXTURE); bad["reachability"]["points"][0]["kind"] = "TREIN"; cases.append(bad)
        bad = deepcopy(FIXTURE); bad["parking"]["includes_visitors"] = "ja"; cases.append(bad)
        bad = deepcopy(FIXTURE); bad["access"]["max_homes_single_access"] = True; cases.append(bad)
        for case in cases:
            with self.assertRaises(ValueError):
                validate_input(case)

    def test_hash_pin_and_project(self):
        with self.assertRaises(ValueError):
            self.service.build(TID, deepcopy(FIXTURE), expected_input_hash="0" * 64)
        other = deepcopy(FIXTURE)
        other["project_id"] = "ANDER-PROJECT"
        with self.assertRaises(ValueError):
            self.service.build(TID, other)

    def test_verify_detects_change(self):
        self.assertTrue(self.service.verify(deepcopy(self.result), TID, deepcopy(FIXTURE)))
        changed = deepcopy(self.result)
        changed["scenarios"][0]["parking"]["places"] = 1
        with self.assertRaises(ValueError):
            self.service.verify(changed, TID, deepcopy(FIXTURE))

    def test_markdown(self):
        text = to_markdown(self.result)
        self.assertIn("Mobiliteitstoets (A05)", text)
        self.assertIn("| Compact (eerste schets) | 167 | 278 |", text)
        self.assertIn("Vragen voor het gesprek met de gemeente", text)
        self.assertIn("TESTDATA", text)

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".tools/test-runs") as tmp:
            data = Path(tmp).relative_to(ROOT).as_posix()
            base = [sys.executable, str(ROOT / "bvc_ai.py"), "--data", data]
            subprocess.run(base + ["demo", "design-test-001"], check=True, capture_output=True, cwd=ROOT)
            out = subprocess.run(base[:-1] + [data + "/milestone-2b", "mobiliteit", TID, "--formaat", "md"],
                                 check=True, capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
            self.assertIn("Mobiliteitstoets (A05)", out.stdout)
            bad = subprocess.run(base + ["mobiliteit", TID, "--invoer", "../buiten.json"],
                                 capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
            self.assertNotEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main()
