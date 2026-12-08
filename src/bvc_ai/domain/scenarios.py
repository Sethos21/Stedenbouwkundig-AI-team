"""A03 Stedenbouwkundige: rekenkern voor maximaal twee indicatieve ontwikkelscenario's.

Deze module is puur en deterministisch: zij leest geometrie en expliciete aannames en
berekent oppervlakten, programma en parkeren. Iedere uitkomst draagt een soort
(AANNAME, AFLEIDING, RISICO, ONDERZOEKSVRAAG) en de formule waarmee hij is berekend.
Er is geen taalmodel, geen netwerk, geen Store-write en geen besluit. Bouwrechten of
vergunbaarheid worden nergens geclaimd.
"""
import math

from shapely.geometry import Polygon
from shapely.ops import unary_union

CALCULATION_VERSION = "A03-SCENARIO-1"
MAX_SCENARIOS = 2

# Grenzen voor plausibele aannames; daarbuiten weigert de rekenkern.
ASSUMPTION_LIMITS = {
    "bebouwingspercentage": (1, 100, "Bebouwingspercentage bouwveld (footprint)", "%"),
    "bouwlagen": (1, 20, "Gemiddeld aantal bouwlagen", "lagen"),
    "gbo_per_woning_m2": (20, 300, "Gebruiksoppervlakte (GBO) per woning", "m²"),
    "parkeernorm_per_woning": (0, 4, "Parkeernorm", "pp/woning"),
    "m2_per_parkeerplaats": (10, 40, "Ruimtebeslag per parkeerplaats incl. rijbaan", "m²"),
}
ASSUMPTION_KEYS = frozenset(ASSUMPTION_LIMITS)
# Vuistregel: gebruiksoppervlakte is circa 80% van het bruto vloeroppervlak.
GBO_BVO_RATIO = 0.8


def _nl(number, decimals=0):
    return f"{number:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def validate_assumptions(assumptions):
    if not isinstance(assumptions, dict) or set(assumptions) != ASSUMPTION_KEYS:
        raise ValueError("Scenario-aannames onvolledig of met onbekende velden: " + ", ".join(sorted(ASSUMPTION_KEYS)))
    for key, (low, high, _, _) in ASSUMPTION_LIMITS.items():
        value = assumptions[key]
        if type(value) not in {int, float} or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"Aanname {key} moet tussen {low} en {high} liggen")
    if type(assumptions["bouwlagen"]) is not int:
        raise ValueError("Aanname bouwlagen moet een geheel getal zijn")


def _polygon(coordinates, label):
    if not isinstance(coordinates, list) or len(coordinates) < 3:
        raise ValueError(f"{label}: polygoon met minimaal drie punten vereist")
    polygon = Polygon(coordinates)
    if not polygon.is_valid or polygon.area <= 0:
        raise ValueError(f"{label}: ongeldige of lege polygoon")
    return polygon


def _line(key, label, value, unit, kind, basis, decimals=0):
    return dict(key=key, label=label, value=value, unit=unit, kind=kind, basis=basis,
                text=f"{label}: {_nl(value, decimals)} {unit}".rstrip())


def calculate_scenario(*, name, strategy, plangebied, bouwvelden, assumptions, exclusions=(), basis_label=""):
    """Bereken één scenario.

    plangebied: lijst coördinaten (meters). bouwvelden: lijst dicts met id, coordinates en
    density_per_ha (woningen per hectare, aanname). exclusions: lijst dicts met id, label en
    coordinates van gebieden waar niet gebouwd mag worden (bijvoorbeeld bestaand water).
    """
    validate_assumptions(assumptions)
    if not bouwvelden:
        raise ValueError(f"Scenario {name}: minimaal één bouwveld vereist")
    site = _polygon(plangebied, "Plangebied")
    fields = []
    for field in bouwvelden:
        density = field["density_per_ha"]
        if type(density) not in {int, float} or not math.isfinite(density) or not 0 < density <= 200:
            raise ValueError(f"Bouwveld {field['id']}: dichtheid moet tussen 0 en 200 woningen/ha liggen")
        fields.append((field, _polygon(field["coordinates"], f"Bouwveld {field['id']}")))

    lines, risks = [], []
    site_m2 = site.area
    union = unary_union([p for _, p in fields])
    inside = union.intersection(site)
    overlap_m2 = sum(p.area for _, p in fields) - union.area
    outside_m2 = union.area - inside.area
    if overlap_m2 > 0.01:
        risks.append(f"Bouwvelden overlappen elkaar ({_nl(overlap_m2)} m²); overlap is niet dubbel geteld.")
    if outside_m2 > 0.01:
        risks.append(f"{_nl(outside_m2)} m² bouwveld ligt buiten het plangebied en telt niet mee.")
    for zone in exclusions:
        conflict = inside.intersection(_polygon(zone["coordinates"], zone["label"])).area
        if conflict > 0.01:
            risks.append(f"{_nl(conflict)} m² bouwveld ligt op '{zone['label']}'; daar kan niet gebouwd worden.")

    # Woningen per bouwveld: alleen het deel binnen het plangebied, zonder dubbele overlap.
    homes, claimed = 0, None
    for field, polygon in fields:
        usable = polygon.intersection(site)
        if claimed is not None:
            usable = usable.difference(claimed)
        claimed = usable if claimed is None else claimed.union(usable)
        homes += int(usable.area / 10000 * field["density_per_ha"])
    field_m2 = inside.area
    open_m2 = site_m2 - field_m2
    footprint_m2 = field_m2 * assumptions["bebouwingspercentage"] / 100
    bvo_m2 = footprint_m2 * assumptions["bouwlagen"]
    gbo_m2 = homes * assumptions["gbo_per_woning_m2"]
    parking = math.ceil(homes * assumptions["parkeernorm_per_woning"])
    parking_m2 = parking * assumptions["m2_per_parkeerplaats"]
    densities = sorted({f["density_per_ha"] for f, _ in fields})

    assumption_lines = [
        _line("dichtheid", "Netto woningdichtheid bouwveld", densities[0] if len(densities) == 1 else densities[-1],
              "woningen/ha", "AANNAME", "Aanname per bouwveld" + ("" if len(densities) == 1 else f" (bereik {densities[0]}–{densities[-1]})")),
    ] + [_line(key, label, assumptions[key], unit, "AANNAME", "Aanname scenario", 1 if key == "parkeernorm_per_woning" else 0)
         for key, (_, _, label, unit) in ASSUMPTION_LIMITS.items()]

    lines += [
        _line("plangebied_m2", "Plangebied (bruto)", site_m2, "m²", "AFLEIDING", "Oppervlakte plangebiedgrens"),
        _line("bouwveld_m2", "Bouwvelden (netto uitgeefbaar)", field_m2, "m²", "AFLEIDING", "Oppervlakte bouwvelden binnen plangebied"),
        _line("bouwveld_pct", "Aandeel bouwvelden in plangebied", 100 * field_m2 / site_m2, "%", "AFLEIDING", "bouwvelden ÷ plangebied", 1),
        _line("openbaar_m2", "Overig gebied (openbare ruimte, groen, water, wegen)", open_m2, "m²", "AFLEIDING", "plangebied − bouwvelden"),
        _line("woningen", "Woningen (indicatief)", homes, "woningen", "AFLEIDING", "per bouwveld: oppervlakte (ha) × dichtheid, naar beneden afgerond"),
        _line("dichtheid_bruto", "Bruto woningdichtheid", homes / (site_m2 / 10000), "woningen/ha", "AFLEIDING", "woningen ÷ plangebied (ha)", 1),
        _line("footprint_m2", "Bebouwd oppervlak (footprint)", footprint_m2, "m²", "AFLEIDING", "bouwvelden × bebouwingspercentage"),
        _line("gsi", "GSI (bebouwd ÷ bouwveld)", footprint_m2 / field_m2, "", "AFLEIDING", "footprint ÷ bouwvelden", 2),
        _line("bvo_m2", "Bruto vloeroppervlak (BVO)", bvo_m2, "m²", "AFLEIDING", "footprint × bouwlagen"),
        _line("fsi", "FSI (BVO ÷ plangebied)", bvo_m2 / site_m2, "", "AFLEIDING", "BVO ÷ plangebied", 2),
        _line("gbo_m2", "Benodigd woonprogramma (GBO)", gbo_m2, "m²", "AFLEIDING", "woningen × GBO per woning"),
        _line("parkeerplaatsen", "Parkeerplaatsen (indicatief)", parking, "pp", "AFLEIDING", "woningen × parkeernorm, naar boven afgerond"),
        _line("parkeer_m2", "Ruimtebeslag parkeren", parking_m2, "m²", "AFLEIDING", "parkeerplaatsen × m² per plaats"),
    ]
    if gbo_m2 > bvo_m2 * GBO_BVO_RATIO:
        risks.append(f"Woonprogramma ({_nl(gbo_m2)} m² GBO) past niet in het bouwvolume "
                     f"({_nl(bvo_m2 * GBO_BVO_RATIO)} m² GBO bij {int(GBO_BVO_RATIO * 100)}% van BVO). "
                     "Verhoog bouwlagen of bebouwingspercentage, of verlaag dichtheid.")
    if parking_m2 > open_m2:
        risks.append(f"Parkeren ({_nl(parking_m2)} m²) is groter dan het overige gebied ({_nl(open_m2)} m²); "
                     "parkeren op maaiveld past niet zonder gebouwde oplossing.")
    elif open_m2 > 0 and parking_m2 > 0.5 * open_m2:
        risks.append(f"Parkeren op maaiveld neemt {_nl(100 * parking_m2 / open_m2)}% van het overige gebied in; "
                     "weinig ruimte voor groen en water.")
    questions = [
        "Toets dichtheid, bouwhoogte en parkeernorm aan het gemeentelijk beleid en het omgevingsplan.",
        "Bevestig de plangebiedgrens en de niet-bebouwbare zones met actuele bronnen.",
    ]
    return dict(
        calculation_version=CALCULATION_VERSION, name=name, strategy=strategy, basis=basis_label,
        assumptions=assumption_lines, results=lines,
        risks=[dict(kind="RISICO", text=t) for t in risks],
        questions=[dict(kind="ONDERZOEKSVRAAG", text=t) for t in questions],
        key_figures={l["key"]: l["value"] for l in lines},
        bouwveld_ids=[f["id"] for f, _ in fields],
    )


COMPARISON_ROWS = (
    ("plangebied_m2", "Plangebied", "m²", 0), ("bouwveld_m2", "Bouwvelden", "m²", 0),
    ("openbaar_m2", "Overig gebied", "m²", 0), ("woningen", "Woningen", "", 0),
    ("dichtheid_bruto", "Bruto dichtheid", "won/ha", 1), ("bvo_m2", "BVO", "m²", 0),
    ("fsi", "FSI", "", 2), ("gsi", "GSI", "", 2), ("parkeerplaatsen", "Parkeerplaatsen", "pp", 0),
)


def comparison(scenarios):
    """Kerncijfers naast elkaar; alle waarden zijn afleidingen uit aannames."""
    if len(scenarios) > MAX_SCENARIOS:
        raise ValueError("Maximaal twee scenario's")
    header = ["Kerncijfer"] + [s["name"] for s in scenarios]
    rows = [[f"{label} ({unit})" if unit else label] + [_nl(s["key_figures"][key], decimals) for s in scenarios]
            for key, label, unit, decimals in COMPARISON_ROWS]
    return [header] + rows
