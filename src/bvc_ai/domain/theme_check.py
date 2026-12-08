"""A08 Thema-toets: vaste bronnencatalogus en gesloten plangebiedscope.

De thema-toets geeft signalen, geen vergunningadvies of besluit. Iedere bron staat
hier vast (host, pad, collectie, buffer). Live ophalen mag uitsluitend voor bronnen
in LIVE_APPROVED_SOURCES; die set verandert alleen na een expliciet besluit van Seth
(AGENTS.md, besluit 8 december 2026).
"""
from dataclasses import dataclass
import math

THEMES = ("water", "geluid", "natuur", "bodem", "erfgoed")
THEME_TITLES = {
    "water": "Water en waterveiligheid", "geluid": "Geluid", "natuur": "Natuur en stikstof",
    "bodem": "Bodem", "erfgoed": "Cultureel erfgoed",
}
HOST = "api.pdok.nl"
RD_URI = "http://www.opengis.net/def/crs/EPSG/0/28992"
GEOJSON = "application/geo+json"
PAGE_LIMIT = 100
MAX_BYTES = 4 * 1024 * 1024
TIMEOUT = 30.0
# Grenzen voor een plangebied: binnen Nederland (RD) en maximaal 2 km per zijde.
RD_BOUNDS = (0.0, 280000.0, 300000.0, 625000.0)
MAX_PLAN_SIDE = 2000.0


@dataclass(frozen=True)
class ThemeSource:
    key: str
    theme: str
    title: str
    owner: str
    base_path: str
    collection: str
    buffer_m: int
    name_fields: tuple
    keep_fields: tuple = ()

    @property
    def items_url(self):
        return f"https://{HOST}/{self.base_path}/collections/{self.collection}/items"


# Collectienamen gecontroleerd tegen de PDOK-collectielijsten (8 dec 2026). Attribuutnamen
# behalve NWB zijn niet bevestigd; daarom leest de toets namen alleen optioneel.
SOURCES = (
    ThemeSource("N2000", "natuur", "Natura 2000-gebieden", "RVO (via PDOK)",
                "rvo/natura2000/ogc/v1", "natura2000", 3000,
                ("naam_n2k", "naam", "name", "sitename")),
    ThemeSource("RCE_VLAKKEN", "erfgoed", "Rijksmonumenten en beschermde gezichten (vlakken)",
                "RCE (via PDOK)", "rce/beschermde-gebieden-cultuurhistorie/ogc/v1",
                "rce_inspire_polygons", 100, ("text", "naam", "sitename", "name", "legalfoundationdocument")),
    ThemeSource("RCE_PUNTEN", "erfgoed", "Rijksmonumenten (punten)", "RCE (via PDOK)",
                "rce/beschermde-gebieden-cultuurhistorie/ogc/v1", "rce_inspire_points", 100,
                ("text", "naam", "sitename", "name", "legalfoundationdocument")),
    ThemeSource("WATERKERING", "water", "Waterkeringen (waterschappen, IMWA)", "Waterschappen (via PDOK)",
                "hwh/waterschappen-keringen-imwa/ogc/v1", "waterkering", 100,
                ("naam", "name", "soortwaterkering", "categorie")),
    ThemeSource("BESCHERMINGSZONE", "water", "Beschermingszones waterstaatswerken", "Waterschappen (via PDOK)",
                "hwh/waterschappen-zoneringen-imwa/ogc/v1", "beschermingszone", 0,
                ("naam", "name", "typezone", "soortzone")),
    ThemeSource("NWB_WEGEN", "geluid", "Nationaal Wegenbestand (wegvakken)", "Rijkswaterstaat (via PDOK)",
                "rws/nationaal-wegenbestand-wegen/ogc/v1", "wegvakken", 250,
                ("stt_naam", "wegnummer"), ("wegbehsrt", "wegnummer", "stt_naam", "wegbehnaam")),
    ThemeSource("SPOOR", "geluid", "Spoorwegen (spooras)", "ProRail (via PDOK)",
                "prorail/spoorwegen/ogc/v1", "spooras", 300, ("naam", "name", "baanvak")),
)
SOURCE_BY_KEY = {s.key: s for s in SOURCES}

# Vrijgegeven door Seth op 8 december 2026 (keuze "Ja, alle zeven vrijgeven"). Alleen de vaste
# verzoeken hierboven; een nieuwe bron vraagt een nieuw besluit.
LIVE_APPROVED_SOURCES = frozenset({"N2000", "RCE_VLAKKEN", "RCE_PUNTEN", "WATERKERING",
                                   "BESCHERMINGSZONE", "NWB_WEGEN", "SPOOR"})

# Handmatige controles: geen open landelijke API gekoppeld; altijd zichtbaar als werk.
MANUAL_CHECKS = {
    "water": ("Klimaateffectatlas (overstroming, wateroverlast, hitte)", "Legger en keur van het waterschap"),
    "geluid": ("Geluidbelastingkaarten en geluidproductieplafonds (Atlas Leefomgeving)",
               "Gemeentelijke wegen: verkeersintensiteit bij de gemeente"),
    "natuur": ("Natuurnetwerk Nederland (provincie)", "Nationale Databank Flora en Fauna (NDFF)"),
    "bodem": ("Bodemloket (bekende verontreinigingen en onderzoeken)",
              "Gemeentelijke bodemkwaliteitskaart en bodemfunctiekaart"),
    "erfgoed": ("Provinciale cultuurhistorische waarden (omgevingsverordening)",
                "Gemeentelijke monumenten (gemeente)"),
}


@dataclass(frozen=True)
class PlanScope:
    """Plangebied als RD-rechthoek (EPSG:28992), in meters."""
    minx: float
    miny: float
    maxx: float
    maxy: float
    label: str = ""

    def __post_init__(self):
        values = (self.minx, self.miny, self.maxx, self.maxy)
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
            raise ValueError("Plangebied vereist eindige RD-coördinaten")
        if not (self.minx < self.maxx and self.miny < self.maxy):
            raise ValueError("Plangebied vereist minx<maxx en miny<maxy")
        bx0, by0, bx1, by1 = RD_BOUNDS
        if not (bx0 <= self.minx and self.maxx <= bx1 and by0 <= self.miny and self.maxy <= by1):
            raise ValueError("Plangebied ligt buiten het Nederlandse RD-bereik")
        if self.maxx - self.minx > MAX_PLAN_SIDE or self.maxy - self.miny > MAX_PLAN_SIDE:
            raise ValueError("Plangebied is groter dan 2 km per zijde")
        if not isinstance(self.label, str) or len(self.label) > 200:
            raise ValueError("Label maximaal 200 tekens")

    @classmethod
    def around(cls, x, y, half_side=100.0, label=""):
        if type(half_side) not in (int, float) or not 0 < half_side <= MAX_PLAN_SIDE / 2:
            raise ValueError("Halve zijde tussen 0 en 1000 m vereist")
        return cls(round(x - half_side, 3), round(y - half_side, 3),
                   round(x + half_side, 3), round(y + half_side, 3), label)

    @property
    def bbox(self):
        return (self.minx, self.miny, self.maxx, self.maxy)

    def buffered(self, meters):
        return (round(self.minx - meters, 3), round(self.miny - meters, 3),
                round(self.maxx + meters, 3), round(self.maxy + meters, 3))


def bbox_text(bbox):
    return ",".join(f"{v:.3f}" for v in bbox)


def envelope_distance(envelope, bbox):
    """Afstand tussen twee rechthoeken; 0 bij overlap. Ondergrens van de echte afstand."""
    dx = max(bbox[0] - envelope[2], envelope[0] - bbox[2], 0.0)
    dy = max(bbox[1] - envelope[3], envelope[1] - bbox[3], 0.0)
    return math.hypot(dx, dy)
