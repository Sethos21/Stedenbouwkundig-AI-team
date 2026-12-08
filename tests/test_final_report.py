import io
import json
import tempfile
import unittest
import unittest.mock
import zipfile
from pathlib import Path
from xml.dom import minidom

from bvc_ai.adapters.report_render import render_docx, render_html, render_markdown
from bvc_ai.agents.provider import DeterministicTestProvider
from bvc_ai.application.design_workflow import DesignWorkflow
from bvc_ai.application.final_report import KINDS, FinalReportService
from bvc_ai.application.workflow import Workflow
from bvc_ai.cli.main import main
from bvc_ai.domain.design import STEPS
from bvc_ai.infrastructure.store import Store

ROOT = Path(__file__).resolve().parents[1]
TID = "DESIGN-TEST-001"
FIXED = "2026-12-08T12:00:00+00:00"


class FinalReportTests(unittest.TestCase):
    def setUp(self):
        directory = ROOT / ".tools/test-runs"
        directory.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.store = Store(self.temp.name)
        self.workflow = DesignWorkflow(self.store, DeterministicTestProvider(), ROOT)
        self.workflow.create()
        self.service = FinalReportService(self.store)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def run_through(self, end):
        for index, step in enumerate(STEPS):
            self.workflow.step(TID, step, f"t-{index}")
            if step == end:
                return

    def chapter(self, report, key):
        return next(c for c in report["chapters"] if c["key"] == key)

    def test_full_run_report_is_complete_and_testdata_marked(self):
        self.workflow.run()
        report = self.service.build(TID, generated_at=FIXED)
        self.assertTrue(report["is_testdata"])
        self.assertEqual(report["workflow_state"], "AWAITING_HUMAN_APPROVAL")
        self.assertTrue(all(c["status"] == "COMPLEET" for c in report["chapters"]))
        self.assertEqual(report["summary"]["a07_verdict"], "PASS_WITH_FINDINGS")
        self.assertIsNone(report["decision"]["human_approval"])
        self.assertEqual(report["decision"]["variants"], ["Compact", "Lineair"])
        for chapter in report["chapters"]:
            for item in chapter["items"]:
                self.assertIn(item["kind"], KINDS)
                self.assertTrue(item["ref"])

    def test_report_is_read_only(self):
        self.workflow.run()
        before_task, before_events = self.store.get(TID), self.store.events(TID)
        self.service.build(TID)
        self.assertEqual(self.store.get(TID), before_task)
        self.assertEqual(self.store.events(TID), before_events)

    def test_report_is_reproducible(self):
        self.workflow.run()
        first = self.service.build(TID, generated_at=FIXED)
        second = self.service.build(TID, generated_at=FIXED)
        self.assertEqual(first, second)
        self.assertEqual(render_docx(first), render_docx(second))

    def test_partial_run_marks_missing_chapters(self):
        self.run_through("A06")
        report = self.service.build(TID, generated_at=FIXED)
        self.assertEqual(self.chapter(report, "locatie")["status"], "COMPLEET")
        self.assertEqual(self.chapter(report, "planologie")["status"], "COMPLEET")
        self.assertEqual(self.chapter(report, "themas")["status"], "NIET_ONDERZOCHT")
        self.assertEqual(self.chapter(report, "scenarios")["status"], "NIET_ONDERZOCHT")
        self.assertEqual(self.chapter(report, "toetsing")["status"], "NIET_ONDERZOCHT")
        self.assertIsNone(report["summary"]["a07_verdict"])
        self.assertIn("Nog niet onderzocht", render_markdown(report))
        self.assertIn("nog geen menselijk besluit", render_markdown(report))

    def test_assumptions_and_derivations_are_separated(self):
        self.workflow.run()
        scenarios = self.chapter(self.service.build(TID), "scenarios")["scenarios"]
        compact = next(s for s in scenarios if s["name"] == "Compact")
        kinds = {i["text"]: i["kind"] for i in compact["items"]}
        self.assertEqual(kinds["Netto woningdichtheid bouwveld: 40 woningen/ha (aanname per bouwveld)"], "AANNAME")
        self.assertEqual(kinds["Parkeernorm: 1,5 pp/woning (aanname scenario)"], "AANNAME")
        self.assertIn("AFLEIDING", {i["kind"] for i in compact["items"] if i["text"].startswith("Woningen")})
        self.assertTrue(compact["integrated"])
        # Uitgewerkte compacte variant: 170 x 140 m = 23.800 m2 x 40 won/ha = 95 woningen.
        self.assertEqual(compact["key_figures"]["bouwveld_m2"], 23800)
        self.assertEqual(compact["key_figures"]["woningen"], 95)

    def test_planning_conditions_keep_classification(self):
        self.workflow.run()
        kinds = {i["kind"] for i in self.chapter(self.service.build(TID), "planologie")["items"]}
        self.assertEqual(kinds, {"RANDVOORWAARDE", "STUREND", "ONZEKER"})

    def test_open_major_findings_appear_in_risks(self):
        self.workflow.run()
        report = self.service.build(TID)
        risks = self.chapter(report, "risicos")["items"]
        self.assertEqual(report["summary"]["open_findings"]["MAJOR"], 2)
        self.assertEqual(sum(i.get("severity") == "MAJOR" for i in risks), 2)

    def test_stale_revisions_are_not_reported(self):
        self.workflow.run()
        task = self.store.get(TID)
        report = self.service.build(TID)
        used = set(report["accountability"]["active_revisions"].values())
        self.assertFalse(used & set(task["stale_revisions"]))

    def test_legacy_workflow_is_refused(self):
        Workflow(self.store, DeterministicTestProvider(), ROOT).demo()
        with self.assertRaises(ValueError):
            self.service.build("GIS-001")

    def test_renderers_produce_valid_documents(self):
        self.workflow.run()
        report = self.service.build(TID, generated_at=FIXED)
        markdown, page = render_markdown(report), render_html(report)
        self.assertIn("TESTDATA", markdown)
        self.assertIn("## 2. Locatie en bronnen", markdown)
        self.assertIn("<svg", page)
        self.assertIn("08-12-2026 12:00 UTC", page)
        with zipfile.ZipFile(io.BytesIO(render_docx(report))) as archive:
            self.assertIn("[Content_Types].xml", archive.namelist())
            document = archive.read("word/document.xml").decode("utf-8")
            minidom.parseString(document)
            minidom.parseString(archive.read("word/styles.xml"))
        self.assertIn("Stedenbouwkundige verkenning", document)

    def test_html_escapes_content(self):
        self.workflow.run()
        report = self.service.build(TID)
        report["chapters"][0]["items"][0]["text"] = "<script>alert(1)</script>"
        self.assertNotIn("<script>", render_html(report))


class FinalReportCliTests(unittest.TestCase):
    def setUp(self):
        directory = ROOT / ".tools/test-runs"
        directory.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.data = Path(self.temp.name).relative_to(ROOT)

    def tearDown(self):
        self.temp.cleanup()

    def demo(self):
        with unittest.mock.patch("builtins.print"):
            self.assertEqual(main(["--data", str(self.data), "demo", "design-test-001"]), 0)

    def test_cli_writes_reports_inside_project(self):
        self.demo()
        out = self.data / "rapporten"
        with unittest.mock.patch("builtins.print") as printed:
            code = main(["--data", str(self.data / "milestone-2b"), "eindrapport", TID, "--uit", str(out)])
        self.assertEqual(code, 0)
        result = json.loads(printed.call_args[0][0])
        self.assertEqual(len(result["files"]), 3)
        for name in result["files"]:
            self.assertTrue((ROOT / name).is_file())

    def test_cli_refuses_output_outside_project(self):
        self.demo()
        with unittest.mock.patch("builtins.print"):
            code = main(["--data", str(self.data / "milestone-2b"), "eindrapport", TID, "--uit", "../buiten"])
        self.assertEqual(code, 2)

    def test_cli_refuses_unknown_format(self):
        self.demo()
        with unittest.mock.patch("builtins.print"):
            code = main(["--data", str(self.data / "milestone-2b"), "eindrapport", TID, "--formaat", "pdf"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
