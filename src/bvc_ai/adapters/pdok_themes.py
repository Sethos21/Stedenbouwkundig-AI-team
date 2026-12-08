"""Begrensde HTTPS GET voor de A08 thema-bronnen. Alleen vaste PDOK-collecties.

Geen willekeurige URL's, geen redirects, geen credentials. Live verkeer vereist dat de
bron in LIVE_APPROVED_SOURCES staat (besluit Seth, 8 dec 2026) en een expliciete live opt-in.
"""
from urllib.parse import urlencode

from bvc_ai.adapters.pdok_live import PDOKLiveGetTransport
from bvc_ai.adapters.source_transport import GetRequest
from bvc_ai.domain import theme_check
from bvc_ai.domain.theme_check import GEOJSON, MAX_BYTES, PAGE_LIMIT, RD_URI, SOURCE_BY_KEY, TIMEOUT, bbox_text


def theme_request(source, scope):
    pairs = (("bbox", bbox_text(scope.buffered(source.buffer_m))), ("bbox-crs", RD_URI),
             ("crs", RD_URI), ("f", "json"), ("limit", str(PAGE_LIMIT)))
    return GetRequest(source.items_url + "?" + urlencode(pairs), pairs,
                      (("Accept", GEOJSON),), TIMEOUT, MAX_BYTES)


def validate_theme_request(request, scope):
    """Weigert alles behalve exact het vaste verzoek voor een vrijgegeven bron."""
    approved = theme_check.LIVE_APPROVED_SOURCES
    if not isinstance(request, GetRequest) or request.method != "GET":
        raise ValueError("GET-verzoek vereist")
    matches = [s for s in SOURCE_BY_KEY.values() if request.url.startswith(s.items_url + "?")]
    if len(matches) != 1:
        raise ValueError("Onbekend thema-endpoint")
    source = matches[0]
    if source.key not in approved:
        raise PermissionError(f"Bron {source.key} is (nog) niet vrijgegeven voor live gebruik")
    if request != theme_request(source, scope):
        raise ValueError("Alleen het vaste begrensde thema-verzoek is toegestaan")
    return source


class PDOKThemeTransport(PDOKLiveGetTransport):
    """Hergebruikt de begrensde PDOK GET (deadline, bytecap, geen redirects)."""

    def __init__(self, scope):
        self._scope = scope

    def _validate_request(self, request):
        validate_theme_request(request, self._scope)
