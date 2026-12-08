"""Markdown-weergave van de A04 Landschapstoets. Pure functie, geen I/O."""
from bvc_ai.application.landscape_check import KINDS, THEMES

KIND_LABEL = {"AFLEIDING": "Afleiding", "AANNAME": "Aanname", "AANDACHTSPUNT": "Aandachtspunt",
              "VRAAG": "Vraag", "ONBEKEND": "Onbekend"}
SEVERITY_LABEL = {"CRITICAL": "kritiek", "MAJOR": "groot", "MINOR": "klein"}


def _line(item):
    severity = f" ({SEVERITY_LABEL[item['severity']]})" if item.get("severity") in SEVERITY_LABEL else ""
    return f"- **{KIND_LABEL[item['kind']]}{severity}:** {item['text']} _[{item['ref']}]_"


def _by_theme(items):
    lines = []
    for theme, title in THEMES.items():
        selected = [i for i in items if i["theme"] == theme]
        if selected:
            lines += [f"**{title}**", ""] + [_line(i) for i in selected] + [""]
    return lines


def _area(value):
    if value is None:
        return "onbekend"
    return f"{value:,.0f} m²".replace(",", ".")


def render_markdown(check):
    lines = [f"# Landschapstoets (A04) — {check['project_id']}", ""]
    if check["is_testdata"]:
        lines += ["> **TESTDATA.** Synthetische gegevens; geen echte locatie.", ""]
    lines += [f"> {check['disclaimer']}", "",
              f"- Taak: {check['task_id']}",
              f"- Gemaakt: {check['generated_at']}",
              f"- Vingerafdruk: `{check['fingerprint'][:12]}`",
              f"- Plangebied: {_area(check['context']['plan_area_m2'])}", ""]
    counts = check["counts"]
    lines += ["## In het kort", "",
              f"{counts['AANDACHTSPUNT']} aandachtspunten, {counts['VRAAG']} vragen en "
              f"{counts['ONBEKEND']} ontbrekende gegevens over {len(check['scenarios'])} scenario's.", "",
              "| Soort | Betekenis |", "|---|---|"]
    lines += [f"| {KIND_LABEL[k]} | {v} |" for k, v in KINDS.items()] + [""]
    lines += ["## Vragen en aandachtspunten voor alle scenario's", ""] + _by_theme(check["general"])
    lines += ["## Per scenario", ""]
    for scenario in check["scenarios"]:
        lines += [f"### {scenario['name']}", "", f"_{scenario['strategy']}_", ""] + _by_theme(scenario["items"])
    lines += ["## Bronnen die de toets beter maken (nog niet gekoppeld)", "",
              "| Thema | Bron | Waarvoor |", "|---|---|---|"]
    lines += [f"| {THEMES[s['theme']]} | {s['source']} | {s['purpose']} |" for s in check["source_needs"]] + [""]
    earlier = [e for e in check["earlier_a04"] if e["step"] != "open_findings"]
    findings = next(e["findings"] for e in check["earlier_a04"] if e["step"] == "open_findings")
    if earlier or findings:
        lines += ["## Eerdere A04-uitkomsten in de workflow", ""]
        for e in earlier:
            verdict = f" Oordeel: {e['verdict']}. {e['rationale']}" if e["verdict"] else ""
            lines.append(f"- {e['step']} ({e['revision_id']}): {e['summary']}{verdict}")
        for f in findings:
            lines.append(f"- Open bevinding {f['finding_id']} ({f['severity']}, {f['status']}): {f['description']}")
        lines.append("")
    return "\n".join(lines)
