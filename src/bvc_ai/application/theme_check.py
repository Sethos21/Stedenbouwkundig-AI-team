"""A08 Thema-toets: water, geluid, natuur, bodem en erfgoed.

Levert per thema bronfeiten, indicatieve afleidingen, risico's en onderzoeksvragen voor
het eindrapport. Fail closed: een bron die niet is opgehaald of niet klopt, levert
"ONZEKER" plus een onderzoeksvraag, nooit "geen risico". De toets schrijft niets naar de
Store, wijzigt geen status en verleent geen Human Approval.
"""
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from bvc_ai.adapters.pdok_themes import theme_request
from bvc_ai.adapters.source_transport import HttpResponse, ResponseOrigin
from bvc_ai.domain.models import now
from bvc_ai.domain.source_hashing import raw_response_hash, strict_json
from bvc_ai.domain.theme_check import (
    MANUAL_CHECKS, MAX_BYTES, PAGE_LIMIT, SOURCES, THEME_TITLES, THEMES, PlanScope, envelope_distance,
)

CHECK_VERSION = "A08-THEMATOETS-1"
MODES = {"LIVE": ResponseOrigin.PROVIDER_RESPONSE, "TESTDATA": ResponseOrigin.TESTDATA}
MAX_COORDINATES = 500_000
DISCLAIMER = ("Indicatieve thema-toets op basis van open bronnen. Geen vergunningadvies, juridische toets "
              "of besluit. Afstanden zijn gemeten tot de omhullende rechthoek van een bronobject en zijn "
              "daardoor een ondergrens. Alleen een mens kan via de HumanApprovalService een besluit vastleggen.")


def _item(kind, theme, text, ref, severity=None):
    return dict(kind=kind, theme=theme, text=text, ref=ref, severity=severity)


def _envelope(geometry):
    """Omhullende van een GeoJSON-geometrie; strikt begrensd."""
    if not isinstance(geometry, dict) or not isinstance(geometry.get("type"), str):
        raise ValueError("Geometrie ontbreekt")
    xs, ys, count = [], [], 0
    stack = [geometry.get("coordinates")] if geometry["type"] != "GeometryCollection" else \
        [g.get("coordinates") for g in geometry.get("geometries", []) if isinstance(g, dict)]
    while stack:
        node = stack.pop()
        if isinstance(node, list) and len(node) >= 2 and all(type(v) in (Decimal, int, float) for v in node[:2]):
            xs.append(float(node[0]))
            ys.append(float(node[1]))
            count += 1
            if count > MAX_COORDINATES:
                raise ValueError("Te veel coördinaten")
        elif isinstance(node, list):
            stack.extend(node)
        else:
            raise ValueError("Ongeldige coördinaten")
    if not xs:
        raise ValueError("Lege geometrie")
    return (min(xs), min(ys), max(xs), max(ys))


def _text(value):
    if isinstance(value, Decimal):
        return str(value)
    return value.strip()[:120] if isinstance(value, str) and value.strip() else None


def parse_features(source, scope, response, expected_origin):
    """Controleer metadata en lees features; gooit ValueError bij elke afwijking."""
    response.__post_init__()
    headers = {k.lower(): v for k, v in response.headers}
    if response.status != 200:
        raise ValueError(f"HTTP-status {response.status}")
    if response.origin != expected_origin:
        raise ValueError("Herkomst van het antwoord past niet bij de modus")
    if len(response.body) > MAX_BYTES:
        raise ValueError("Antwoord groter dan toegestaan")
    content_type = headers.get("content-type", "").split(";")[0].strip()
    if content_type not in ("application/geo+json", "application/json"):
        raise ValueError(f"Onverwacht content-type {content_type or '(leeg)'}")
    if headers.get("content-encoding", "identity") != "identity":
        raise ValueError("Gecomprimeerd antwoord niet toegestaan")
    crs = headers.get("content-crs", "").strip("<>")
    if crs and crs not in ("http://www.opengis.net/def/crs/EPSG/0/28992", "EPSG:28992"):
        raise ValueError("Onverwachte coördinatenreferentie")
    data = strict_json(response.body.decode("utf-8"))
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
        raise ValueError("GeoJSON FeatureCollection vereist")
    links = data.get("links") if isinstance(data.get("links"), list) else []
    truncated = len(data["features"]) >= PAGE_LIMIT or any(
        isinstance(l, dict) and l.get("rel") == "next" for l in links)
    features = []
    for feature in data["features"]:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError("Feature vereist")
        props = feature.get("properties") if isinstance(feature.get("properties"), dict) else {}
        envelope = _envelope(feature.get("geometry"))
        name = next((t for t in (_text(props.get(f)) for f in source.name_fields) if t), None)
        kept = {f: _text(props.get(f)) for f in source.keep_fields if _text(props.get(f))}
        distance = envelope_distance(envelope, scope.bbox)
        features.append(dict(id=_text(feature.get("id")) or "(zonder id)", name=name, properties=kept,
                             distance_m=round(distance, 1), in_plan=distance == 0.0))
    features.sort(key=lambda f: (f["distance_m"], f["id"]))
    return features, truncated


class ThemeCheckService:
    """A08 Omgevingsthema's. Krijgt alleen een begrensde GET-transport; geen Store of approval."""

    def __init__(self, transport, *, mode):
        if mode not in MODES:
            raise ValueError("Modus LIVE of TESTDATA vereist")
        self.__transport = transport
        self.__mode = mode

    def run(self, scope, *, live_opt_in=False, evidence_dir=None, generated_at=None):
        if not isinstance(scope, PlanScope):
            raise ValueError("PlanScope vereist")
        if self.__mode == "LIVE" and live_opt_in is not True:
            raise PermissionError("Live thema-toets vereist expliciete opt-in (--live)")
        evidence_dir = Path(evidence_dir) if evidence_dir is not None else None
        sources = [self._fetch(source, scope, evidence_dir) for source in SOURCES]
        themes = [self._theme(theme, scope, [s for s in sources if s["theme"] == theme]) for theme in THEMES]
        provenance = [{k: v for k, v in s.items() if k != "features"} for s in sources]
        result = dict(
            check_version=CHECK_VERSION, agent_id="A08", agent_name="Omgevingsthema's",
            mode=self.__mode, is_testdata=self.__mode == "TESTDATA",
            source_status="TESTDATA" if self.__mode == "TESTDATA" else "OPEN_BRON_ONGEVALIDEERD",
            generated_at=generated_at or now(), plan_scope=dict(bbox=list(scope.bbox), crs="EPSG:28992",
                                                                 label=scope.label),
            disclaimer=DISCLAIMER, themes=themes, sources=provenance,
            human_approval="Niet van toepassing: de thema-toets levert input, geen besluit.",
        )
        # Vingerafdruk over inhoud en ruwe hashes; tijdstippen tellen niet mee.
        stable = dict(result, generated_at=None,
                      sources=[{k: v for k, v in s.items() if k != "retrieved_at"} for s in provenance])
        result["fingerprint"] = hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False)
                                               .encode("utf-8")).hexdigest()
        return result

    def _fetch(self, source, scope, evidence_dir):
        request = theme_request(source, scope)
        record = dict(key=source.key, theme=source.theme, title=source.title, owner=source.owner,
                      request_url=request.url, buffer_m=source.buffer_m, retrieved_at=now(),
                      status="NIET_OPGEHAALD", features=[], feature_count=0, truncated=False)
        try:
            response = self.__transport.get(request)
            record.update(http_status=response.status, raw_sha256=raw_response_hash(response.body),
                          raw_bytes=len(response.body))
            if evidence_dir is not None:
                evidence_dir.mkdir(parents=True, exist_ok=True)
                raw_file = evidence_dir / f"{source.key}.raw"
                raw_file.write_bytes(response.body)
                record["raw_file"] = raw_file.name
            features, truncated = parse_features(source, scope, response, MODES[self.__mode])
            record.update(status="OPGEHAALD", features=features, feature_count=len(features), truncated=truncated)
        except PermissionError as exc:
            record.update(status="NIET_VRIJGEGEVEN", reason=str(exc))
        except (ValueError, OSError, TimeoutError, UnicodeDecodeError) as exc:
            record.update(status="FOUT", reason=f"{type(exc).__name__}: {exc}"[:300])
        return record

    def _theme(self, theme, scope, records):
        items = []
        prefix = "TESTDATA: " if self.__mode == "TESTDATA" else ""
        for record in records:
            ref = f"{record['key']}#{record.get('raw_sha256', 'geen-antwoord')[:12]}"
            if record["status"] != "OPGEHAALD":
                items.append(_item("ONZEKER", theme, f"Bron '{record['title']}' is niet beoordeeld "
                                   f"({record['status'].lower().replace('_', ' ')}). Dit thema is op dit punt "
                                   "niet getoetst; er is niets uitgesloten.", ref))
                items.append(_item("ONDERZOEKSVRAAG", theme, f"Raadpleeg '{record['title']}' "
                                   f"({record['owner']}) handmatig voor dit plangebied.", ref))
                continue
            if record["truncated"]:
                items.append(_item("ONZEKER", theme, f"Bron '{record['title']}' gaf meer dan {PAGE_LIMIT} objecten; "
                                   "alleen de eerste pagina is getoetst.", ref))
            items.extend(RULES[record["key"]](record, ref, prefix))
        items.extend(dict(i) for i in STANDARD_QUESTIONS[theme])
        for check in MANUAL_CHECKS[theme]:
            items.append(_item("ONDERZOEKSVRAAG", theme, f"Handmatig controleren (geen open API gekoppeld): {check}.",
                               "HANDMATIG"))
        statuses = {r["status"] for r in records}
        if not records:
            coverage = "ALLEEN_HANDMATIG"
        elif statuses == {"OPGEHAALD"}:
            coverage = "BRONNEN_OPGEHAALD"
        elif "OPGEHAALD" in statuses:
            coverage = "GEDEELTELIJK"
        else:
            coverage = "NIET_GETOETST"
        risk = "ONBEKEND" if coverage == "NIET_GETOETST" else "HOOG" if any(i["severity"] == "HOOG" for i in items) else \
            "AANDACHT" if any(i["kind"] in ("RISICO", "ONZEKER") for i in items) else "GEEN_SIGNAAL"
        return dict(theme=theme, title=THEME_TITLES[theme], coverage=coverage, signal=risk,
                    sources=[r["key"] for r in records], items=items)


def _where(distance):
    return "in of direct tegen het plangebied" if distance == 0 else f"binnen circa {distance:.0f} m"


def _names(features, limit=3):
    names = [f["name"] or f["id"] for f in features[:limit]]
    more = len(features) - len(names)
    return ", ".join(names) + (f" en {more} meer" if more > 0 else "")


def _rule_n2000(record, ref, prefix):
    f = record["features"]
    inside = [x for x in f if x["in_plan"]]
    if inside:
        return [_item("BRONFEIT", "natuur", f"{prefix}Plangebied raakt mogelijk Natura 2000-gebied: {_names(inside)}.", ref),
                _item("RISICO", "natuur", "Ingreep in of direct naast Natura 2000: passende beoordeling en "
                      "natuurvergunning zijn waarschijnlijk nodig.", ref, "HOOG")]
    if f:
        return [_item("BRONFEIT", "natuur", f"{prefix}Natura 2000-gebied binnen circa {f[0]['distance_m']:.0f} m: "
                      f"{_names(f)}.", ref),
                _item("RISICO", "natuur", "Stikstofdepositie in aanleg- en gebruiksfase kan gevolgen hebben; "
                      "AERIUS-berekening nodig.", ref, "MIDDEL")]
    return [_item("AFLEIDING", "natuur", f"{prefix}Geen Natura 2000-gebied binnen {record['buffer_m']} m gevonden. "
                  "Stikstof kan ook op grotere afstand relevant zijn.", ref)]


def _rule_heritage(record, ref, prefix):
    f = record["features"]
    inside = [x for x in f if x["in_plan"]]
    items = []
    if inside:
        items += [_item("BRONFEIT", "erfgoed", f"{prefix}Rijksbeschermd erfgoed in het plangebied: {_names(inside)}.", ref),
                  _item("RISICO", "erfgoed", "Wijziging van of bij rijksbeschermd erfgoed vraagt een "
                        "omgevingsvergunning en vroeg overleg met gemeente en RCE.", ref, "HOOG")]
    near = [x for x in f if not x["in_plan"]]
    if near:
        items += [_item("BRONFEIT", "erfgoed", f"{prefix}Rijksbeschermd erfgoed binnen circa {near[0]['distance_m']:.0f} m: "
                        f"{_names(near)}.", ref),
                  _item("RISICO", "erfgoed", "Let op zichtlijnen, schaal en inpassing nabij beschermd erfgoed.",
                        ref, "MIDDEL")]
    if not f:
        items.append(_item("AFLEIDING", "erfgoed", f"{prefix}Geen rijksbeschermd erfgoed in deze bron binnen "
                           f"{record['buffer_m']} m gevonden.", ref))
    return items


def _rule_kering(record, ref, prefix):
    f = record["features"]
    if f:
        return [_item("BRONFEIT", "water", f"{prefix}Waterkering {_where(f[0]['distance_m'])}: {_names(f)}.", ref),
                _item("RISICO", "water", "Bouwen in of nabij de kernzone/beschermingszone van een waterkering "
                      "vraagt toestemming van het waterschap (keur/omgevingsvergunning wateractiviteit).", ref,
                      "HOOG" if f[0]["in_plan"] else "MIDDEL")]
    return [_item("AFLEIDING", "water", f"{prefix}Geen waterkering binnen {record['buffer_m']} m in deze bron.", ref)]


def _rule_zone(record, ref, prefix):
    f = record["features"]
    if f:
        return [_item("BRONFEIT", "water", f"{prefix}Plangebied raakt mogelijk een beschermingszone: {_names(f)}.", ref),
                _item("RISICO", "water", "Beschermingszone van een waterstaatswerk: beperkingen voor bebouwing "
                      "en grondwerk; afstemmen met het waterschap.", ref, "HOOG")]
    return [_item("AFLEIDING", "water", f"{prefix}Geen beschermingszone van een waterstaatswerk in het plangebied "
                  "in deze bron.", ref)]


ROAD_TYPES = {"R": "rijksweg", "P": "provinciale weg", "G": "gemeentelijke weg", "W": "waterschapsweg",
              "T": "overige weg"}


def _rule_roads(record, ref, prefix):
    f = record["features"]
    if not f:
        return [_item("AFLEIDING", "geluid", f"{prefix}Geen wegvakken binnen {record['buffer_m']} m in het NWB.", ref)]
    items = []
    by_type = {}
    for x in f:
        by_type.setdefault(x["properties"].get("wegbehsrt", "?"), []).append(x)
    for code, group in sorted(by_type.items()):
        label = ROAD_TYPES.get(code, "weg (beheerder onbekend)")
        streets = sorted({x["properties"].get("stt_naam") or x["properties"].get("wegnummer") or x["id"] for x in group})
        items.append(_item("BRONFEIT", "geluid", f"{prefix}{len(group)} wegvak(ken) {label} "
                           f"{_where(group[0]['distance_m'])}: {', '.join(streets[:4])}"
                           f"{' e.a.' if len(streets) > 4 else ''}.", ref))
    if by_type.keys() & {"R", "P"}:
        items.append(_item("RISICO", "geluid", "Rijks- of provinciale weg binnen 250 m: geluidbelasting op "
                           "nieuwe geluidgevoelige gebouwen is waarschijnlijk relevant; akoestisch onderzoek "
                           "wegverkeerslawaai nodig.", ref, "HOOG"))
    else:
        items.append(_item("RISICO", "geluid", "Lokale wegen binnen 250 m: geluidbelasting hangt af van "
                           "verkeersintensiteit en snelheid; toets of akoestisch onderzoek nodig is.", ref, "MIDDEL"))
    return items


def _rule_rail(record, ref, prefix):
    f = record["features"]
    if f:
        return [_item("BRONFEIT", "geluid", f"{prefix}Spoorweg {_where(f[0]['distance_m'])}.", ref),
                _item("RISICO", "geluid", "Spoorweg binnen 300 m: akoestisch onderzoek spoorweglawaai en "
                      "trillingen nodig; mogelijk ook externe veiligheid (vervoer gevaarlijke stoffen).", ref, "HOOG")]
    return [_item("AFLEIDING", "geluid", f"{prefix}Geen spoorweg binnen {record['buffer_m']} m gevonden.", ref)]


RULES = {"N2000": _rule_n2000, "RCE_VLAKKEN": _rule_heritage, "RCE_PUNTEN": _rule_heritage,
         "WATERKERING": _rule_kering, "BESCHERMINGSZONE": _rule_zone, "NWB_WEGEN": _rule_roads,
         "SPOOR": _rule_rail}

STANDARD_QUESTIONS = {
    "water": [_item("ONDERZOEKSVRAAG", "water", "Watertoets met het waterschap: hoeveel extra verharding, "
                    "hoeveel waterberging is nodig en waar?", "STANDAARD")],
    "geluid": [_item("ONDERZOEKSVRAAG", "geluid", "Ligt het plangebied binnen een aandachtsgebied geluid van weg, "
                     "spoor of industrie (Omgevingswet)? Zo ja: akoestisch onderzoek.", "STANDAARD")],
    "natuur": [_item("ONDERZOEKSVRAAG", "natuur", "Quickscan flora en fauna: welke beschermde soorten kunnen "
                     "voorkomen (bijvoorbeeld vleermuizen, huismus, gierzwaluw bij sloop)?", "STANDAARD")],
    "bodem": [_item("ONZEKER", "bodem", "Er is geen open landelijke bron voor bodemkwaliteit gekoppeld. "
                    "Bodemkwaliteit is daarom niet getoetst.", "STANDAARD"),
              _item("ONDERZOEKSVRAAG", "bodem", "Verkennend bodemonderzoek (NEN 5740) voor de "
                    "omgevingsvergunning bouwen.", "STANDAARD"),
              _item("ONDERZOEKSVRAAG", "bodem", "Asbestinventarisatie bij sloop en asbest in bodem (NEN 5707) "
                    "waar verdacht.", "STANDAARD"),
              _item("ONDERZOEKSVRAAG", "bodem", "Grondverzet: PFAS en kwaliteit af te voeren grond.", "STANDAARD")],
    "erfgoed": [_item("ONDERZOEKSVRAAG", "erfgoed", "Archeologie: welke verwachtingswaarde en vrijstellingsgrens "
                      "gelden in het omgevingsplan? Zo nodig bureauonderzoek.", "STANDAARD")],
}


def report_items(result):
    """Platte lijst in het itemformaat van de A01 Rapportmaker (kind, text, ref)."""
    return [dict(kind=i["kind"], text=f"{THEME_TITLES[i['theme']]}: {i['text']}", ref=f"A08:{i['ref']}",
                 **({"severity": i["severity"]} if i["severity"] else {}))
            for theme in result["themes"] for i in theme["items"]]


def verify_evidence(result, evidence_dir):
    """Controleer dat opgeslagen ruwe antwoorden ongewijzigd zijn (sha256)."""
    evidence_dir = Path(evidence_dir)
    checked = 0
    for source in result["sources"]:
        if "raw_file" not in source:
            continue
        body = (evidence_dir / source["raw_file"]).read_bytes()
        if raw_response_hash(body) != source["raw_sha256"]:
            raise ValueError(f"Hash wijkt af voor {source['key']}")
        checked += 1
    return checked


class TestdataThemeTransport:
    """Levert synthetische TESTDATA-antwoorden per bronsleutel. Nooit netwerk."""

    def __init__(self, bodies):
        self.__bodies = dict(bodies)
        self.requests = []

    def get(self, request):
        self.requests.append(request)
        key = next((s.key for s in SOURCES if request.url.startswith(s.items_url + "?")), None)
        if key not in self.__bodies:
            raise OSError("Geen TESTDATA-antwoord voor deze bron")
        body = self.__bodies[key]
        if isinstance(body, str):
            body = body.encode("utf-8")
        elif not isinstance(body, bytes):
            body = json.dumps(body).encode("utf-8")
        return HttpResponse(200, (("Content-Type", "application/geo+json"),), body, ResponseOrigin.TESTDATA)


KIND_LABEL = {"BRONFEIT": "Bronfeit", "AFLEIDING": "Afleiding", "ONZEKER": "Onzeker", "RISICO": "Risico",
              "ONDERZOEKSVRAAG": "Onderzoeksvraag"}
SIGNAL_TEXT = {"ONBEKEND": "Onbekend (niet getoetst)", "HOOG": "Hoog risico", "AANDACHT": "Aandacht nodig", "GEEN_SIGNAAL": "Geen signaal in de bronnen"}
COVERAGE_TEXT = {"BRONNEN_OPGEHAALD": "bronnen opgehaald", "GEDEELTELIJK": "deels opgehaald",
                 "NIET_GETOETST": "niet getoetst (bronnen niet beschikbaar)", "ALLEEN_HANDMATIG": "alleen handmatige controle"}


def render_markdown(result):
    """Leesbaar overzicht in eenvoudig Nederlands; bedoeld als bijlage bij het eindrapport."""
    lines = [f"# Thema-toets (A08) {result['plan_scope']['label']}".rstrip(), ""]
    if result["is_testdata"]:
        lines += ["> **TESTDATA**: dit overzicht gebruikt synthetische voorbeeldbronnen, geen echte brondata.", ""]
    bbox = ", ".join(f"{v:.0f}" for v in result["plan_scope"]["bbox"])
    lines += [f"- Plangebied (RD, EPSG:28992): {bbox}", f"- Gemaakt: {result['generated_at']}",
              f"- Vingerafdruk: `{result['fingerprint'][:16]}`", "", f"_{result['disclaimer']}_", "",
              "## Overzicht", "", "| Thema | Signaal | Dekking | Risico's | Onderzoeksvragen |", "|---|---|---|---|---|"]
    for t in result["themes"]:
        count = lambda k: sum(1 for i in t["items"] if i["kind"] == k)
        lines.append(f"| {t['title']} | {SIGNAL_TEXT[t['signal']]} | {COVERAGE_TEXT[t['coverage']]} | "
                     f"{count('RISICO')} | {count('ONDERZOEKSVRAAG')} |")
    for t in result["themes"]:
        lines += ["", f"## {t['title']}", ""]
        for kind in ("RISICO", "BRONFEIT", "AFLEIDING", "ONZEKER", "ONDERZOEKSVRAAG"):
            for i in (i for i in t["items"] if i["kind"] == kind):
                sev = f" ({i['severity'].lower()})" if i["severity"] else ""
                lines.append(f"- **{KIND_LABEL[kind]}{sev}**: {i['text']} _[{i['ref']}]_")
    lines += ["", "## Bronnen en herkomst", "", "| Bron | Beheerder | Status | Objecten | SHA-256 |", "|---|---|---|---|---|"]
    for s in result["sources"]:
        sha = s.get("raw_sha256", "")[:16] or "-"
        lines.append(f"| {s['title']} | {s['owner']} | {s['status']}{' (afgekapt)' if s['truncated'] else ''} | "
                     f"{s['feature_count']} | `{sha}` |")
    return "\n".join(lines) + "\n"
