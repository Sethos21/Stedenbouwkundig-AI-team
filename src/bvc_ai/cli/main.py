import argparse
import json
import os
from pathlib import Path
from uuid import uuid4
from bvc_ai.infrastructure.store import Store
from bvc_ai.application.source_basis import SourceBasisService
from bvc_ai.application.spatial_context import SpatialContextService
from bvc_ai.application.workflow import Workflow
from bvc_ai.application.design_workflow import DesignWorkflow
from bvc_ai.application.final_report import FinalReportService
from bvc_ai.application.urban_scenarios import scenarios_from_input
from bvc_ai.adapters.report_render import RENDERERS
from bvc_ai.application.approval import HumanApprovalService, _HUMAN_CAPABILITY
from bvc_ai.agents.factory import create_provider
from bvc_ai.agents.openai_provider import DEFAULT_MODEL
from bvc_ai.agents.smoke import InventorySmokeProvider

PROJECT = Path(__file__).resolve().parents[3]

def write_final_report(store, task_id, out, formats):
    """Schrijft het eindrapport; leest alleen uit de Store."""
    chosen = [f.strip() for f in formats.split(",") if f.strip()]
    unknown = sorted(set(chosen) - set(RENDERERS))
    if not chosen or unknown:
        raise ValueError(f"Onbekend rapportformaat: {', '.join(unknown) or '(leeg)'}")
    target = (PROJECT / out).resolve()
    if not target.is_relative_to(PROJECT):
        raise ValueError("--uit moet binnen de projectmap liggen")
    report = FinalReportService(store).build(task_id)
    target.mkdir(parents=True, exist_ok=True)
    stem = f"eindrapport-{task_id}-{report['fingerprint'][:12]}"
    files = []
    for fmt in chosen:
        content = RENDERERS[fmt](report)
        path = target / f"{stem}.{fmt}"
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        files.append(str(path.relative_to(PROJECT)))
    return {"task_id": task_id, "fingerprint": report["fingerprint"], "source_status": report["source_status"],
            "workflow_state": report["workflow_state"], "chapters": report["summary"]["chapters_status"],
            "files": files}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bvc-ai")
    parser.add_argument("--data", default="runtime", help="Opslagmap binnen dit project")
    parser.add_argument("--provider", choices=["mock", "openai"], default="mock")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Model voor de OpenAI-provider")
    parser.add_argument("--timeout", type=float, default=30, help="OpenAI socket-timeout in seconden (maximaal 120)")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("name", choices=["gis-001", "design-test-001"])
    commands.add_parser("smoke", help="EÃ©n A02-call, mockreview, eigen opslagmap")
    commands.add_parser("tasks")
    basis = commands.add_parser("source-basis", help="Lees actueel gevalideerd A02-bronbeeld")
    basis.add_argument("task_id")
    basis.add_argument("--revision", help="Verwachte A02-revisie; weigert stale bronbeeld")
    spatial = commands.add_parser('spatial-context', help='Lees feitelijke A02 ruimtelijke basissituatie')
    spatial.add_argument('task_id')
    spatial.add_argument('--revision', help='Verwachte A02-revisie')
    report = commands.add_parser("design-report")
    report.add_argument("task_id")
    final = commands.add_parser("eindrapport", help="A01 Rapportmaker: eindrapport als Markdown, HTML en Word")
    final.add_argument("task_id")
    final.add_argument("--uit", default="runtime/rapporten", help="Uitvoermap binnen dit project")
    final.add_argument("--formaat", default="md,html,docx", help="Kommagescheiden: md, html, docx")
    scen = commands.add_parser("scenarios", help="A03: bereken max. twee scenario's uit een invoerbestand (alleen-lezen)")
    scen.add_argument("invoer", help="JSON-bestand binnen de projectmap")
    risk = commands.add_parser("accept-risk")
    risk.add_argument("task_id")
    risk.add_argument("finding_id")
    risk.add_argument("--actor", required=True)
    risk.add_argument("--reason", required=True)
    risk.add_argument("--idempotency-key")
    for name in ("status", "review", "audit", "resume"):
        sub = commands.add_parser(name)
        sub.add_argument("task_id")
    for name in ("approve", "reject"):
        sub = commands.add_parser(name)
        sub.add_argument("task_id")
        sub.add_argument("--actor", required=True)
        sub.add_argument("--reason", default="")
        sub.add_argument("--idempotency-key")
    args = parser.parse_args(argv)
    directory = (PROJECT / args.data).resolve()
    if not directory.is_relative_to(PROJECT):
        parser.error("--data moet binnen de projectmap liggen")
    if args.command == "smoke":
        # Every run has a separate task store, also when --data names a test directory.
        directory = (directory / "smoke" / uuid4().hex).resolve()
        if not directory.is_relative_to(PROJECT):
            parser.error("Smoke-opslag moet binnen de projectmap liggen")
        if args.provider == "openai" and not os.environ.get("OPENAI_API_KEY", "").strip():
            print(json.dumps({"status": "SKIPPED", "reason": "OPENAI_API_KEY ontbreekt; live call niet uitgevoerd."}))
            return 0
    if args.command == "scenarios":
        source = (PROJECT / args.invoer).resolve()
        if not source.is_relative_to(PROJECT):
            parser.error("Invoerbestand moet binnen de projectmap liggen")
        try:
            result = scenarios_from_input(json.loads(source.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False))
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    design_demo = args.command == "demo" and args.name == "design-test-001"
    if design_demo:
        if args.provider != "mock":
            parser.error("Milestone 2B gebruikt uitsluitend mock/TESTDATA")
        directory = directory / "milestone-2b"
    store = None
    try:
        provider = None
        if args.command in {"demo", "resume", "smoke"}:
            provider = create_provider(args.provider, model=args.model, timeout=args.timeout)
            if args.command == "smoke":
                provider = InventorySmokeProvider(provider)
        store = Store(directory)
        if design_demo:
            workflow = DesignWorkflow(store, provider, PROJECT)
            workflow.create()
            workflow.run()
            result = workflow.report("DESIGN-TEST-001")
        elif args.command in {"demo", "smoke"}:
            result = Workflow(store, provider, PROJECT).demo()
            if args.command == "smoke":
                result = {"data_directory": str(directory.relative_to(PROJECT)),
                          "inventory_provider": args.provider, "review_provider": "mock", "task": result}
        elif args.command == "resume":
            if store.get(args.task_id).get("workflow") == "ONTWERPLUS_2B":
                if args.provider != "mock":
                    raise ValueError("Ontwerplus gebruikt uitsluitend mock")
                result = DesignWorkflow(store, provider, PROJECT).run(args.task_id)
            else:
                result = Workflow(store, provider, PROJECT).run(args.task_id)
        elif args.command == "design-report":
            result = DesignWorkflow(store, None, PROJECT).report(args.task_id)
        elif args.command == "eindrapport":
            result = write_final_report(store, args.task_id, args.uit, args.formaat)
        elif args.command == "accept-risk":
            service = HumanApprovalService(store, capability=_HUMAN_CAPABILITY)
            service.decide(args.task_id, args.actor, "ACCEPTED_RISK", args.reason, finding_id=args.finding_id, idempotency_key=args.idempotency_key)
            result = store.get(args.task_id)
        elif args.command == 'spatial-context':
            result = SpatialContextService(store).build(args.task_id, expected_revision=args.revision)
        elif args.command == "source-basis":
            result = SourceBasisService(store).build(args.task_id, expected_revision=args.revision)
        elif args.command == "tasks":
            result = store.list()
        elif args.command == "audit":
            result = store.events(args.task_id)
        elif args.command == "review":
            result = store.get(args.task_id)["reviews"]
        elif args.command == "status":
            result = store.get(args.task_id)
        else:
            service = HumanApprovalService(store, capability=_HUMAN_CAPABILITY)
            service.decide(args.task_id, args.actor, "APPROVED" if args.command == "approve" else "REJECTED", args.reason, idempotency_key=args.idempotency_key)
            result = store.get(args.task_id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, PermissionError, KeyError) as exc:
        print(f"Fout: {exc}")
        return 2
    finally:
        if store is not None:
            store.export_audit()
            store.close()
