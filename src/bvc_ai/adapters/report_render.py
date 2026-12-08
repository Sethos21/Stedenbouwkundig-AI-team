"""Weergave van het A01-eindrapport als Markdown, HTML (printbaar naar PDF) en Word (.docx).

Alleen standaardbibliotheek. Renderers lezen het rapportmodel en veranderen niets.
"""
import html
import io
import zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape

STATUS_TEXT = {"COMPLEET": "compleet", "ONVOLLEDIG": "onvolledig", "NIET_ONDERZOCHT": "nog niet onderzocht"}
KIND_COLOURS = {
    "BRONFEIT": "#1d6b3a", "AFLEIDING": "#245d8f", "AANNAME": "#7a5a00", "RANDVOORWAARDE": "#6b1d1d",
    "STUREND": "#4b4b8f", "ONZEKER": "#8a4b00", "RISICO": "#a11d1d", "ONDERZOEKSVRAAG": "#8a1d6b",
    "OORDEEL": "#3d3d3d",
}
LAYER_COLOURS = {
    "PROJECT_BOUNDARY": ("none", "#222"), "EXISTING_FEATURE": ("#9cc9e8", "#2a6f9e"),
    "SOURCE_ZONE": ("#f2d7d5", "#a11d1d"), "DEVELOPMENT_FIELD": ("#f3c77c", "#8a5a00"),
    "LANDSCAPE_STRUCTURE": ("#a8d5a2", "#1d6b3a"), "PROPOSED_ACCESS": ("#d0d0d0", "#555"),
    "CENTRAL_PLACE": ("#e3c9ef", "#6b2d8f"),
}


def _datum(value):
    try:
        moment = datetime.fromisoformat(value).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return str(value)
    return moment.strftime("%d-%m-%Y %H:%M UTC")


def _title(report):
    return f"Stedenbouwkundige verkenning — {report['project_id']}"


def _meta_lines(report):
    return [
        ("Project", report["project_id"]),
        ("Status", report["workflow_state_text"]),
        ("Gegevensstatus", "TESTDATA (synthetisch, geen echte locatie)" if report["is_testdata"] else report["source_status"]),
        ("Gemaakt op", _datum(report["generated_at"])),
        ("Rapportversie", report["report_version"]),
        ("Vingerafdruk", report["fingerprint"][:16]),
    ]


def _summary_lines(report):
    s = report["summary"]
    f = s["open_findings"]
    return [
        f"Oordeel gemeentelijke reviewer (A07): {s['a07_verdict_text']}.",
        f"Open bevindingen: {f['CRITICAL']} kritiek, {f['MAJOR']} groot, {f['MINOR']} klein, {f['INFO']} info.",
        f"Openstaande onderzoeksvragen: {s['research_questions']}; onzekerheden: {s['uncertainties']}.",
        f"Ontwerprondes: {s['iterations']}; verouderde reviews: {s['stale_reviews']}.",
    ]


def _decision_lines(report):
    d = report["decision"]
    lines = [f"Stand: {d['status_text']}."]
    if d["question"]:
        lines.append(f"Voorgelegde vraag: {d['question']}")
    if d["variants"]:
        lines.append("Varianten ter keuze: " + ", ".join(d["variants"]) + ".")
    if d["human_approval"]:
        a = d["human_approval"]
        lines.append(f"Menselijk besluit: {a.get('decision')} door {a.get('human_actor')} op {a.get('timestamp')}.")
    else:
        lines.append("Er is nog geen menselijk besluit vastgelegd. Dit rapport is géén goedkeuring.")
    return lines


# Markdown ------------------------------------------------------------------------

def render_markdown(report):
    out = [f"# {_title(report)}", ""]
    if report["is_testdata"]:
        out += ["> **TESTDATA — niet geschikt voor gebruik richting gemeente.** "
                "Alle inhoud is synthetisch en dient alleen om de werking te tonen.", ""]
    out += [f"*{report['disclaimer']}*", ""]
    out += [f"| {k} | {v} |" if i else f"| {k} | {v} |\n|---|---|" for i, (k, v) in enumerate(_meta_lines(report))]
    out += ["", "## 1. Samenvatting", ""] + [f"- {line}" for line in _summary_lines(report)]
    out += ["", "| Hoofdstuk | Status |", "|---|---|"]
    out += [f"| {c['title']} | {STATUS_TEXT[c['status']]} |" for c in report["chapters"]]
    for number, chapter in enumerate(report["chapters"], 2):
        out += ["", f"## {number}. {chapter['title']}", "", chapter["intro"], ""]
        if chapter["status"] == "NIET_ONDERZOCHT":
            out += ["**Nog niet onderzocht.** Dit onderdeel volgt zodra de betreffende agent zijn werk heeft vastgelegd.", ""]
            continue
        if chapter["missing_steps"]:
            out += [f"*Onvolledig: nog geen uitkomst van {', '.join(chapter['missing_steps'])}.*", ""]
        if chapter.get("scenarios"):
            table = chapter.get("comparison") or []
            if table:
                out += ["**Kerncijfers (AFLEIDING uit aannames)**", "", "| " + " | ".join(table[0]) + " |",
                        "|" + "---|" * len(table[0])] + ["| " + " | ".join(row) + " |" for row in table[1:]] + [""]
            for scenario in chapter["scenarios"]:
                tag = " (uitgewerkt)" if scenario["integrated"] else ""
                out += [f"### Scenario {scenario['name']}{tag}", ""]
                if scenario.get("basis"):
                    out += [f"*Rekenbasis: {scenario['basis']}*", ""]
                out += [f"- **{i['kind']}** — {i['text']} `{i['ref']}`" for i in scenario["items"]]
                out.append("")
            if chapter.get("questions"):
                out += ["### Onderzoeksvragen bij de scenario's", ""]
                out += [f"- **{i['kind']}** — {i['text']}" for i in chapter["questions"]] + [""]
            continue
        if not chapter["items"]:
            out += ["Geen punten vastgelegd.", ""]
        out += [f"- **{i['kind']}** — {i['text']} `{i['ref']}`" for i in chapter["items"]]
    n = len(report["chapters"]) + 2
    out += ["", f"## {n}. Besluitvorming", ""] + [f"- {line}" for line in _decision_lines(report)]
    out += ["", f"## {n + 1}. Verantwoording", "", "Betekenis van de labels:", ""]
    out += [f"- **{k}**: {v}" for k, v in report["kinds"].items()]
    acc = report["accountability"]
    out += ["", f"Gebruikte revisies ({len(acc['active_revisions'])}), auditgebeurtenissen: {acc['audit_event_count']}.", ""]
    out += [f"- {step}: `{rev}`" for step, rev in acc["active_revisions"].items()]
    out.append("")
    return "\n".join(out)


# HTML ----------------------------------------------------------------------------

def _svg(layers):
    if not layers:
        return ""
    xs = [p[0] for layer in layers for p in layer["coordinates"]]
    ys = [p[1] for layer in layers for p in layer["coordinates"]]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    w, h = (maxx - minx) or 1, (maxy - miny) or 1
    scale = 460 / max(w, h)
    shapes, legend = [], []
    order = sorted(layers, key=lambda layer: layer["object_type"] != "PROJECT_BOUNDARY")
    for layer in order:
        fill, stroke = LAYER_COLOURS.get(layer["object_type"], ("#eee", "#666"))
        points = " ".join(f"{20 + (x - minx) * scale:.1f},{20 + (maxy - y) * scale:.1f}" for x, y in layer["coordinates"])
        dash = ' stroke-dasharray="6 3"' if layer["status"] == "PROPOSED" else ""
        shapes.append(f'<polygon points="{points}" fill="{fill}" fill-opacity="0.7" stroke="{stroke}" stroke-width="2"{dash}>'
                      f'<title>{html.escape(layer["label"])}</title></polygon>')
        legend.append(f'<li><span class="swatch" style="background:{fill};border-color:{stroke}"></span>'
                      f'{html.escape(layer["label"])} <small>({"voorstel" if layer["status"] == "PROPOSED" else "bestaand"})</small></li>')
    size = 40 + max(w, h) * scale
    crs = html.escape(layers[0].get("crs") or "onbekend")
    return (f'<figure><svg viewBox="0 0 {size:.0f} {size:.0f}" width="100%" style="max-width:520px" role="img" '
            f'aria-label="Kaartschets">{"".join(shapes)}</svg><figcaption>Kaartschets (schematisch, coördinatenstelsel: {crs}). '
            f'Gestippeld = voorstel.</figcaption><ul class="legend">{"".join(legend)}</ul></figure>')


def _html_items(items):
    if not items:
        return "<p>Geen punten vastgelegd.</p>"
    rows = "".join(
        f'<tr><td><span class="kind" style="background:{KIND_COLOURS[i["kind"]]}">{i["kind"]}</span></td>'
        f'<td>{html.escape(i["text"])}</td><td class="ref">{html.escape(i["ref"])}</td></tr>' for i in items)
    return f'<table class="items"><thead><tr><th>Soort</th><th>Inhoud</th><th>Herkomst</th></tr></thead><tbody>{rows}</tbody></table>'


CSS = """
body{font-family:Calibri,Arial,sans-serif;color:#1f1f1f;max-width:900px;margin:2rem auto;padding:0 1rem;line-height:1.45}
h1{font-size:1.7rem;border-bottom:3px solid #245d8f;padding-bottom:.3rem}h2{color:#245d8f;margin-top:2rem;border-bottom:1px solid #ccd}
.banner{background:#a11d1d;color:#fff;padding:.7rem 1rem;font-weight:bold;border-radius:4px}
.disclaimer{font-style:italic;color:#555}table{border-collapse:collapse;width:100%;margin:.5rem 0}
th,td{border:1px solid #d5d8de;padding:.35rem .5rem;text-align:left;vertical-align:top}th{background:#eef2f7}
.kind{color:#fff;font-size:.72rem;padding:.1rem .4rem;border-radius:3px;white-space:nowrap}
.ref{font-family:Consolas,monospace;font-size:.75rem;color:#666}.status-NIET_ONDERZOCHT{color:#8a4b00;font-weight:bold}
.legend{list-style:none;padding:0;font-size:.85rem}.swatch{display:inline-block;width:14px;height:14px;border:2px solid;margin-right:6px;vertical-align:middle}
figure{margin:1rem 0}figcaption{font-size:.85rem;color:#555}
@media print{body{margin:0;max-width:none}h2{page-break-after:avoid}table{page-break-inside:auto}tr{page-break-inside:avoid}}
"""


def render_html(report):
    e = html.escape
    parts = [f"<!DOCTYPE html><html lang=\"nl\"><head><meta charset=\"utf-8\"><title>{e(_title(report))}</title>",
             f"<style>{CSS}</style></head><body><h1>{e(_title(report))}</h1>"]
    if report["is_testdata"]:
        parts.append('<p class="banner">TESTDATA — niet geschikt voor gebruik richting gemeente. '
                     'Alle inhoud is synthetisch en dient alleen om de werking te tonen.</p>')
    parts.append(f'<p class="disclaimer">{e(report["disclaimer"])}</p><table>')
    parts += [f"<tr><th>{e(k)}</th><td>{e(str(v))}</td></tr>" for k, v in _meta_lines(report)]
    parts.append("</table><h2>1. Samenvatting</h2><ul>")
    parts += [f"<li>{e(line)}</li>" for line in _summary_lines(report)]
    parts.append("</ul><table><tr><th>Hoofdstuk</th><th>Status</th></tr>")
    parts += [f'<tr><td>{e(c["title"])}</td><td class="status-{c["status"]}">{STATUS_TEXT[c["status"]]}</td></tr>'
              for c in report["chapters"]]
    parts.append("</table>")
    for number, chapter in enumerate(report["chapters"], 2):
        parts.append(f"<h2>{number}. {e(chapter['title'])}</h2><p>{e(chapter['intro'])}</p>")
        if chapter["key"] == "locatie":
            parts.append(_svg(report["geometry"]))
        if chapter["status"] == "NIET_ONDERZOCHT":
            parts.append('<p class="status-NIET_ONDERZOCHT">Nog niet onderzocht. Dit onderdeel volgt zodra de betreffende agent zijn werk heeft vastgelegd.</p>')
            continue
        if chapter["missing_steps"]:
            parts.append(f"<p><em>Onvolledig: nog geen uitkomst van {e(', '.join(chapter['missing_steps']))}.</em></p>")
        if chapter.get("scenarios"):
            table = chapter.get("comparison") or []
            if table:
                head = "".join(f"<th>{e(c)}</th>" for c in table[0])
                body = "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in row) + "</tr>" for row in table[1:])
                parts.append(f'<p><strong>Kerncijfers (AFLEIDING uit aannames)</strong></p><table class="kerncijfers"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')
            for scenario in chapter["scenarios"]:
                tag = " (uitgewerkt)" if scenario["integrated"] else ""
                basis = f"<p><em>Rekenbasis: {e(scenario['basis'])}</em></p>" if scenario.get("basis") else ""
                parts.append(f"<h3>Scenario {e(scenario['name'])}{tag}</h3>{basis}{_html_items(scenario['items'])}")
            if chapter.get("questions"):
                parts.append(f"<h3>Onderzoeksvragen bij de scenario's</h3>{_html_items(chapter['questions'])}")
        else:
            parts.append(_html_items(chapter["items"]))
    n = len(report["chapters"]) + 2
    parts.append(f"<h2>{n}. Besluitvorming</h2><ul>")
    parts += [f"<li>{e(line)}</li>" for line in _decision_lines(report)]
    parts.append(f"</ul><h2>{n + 1}. Verantwoording</h2><p>Betekenis van de labels:</p><table>")
    parts += [f'<tr><td><span class="kind" style="background:{KIND_COLOURS[k]}">{k}</span></td><td>{e(v)}</td></tr>'
              for k, v in report["kinds"].items()]
    acc = report["accountability"]
    parts.append(f"</table><p>Gebruikte revisies ({len(acc['active_revisions'])}), auditgebeurtenissen: "
                 f"{acc['audit_event_count']}. Volledige vingerafdruk: <span class=\"ref\">{report['fingerprint']}</span></p><table>")
    parts += [f'<tr><td>{e(s)}</td><td class="ref">{e(r)}</td></tr>' for s, r in acc["active_revisions"].items()]
    parts.append("</table></body></html>")
    return "".join(parts)


# Word (.docx) --------------------------------------------------------------------

def _run(text, bold=False, italic=False, colour=None, size=None):
    props = "".join([
        "<w:b/>" if bold else "", "<w:i/>" if italic else "",
        f'<w:color w:val="{colour.lstrip("#")}"/>' if colour else "",
        f'<w:sz w:val="{size}"/>' if size else "",
    ])
    return f'<w:r>{f"<w:rPr>{props}</w:rPr>" if props else ""}<w:t xml:space="preserve">{xml_escape(text)}</w:t></w:r>'


def _p(runs, style=None, shading=None):
    ppr = ""
    if style or shading:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "") + \
              (f'<w:shd w:val="clear" w:color="auto" w:fill="{shading}"/>' if shading else "") + "</w:pPr>"
    return f"<w:p>{ppr}{''.join(runs) if isinstance(runs, list) else runs}</w:p>"


def _table(rows, header=True, widths=None):
    # widths in twips (A4 met marges: 9638 bruikbaar)
    widths = widths or [9638 // len(rows[0])] * len(rows[0])
    cells = []
    head_shading = '<w:shd w:val="clear" w:color="auto" w:fill="EEF2F7"/>'
    for index, row in enumerate(rows):
        shading = head_shading if header and index == 0 else ""
        tcs = "".join(
            f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shading}</w:tcPr>'
            f'{_p(cell if isinstance(cell, list) else [_run(str(cell), bold=header and index == 0)])}</w:tc>'
            for cell, width in zip(row, widths))
        cells.append(f"<w:tr>{tcs}</w:tr>")
    border = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="C8CCD4"/>'
    borders = "".join(border.format(b) for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
            f'<w:tblBorders>{borders}</w:tblBorders></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(cells)}</w:tbl>')


def _item_table(items):
    if not items:
        return _p([_run("Geen punten vastgelegd.")])
    rows = [["Soort", "Inhoud", "Herkomst"]]
    rows += [[[_run(i["kind"], bold=True, colour=KIND_COLOURS[i["kind"]])], i["text"],
              [_run(i["ref"], colour="#666666", size=16)]] for i in items]
    return _table(rows, widths=[2000, 5638, 2000])


def _document_xml(report):
    body = [_p([_run(_title(report))], "Title")]
    if report["is_testdata"]:
        body.append(_p([_run("TESTDATA — niet geschikt voor gebruik richting gemeente. Alle inhoud is synthetisch.",
                             bold=True, colour="#FFFFFF")], shading="A11D1D"))
    body.append(_p([_run(report["disclaimer"], italic=True, colour="#555555")]))
    body.append(_table([["Gegeven", "Waarde"]] + [[k, str(v)] for k, v in _meta_lines(report)]))
    body.append(_p([_run("1. Samenvatting")], "Heading1"))
    body += [_p([_run("• " + line)]) for line in _summary_lines(report)]
    body.append(_table([["Hoofdstuk", "Status"]] + [[c["title"], STATUS_TEXT[c["status"]]] for c in report["chapters"]]))
    for number, chapter in enumerate(report["chapters"], 2):
        body.append(_p([_run(f"{number}. {chapter['title']}")], "Heading1"))
        body.append(_p([_run(chapter["intro"])]))
        if chapter["status"] == "NIET_ONDERZOCHT":
            body.append(_p([_run("Nog niet onderzocht. Dit onderdeel volgt zodra de betreffende agent zijn werk heeft vastgelegd.",
                                 bold=True, colour="#8A4B00")]))
            continue
        if chapter["missing_steps"]:
            body.append(_p([_run("Onvolledig: nog geen uitkomst van " + ", ".join(chapter["missing_steps"]) + ".", italic=True)]))
        if chapter.get("scenarios"):
            table = chapter.get("comparison") or []
            if table:
                body.append(_p([_run("Kerncijfers (AFLEIDING uit aannames)", bold=True)]))
                first = 3638
                rest = (9638 - first) // (len(table[0]) - 1)
                body.append(_table(table, widths=[first] + [rest] * (len(table[0]) - 1)))
            for scenario in chapter["scenarios"]:
                tag = " (uitgewerkt)" if scenario["integrated"] else ""
                body.append(_p([_run(f"Scenario {scenario['name']}{tag}")], "Heading2"))
                if scenario.get("basis"):
                    body.append(_p([_run(f"Rekenbasis: {scenario['basis']}", italic=True)]))
                body.append(_item_table(scenario["items"]))
            if chapter.get("questions"):
                body.append(_p([_run("Onderzoeksvragen bij de scenario's")], "Heading2"))
                body.append(_item_table(chapter["questions"]))
        else:
            body.append(_item_table(chapter["items"]))
    n = len(report["chapters"]) + 2
    body.append(_p([_run(f"{n}. Besluitvorming")], "Heading1"))
    body += [_p([_run("• " + line)]) for line in _decision_lines(report)]
    body.append(_p([_run(f"{n + 1}. Verantwoording")], "Heading1"))
    body.append(_table([["Label", "Betekenis"]] + [[[_run(k, bold=True, colour=KIND_COLOURS[k])], v]
                                                   for k, v in report["kinds"].items()]))
    acc = report["accountability"]
    body.append(_p([_run(f"Gebruikte revisies ({len(acc['active_revisions'])}), auditgebeurtenissen: "
                         f"{acc['audit_event_count']}. Vingerafdruk: {report['fingerprint']}")]))
    body.append(_table([["Stap", "Revisie"]] + [[s, r] for s, r in acc["active_revisions"].items()]))
    body.append('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:body>{"".join(body)}</w:body></w:document>')


STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
          '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
          '<w:sz w:val="21"/><w:lang w:val="nl-NL"/></w:rPr></w:rPrDefault>'
          '<w:pPrDefault><w:pPr><w:spacing w:after="100" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
          '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>'
          '<w:pPr><w:spacing w:after="200"/></w:pPr><w:rPr><w:b/><w:color w:val="245D8F"/><w:sz w:val="40"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
          '<w:pPr><w:keepNext/><w:spacing w:before="360" w:after="120"/><w:outlineLvl w:val="0"/></w:pPr>'
          '<w:rPr><w:b/><w:color w:val="245D8F"/><w:sz w:val="30"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/>'
          '<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="1"/></w:pPr>'
          '<w:rPr><w:b/><w:sz w:val="25"/></w:rPr></w:style></w:styles>')
CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                 '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                 '</Types>')
ROOT_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
             '</Relationships>')
DOC_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>')


def render_docx(report):
    buffer = io.BytesIO()
    fixed = (1980, 1, 1, 0, 0, 0)  # vaste tijdstempel: zelfde rapport geeft dezelfde bytes
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", ROOT_RELS),
                              ("word/_rels/document.xml.rels", DOC_RELS), ("word/styles.xml", STYLES),
                              ("word/document.xml", _document_xml(report))):
            archive.writestr(zipfile.ZipInfo(name, fixed), content.encode("utf-8"))
    return buffer.getvalue()


RENDERERS = {"md": render_markdown, "html": render_html, "docx": render_docx}
