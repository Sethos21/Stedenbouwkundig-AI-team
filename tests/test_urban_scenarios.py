"""A03 Stedenbouwkundige: rekenkern, workflowgrenzen en hoofdstuk 5 van het eindrapport."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from bvc_ai.adapters.report_render import render_docx, render_html, render_markdown
from bvc_ai.agents.provider import DeterministicTestProvider
from bvc_ai.application.design_workflow import DesignWorkflow
from bvc_ai.application.final_report import FinalReportService
from bvc_ai.application.urban_scenarios import scenario_overview, scenarios_from_input
from bvc_ai.cli.main import main
from bvc_ai.domain.scenarios import calculate_scenario, comparison
from bvc_ai.infrastructure.store import Store

ROOT = Path(__file__).resolve().parents[1]
TID = "DESIGN-TEST-001"
SITE = [[0, 0], [200, 0], [200, 100], [0, 100]]
ASSUME = dict(bebouwingspercentage=50, bouwlagen=3, gbo_per_woning_m2=100, parkeernorm_per_woning=1.5, m2_per_parkeerplaats=25)


def field(fid, x0, y0, x1, y1, density=40):
    return dict(id=fid, coordinates=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]], density_per_ha=density)


class ScenarioCalculationTests(unittest.TestCase):
    def calc(self, fields, assumptions=ASSUME, exclusions=()):
        return calculate_scenario(name="T", strategy="test", plangebied=SITE, bouwvelden=fields,
                                  assumptions=assumptions, exclusions=exclusions)

    def test_areas_and_programme_are_derived_from_geometry_and_assumptions(self):
        result = self.calc([field("a", 0, 0, 100, 100)])
        k = result["key_figures"]
        self.assertEqual(k["plangebied_m2"], 20000)
        self.assertEqual(k["bouwveld_m2"], 10000)
        self.assertEqual(k["openbaar_m2"], 10000)
        self.assertEqual(k["woningen"], 40)                # 1 ha x 40
        self.assertEqual(k["footprint_m2"], 5000)           # 50%
        self.assertEqual(k["bvo_m2"], 15000)                # x 3 lagen
        self.assertAlmostEqual(k["fsi"], 0.75)
        self.assertAlmostEqual(k["gsi"], 0.5)
        self.assertEqual(k["parkeerplaatsen"], 60)
        self.assertEqual(k["parkeer_m2"], 1500)
        self.assertEqual({l["kind"] for l in result["assumptions"]}, {"AANNAME"})
        self.assertEqual({l["kind"] for l in result["results"]}, {"AFLEIDING"})
        self.assertTrue(all(l["basis"] for l in result["results"]))
        self.assertEqual(result["risks"], [])

    def test_outside_overlap_and_exclusion_are_risks_and_not_counted(self):
        fields = [field("a", 150, 0, 250, 100), field("b", 100, 0, 180, 100)]
        water = dict(id="w", label="Watergang", coordinates=[[100, 0], [110, 0], [110, 100], [100, 100]])
        result = self.calc(fields, exclusions=[water])
        self.assertEqual(result["key_figures"]["bouwveld_m2"], 10000)  # x 100..200 binnen plangebied
        self.assertEqual(result["key_figures"]["woningen"], 40)
        text = " ".join(r["text"] for r in result["risks"])
        self.assertIn("buiten het plangebied", text)
        self.assertIn("overlappen", text)
        self.assertIn("Watergang", text)

    def test_programme_that_does_not_fit_and_parking_pressure_are_flagged(self):
        tight = dict(ASSUME, bouwlagen=1, bebouwingspercentage=20, gbo_per_woning_m2=150, parkeernorm_per_woning=4)
        result = self.calc([field("a", 0, 0, 180, 100, density=100)], tight)
        text = " ".join(r["text"] for r in result["risks"])
        self.assertIn("past niet in het bouwvolume", text)
        self.assertIn("Parkeren", text)

    def test_invalid_assumptions_and_geometry_fail_closed(self):
        for bad in (dict(ASSUME, bouwlagen=0), dict(ASSUME, bouwlagen=2.5), dict(ASSUME, extra=1),
                    {k: v for k, v in ASSUME.items() if k != "bouwlagen"}, dict(ASSUME, parkeernorm_per_woning=float("nan"))):
            with self.assertRaises(ValueError):
                self.calc([field("a", 0, 0, 10, 10)], bad)
        with self.assertRaises(ValueError):
            self.calc([field("a", 0, 0, 10, 10, density=0)])
        with self.assertRaises(ValueError):
            self.calc([dict(id="x", coordinates=[[0, 0], [10, 10], [10, 0], [0, 10]], density_per_ha=40)])
        with self.assertRaises(ValueError):
            self.calc([])

    def test_comparison_is_limited_to_two_scenarios(self):
        one = self.calc([field("a", 0, 0, 100, 100)])
        self.assertEqual(comparison([one, one])[0], ["Kerncijfer", "T", "T"])
        with self.assertRaises(ValueError):
            comparison([one, one, one])


class ScenarioInputTests(unittest.TestCase):
    def example(self):
        return json.loads((ROOT / "examples/a03-scenario-invoer-TESTDATA.json").read_text(encoding="utf-8"))

    def test_example_input(self):
        result = scenarios_from_input(self.example())
        self.assertEqual(result["source_status"], "TESTDATA")
        self.assertEqual([s["name"] for s in result["scenarios"]], ["Grondgebonden", "Gestapeld"])
        self.assertEqual(result["scenarios"][1]["key_figures"]["woningen"], 84)  # 0,7 ha x 120

    def test_input_rules(self):
        data = self.example()
        for mutate in (lambda d: d.update(source_status="BAG"), lambda d: d["scenarios"].append(deepcopy(d["scenarios"][0])),
                       lambda d: d["scenarios"].clear(), lambda d: d.update(extra=1),
                       lambda d: d["scenarios"][1].update(name=d["scenarios"][0]["name"])):
            bad = deepcopy(data)
            mutate(bad)
            with self.assertRaises(ValueError):
                scenarios_from_input(bad)


class WorkflowScenarioTests(unittest.TestCase):
    def setUp(self):
        directory = ROOT / ".tools/test-runs"
        directory.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.store = Store(self.temp.name)
        self.workflow = DesignWorkflow(self.store, DeterministicTestProvider(), ROOT)
        self.workflow.create()

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def provider_with(self, change):
        class Changed(DeterministicTestProvider):
            def design_step(self, step, context, inputs):
                proposal = super().design_step(step, context, inputs)
                if step == "A03_HYPOTHESIS":
                    change(proposal)
                return proposal
        return Changed()

    def run_to_hypothesis(self, provider):
        workflow = DesignWorkflow(self.store, provider, ROOT)
        for step in ("A01_START", "A02", "A06", "A08_GATE"):
            workflow.step(TID, step, f"k-{step}")
        return lambda: workflow.step(TID, "A03_HYPOTHESIS", "k-hyp")

    def test_more_than_two_scenarios_rejected_without_mutation(self):
        def third(p):
            p["variants"].append(dict(deepcopy(p["variants"][0]), name="Derde"))
        step = self.run_to_hypothesis(self.provider_with(third))
        before = self.store.get(TID)
        with self.assertRaisesRegex(ValueError, "Maximaal twee"):
            step()
        self.assertEqual(self.store.get(TID)["outputs"], before["outputs"])

    def test_missing_or_invalid_assumptions_rejected(self):
        for change in (lambda p: p["variants"][0].pop("assumptions"),
                       lambda p: p["variants"][0]["assumptions"].update(bouwlagen=99)):
            store_before = self.store.get(TID)
            with self.assertRaises(ValueError):
                self.run_to_hypothesis(self.provider_with(change))()
            self.assertNotIn("A03_HYPOTHESIS", self.store.get(TID)["active_revisions"])
            self.assertEqual(store_before["task_id"], TID)

    def test_overview_follows_integration_and_is_read_only(self):
        self.assertIsNone(scenario_overview(self.store.get(TID)))
        self.workflow.run()
        task = self.store.get(TID)
        events = len(self.store.events(TID))
        overview = scenario_overview(task)
        self.assertEqual(self.store.get(TID), task)
        self.assertEqual(len(self.store.events(TID)), events)
        compact, linear = overview["scenarios"]
        self.assertTrue(compact["integrated"])
        self.assertEqual(compact["calculation"]["bouwveld_ids"], ["A03_INTEGRATION/v1/integrated"])
        self.assertEqual(linear["calculation"]["key_figures"]["bouwveld_m2"], 14000)
        self.assertEqual(linear["calculation"]["key_figures"]["woningen"], 35)
        self.assertEqual(overview["comparison"][0], ["Kerncijfer", "Compact", "Lineair"])

    def test_chapter_five_in_all_formats(self):
        self.workflow.run()
        report = FinalReportService(self.store).build(TID)
        chapter = next(c for c in report["chapters"] if c["key"] == "scenarios")
        self.assertEqual(chapter["status"], "COMPLEET")
        self.assertEqual(len(chapter["scenarios"]), 2)
        self.assertTrue(chapter["questions"])
        self.assertIn("Kerncijfers", render_markdown(report))
        self.assertIn('class="kerncijfers"', render_html(report))
        import io, zipfile
        document = zipfile.ZipFile(io.BytesIO(render_docx(report))).read("word/document.xml").decode("utf-8")
        self.assertIn("Kerncijfers", document)
        self.assertIn("23.800", document)

    def test_cli_scenarios_command(self):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["scenarios", "examples/a03-scenario-invoer-TESTDATA.json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["source_status"], "TESTDATA")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["scenarios", "README.md"]), 2)
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                main(["scenarios", "../buiten.json"])


if __name__ == "__main__":
    unittest.main()
