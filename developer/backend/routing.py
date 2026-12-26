"""Pure route validation and ranking; no external calls or stored coordinates."""

from dataclasses import dataclass
from math import asin, cos, isfinite, radians, sin, sqrt
from typing import Literal

from .models import Evidence, LineString, RecommendationRequest, Route

Point = tuple[float, float]  # longitude, latitude

EARTH_RADIUS_M = 6_371_008.8
MAX_OFFSET_M = 100.0
MAX_RETURN_GAP_M = 20.0
TIME_TOLERANCE = 0.20
DEDUP_RATIO = 0.80
SAMPLE_STEP_M = 20.0
SAMPLE_MATCH_M = 15.0


class CandidateInvalid(Exception):
    """Provider response/geometry is inconsistent. Never expose provider values in errors."""


@dataclass(frozen=True)
class Candidate:
    id: str
    title: str
    distance: float
    seconds: float
    points: tuple[Point, ...]
    provider: str
    mode: str = "walking"
    route_type: Literal["loop", "out_and_back"] = "loop"
    data_mode: Literal["synthetic", "live"] = "live"


def distance_m(a: Point, b: Point) -> float:
    lon1, lat1, lon2, lat2 = map(radians, (*a, *b))
    v = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(max(0.0, min(1.0, v))))


def geometry_length(points: tuple[Point, ...]) -> float:
    return sum(distance_m(a, b) for a, b in zip(points, points[1:]))


def positive_number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CandidateInvalid()
    result = float(value)
    if not isfinite(result) or result <= 0:
        raise CandidateInvalid()
    return result


def point(raw: object) -> Point:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise CandidateInvalid()
    x, y = raw
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in (x, y)):
        raise CandidateInvalid()
    x, y = float(x), float(y)
    if not isfinite(x) or not isfinite(y) or abs(x) > 180 or abs(y) > 90:
        raise CandidateInvalid()
    return x, y


def line_points(raw: object) -> tuple[Point, ...]:
    if not isinstance(raw, dict) or raw.get("type") != "LineString":
        raise CandidateInvalid()
    coords = raw.get("coordinates")
    if not isinstance(coords, list) or not 4 <= len(coords) <= 20_000:
        raise CandidateInvalid()
    return tuple(point(p) for p in coords)


def unknown_evidence() -> list[Evidence]:
    # Neither a route polyline nor a missing field proves a park or low gradient.
    return [Evidence(kind="park", status="unknown"), Evidence(kind="low_incline", status="unknown")]


def _mostly_backtracking(points: tuple[Point, ...], length: float) -> bool:
    """Cheap safeguard against an exact reversed-path masquerading as a loop.

    Cannot certify topological continuity or arbitrary parallel/reversed segments.
    A live provider/fixed acceptance sample must still be validated before launch.
    """
    seen = set()
    repeated = 0.0
    for a, b in zip(points, points[1:]):
        key = tuple(sorted((tuple(round(x, 5) for x in a), tuple(round(x, 5) for x in b))))
        if key in seen:
            repeated += distance_m(a, b)
        seen.add(key)
    return repeated > 0.45 * length


def validate_candidate(candidate: Candidate, request: RecommendationRequest, expected_mode: str) -> Route | None:
    """Return validated candidate, or None only when a route is valid but ineligible.

    Invalid data raises CandidateInvalid, so a failed evaluation cannot be silently
    translated into a genuine no-results. Bounds are tentative pilot policies.
    """
    if candidate.mode != "walking" or candidate.data_mode != expected_mode or not candidate.provider.strip():
        raise CandidateInvalid()
    if candidate.route_type != "loop":
        # This MVP does not implement live out-and-back; never invent a reversal.
        raise CandidateInvalid()
    distance, seconds = positive_number(candidate.distance), positive_number(candidate.seconds)
    # Generous sanity bound (not a claimed walking speed or provider SLA).
    if not 4 <= len(candidate.points) <= 20_000 or distance > 30_000 or distance / seconds > 4:
        raise CandidateInvalid()
    points = tuple(point(p) for p in candidate.points)
    length = geometry_length(points)
    if len(set(points)) < 3 or length <= 0 or not 0.65 <= length / distance <= 1.35:
        raise CandidateInvalid()
    if _mostly_backtracking(points, length):
        return None
    start_offset, end_offset = distance_m(request.start.point(), points[0]), distance_m(request.start.point(), points[-1])
    gap = distance_m(points[0], points[-1])
    target = 60 * request.duration_minutes
    if start_offset > MAX_OFFSET_M or end_offset > MAX_OFFSET_M or gap > MAX_RETURN_GAP_M:
        return None
    if not target * (1 - TIME_TOLERANCE) <= seconds <= target * (1 + TIME_TOLERANCE):
        return None
    description = (
        "가상 데모 코스예요. 실제 길이나 산책 안내에 사용할 수 없어요."
        if expected_mode == "synthetic"
        else "보행 경로 제공자의 순환 코스예요. 공원·경사 정보와 경로까지의 실제 연결은 확인되지 않았어요."
    )
    return Route(
        id=candidate.id, title=candidate.title, distance_meters=distance,
        duration_seconds=seconds, route_type=candidate.route_type,
        geometry=LineString(coordinates=list(points)), start_offset_meters=start_offset,
        end_offset_meters=end_offset, return_gap_meters=gap, provider=candidate.provider,
        evidence=unknown_evidence(), description=description,
    )


def resample(points: list[Point]) -> list[Point]:
    """Approximately twenty-metre sampling for a conservative duplicate heuristic."""
    length = geometry_length(tuple(points))
    step = max(SAMPLE_STEP_M, length / 600.0)
    result = [points[0]]
    remaining = step
    for a, b in zip(points, points[1:]):
        part = distance_m(a, b)
        if part <= 0:
            continue
        offset = remaining
        while offset < part:
            f = offset / part
            result.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            offset += step
        remaining = offset - part
    result.append(points[-1])
    return result


def _share(samples: list[Point], other: list[Point]) -> float:
    return sum(any(distance_m(p, q) <= SAMPLE_MATCH_M for q in other) for p in samples) / len(samples)


def rank_routes(routes: list[Route], request: RecommendationRequest) -> list[Route]:
    target = request.duration_minutes * 60

    def sort_key(route: Route):
        error = abs(route.duration_seconds - target)
        time_score = max(0.0, 1.0 - error / (TIME_TOLERANCE * target))
        preference_score = int(any(e.kind == request.preference and e.status == "verified" for e in route.evidence))
        score = 0.8 * time_score + 0.2 * preference_score
        return (route.route_type != "loop", -score, error, route.distance_meters, route.id)

    kept: list[Route] = []
    samples: list[list[Point]] = []
    for route in sorted(routes, key=sort_key):
        candidate_samples = resample(route.geometry.coordinates)
        if any(min(_share(candidate_samples, old), _share(old, candidate_samples)) > DEDUP_RATIO for old in samples):
            continue
        kept.append(route)
        samples.append(candidate_samples)
        if len(kept) == 3:
            break
    return kept
