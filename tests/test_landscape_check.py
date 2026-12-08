import json
import tempfile
import unittest
from pathlib import Path

from bvc_ai.adapters.landscape_render import render_markdown
from bvc_ai.agents.provider import DeterministicTestProvider
from bvc_ai.application.design_workflow import DesignWorkflow
from bvc_ai.application.landscape_check import KINDS, THEMES, LandscapeCheckService
from bvc_ai.cli.main import main
from bvc_ai.domain.design import STEPS
from bvc_ai.infrastructure.store import Store

ROOT = Path(__file__).resolve().parents[1]
TID = "DESIGN-TEST-001"
FIXED = "2026-12-08T12:00:00+00:00"


class LandscapeCheckTests(unittest.TestCase):
    def setUp(self):
        directory = ROOT / ".tools/test-runs"
        directory.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.store = Store(self.temp.name)
        self.workflow = DesignWorkflow(self.store, DeterministicTestProvider(), ROOT)
        self.workflow.create()
        self.service = LandscapeCheckService(self.store)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def run_through(self, end):
        for index, step in enumerate(STEPS):
            self.workflow.step(TID, step, f"t-{index}")
            if step == end:
                return

    def scenario(self, check, name):
        return next(s for s in check["scenarios"] if s["name"] == name)

    def test_requires_scenarios(self):
        self.run_through("A08_GATE")
        with self.assertRaisesRegex(ValueError, "scenario"):
            self.service.build(TID)

    def test_full_run_checks_all_scenarios_and_labels_every_item(self):
        self.workflow.run()
        check = self.service.build(TID, generated_at=FIXED)
        self.assertTrue(check["is_testdata"])
        self.assertEqual([s["name"] for s in check["scenarios"]], ["Compact", "Compact (uitgewerkt)", "Lineair"])
        self.assertEqual(check["context"]["plan_area_m2"], 90000)
        for item in check["general"] + [i for s in check["scenarios"] for i in s["items"]]:
            self.assertIn(item["kind"], KINDS)
            self.assertIn(item["theme"], THEMES)
            self.assertTrue(item["ref"])
        self.assertGreater(check["counts"]["VRAAG"], 0)

    def test_metrics_follow_registered_geometry(self):
        self.workflow.run()
        check = self.service.build(TID)
        compact = self.scenario(check, "Compact")["metrics"]
        self.assertEqual(compact["built_area_m2"], 190 * 220)
        self.assertEqual(compact["water_distance_m"]["A02/v1/existing"], 40)
        self.assertEqual(compact["edge_distance_m"], 40)
        self.assertEqual(self.scenario(check, "Lineair")["metrics"]["water_distance_m"]["A02/v1/existing"], 140)

    def test_overlap_with_green_is_flagged_and_integration_clears_it(self):
        self.workflow.run()
        check = self.service.build(TID)
        compact = [i for i in self.scenario(check, "Compact")["items"] if i["kind"] == "AANDACHTSPUNT"]
        self.assertTrue(any("overlapt 2.100 m²" in i["text"] for i in compact))
        integrated = self.scenario(check, "Compact (uitgewerkt)")["items"]
        self.assertFalse(any("overlapt" in i["text"] for i in integrated))

    def test_green_norm_only_judged_when_given(self):
        self.workflow.run()
        without = self.service.build(TID)
        self.assertTrue(any(i["kind"] == "VRAAG" and "groennorm" in i["text"] for i in without["general"]))
        self.assertFalse(any("groennorm van" in i["text"] for s in without["scenarios"] for i in s["items"]))
        with_norm = self.service.build(TID, green_norm_m2_per_home=75)
        flagged = [s["name"] for s in with_norm["scenarios"] if any("groennorm van" in i["text"] for i in s["items"])]
        self.assertEqual(flagged, ["Compact"])
        self.assertNotEqual(without["fingerprint"], with_norm["fingerprint"])
        with self.assertRaises(ValueError):
            self.service.build(TID, green_norm_m2_per_home=0)

    def test_without_landscape_step_asks_where_green_goes(self):
        self.run_through("A03_HYPOTHESIS")
        check = self.service.build(TID)
        for scenario in check["scenarios"]:
            self.assertTrue(any(i["kind"] == "AANDACHTSPUNT" and "geen groenstructuur" in i["text"]
                                for i in scenario["items"]))

    def test_read_only_and_deterministic(self):
        self.workflow.run()
        before = json.dumps(self.store.get(TID), sort_keys=True)
        events = len(self.store.events(TID))
        first = self.service.build(TID, generated_at=FIXED)
        second = self.service.build(TID, generated_at=FIXED)
        self.assertEqual(first, second)
        self.assertEqual(json.dumps(self.store.get(TID), sort_keys=True), before)
        self.assertEqual(len(self.store.events(TID)), events)
        self.assertIsNone(self.store.get(TID)["human_approval"])

    def test_markdown_render(self):
        self.workflow.run()
        text = render_markdown(self.service.build(TID, generated_at=FIXED))
        self.assertIn("TESTDATA", text)
        self.assertIn("### Compact (uitgewerkt)", text)
        self.assertIn("90.000 m²", text)
        self.assertIn("nog niet gekoppeld", text)

    def test_cli_writes_inside_project_only(self):
        data = Path(self.temp.name).relative_to(ROOT)
        self.workflow.run()
        self.store.close()
        self.assertEqual(main(["--data", str(data), "landschapstoets", TID, "--uit", str(data / "uit")]), 0)
        self.assertEqual(len(list((Path(self.temp.name) / "uit").glob("landschapstoets-*"))), 2)
        self.assertEqual(main(["--data", str(data), "landschapstoets", TID, "--uit", "../buiten"]), 2)
        self.store = Store(self.temp.name)


if __name__ == "__main__":
    unittest.main()
