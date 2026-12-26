"""Provider boundary. No live-data call occurs in synthetic mode or mock tests."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Literal

import httpx

from .models import Coordinate, Place, RecommendationRequest
from .routing import Candidate, CandidateInvalid, distance_m, geometry_length, line_points, point, positive_number

# HTTP client debug/access logs may otherwise reveal query strings, keys or location.
logging.getLogger("httpx").disabled = True
logging.getLogger("httpcore").disabled = True

PROVIDER_TIMEOUT_SECONDS = 2.0
PROVIDER_ORIGIN = "https://graphhopper.com"
MAX_PROVIDER_BYTES = 2_000_000


class ProviderError(Exception):
    MESSAGES = {
        429: ("rate_limited", "요청 한도에 도달했어요. 잠시 기다린 후 다시 시도해 주세요."),
        502: ("provider_invalid_response", "경로 제공자의 응답을 확인하지 못했어요. 다시 시도해 주세요."),
        503: ("provider_unavailable", "경로 제공자에 연결할 수 없어요. 잠시 후 다시 시도해 주세요."),
        504: ("provider_timeout", "경로를 확인하는 데 시간이 오래 걸렸어요. 다시 시도해 주세요."),
    }

    def __init__(self, status: int, retry_after: int = 60):
        self.status = status
        self.code, self.message = self.MESSAGES[status]
        self.retry_after = max(1, retry_after)
        super().__init__(self.code)


@dataclass(frozen=True)
class Outcome:
    candidate: Candidate | None = None
    unsupported: bool = False


DEMO_PLACES = (
    ("demo-square", "가상 출발점 · 데모 광장", (0.0, 0.0)),
    ("demo-garden", "가상 출발점 · 데모 정원", (0.01, 0.01)),
)
SYNTHETIC_PROVIDER = "GilMate synthetic (가상 데이터)"


def demo_search(q: str) -> list[Place]:
    normalized = q.lower().strip()
    if normalized in {"데모", "가상", "demo"}:
        matches = DEMO_PLACES
    else:
        matches = tuple(p for p in DEMO_PLACES if normalized in p[1].lower())
    return [Place(id=id_, label=label, coordinate=Coordinate(lng=xy[0], lat=xy[1]), provider=SYNTHETIC_PROVIDER)
            for id_, label, xy in matches]


def demo_candidates(request: RecommendationRequest) -> list[Candidate]:
    # Never synthesize at an arbitrary real-world coordinate; only known demo anchors.
    anchor = next((xy for _, _, xy in DEMO_PLACES if distance_m(request.start.point(), xy) <= 1.0), None)
    if anchor is None:
        return []
    x, y = anchor
    candidates = []
    for idx, factor, (dx, dy) in ((1, 1.0, (1, 1)), (2, 0.95, (-1, 1)), (3, 1.10, (1, -1))):
        duration = request.duration_minutes * 60 * factor
        # Scenario only: fictional rectangular geometry + fictional duration; not live routing.
        width = duration * 1.2 / 4.0 / 111_195.0
        points = (anchor, (x + dx * width, y), (x + dx * width, y + dy * width),
                  (x, y + dy * width), anchor)
        candidates.append(Candidate(id=f"demo-route-{idx}", title=f"가상 코스 {idx}",
            distance=geometry_length(points), seconds=duration, points=points,
            provider=SYNTHETIC_PROVIDER, data_mode="synthetic"))
    return candidates


class GraphHopperProvider:
    """GraphHopper foot / round_trip adapter. Real Seoul support not yet verified."""

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None):
        self._key = api_key
        self._transport = transport

    async def _request(self, method: str, path: str, *, params=None, json=None, allow_no_path=False):
        if not self._key:
            raise ProviderError(503)
        # Fixed origin; do not follow redirects, log requests or expose upstream content.
        query = {**(params or {}), "key": self._key}
        try:
            async with httpx.AsyncClient(base_url=PROVIDER_ORIGIN, transport=self._transport,
                                        timeout=PROVIDER_TIMEOUT_SECONDS, follow_redirects=False, trust_env=False) as client:
                async with asyncio.timeout(PROVIDER_TIMEOUT_SECONDS):
                    async with client.stream(method, path, params=query, json=json) as response:
                        status = response.status_code
                        retry = response.headers.get("Retry-After", "60")
                        if status == 429:
                            raise ProviderError(429, int(retry) if retry.isascii() and retry.isdigit() and len(retry) <= 8 else 60)
                        if status in {401, 403, 503}:
                            raise ProviderError(503)
                        if status in {408, 504}:
                            raise ProviderError(504)
                        if status >= 500:
                            raise ProviderError(503 if status == 500 else 502)
                        if not (200 <= status < 300 or (allow_no_path and status == 400)):
                            raise ProviderError(502)
                        chunks, total = [], 0
                        async for chunk in response.aiter_bytes():
                            total += len(chunk)
                            if total > MAX_PROVIDER_BYTES:
                                raise ProviderError(502)
                            chunks.append(chunk)
            import json as jsonlib
            try:
                data = jsonlib.loads(b"".join(chunks))
            except (ValueError, UnicodeDecodeError):
                raise ProviderError(502) from None
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError(504) from None
        except httpx.TransportError:
            raise ProviderError(503) from None
        if not isinstance(data, dict):
            raise ProviderError(502)
        if status == 400:
            # Match a small, fixed set of structured exception identifiers only. Never pass
            # through provider message (it may contain the user's address/coordinates).
            hints = data.get("hints")
            identifiers = {h.get("details") for h in hints if isinstance(h, dict) and isinstance(h.get("details"), str)} if isinstance(hints, list) else set()
            if identifiers & {"com.graphhopper.util.exceptions.PointNotFoundException", "com.graphhopper.util.exceptions.PointOutOfBoundsException"}:
                return Outcome(unsupported=True)
            if identifiers & {"com.graphhopper.util.exceptions.ConnectionNotFoundException"}:
                return Outcome()
            raise ProviderError(502)
        return data

    async def search(self, q: str) -> list[Place]:
        data = await self._request("GET", "/api/1/geocode", params={"q": q, "limit": 10})
        hits = data.get("hits") if isinstance(data, dict) else None
        if not isinstance(hits, list) or len(hits) > 100:
            raise ProviderError(502)
        places, seen = [], set()
        try:
            for hit in hits:
                if not isinstance(hit, dict) or not isinstance(hit.get("point"), dict):
                    raise CandidateInvalid()
                xy = point((hit["point"].get("lng"), hit["point"].get("lat")))
                pieces = []
                for key in ("name", "street", "housenumber", "city", "state", "country"):
                    item = hit.get(key)
                    if isinstance(item, str) and item.strip() and item.strip() not in pieces:
                        pieces.append(item.strip()[:120])
                if not pieces:
                    raise CandidateInvalid()
                label = " · ".join(pieces)
                identity = (label, xy)
                if identity not in seen:
                    seen.add(identity)
                    places.append(Place(id=f"gh-place-{len(places)+1}", label=label,
                                        coordinate=Coordinate(lng=xy[0], lat=xy[1]), provider="GraphHopper"))
                if len(places) == 10:
                    break
        except (CandidateInvalid, ValueError, TypeError):
            raise ProviderError(502) from None
        return places

    async def round_trip(self, request: RecommendationRequest, seed: int, factor: float) -> Outcome:
        # Initial distance is ONLY a request hint; never used to claim ETA or route distance.
        payload = {
            "profile": "foot", "algorithm": "round_trip",
            "round_trip.distance": round(request.duration_minutes * 60 * 1.25 * factor),
            "round_trip.seed": seed,
            "points": [[request.start.lng, request.start.lat]],
            "points_encoded": False, "instructions": False, "elevation": False,
        }
        data = await self._request("POST", "/api/1/route", json=payload, allow_no_path=True)
        if isinstance(data, Outcome):
            return data
        paths = data.get("paths")
        if not isinstance(paths, list):
            raise ProviderError(502)
        if not paths:
            return Outcome()
        try:
            route = paths[0]
            if not isinstance(route, dict):
                raise CandidateInvalid()
            if "profile" in route and route["profile"] != "foot":
                raise CandidateInvalid()
            # GraphHopper time is milliseconds; output ETA in seconds.
            candidate = Candidate(id=f"live-route-{seed}", title=f"순환 산책 코스 {seed+1}",
                distance=positive_number(route.get("distance")), seconds=positive_number(route.get("time"))/1000.0,
                points=line_points(route.get("points")), provider="GraphHopper")
            return Outcome(candidate=candidate)
        except (CandidateInvalid, ValueError, TypeError):
            raise ProviderError(502) from None


def choose_failure(errors: list[ProviderError]) -> ProviderError:
    """Do not hide a provider failure as a valid no_results outcome."""
    for status in (429, 504, 503, 502):
        matching = [e for e in errors if e.status == status]
        if matching:
            return max(matching, key=lambda e: e.retry_after) if status == 429 else matching[0]
    return ProviderError(503)
