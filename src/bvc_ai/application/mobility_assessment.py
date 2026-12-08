"""A05 Mobiliteit V1: read-only toets van scenario's op parkeren, ontsluiting en bereikbaarheid.

De toets leest een Ontwerplus-taak (alleen actuele revisies) en een gecontroleerde
mobiliteitsinvoer (BVC_A05_MOBILITY_INPUT_V1, nu uitsluitend TESTDATA). Hij rekent
alleen eenvoudig door wat de invoer expliciet geeft en levert vooral vragen en
aandachtspunten op. Geen Store-writes, geen statusovergang, geen Human Approval,
geen netwerk of taalmodel. Ontbrekende gegevens worden een vraag, nooit een
aangevulde waarde. Normen en kencijfers komen altijd uit de invoer, nooit uit code.
"""
import hashlib
import json
import math
from copy import deepcopy

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from bvc_ai.domain.design import current_output, decision_variants

FORMAT = "BVC_A05_MOBILITY_ASSESSMENT_V1"
INPUT_FORMAT = "BVC_A05_MOBILITY_INPUT_V1"
POINT_KINDS = ("OV_HALTE", "FIETSROUTE", "VOORZIENINGEN")
POINT_TEXT = {"OV_HALTE": "OV-halte", "FIETSROUTE": "hoofdfietsroute", "VOORZIENINGEN": "dagelijkse voorzieningen"}
POINT_LABEL = {"OV_HALTE": "OV-halte", "FIETSROUTE": "Hoofdfietsroute", "VOORZIENINGEN": "Dagelijkse voorzieningen"}
# Zelfde labels als de Rapportmaker (A01), zodat punten later direct in het eindrapport passen.
KINDS = ("AFLEIDING", "AANNAME", "ONZEKER", "RISICO", "ONDERZOEKSVRAAG")
SEVERITIES = ("INFO", "MINOR", "MAJOR")

STANDARD_QUESTIONS = [
    "Welke parkeernota of beleidsregel van de gemeente geldt hier, en is die vastgesteld?",
    "Mag worden afgeweken van de parkeernorm met een mobiliteitsconcept (deelauto's, dubbelgebruik, betaald parkeren)?",
    "Waar mag het plan aantakken op het bestaande wegennet, en welke wegcategorie heeft die weg?",
    "Zijn er verkeerstellingen of een verkeersmodel beschikbaar voor de aansluitende wegen?",
    "Welke eisen stelt de veiligheidsregio aan bereikbaarheid voor hulpdiensten?",
    "Welke eisen gelden voor laadpunten, fietsparkeren en laden/lossen?",
]
LIMITS = [
    "Uitsluitend TESTDATA: geen echte parkeernota, CROW-kencijfers, haltes of wegen gebruikt.",
    "Geen verkeerskundige capaciteits- of kruispuntberekening en geen verkeersmodel uitgevoerd.",
    "Afstanden zijn hemelsbreed vanaf het midden van het bouwveld, niet over de weg gemeten.",
    "Dit is geen toetsing aan regelgeving en geen besluit; de mens beslist via de bestaande route.",
]


def input_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _fields(value, required, optional=(), where="invoer"):
    if type(value) is not dict or not set(required) <= set(value) or set(value) - set(required) - set(optional):
        raise ValueError(f"Ongeldige of onvolledige velden in {where}")


def _number(value, where, *, minimum=0.0, maximum=None, positive=False):
    if type(value) not in (int, float) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"Getal verwacht: {where}")
    if value < minimum or (positive and value <= 0) or (maximum is not None and value > maximum):
        raise ValueError(f"Getal buiten bereik: {where}")
    return value


def _text(value, where):
    if type(value) is not str or not value.strip():
        raise ValueError(f"Tekst verwacht: {where}")
    return value


def validate_input(data):
    """Fail closed: onbekende velden, ontbrekende waarden of ongeldige mix worden geweigerd."""
    _fields(data, ("format", "source_status", "input_revision", "project_id", "parking", "access", "reachability"),
            ("description",))
    if data["format"] != INPUT_FORMAT:
        raise ValueError("Onbekend invoerformat voor A05")
    if data["source_status"] != "TESTDATA":
        raise ValueError("A05 V1 accepteert uitsluitend TESTDATA-invoer")
    _text(data["input_revision"], "input_revision")
    _text(data["project_id"], "project_id")
    parking = data["parking"]
    _fields(parking, ("source", "legal_status", "includes_visitors", "housing_mix", "space_per_place_m2",
                      "space_share_attention"), ("area_type",), "parking")
    _text(parking["source"], "parking.source")
    if parking["legal_status"] not in ("EFFECTIVE", "DRAFT", "UNKNOWN"):
        raise ValueError("parking.legal_status moet EFFECTIVE, DRAFT of UNKNOWN zijn")
    if type(parking["includes_visitors"]) is not bool:
        raise ValueError("parking.includes_visitors moet ja/nee zijn")
    mix = parking["housing_mix"]
    if type(mix) is not list or not mix:
        raise ValueError("parking.housing_mix mag niet leeg zijn")
    for i, item in enumerate(mix):
        _fields(item, ("type", "share", "norm_per_home"), (), f"housing_mix[{i}]")
        _text(item["type"], f"housing_mix[{i}].type")
        _number(item["share"], f"housing_mix[{i}].share", maximum=1, positive=True)
        _number(item["norm_per_home"], f"housing_mix[{i}].norm_per_home", maximum=10)
    if abs(sum(i["share"] for i in mix) - 1) > 1e-9:
        raise ValueError("Aandelen in parking.housing_mix moeten samen 1 zijn")
    if len({i["type"] for i in mix}) != len(mix):
        raise ValueError("Dubbel woningtype in parking.housing_mix")
    _number(parking["space_per_place_m2"], "parking.space_per_place_m2", positive=True, maximum=100)
    _number(parking["space_share_attention"], "parking.space_share_attention", positive=True, maximum=1)
    access = data["access"]
    _fields(access, ("trip_rate_per_home_per_day", "trip_rate_source", "max_homes_single_access", "max_homes_source"),
            (), "access")
    _number(access["trip_rate_per_home_per_day"], "access.trip_rate_per_home_per_day", positive=True, maximum=50)
    _number(access["max_homes_single_access"], "access.max_homes_single_access", positive=True)
    _text(access["trip_rate_source"], "access.trip_rate_source")
    _text(access["max_homes_source"], "access.max_homes_source")
    reach = data["reachability"]
    _fields(reach, ("points", "attention_distance_m"), (), "reachability")
    if type(reach["points"]) is not list:
        raise ValueError("reachability.points moet een lijst zijn")
    for i, point in enumerate(reach["points"]):
        _fields(point, ("kind", "name", "coordinates"), (), f"points[{i}]")
        if point["kind"] not in POINT_KINDS:
            raise ValueError(f"Onbekende soort bereikbaarheidspunt: {point['kind']}")
        _text(point["name"], f"points[{i}].name")
        xy = point["coordinates"]
        if type(xy) is not list or len(xy) != 2:
            raise ValueError(f"points[{i}].coordinates moet [x, y] zijn")
        for v in xy:
            _number(v, f"points[{i}].coordinates", minimum=-math.inf)
    distances = reach["attention_distance_m"]
    if type(distances) is not dict or set(distances) - set(POINT_KINDS):
        raise ValueError("reachability.attention_distance_m kent alleen OV_HALTE, FIETSROUTE, VOORZIENINGEN")
    for kind, value in distances.items():
        _number(value, f"attention_distance_m.{kind}", positive=True)
    return data


def _nl(number, decimals=0):
    return f"{number:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _point(kind, severity, theme, text, basis):
    if kind not in KINDS or severity not in SEVERITIES:
        raise ValueError("Ongeldig A05-punt")
    return dict(kind=kind, severity=severity, theme=theme, text=text, basis=basis)


class MobilityAssessmentService:
    """Vertrouwde lokale aanroeper; providers krijgen deze service of de Store nooit."""

    def __init__(self, store):
        self.store = store

    def build(self, task_id, mobility_input, *, expected_input_hash=None):
        data = validate_input(deepcopy(mobility_input))
        digest = input_hash(data)
        if expected_input_hash is not None and expected_input_hash != digest:
            raise ValueError("A05-invoer wijkt af van de vastgelegde hash")
        task = deepcopy(self.store.get(task_id))
        if task.get("workflow") != "ONTWERPLUS_2B":
            raise ValueError("A05 toetst alleen Ontwerplus-taken")
        if data["project_id"] != task["project_id"]:
            raise ValueError("A05-invoer hoort bij een ander project")
        hypothesis = current_output(task, "A03_HYPOTHESIS")  # zonder scenario's geen toets
        registry = task["geometry_registry"]
        objects = {o["object_id"]: o for o in task["objects"]}
        boundary = next((Polygon(registry[o["geometry_ref"]]["coordinates"]) for o in task["objects"]
                         if o["object_type"] == "PROJECT_BOUNDARY"), None)
        accesses = self._accesses(task, registry)
        scenarios = []
        for variant in decision_variants(task):
            scenarios.append(self._scenario(variant["name"] + " (eerste schets)", variant["variant_id"], "HYPOTHESE",
                                            [objects[i] for i in variant["object_ids"]], registry, boundary, accesses, data))
            if variant["integrated_object_ids"]:
                scenarios.append(self._scenario(variant["name"] + " (na verwerking adviezen)", variant["variant_id"],
                                                "INTEGRATIE", [objects[i] for i in variant["integrated_object_ids"]],
                                                registry, boundary, accesses, data))
        general = self._general(data, accesses, boundary)
        result = dict(
            format=FORMAT, source_status="TESTDATA", agent_id="A05", task_id=task_id,
            project_id=task["project_id"], input_revision=data["input_revision"], input_hash=digest,
            task_revisions={s: r for s, r in task["active_revisions"].items()
                            if s in ("A03_HYPOTHESIS", "A03_INTEGRATION", "A05")},
            hypothesis_revision=hypothesis["revision_id"],
            assumptions=self._assumptions(data), scenarios=scenarios, general_points=general,
            questions_for_municipality=list(STANDARD_QUESTIONS), limitations=list(LIMITS),
            human_approval=None,
        )
        result["result_hash"] = input_hash(result)
        return result

    def verify(self, result, task_id, mobility_input, *, expected_input_hash=None):
        """Een oud resultaat telt alleen als het opnieuw exact uit de huidige taak en invoer volgt."""
        current = self.build(task_id, mobility_input, expected_input_hash=expected_input_hash)
        if result != current:
            raise ValueError("A05-resultaat is stale of gewijzigd")
        return True

    @staticmethod
    def _accesses(task, registry):
        try:
            output = current_output(task, "A05")
        except ValueError:
            return []
        return [dict(object_id=o["object_id"], description=o["properties"].get("description", ""),
                     polygon=Polygon(registry[o["geometry_ref"]]["coordinates"]))
                for o in task["objects"]
                if o["revision_id"] == output["revision_id"] and o["object_type"] == "PROPOSED_ACCESS"]

    @staticmethod
    def _assumptions(data):
        p, a = data["parking"], data["access"]
        mix = ", ".join(f"{_nl(i['share'] * 100)}% {i['type']} ({_nl(i['norm_per_home'], 1)} pp/woning)"
                        for i in p["housing_mix"])
        return [
            _point("AANNAME", "INFO", "parkeren", f"Woningmix en parkeernorm: {mix}. Bron: {p['source']}.", "invoer.parking"),
            _point("AANNAME", "INFO", "parkeren",
                   f"Ruimtebeslag {_nl(p['space_per_place_m2'])} m² per parkeerplaats op maaiveld (inclusief rijloper).",
                   "invoer.parking.space_per_place_m2"),
            _point("AANNAME", "INFO", "ontsluiting",
                   f"{_nl(a['trip_rate_per_home_per_day'], 1)} autoritten per woning per etmaal. Bron: {a['trip_rate_source']}.",
                   "invoer.access.trip_rate_per_home_per_day"),
            _point("AANNAME", "INFO", "ontsluiting",
                   f"Boven {_nl(a['max_homes_single_access'])} woningen is een tweede ontsluiting gewenst. Bron: {a['max_homes_source']}.",
                   "invoer.access.max_homes_single_access"),
        ]

    @staticmethod
    def _general(data, accesses, boundary):
        points = []
        p = data["parking"]
        if p["legal_status"] != "EFFECTIVE":
            points.append(_point("ONZEKER", "MAJOR", "parkeren",
                                 "Status van de parkeernorm is niet bevestigd als geldend beleid; alle parkeeruitkomsten zijn voorlopig.",
                                 "invoer.parking.legal_status"))
        if not p["includes_visitors"]:
            points.append(_point("ONZEKER", "MINOR", "parkeren",
                                 "Norm is exclusief bezoekers; het bezoekersaandeel is niet meegerekend.",
                                 "invoer.parking.includes_visitors"))
        if not accesses:
            points.append(_point("ONDERZOEKSVRAAG", "MAJOR", "ontsluiting",
                                 "Er is (nog) geen ontsluiting ingetekend; waar het plan op het wegennet aantakt is onbekend.",
                                 "taak: geen actuele A05-toegang"))
        for access in accesses:
            if boundary is not None and access["polygon"].distance(boundary.exterior) > 0:
                gap = access["polygon"].distance(boundary.exterior)
                points.append(_point("ONDERZOEKSVRAAG", "MAJOR", "ontsluiting",
                                     f"De ingetekende toegang raakt de plangrens niet (ca. {_nl(gap)} m ertussen); "
                                     "de aansluiting op de openbare weg is nog niet aangetoond.",
                                     access["object_id"]))
        return points

    @staticmethod
    def _scenario(name, variant_id, stage, objs, registry, boundary, accesses, data):
        fields = [o for o in objs if o["object_type"] == "DEVELOPMENT_FIELD"]
        homes = sum(o["properties"].get("capacity", 0) for o in fields)
        area = sum(o["properties"].get("area_m2", 0) for o in fields)
        p, a, reach = data["parking"], data["access"], data["reachability"]
        points = []
        # Parkeren
        norm = sum(i["share"] * i["norm_per_home"] for i in p["housing_mix"])
        demand = math.ceil(round(homes * norm, 9))
        space = demand * p["space_per_place_m2"]
        share = space / area if area else None
        parking = dict(homes=homes, weighted_norm=round(norm, 4), places=demand, space_m2=space,
                       field_area_m2=area, space_share=None if share is None else round(share, 4),
                       basis="woningen × gewogen norm (naar boven afgerond); ruimtebeslag = plaatsen × m²/plaats")
        points.append(_point("AFLEIDING", "INFO", "parkeren",
                             f"{_nl(homes)} woningen × {_nl(norm, 2)} = {_nl(demand)} parkeerplaatsen, "
                             f"circa {_nl(space)} m² op maaiveld"
                             + (f" ({_nl(share * 100)}% van het bouwveld)." if share is not None else "."),
                             "berekening parkeren"))
        if homes == 0:
            points.append(_point("ONZEKER", "MAJOR", "parkeren",
                                 "Scenario heeft geen woningaantal; parkeerbehoefte kan niet worden bepaald.", "scenario"))
        elif share is not None and share > p["space_share_attention"]:
            points.append(_point("RISICO", "MAJOR", "parkeren",
                                 f"Parkeren op maaiveld neemt {_nl(share * 100)}% van het bouwveld in (signaalwaarde "
                                 f"{_nl(p['space_share_attention'] * 100)}%). Onderzoek gebundeld of gebouwd parkeren, "
                                 "of een lagere norm via een mobiliteitsconcept.", "berekening parkeren"))
        # Ontsluiting
        trips = homes * a["trip_rate_per_home_per_day"]
        access = dict(access_count=len(accesses), trips_per_day=round(trips, 1),
                      access_ids=[x["object_id"] for x in accesses],
                      basis="woningen × ritten per woning per etmaal (indicatief, geen verkeersmodel)")
        points.append(_point("AFLEIDING", "INFO", "ontsluiting",
                             f"Indicatief {_nl(trips)} autoritten per etmaal over {len(accesses)} ontsluiting(en).",
                             "berekening ontsluiting"))
        if homes > a["max_homes_single_access"] and len(accesses) < 2:
            points.append(_point("RISICO", "MAJOR", "ontsluiting",
                                 f"{_nl(homes)} woningen met {len(accesses)} ontsluiting: boven de signaalwaarde van "
                                 f"{_nl(a['max_homes_single_access'])} woningen is een tweede (calamiteiten)ontsluiting gewenst.",
                                 "invoer.access.max_homes_single_access"))
        for field in fields:
            poly = Polygon(registry[field["geometry_ref"]]["coordinates"])
            for x in accesses:
                overlap = poly.intersection(x["polygon"]).area
                if overlap > 0:
                    points.append(_point("RISICO", "MAJOR", "ontsluiting",
                                         f"Toegang overlapt het bouwveld over circa {_nl(overlap)} m²; bouwveld en "
                                         "ontsluiting zijn ruimtelijk nog niet op elkaar afgestemd.",
                                         f"{field['object_id']} × {x['object_id']}"))
        # Bereikbaarheid
        reach_rows = []
        centre = unary_union([Polygon(registry[f["geometry_ref"]]["coordinates"]) for f in fields]).centroid if fields else None
        for kind in POINT_KINDS:
            limit = reach["attention_distance_m"].get(kind)
            candidates = [pt for pt in reach["points"] if pt["kind"] == kind]
            if not candidates or centre is None:
                reach_rows.append(dict(kind=kind, nearest=None, distance_m=None, attention_distance_m=limit))
                points.append(_point("ONDERZOEKSVRAAG", "MINOR", "bereikbaarheid",
                                     f"Geen gegevens over de dichtstbijzijnde {POINT_TEXT[kind]}; afstand onbekend.",
                                     f"invoer.reachability ({kind})"))
                continue
            nearest = min(candidates, key=lambda pt: centre.distance(Point(pt["coordinates"])))
            dist = centre.distance(Point(nearest["coordinates"]))
            reach_rows.append(dict(kind=kind, nearest=nearest["name"], distance_m=round(dist, 1), attention_distance_m=limit))
            points.append(_point("AFLEIDING", "INFO", "bereikbaarheid",
                                 f"{POINT_LABEL[kind]} '{nearest['name']}' op circa {_nl(dist)} m hemelsbreed.",
                                 f"invoer.reachability ({kind})"))
            if limit is not None and round(dist) > limit:
                points.append(_point("RISICO", "MINOR", "bereikbaarheid",
                                     f"Afstand tot {POINT_TEXT[kind]} ({_nl(dist)} m) is groter dan de signaalwaarde "
                                     f"van {_nl(limit)} m.", f"invoer.reachability ({kind})"))
        return dict(name=name, variant_id=variant_id, stage=stage, object_ids=[o["object_id"] for o in objs],
                    parking=parking, access=access, reachability=reach_rows, points=points)


STAGE_TEXT = {"HYPOTHESE": "eerste schets", "INTEGRATIE": "na verwerking adviezen"}
KIND_TEXT = {"AFLEIDING": "Berekend", "AANNAME": "Aanname", "ONZEKER": "Onzeker",
             "RISICO": "Aandachtspunt", "ONDERZOEKSVRAAG": "Vraag"}


def to_markdown(result):
    """Leesbare samenvatting in eenvoudig Nederlands; geen nieuwe inhoud."""
    lines = [f"# Mobiliteitstoets (A05) — {result['project_id']}", "",
             f"**TESTDATA** · invoer {result['input_revision']} · hash `{result['input_hash'][:12]}` · "
             "geen besluit, alleen vragen en aandachtspunten.", "",
             "## Overzicht per scenario", "",
             "| Scenario | Woningen | Parkeerplaatsen | Ruimte parkeren | Autoritten/etmaal | Ontsluitingen | Aandachtspunten |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for sc in result["scenarios"]:
        p, a = sc["parking"], sc["access"]
        share = "" if p["space_share"] is None else f" ({_nl(p['space_share'] * 100)}%)"
        risks = sum(x["kind"] in ("RISICO", "ONZEKER", "ONDERZOEKSVRAAG") for x in sc["points"])
        lines.append(f"| {sc['name']} | {_nl(p['homes'])} | {_nl(p['places'])} | {_nl(p['space_m2'])} m²{share} | "
                     f"{_nl(a['trips_per_day'])} | {a['access_count']} | {risks} |")
    lines += ["", "## Algemene aandachtspunten", ""]
    lines += [f"- **{KIND_TEXT[x['kind']]}** ({x['theme']}): {x['text']}" for x in result["general_points"]] or ["- Geen."]
    for sc in result["scenarios"]:
        lines += ["", f"## {sc['name']}", ""]
        lines += [f"- **{KIND_TEXT[x['kind']]}** ({x['theme']}): {x['text']}" for x in sc["points"]]
    lines += ["", "## Vragen voor het gesprek met de gemeente", ""]
    lines += [f"{i}. {q}" for i, q in enumerate(result["questions_for_municipality"], 1)]
    lines += ["", "## Uitgangspunten", ""]
    lines += [f"- {x['text']}" for x in result["assumptions"]]
    lines += ["", "## Beperkingen", ""]
    lines += [f"- {x}" for x in result["limitations"]]
    return "\n".join(lines) + "\n"
