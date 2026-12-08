"""A03 Stedenbouwkundige: scenario-overzicht uit een Ontwerplus-taak (alleen-lezen).

Leest de actuele A02-plangebiedgrens, de bestaande (niet-bebouwbare) objecten en de
A03-varianten met hun aannames, en laat de rekenkern oppervlakten en programma
berekenen. Schrijft niets naar de Store en wijzigt geen status.
"""
from bvc_ai.domain.design import current_output, decision_variants
from bvc_ai.domain.scenarios import MAX_SCENARIOS, calculate_scenario, comparison


def _output(task, step):
    try:
        return current_output(task, step)
    except ValueError:
        return None


def scenario_overview(task):
    """Geeft None als A02 of A03_HYPOTHESIS nog geen actuele uitkomst heeft."""
    a02, hypothesis = _output(task, "A02"), _output(task, "A03_HYPOTHESIS")
    if a02 is None or hypothesis is None:
        return None
    registry = task["geometry_registry"]
    source_objects = [o for o in task["objects"] if o["revision_id"] == a02["revision_id"]]
    boundary = next((o for o in source_objects if o["object_type"] == "PROJECT_BOUNDARY"), None)
    if boundary is None:
        raise ValueError("A02 heeft geen plangebiedgrens vastgelegd; scenario's niet berekenbaar")
    exclusions = [dict(id=o["object_id"], label=o["properties"].get("description", o["object_type"]),
                       coordinates=registry[o["geometry_ref"]]["coordinates"])
                  for o in source_objects if o["object_type"] == "EXISTING_FEATURE"]
    objects = {o["object_id"]: o for o in task["objects"]}
    scenarios = []
    for variant in decision_variants(task)[:MAX_SCENARIOS]:
        integrated = bool(variant["integrated_object_ids"])
        ids = variant["integrated_object_ids"] if integrated else variant["object_ids"]
        fields = [dict(id=oid, coordinates=registry[objects[oid]["geometry_ref"]]["coordinates"],
                       density_per_ha=objects[oid]["properties"]["density_per_ha"])
                  for oid in ids if objects[oid]["object_type"] == "DEVELOPMENT_FIELD"]
        if not variant["assumptions"]:
            scenarios.append(dict(name=variant["name"], strategy=variant["strategy"], variant_id=variant["variant_id"],
                                  integrated=integrated, calculation=None))
            continue
        calculation = calculate_scenario(
            name=variant["name"], strategy=variant["strategy"],
            plangebied=registry[boundary["geometry_ref"]]["coordinates"], bouwvelden=fields,
            assumptions=variant["assumptions"], exclusions=exclusions,
            basis_label=("Uitgewerkt ontwerp na verwerking van A04/A05/A08 (" + (variant["integration_revision_id"] or "") + ")")
            if integrated else "Eerste hypothese (" + variant["hypothesis_revision_id"] + ")")
        scenarios.append(dict(name=variant["name"], strategy=variant["strategy"], variant_id=variant["variant_id"],
                              integrated=integrated, calculation=calculation))
    calculated = [s["calculation"] for s in scenarios if s["calculation"]]
    return dict(scenarios=scenarios, comparison=comparison(calculated) if calculated else [],
                plangebied_ref=boundary["object_id"], crs=registry[boundary["geometry_ref"]].get("crs"))


INPUT_KEYS = {"project_id", "source_status", "crs", "plangebied", "niet_bebouwbaar", "scenarios"}
SOURCE_STATUSES = {"TESTDATA", "GEBRUIKERSINVOER"}


def scenarios_from_input(data):
    """Losse A03-berekening uit een invoerbestand (plangebied, niet-bebouwbare zones, max. twee scenario's).

    De invoer is nooit een officiële bron: de bronstatus is TESTDATA of GEBRUIKERSINVOER en
    blijft zichtbaar in de uitkomst. Geometrie in meters (bijvoorbeeld RD New, EPSG:28992).
    """
    if not isinstance(data, dict) or set(data) != INPUT_KEYS:
        raise ValueError("Invoer vereist precies: " + ", ".join(sorted(INPUT_KEYS)))
    if data["source_status"] not in SOURCE_STATUSES:
        raise ValueError("source_status moet TESTDATA of GEBRUIKERSINVOER zijn; officiële bronnen lopen via A02")
    scenarios = data["scenarios"]
    if not isinstance(scenarios, list) or not 1 <= len(scenarios) <= MAX_SCENARIOS:
        raise ValueError("Geef één of twee scenario's op")
    if len({s.get("name") for s in scenarios}) != len(scenarios):
        raise ValueError("Scenarionamen moeten uniek zijn")
    exclusions = data["niet_bebouwbaar"]
    if not isinstance(exclusions, list) or any(not isinstance(z, dict) or set(z) != {"id", "label", "coordinates"} for z in exclusions):
        raise ValueError("niet_bebouwbaar: lijst met id, label en coordinates")
    results = []
    for scenario in scenarios:
        if not isinstance(scenario, dict) or set(scenario) != {"name", "strategy", "bouwvelden", "assumptions"}:
            raise ValueError("Scenario vereist name, strategy, bouwvelden en assumptions")
        fields = scenario["bouwvelden"]
        if not isinstance(fields, list) or any(not isinstance(f, dict) or set(f) != {"id", "coordinates", "density_per_ha"} for f in fields):
            raise ValueError("bouwvelden: lijst met id, coordinates en density_per_ha")
        results.append(calculate_scenario(name=scenario["name"], strategy=scenario["strategy"],
                                          plangebied=data["plangebied"], bouwvelden=fields,
                                          assumptions=scenario["assumptions"], exclusions=exclusions,
                                          basis_label=f"Invoerbestand ({data['source_status']})"))
    return dict(project_id=data["project_id"], source_status=data["source_status"], crs=data["crs"],
                disclaimer="Indicatieve berekening. Geen bouwrecht, vergunbaarheid of besluit.",
                scenarios=results, comparison=comparison(results))
