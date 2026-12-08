"""A01 Rapportmaker: read-only eindrapport uit een Ontwerplus-taak.

De rapportmaker verzint niets. Hij ordent uitsluitend wat actuele (niet-stale)
agentrevisies hebben vastgelegd en labelt ieder punt als bronfeit, afleiding,
aanname, randvoorwaarde, onzekerheid, risico, onderzoeksvraag of oordeel.
Ontbrekende stappen worden zichtbaar als "nog niet onderzocht". Het rapport
schrijft niets naar de Store, wijzigt geen status en verleent geen Human Approval.
"""
import hashlib
import json
from copy import deepcopy

from bvc_ai.domain.design import ENV_THEMES, ROLES, current_output, decision_variants, open_findings
from bvc_ai.domain.models import now

REPORT_VERSION = "A01-EINDRAPPORT-1"

ROLE_NAMES = {
    "A01": "Regisseur", "A02": "GIS & Brondata", "A03": "Stedenbouwkundige",
    "A04": "Landschapsarchitect", "A05": "Mobiliteitsontwerper", "A06": "Planoloog & Beleid",
    "A07": "Gemeentelijke Reviewer", "A08": "Omgevingsthema's",
}

# Vaste betekenis per soort; de rapportlezer ziet altijd wat voor uitspraak iets is.
KINDS = {
    "BRONFEIT": "Vastgesteld in een bron (met bronverwijzing)",
    "AFLEIDING": "Berekend of afgeleid uit bronnen en aannames",
    "AANNAME": "Uitgangspunt dat nog niet is bevestigd",
    "RANDVOORWAARDE": "Harde voorwaarde waaraan een plan moet voldoen",
    "STUREND": "Sturend uitgangspunt, geen harde eis",
    "ONZEKER": "Onbekend of onvoldoende onderbouwd",
    "RISICO": "Mogelijk knelpunt dat nader onderzoek vraagt",
    "ONDERZOEKSVRAAG": "Formeel onderzoek is nog nodig",
    "OORDEEL": "Oordeel van een reviewende rol (geen besluit)",
}
CLASSIFICATION_KIND = {
    "HARD_CONSTRAINT": "RANDVOORWAARDE", "STEERING": "STUREND", "UNCERTAIN": "ONZEKER",
    "RESEARCH_REQUIRED": "ONDERZOEKSVRAAG", "ENVIRONMENTAL_RISK": "RISICO",
}
VERDICT_TEXT = {
    "PASS": "voldoende", "PASS_WITH_FINDINGS": "voldoende met aandachtspunten",
    "REVISE": "herzien nodig", "BLOCKED": "geblokkeerd",
}
STATE_TEXT = {
    "AWAITING_HUMAN_APPROVAL": "Wacht op uw besluit",
    "REQUIRES_HUMAN_DECISION": "Menselijke keuze nodig (iteratiegrens bereikt)",
    "APPROVED": "Door mens goedgekeurd", "REJECTED": "Door mens afgewezen",
    "BLOCKED": "Geblokkeerd door review", "A03_INTEGRATION": "Ontwerp wordt herzien",
    "READY": "In uitvoering",
}
FINDING_STATUS_SUFFIX = {"RESOLVED": " (opgelost)", "ACCEPTED_RISK": " (risico bewust geaccepteerd door mens)",
                         "UNRESOLVED": " (nog niet opgelost)", "BLOCKED": " (blokkeert)"}
SEVERITY_ORDER = ("CRITICAL", "MAJOR", "MINOR", "INFO")
SEVERITY_TEXT = {"CRITICAL": "kritiek", "MAJOR": "groot", "MINOR": "klein", "INFO": "info"}


def _nl(number, decimals):
    """Nederlandse getalnotatie: 41.800 en 4,18."""
    return f"{number:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _output(task, step):
    try:
        return current_output(task, step)
    except ValueError:
        return None


def _item(kind, text, ref, **extra):
    if kind not in KINDS:
        raise ValueError(f"Onbekende rapportsoort: {kind}")
    return dict(kind=kind, text=text, ref=ref, **extra)


def _chapter(key, title, intro, steps, items, task, *, extra=None):
    missing = [s for s in steps if _output(task, s) is None]
    status = "COMPLEET" if not missing else "ONVOLLEDIG" if len(missing) < len(steps) else "NIET_ONDERZOCHT"
    chapter = dict(key=key, title=title, intro=intro, status=status, missing_steps=missing, items=items)
    if extra:
        chapter.update(extra)
    return chapter


def _condition_items(output):
    return [_item(CLASSIFICATION_KIND.get(c["classification"], "ONZEKER"),
                  f"{c['theme']}: {c['description']}", output["revision_id"])
            for c in output["output"]["conditions"]]


def _finding_items(task, output):
    items = []
    for finding in task["findings"]:
        if finding["revision_id"] != output["revision_id"]:
            continue
        items.append(_item(CLASSIFICATION_KIND.get(finding["classification"], "ONZEKER"),
                           f"{finding['description']}. Ruimtelijk gevolg: {finding['spatial_effect']}"
                           f"{FINDING_STATUS_SUFFIX.get(finding['status'], '')}",
                           finding["finding_id"], severity=finding["severity"], status=finding["status"]))
    return items


def _review_items(task, output):
    review = output["output"].get("review")
    if not review:
        return []
    return [_item("OORDEEL", f"{ROLE_NAMES[output['agent_id']]}: {VERDICT_TEXT.get(review['verdict'], review['verdict'])}. "
                  f"{review['rationale']}", output["revision_id"], verdict=review["verdict"],
                  reviewed_revision=review["revision_id"])]


def _objects(task, revision):
    return [o for o in task["objects"] if o["revision_id"] == revision]


def _fingerprint(task):
    active = {s: r for s, r in sorted(task["active_revisions"].items())}
    used = [o for o in task["outputs"] if o["revision_id"] in active.values()]
    body = json.dumps({"active": active, "outputs": used, "findings": task["findings"],
                       "decisions": task["human_decisions"], "approval": task["human_approval"],
                       "version": REPORT_VERSION}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


class FinalReportService:
    """A01 Rapportmaker. Alleen-lezen: geen Store-writes, geen statuswijziging."""

    def __init__(self, store):
        self.__store = store

    def build(self, task_id, *, generated_at=None):
        task = deepcopy(self.__store.get(task_id))
        if task.get("workflow") != "ONTWERPLUS_2B":
            raise ValueError("Eindrapport vereist een Ontwerplus-taak (bijvoorbeeld DESIGN-TEST-001)")
        audit_count = len(self.__store.events(task_id))
        source_status = task.get("source_status", "ONBEKEND")
        chapters = [
            self._location(task), self._planning(task), self._themes(task), self._scenarios(task),
            self._landscape_mobility(task), self._reviews(task), self._risks(task),
        ]
        summary = self._summary(task, chapters)
        decision = self._decision(task)
        return dict(
            report_version=REPORT_VERSION, task_id=task_id, project_id=task["project_id"],
            generated_at=generated_at or now(), fingerprint=_fingerprint(task),
            source_status=source_status, is_testdata=source_status == "TESTDATA",
            workflow_state=task["status"], workflow_state_text=STATE_TEXT.get(task["status"], task["status"]),
            disclaimer=("Indicatieve verkenning. Geen vergunningadvies, juridische toets of besluit. "
                        "Alleen een mens kan via de HumanApprovalService een besluit vastleggen."),
            kinds=KINDS, summary=summary, chapters=chapters, decision=decision,
            accountability=self._accountability(task, audit_count),
            geometry=self._geometry(task),
        )

    # Hoofdstukken -----------------------------------------------------------------

    def _location(self, task):
        output = _output(task, "A02")
        items = []
        if output:
            for obj in _objects(task, output["revision_id"]):
                kind = "BRONFEIT" if obj["geometry_status"] == "EXISTING_VALIDATED" else "ONZEKER"
                bronnen = ", ".join(obj["source_basis"]) or "geen bronverwijzing"
                items.append(_item(kind, f"{obj['properties'].get('description', obj['object_type'])} "
                                         f"(bron: {bronnen}; bronstatus {obj['source_status']})", obj["object_id"]))
            items += _finding_items(task, output) + _condition_items(output)
        return _chapter("locatie", "Locatie en bronnen",
                        "Wat er nu op en rond de locatie ligt, volgens de geregistreerde bronnen (A02).",
                        ["A02"], items, task)

    def _planning(self, task):
        output = _output(task, "A06")
        items = (_condition_items(output) + _finding_items(task, output)) if output else []
        return _chapter("planologie", "Planologische kaders",
                        "Randvoorwaarden en uitgangspunten uit omgevingsplan en beleid (A06).",
                        ["A06"], items, task)

    def _themes(self, task):
        output = _output(task, "A08_GATE")
        items, covered = [], set()
        if output:
            items = _finding_items(task, output) + _condition_items(output)
            covered = {c["theme"] for c in output["output"]["conditions"]}
        not_assessed = sorted(ENV_THEMES - covered)
        if output and not_assessed:
            items.append(_item("ONZEKER", "Nog niet expliciet beoordeelde thema's: " + ", ".join(not_assessed),
                               output["revision_id"]))
        return _chapter("themas", "Milieu- en omgevingsthema's",
                        "Eerste toets op geluid, water, natuur, bodem en andere omgevingsthema's (A08).",
                        ["A08_GATE"], items, task, extra=dict(not_assessed=not_assessed))

    def _scenarios(self, task):
        hypothesis = _output(task, "A03_HYPOTHESIS")
        scenarios = []
        if hypothesis:
            try:
                variants = decision_variants(task)
            except ValueError:
                variants = []
            objects = {o["object_id"]: o for o in task["objects"]}
            for variant in variants:
                items = [_item("AANNAME", f"Strategie: {variant['strategy']}", variant["variant_id"])]
                for oid in variant["object_ids"] + variant["integrated_object_ids"]:
                    obj = objects.get(oid)
                    if obj is None:
                        continue
                    props = obj["properties"]
                    label = "Uitgewerkt na integratie" if oid in variant["integrated_object_ids"] else "Eerste hypothese"
                    items.append(_item("AANNAME", f"{label}: {props.get('description', obj['object_type'])}", oid))
                    if "density_per_ha" in props:
                        items.append(_item("AANNAME", f"Dichtheid {props['density_per_ha']} woningen per hectare", oid))
                    if "area_m2" in props:
                        items.append(_item("AFLEIDING", f"Oppervlakte bouwveld {_nl(props['area_m2'], 0)} m² "
                                           f"({_nl(props['area_m2'] / 10000, 2)} ha)", oid))
                    if "capacity" in props:
                        items.append(_item("AFLEIDING", f"Indicatieve capaciteit circa {props['capacity']} woningen "
                                           "(oppervlakte × aangenomen dichtheid)", oid))
                scenarios.append(dict(name=variant["name"], variant_id=variant["variant_id"],
                                      integrated=bool(variant["integrated_object_ids"]), items=items))
        items = [i for s in scenarios for i in s["items"]]
        return _chapter("scenarios", "Ontwikkelscenario's",
                        "Maximaal twee indicatieve scenario's met expliciete aannames (A03).",
                        ["A03_HYPOTHESIS", "A03_INTEGRATION"], items, task, extra=dict(scenarios=scenarios))

    def _landscape_mobility(self, task):
        items = []
        for step in ("A04", "A05"):
            output = _output(task, step)
            if output:
                for obj in _objects(task, output["revision_id"]):
                    items.append(_item("AANNAME", f"{ROLE_NAMES[output['agent_id']]}: "
                                       f"{obj['properties'].get('description', obj['object_type'])}", obj["object_id"]))
                items += _finding_items(task, output) + _condition_items(output)
        return _chapter("landschap_mobiliteit", "Landschap en mobiliteit",
                        "Groenstructuur, ontsluiting en parkeren (A04 en A05).", ["A04", "A05"], items, task)

    def _reviews(self, task):
        items = []
        for step in ("A04_REVIEW", "A05_REVIEW", "A08_REVIEW", "A07"):
            output = _output(task, step)
            if output:
                items += _review_items(task, output) + _finding_items(task, output)
        return _chapter("toetsing", "Toetsing door vakspecialisten en gemeentelijke reviewer",
                        "Oordelen van de reviewende rollen over het uitgewerkte ontwerp. Een oordeel is geen besluit.",
                        ["A04_REVIEW", "A05_REVIEW", "A08_REVIEW", "A07"], items, task)

    def _risks(self, task):
        items = []
        for finding in sorted(open_findings(task), key=lambda f: SEVERITY_ORDER.index(f["severity"])):
            items.append(_item(CLASSIFICATION_KIND.get(finding["classification"], "ONZEKER"),
                               f"[{SEVERITY_TEXT[finding['severity']]}] {finding['description']}",
                               finding["finding_id"], severity=finding["severity"], status=finding["status"]))
        active = set(task["active_revisions"].values())
        for output in task["outputs"]:
            if output["revision_id"] not in active:
                continue
            for condition in output["output"]["conditions"]:
                if condition["classification"] in {"UNCERTAIN", "RESEARCH_REQUIRED"}:
                    items.append(_item(CLASSIFICATION_KIND[condition["classification"]],
                                       f"{condition['theme']}: {condition['description']}", output["revision_id"]))
        return _chapter("risicos", "Risico's, onzekerheden en onderzoeksvragen",
                        "Alles wat nog openstaat en vóór een besluit of indiening aandacht vraagt.",
                        [], items, task)

    # Overige onderdelen -----------------------------------------------------------

    def _summary(self, task, chapters):
        opens = open_findings(task)
        counts = {s: sum(f["severity"] == s for f in opens) for s in SEVERITY_ORDER}
        a07 = next((r for r in reversed(task["reviews"])
                    if r["reviewer"] == "A07" and r["review_id"] not in task["stale_reviews"]), None)
        risks = next(c for c in chapters if c["key"] == "risicos")["items"]
        return dict(
            open_findings=counts,
            research_questions=sum(i["kind"] == "ONDERZOEKSVRAAG" for i in risks),
            uncertainties=sum(i["kind"] == "ONZEKER" for i in risks),
            a07_verdict=a07["verdict"] if a07 else None,
            a07_verdict_text=VERDICT_TEXT.get(a07["verdict"]) if a07 else "nog geen review",
            chapters_status={c["key"]: c["status"] for c in chapters},
            stale_reviews=len(task["stale_reviews"]), iterations=task["iteration_count"],
        )

    def _decision(self, task):
        request = task["decision_requests"][-1] if task["decision_requests"] else None
        approval = task.get("human_approval")
        return dict(
            question=request["question"] if request else None,
            variants=[v["name"] for v in request["variants"]] if request else [],
            human_approval=deepcopy(approval),
            human_decisions=deepcopy(task["human_decisions"]),
            status_text=STATE_TEXT.get(task["status"], task["status"]),
        )

    def _accountability(self, task, audit_count):
        return dict(
            active_revisions=dict(sorted(task["active_revisions"].items())),
            stale_revisions=list(task["stale_revisions"]),
            audit_event_count=audit_count,
            roles={r: ROLE_NAMES[r] for r in sorted(ROLES)},
        )

    def _geometry(self, task):
        """Kaartlagen voor presentatie: bron-geometrie en actieve ontwerpobjecten."""
        registry = task.get("geometry_registry") or {}
        active = set(task["active_revisions"].values())
        layers, seen = [], set()
        for obj in task["objects"]:
            if obj["revision_id"] not in active:
                continue
            ref = obj["geometry_ref"]
            geometry = registry.get(ref)
            if not geometry or ref in seen or len(geometry.get("coordinates", [])) < 3:
                continue
            seen.add(ref)
            layers.append(dict(ref=ref, object_type=obj["object_type"], status=obj["geometry_status"],
                               label=obj["properties"].get("description", obj["object_type"]),
                               coordinates=deepcopy(geometry["coordinates"]), crs=geometry.get("crs")))
        return layers
