"""A04 Landschapstoets: read-only toets van scenario's op groen, water en kwaliteit.

Eerste versie. De toets ontwerpt niets en beslist niets. Hij leest de actuele
(niet-stale) revisies van een Ontwerplus-taak, rekent een paar eenvoudige maten
uit de geregistreerde geometrie en zet daar vragen en aandachtspunten tegenover.
Iedere uitspraak krijgt een soort (afleiding, aanname, aandachtspunt, vraag,
onbekend) en een verwijzing naar de revisie of het object waar hij op rust.

Er zijn geen normen ingebouwd. Een groennorm of waterbergingseis wordt alleen
getoetst als de gebruiker die zelf opgeeft; anders wordt de norm als vraag
gesteld aan gemeente of waterschap. De toets schrijft niets naar de Store,
wijzigt geen status, roept geen netwerk aan en verleent geen Human Approval.
"""
import hashlib
import json
from copy import deepcopy

from shapely.geometry import Polygon

from bvc_ai.domain.design import current_output, decision_variants, open_findings
from bvc_ai.domain.models import now

CHECK_VERSION = "A04-LANDSCHAPSTOETS-1"
METRIC_CRS = {"SYNTHETIC_LOCAL_METRES", "EPSG:28992"}

KINDS = {
    "AFLEIDING": "Berekend uit geregistreerde geometrie of gegevens",
    "AANNAME": "Uitgangspunt van de toets dat nog bevestigd moet worden",
    "AANDACHTSPUNT": "Mogelijk knelpunt voor groen, water of kwaliteit",
    "VRAAG": "Vraag aan gemeente, waterschap of ontwerper",
    "ONBEKEND": "Gegeven ontbreekt; zonder bron geen oordeel",
}
THEMES = {
    "GROEN": "Groen en natuur",
    "WATER": "Water in het landschap",
    "KWALITEIT": "Landschappelijke kwaliteit en inpassing",
}
BUILT_TYPES = {"DEVELOPMENT_FIELD", "BUILDING_ZONE", "MASSING_ZONE"}
GREEN_TYPES = {"LANDSCAPE_STRUCTURE", "PUBLIC_SPACE"}
WATER_WORDS = ("water", "sloot", "vaart", "beek", "kanaal", "gracht", "plas")
WATER_THEMES = {"water/bodem", "klimaatrisico's", "watergang"}
GREEN_THEMES = {"groen", "natuurstructuren", "beschermde soorten", "Natura 2000"}

# Bronnen die de toets beter maken. Geen ervan is gekoppeld; koppelen vraagt een
# apart besluit van Seth (AGENTS.md: geen nieuwe externe bronnen zonder opdracht).
SOURCE_NEEDS = [
    dict(theme="KWALITEIT", source="AHN (Actueel Hoogtebestand Nederland), via PDOK",
         purpose="Hoogteverschillen, laagtes en afstroming op en rond de locatie"),
    dict(theme="WATER", source="Legger en keur van het waterschap",
         purpose="Status van watergangen en de beschermingszone langs het water"),
    dict(theme="WATER", source="Klimaateffectatlas",
         purpose="Wateroverlast, hitte en droogte als indicatie voor klimaatadaptatie"),
    dict(theme="GROEN", source="BGT begroeiing en gemeentelijk bomenregister",
         purpose="Bestaande bomen, beplanting en waardevol groen"),
    dict(theme="GROEN", source="Natuurnetwerk Nederland en Natura 2000 (provincie, PDOK)",
         purpose="Ligging ten opzichte van beschermde natuur"),
    dict(theme="KWALITEIT", source="Provinciale cultuurhistorische waardenkaart",
         purpose="Landschapstype, cultuurhistorie en kenmerkende structuren"),
]


# Geometrie (Shapely, al projectafhankelijkheid sinds Milestone 2C) ----------

def _poly(points):
    return Polygon(points)


def _area(points):
    return _poly(points).area


def _overlap(a, b):
    return _poly(a).intersection(_poly(b)).area


def _distance(a, b):
    """Kleinste afstand tussen twee vlakken; 0 bij overlap of raken."""
    return _poly(a).distance(_poly(b))


def _edge_distance(inner, outer):
    """Kleinste afstand van een vlak tot de rand van een ander vlak."""
    return _poly(inner).distance(_poly(outer).exterior)


# Hulpfuncties -----------------------------------------------------------------

def _nl(number, decimals=0):
    return f"{number:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _item(theme, kind, text, ref, **extra):
    if kind not in KINDS or theme not in THEMES:
        raise ValueError(f"Onbekende soort of thema: {kind}/{theme}")
    return dict(theme=theme, kind=kind, text=text, ref=ref, **extra)


def _output(task, step):
    try:
        return current_output(task, step)
    except ValueError:
        return None


def _active_objects(task, types):
    active = set(task["active_revisions"].values())
    return [o for o in task["objects"] if o["revision_id"] in active and o["object_type"] in types]


def _is_water(obj):
    text = (obj["properties"].get("description", "") + " " + obj["object_id"]).lower()
    return any(word in text for word in WATER_WORDS)


def _conditions(task, themes):
    found = []
    active = set(task["active_revisions"].values())
    for output in task["outputs"]:
        if output["revision_id"] in active:
            for condition in output["output"].get("conditions", []):
                if condition["theme"] in themes:
                    found.append((output["revision_id"], condition))
    return found


def _fingerprint(task, params):
    active = dict(sorted(task["active_revisions"].items()))
    used = [o for o in task["outputs"] if o["revision_id"] in active.values()]
    body = json.dumps({"active": active, "outputs": used, "objects": task["objects"],
                       "geometry": task["geometry_registry"], "params": params, "version": CHECK_VERSION},
                      sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


# Service ----------------------------------------------------------------------

class LandscapeCheckService:
    """A04 Landschapsarchitect, eerste versie. Alleen-lezen; geen ontwerp, geen besluit."""

    def __init__(self, store):
        self.__store = store

    def build(self, task_id, *, green_norm_m2_per_home=None, generated_at=None):
        if green_norm_m2_per_home is not None and green_norm_m2_per_home <= 0:
            raise ValueError("Groennorm moet groter dan 0 zijn")
        task = deepcopy(self.__store.get(task_id))
        if task.get("workflow") != "ONTWERPLUS_2B":
            raise ValueError("Landschapstoets vereist een Ontwerplus-taak (bijvoorbeeld DESIGN-TEST-001)")
        if _output(task, "A03_HYPOTHESIS") is None:
            raise ValueError("Nog geen actuele scenario's (A03_HYPOTHESIS); eerst scenario's maken")
        params = dict(green_norm_m2_per_home=green_norm_m2_per_home)
        context = self._context(task)
        scenarios = [self._scenario(task, context, s, green_norm_m2_per_home) for s in self._scenario_list(task)]
        general = self._general(task, context, green_norm_m2_per_home)
        source_status = task.get("source_status", "ONBEKEND")
        all_items = general + [i for s in scenarios for i in s["items"]]
        return dict(
            check_version=CHECK_VERSION, agent_id="A04", agent_name="Landschapsarchitect",
            task_id=task_id, project_id=task["project_id"], generated_at=generated_at or now(),
            fingerprint=_fingerprint(task, params), parameters=params,
            source_status=source_status, is_testdata=source_status == "TESTDATA",
            disclaimer=("Eerste landschapstoets: vragen en aandachtspunten, geen ontwerp, geen norm-oordeel "
                        "en geen besluit. Alleen een mens legt via de HumanApprovalService een besluit vast."),
            kinds=KINDS, themes=THEMES,
            context=dict(plan_area_m2=context["plan_area"], geometry_crs=sorted(context["crs"]),
                         geometry_measurable=context["measurable"],
                         landscape_objects=[o["object_id"] for o in context["green"]],
                         water_objects=[o["object_id"] for o in context["water"]]),
            general=general, scenarios=scenarios,
            counts={kind: sum(i["kind"] == kind for i in all_items) for kind in KINDS},
            source_needs=deepcopy(SOURCE_NEEDS),
            earlier_a04=self._earlier_a04(task),
        )

    # Context -------------------------------------------------------------------

    def _context(self, task):
        registry = task["geometry_registry"]
        boundary = next(iter(_active_objects(task, {"PROJECT_BOUNDARY"})), None)
        existing = _active_objects(task, {"EXISTING_FEATURE"})
        green = _active_objects(task, GREEN_TYPES)
        crs = {registry[o["geometry_ref"]].get("crs", "ONBEKEND") for o in task["objects"]
               if o["geometry_ref"] in registry}
        measurable = bool(crs) and crs <= METRIC_CRS
        plan_area = _area(registry[boundary["geometry_ref"]]["coordinates"]) if boundary and measurable else None
        return dict(registry=registry, boundary=boundary, water=[o for o in existing if _is_water(o)],
                    green=green, crs=crs, measurable=measurable, plan_area=plan_area)

    def _scenario_list(self, task):
        objects = {o["object_id"]: o for o in task["objects"]}
        scenarios = []
        for variant in decision_variants(task):
            scenarios.append(dict(name=variant["name"], strategy=variant["strategy"], ref=variant["variant_id"],
                                  objects=[objects[i] for i in variant["object_ids"]], integrated=False))
            if variant["integrated_object_ids"]:
                scenarios.append(dict(name=f"{variant['name']} (uitgewerkt)", strategy=variant["strategy"],
                                      ref=variant["integration_revision_id"],
                                      objects=[objects[i] for i in variant["integrated_object_ids"]], integrated=True))
        return scenarios

    def _geometry(self, context, obj):
        return context["registry"].get(obj["geometry_ref"], {}).get("coordinates")

    # Per scenario --------------------------------------------------------------

    def _scenario(self, task, context, scenario, norm):
        built = [o for o in scenario["objects"] if o["object_type"] in BUILT_TYPES]
        items, metrics = [], {}
        ref = scenario["ref"]
        if not built:
            items.append(_item("KWALITEIT", "ONBEKEND", "Scenario bevat geen bouwveld; niets te toetsen op ruimtebeslag.", ref))
            return dict(name=scenario["name"], strategy=scenario["strategy"], ref=ref,
                        integrated=scenario["integrated"], metrics=metrics, items=items)
        if not context["measurable"]:
            items.append(_item("KWALITEIT", "ONBEKEND",
                               "Geometrie heeft geen metrisch coördinatenstelsel; oppervlaktes en afstanden niet berekend.", ref))
            return dict(name=scenario["name"], strategy=scenario["strategy"], ref=ref,
                        integrated=scenario["integrated"], metrics=metrics, items=items)

        built_area = sum(_area(self._geometry(context, o)) for o in built)
        homes = sum(o["properties"].get("capacity", 0) for o in built)
        metrics.update(built_area_m2=built_area, homes=homes)
        green_area = sum(_area(self._geometry(context, g)) for g in context["green"])
        metrics["green_area_m2"] = green_area

        # Ruimtebeslag en open ruimte
        if context["plan_area"]:
            share = built_area / context["plan_area"]
            metrics["built_share"] = share
            items.append(_item("KWALITEIT", "AFLEIDING",
                               f"Bouwveld beslaat {_nl(built_area)} m², {_nl(share * 100)}% van het plangebied; "
                               f"{_nl(100 - share * 100)}% blijft onbebouwd veld.", ref))
            if share > 0.6:
                items.append(_item("KWALITEIT", "AANDACHTSPUNT",
                                   "Meer dan 60% van het plangebied is bouwveld. Er blijft weinig ruimte voor groen, "
                                   "water en een zachte overgang naar het landschap.", ref, severity="MAJOR"))

        # Groen
        if not context["green"]:
            items.append(_item("GROEN", "AANDACHTSPUNT",
                               "Er is geen groenstructuur vastgelegd. Waar komt het groen in dit scenario?", ref, severity="MAJOR"))
        else:
            for green in context["green"]:
                overlap = sum(_overlap(self._geometry(context, b), self._geometry(context, green)) for b in built)
                if overlap > 0:
                    items.append(_item("GROEN", "AANDACHTSPUNT",
                                       f"Bouwveld overlapt {_nl(overlap)} m² met groenstructuur "
                                       f"'{green['properties'].get('description', green['object_id'])}'.",
                                       green["object_id"], severity="MAJOR"))
                else:
                    gap = min(_distance(self._geometry(context, b), self._geometry(context, green)) for b in built)
                    items.append(_item("GROEN", "AFLEIDING",
                                       f"Groenstructuur '{green['properties'].get('description', green['object_id'])}' "
                                       f"blijft vrij van bebouwing (afstand {_nl(gap, 1)} m).", green["object_id"]))
        if homes:
            per_home = green_area / homes
            metrics["green_m2_per_home"] = per_home
            items.append(_item("GROEN", "AFLEIDING",
                               f"Vastgelegd groen per woning: {_nl(per_home, 1)} m² ({_nl(green_area)} m² groen, "
                               f"{homes} woningen als afgeleide capaciteit).", ref))
            if norm is not None and per_home < norm:
                items.append(_item("GROEN", "AANDACHTSPUNT",
                                   f"Lager dan de opgegeven groennorm van {_nl(norm)} m² per woning "
                                   f"(tekort circa {_nl((norm - per_home) * homes)} m²).", ref, severity="MAJOR"))

        # Water
        for water in context["water"]:
            gap = min(_distance(self._geometry(context, b), self._geometry(context, water)) for b in built)
            metrics.setdefault("water_distance_m", {})[water["object_id"]] = gap
            label = water["properties"].get("description", water["object_id"])
            if gap == 0:
                items.append(_item("WATER", "AANDACHTSPUNT", f"Bouwveld raakt of overlapt '{label}'.",
                                   water["object_id"], severity="CRITICAL"))
            else:
                items.append(_item("WATER", "AFLEIDING", f"Kleinste afstand bouwveld tot '{label}': {_nl(gap, 1)} m.",
                                   water["object_id"]))
        items.append(_item("WATER", "AANNAME",
                           f"Toename verhard oppervlak is hoogstens {_nl(built_area)} m² (heel bouwveld verhard). "
                           "Echt verhard oppervlak volgt uit de uitwerking.", ref))
        items.append(_item("WATER", "VRAAG",
                           "Hoeveel waterberging vraagt het waterschap voor deze toename van verhard oppervlak, "
                           "en mag die in het openbaar groen of moet die op eigen terrein?", ref))

        # Rand en inpassing
        boundary = context["boundary"]
        if boundary:
            edge = min(_edge_distance(self._geometry(context, b), self._geometry(context, boundary)) for b in built)
            metrics["edge_distance_m"] = edge
            items.append(_item("KWALITEIT", "AFLEIDING", f"Kleinste afstand bouwveld tot de plangrens: {_nl(edge, 1)} m.",
                               boundary["object_id"]))
            if edge < 10:
                items.append(_item("KWALITEIT", "AANDACHTSPUNT",
                                   "Bouwveld ligt (bijna) op de plangrens. Is er ruimte voor een landschappelijke "
                                   "overgang naar de omgeving?", boundary["object_id"], severity="MINOR"))
        if not _active_objects(task, {"URBAN_EDGE"}):
            items.append(_item("KWALITEIT", "VRAAG",
                               "Hoe ziet de rand van het plan eruit vanuit het omliggende landschap? "
                               "Er is nog geen randzone (URBAN_EDGE) uitgewerkt.", ref))
        return dict(name=scenario["name"], strategy=scenario["strategy"], ref=ref,
                    integrated=scenario["integrated"], metrics=metrics, items=items)

    # Algemeen ------------------------------------------------------------------

    def _general(self, task, context, norm):
        items = []
        ref = task["active_revisions"].get("A03_HYPOTHESIS")
        if norm is None:
            items.append(_item("GROEN", "VRAAG",
                               "Welke groennorm hanteert de gemeente (m² openbaar groen per woning of % van het "
                               "plangebied)? Zonder norm toetst A04 niet op een getal.", ref))
        else:
            items.append(_item("GROEN", "AANNAME", f"Toets gebruikt opgegeven groennorm {_nl(norm)} m² per woning.", ref))
        for revision, condition in _conditions(task, GREEN_THEMES):
            items.append(_item("GROEN", "VRAAG", f"Hoe voldoet ieder scenario aan: {condition['description']}",
                               revision, classification=condition["classification"]))
        if not context["water"]:
            items.append(_item("WATER", "ONBEKEND",
                               "Geen bestaande watergang geregistreerd. Ligt er echt geen water, of ontbreekt de bron?", ref))
        for revision, condition in _conditions(task, WATER_THEMES):
            items.append(_item("WATER", "VRAAG", f"Hoe wordt hiermee omgegaan: {condition['description']}",
                               revision, classification=condition["classification"]))
        items.append(_item("WATER", "VRAAG",
                           "Welke beschermingszone (keur) geldt langs de watergangen, en is de watergang primair "
                           "of secundair volgens de legger van het waterschap?", ref))
        items.append(_item("WATER", "ONBEKEND",
                           "Hoogteligging en grondwaterstand zijn niet bekend. Daardoor is niet te zeggen waar "
                           "regenwater naartoe stroomt of waar water vasthouden kan.", ref))
        items.append(_item("GROEN", "ONBEKEND",
                           "Bestaande bomen, beplanting en ecologische waarden zijn niet geregistreerd.", ref))
        items.append(_item("KWALITEIT", "VRAAG",
                           "Welk landschapstype en welke cultuurhistorische lijnen bepalen de plek, en welke "
                           "zichtlijnen moeten open blijven?", ref))
        items.append(_item("KWALITEIT", "VRAAG",
                           "Wie beheert straks het groen en water (gemeente, waterschap, VvE), en is daar budget "
                           "voor?", ref))
        if context["measurable"] and "SYNTHETIC_LOCAL_METRES" in context["crs"]:
            items.append(_item("KWALITEIT", "AANNAME",
                               "Geometrie is synthetische TESTDATA in lokale meters; maten zeggen niets over een echte locatie.", ref))
        return items

    def _earlier_a04(self, task):
        result = []
        for step in ("A04", "A04_REVIEW"):
            output = _output(task, step)
            if output is None:
                continue
            review = output["output"].get("review")
            result.append(dict(step=step, revision_id=output["revision_id"], summary=output["output"]["summary"],
                               verdict=review["verdict"] if review else None,
                               rationale=review["rationale"] if review else None))
        result.append(dict(step="open_findings", findings=[
            dict(finding_id=f["finding_id"], severity=f["severity"], status=f["status"], description=f["description"])
            for f in open_findings(task) if f["created_by"] == "A04"]))
        return result
