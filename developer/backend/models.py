"""Request and response shapes, derived from the shared API v0.3 contract."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Coordinate(StrictModel):
    lat: Annotated[float, Field(ge=-90, le=90)]
    lng: Annotated[float, Field(ge=-180, le=180)]

    def point(self) -> tuple[float, float]:
        return (self.lng, self.lat)


class PlaceSearchRequest(StrictModel):
    q: Annotated[str, Field(min_length=1, max_length=100)]

    @field_validator("q")
    @classmethod
    def nonblank(cls, q: str) -> str:
        if not q.strip():
            raise ValueError("Blank query")
        return q.strip()


class RecommendationRequest(StrictModel):
    start: Coordinate
    duration_minutes: Literal[20, 30, 45, 60]
    preference: Literal["balanced", "park", "low_incline"]

    @field_validator("duration_minutes", mode="before")
    @classmethod
    def integer_minutes(cls, value):
        if type(value) is not int:
            raise ValueError("Duration must be an integer")
        return value


class Place(StrictModel):
    id: Annotated[str, Field(min_length=1)]
    label: Annotated[str, Field(min_length=1)]
    coordinate: Coordinate
    provider: Annotated[str, Field(min_length=1)]


class PlaceSearchResponse(StrictModel):
    request_id: str
    data_mode: Literal["synthetic", "live"]
    places: Annotated[list[Place], Field(max_length=10)]


class LineString(StrictModel):
    # Positions are validated for finite WGS84 bounds by routing.py.
    type: Literal["LineString"] = "LineString"
    coordinates: Annotated[list[tuple[float, float]], Field(min_length=2)]


class Evidence(StrictModel):
    kind: Literal["park", "low_incline"]
    status: Literal["verified", "not_present", "unknown"]
    source: Annotated[str, Field(min_length=1)] | None = None
    detail: Annotated[str, Field(min_length=1)] | None = None

    @field_validator("source", "detail")
    @classmethod
    def nonblank_detail(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Blank evidence detail")
        return value

    @model_validator(mode="after")
    def evidence_requires_source(self):
        if self.status in {"verified", "not_present"} and not (self.source and self.detail):
            raise ValueError("Source and detail required for a known feature status")
        return self


class Route(StrictModel):
    id: Annotated[str, Field(min_length=1)]
    title: Annotated[str, Field(min_length=1)]
    mode: Literal["walking"] = "walking"
    distance_meters: Annotated[float, Field(gt=0)]
    duration_seconds: Annotated[float, Field(gt=0)]
    route_type: Literal["loop", "out_and_back"]
    geometry: LineString
    start_offset_meters: Annotated[float, Field(ge=0, le=100)]
    end_offset_meters: Annotated[float, Field(ge=0, le=100)]
    return_gap_meters: Annotated[float, Field(ge=0, le=20)]
    provider: Annotated[str, Field(min_length=1)]
    evidence: Annotated[list[Evidence], Field(min_length=2, max_length=2)]
    description: Annotated[str, Field(min_length=1)]
    description_source: Literal["template"] = "template"

    @field_validator("evidence")
    @classmethod
    def unique_feature_kinds(cls, evidence: list[Evidence]) -> list[Evidence]:
        if {e.kind for e in evidence} != {"park", "low_incline"}:
            raise ValueError("Exactly one evidence record per kind is required")
        return evidence


class RecommendationResponse(StrictModel):
    request_id: str
    data_mode: Literal["synthetic", "live"]
    status: Literal["ok", "no_results"]
    routes: Annotated[list[Route], Field(max_length=3)]
    partial: bool = False
    warnings: list[Literal["some_candidates_unavailable"]] = Field(default_factory=list)
    reason: Literal["no_eligible_routes", "unsupported_area"] | None = None
    message: str | None = None

    @model_validator(mode="after")
    def consistent_result(self):
        if len({r.id for r in self.routes}) != len(self.routes):
            raise ValueError("Route ids must be unique")
        if self.status == "ok":
            if not self.routes or self.reason is not None:
                raise ValueError("An ok result requires routes and no reason")
        elif self.routes or self.reason is None or self.partial or self.warnings:
            raise ValueError("No-results requires a reason and no routes/partial/warnings")
        if self.warnings != (["some_candidates_unavailable"] if self.partial else []):
            raise ValueError("Partial warnings mismatch")
        return self


class ErrorResponse(StrictModel):
    code: Literal[
        "invalid_request", "rate_limited", "provider_invalid_response",
        "provider_unavailable", "provider_timeout"
    ]
    message: str
    request_id: str
