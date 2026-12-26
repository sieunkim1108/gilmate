"""HTTP contract and mocked live-provider tests. No network call or real key used."""

import copy
import json
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from shared.contracts.verify_contract import schema, semantic_synthetic_check, validate

from .app import create_app
from .models import Evidence, RecommendationRequest, Route
from .providers import GraphHopperProvider, ProviderError, demo_candidates
from .routing import CandidateInvalid, rank_routes, validate_candidate


SEARCH = "/api/v1/places/search"
ROUTES = "/api/v1/recommendations"
REQ = {"start": {"lat": 0.0, "lng": 0.0}, "duration_minutes": 20, "preference": "balanced"}
MOCK_KEY = "test-key-never-a-real-secret"


def synthetic_client():
    return TestClient(create_app(mode="synthetic", environment="test", api_key=""))


def mocked_live(handler, limit=12):
    provider = GraphHopperProvider(MOCK_KEY, transport=httpx.MockTransport(handler))
    return TestClient(create_app(mode="live", environment="test", api_key=MOCK_KEY, provider=provider,
                                 live_request_limit=limit))


def assert_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    validate(body, schema("Error"))
    assert body["code"] == code
    assert response.headers["Cache-Control"] == "no-store"
    assert MOCK_KEY not in response.text


def mock_path(seed, factor=1.0):
    candidate = demo_candidates(RecommendationRequest.model_validate(REQ))[seed % 3]
    return {
        "paths": [{"time": candidate.seconds * 1000 * factor, "distance": candidate.distance,
                   "points": {"type": "LineString", "coordinates": [list(p) for p in candidate.points]}}]
    }


def test_health_config_and_contract():
    client = synthetic_client()
    assert client.get("/health").json() == {"status": "ok"}
    config = client.get("/api/v1/config").json()
    assert config == {"data_mode": "synthetic", "live_ready": False}
    validate(config, schema("ConfigResponse"))
    assert client.get("/openapi.json").json()["info"]["version"] == "0.3.0"


@pytest.mark.parametrize("q,count", [("demo", 2), ("데모", 2), ("가상", 2),
                                     ("광장", 1), ("정원", 1), ("서울역", 0)])
def test_synthetic_search(q, count):
    response = synthetic_client().post(SEARCH, json={"q": q})
    assert response.status_code == 200
    data = response.json()
    validate(data, schema("PlaceSearchResponse"))
    assert data["data_mode"] == "synthetic" and len(data["places"]) == count
    for place in data["places"]:
        assert "가상" in place["label"]
        assert "synthetic" in place["provider"]


@pytest.mark.parametrize("minutes", [20, 30, 45, 60])
@pytest.mark.parametrize("start", [{"lat": 0.0, "lng": 0.0}, {"lat": 0.01, "lng": 0.01}])
def test_synthetic_routes_are_valid_demo_only(minutes, start):
    request = {**REQ, "start": start, "duration_minutes": minutes}
    response = synthetic_client().post(ROUTES, json=request)
    assert response.status_code == 200
    data = response.json()
    validate(data, schema("RecommendationResponse"))
    semantic_synthetic_check(request, data)
    assert data["status"] == "ok" and len(data["routes"]) == 3
    assert not data["partial"] and "reason" not in data
    assert data["routes"][0]["duration_seconds"] == minutes * 60
    for route in data["routes"]:
        assert route["evidence"] == [{"kind": "park", "status": "unknown"}, {"kind": "low_incline", "status": "unknown"}]
        assert "가상" in route["description"]


def test_synthetic_rejects_real_location():
    response = synthetic_client().post(ROUTES, json={**REQ, "start": {"lat": 37.55, "lng": 126.97}})
    body = response.json()
    validate(body, schema("RecommendationResponse"))
    assert body["status"] == "no_results" and body["reason"] == "unsupported_area" and body["routes"] == []


@pytest.mark.parametrize("body", [{"q": ""}, {"q": "   "}, {"q": "a" * 101}, {"q": 123}, {"q": "demo", "extra": True}])
def test_invalid_search_sanitized(body):
    assert_error(synthetic_client().post(SEARCH, json=body), 422, "invalid_request")


@pytest.mark.parametrize("changes", [{"duration_minutes": 21}, {"duration_minutes": "20"}, {"duration_minutes": 20.0},
                                      {"preference": "unavailable"}, {"start": {"lat": 91, "lng": 0}},
                                      {"start": {"lat": 0, "lng": "private-address"}}, {"extra": "private-address"}])
def test_invalid_route_request_sanitized(changes):
    response = synthetic_client().post(ROUTES, json={**REQ, **changes})
    assert_error(response, 422, "invalid_request")
    assert "private-address" not in response.text


def test_live_not_configured_never_falls_back():
    client = TestClient(create_app(mode="live", environment="test", api_key=""))
    assert client.get("/api/v1/config").json() == {"data_mode": "live", "live_ready": False}
    assert_error(client.post(SEARCH, json={"q": "demo"}), 503, "provider_unavailable")
    assert_error(client.post(ROUTES, json=REQ), 503, "provider_unavailable")


@pytest.mark.parametrize("env", ["prod", "stagng", " "])
def test_unknown_environment_fails_closed(env):
    with pytest.raises(RuntimeError, match="GILMATE_ENV"):
        create_app(mode="synthetic", environment=env, api_key="")


@pytest.mark.parametrize("env", ["production", "staging"])
def test_release_mode_guard(env):
    with pytest.raises(RuntimeError):
        create_app(mode="synthetic", environment=env, api_key="")
    with pytest.raises(RuntimeError):
        create_app(mode="live", environment=env, api_key="")


def test_live_mock_search_and_three_provider_roundtrips(caplog):
    seen = []

    def handler(request):
        assert request.url.host == "graphhopper.com"
        assert request.url.params["key"] == MOCK_KEY
        if request.url.path == "/api/1/geocode":
            assert request.method == "GET" and request.url.params["q"] == "mock public place"
            return httpx.Response(200, json={"hits": [{"name": "Mock park", "city": "Mock city", "point": {"lat": 0., "lng": 0.}}]})
        assert request.url.path == "/api/1/route" and request.method == "POST"
        payload = json.loads(request.content)
        assert payload["profile"] == "foot" and payload["algorithm"] == "round_trip"
        assert payload["points"] == [[0., 0.]] and payload["points_encoded"] is False
        assert payload["elevation"] is False and payload["instructions"] is False
        seed = payload["round_trip.seed"]
        seen.append(seed)
        return httpx.Response(200, json=mock_path(seed))

    client = mocked_live(handler)
    assert client.get("/api/v1/config").json() == {"data_mode": "live", "live_ready": True}
    response = client.post(SEARCH, json={"q": "mock public place"})
    validate(response.json(), schema("PlaceSearchResponse"))
    assert response.json()["places"][0]["label"] == "Mock park · Mock city"
    response = client.post(ROUTES, json=REQ)
    assert response.status_code == 200 and sorted(seen) == [0, 1, 2]
    body = response.json()
    validate(body, schema("RecommendationResponse"))
    assert body["data_mode"] == "live" and body["status"] == "ok" and len(body["routes"]) == 3
    assert all(route["provider"] == "GraphHopper" and route["description_source"] == "template" for route in body["routes"])
    assert "mock public place" not in caplog.text and MOCK_KEY not in caplog.text


@pytest.mark.parametrize("upstream,expected,code", [(429, 429, "rate_limited"), (503, 503, "provider_unavailable"),
    (401, 503, "provider_unavailable"), (504, 504, "provider_timeout"), (400, 502, "provider_invalid_response")])
def test_provider_errors(upstream, expected, code):
    def handler(_):
        return httpx.Response(upstream, headers={"Retry-After": "13"}, json={"message": "secret raw upstream coordinates"})
    client = mocked_live(handler)
    for path, body in [(SEARCH, {"q": "mock private address"}), (ROUTES, REQ)]:
        response = client.post(path, json=body)
        assert_error(response, expected, code)
        assert "secret raw upstream" not in response.text
        if expected == 429:
            assert response.headers["Retry-After"] == "13"


def test_provider_timeout_and_raw_error_not_echoed(caplog):
    def handler(request):
        raise httpx.ReadTimeout("mock private address and key " + MOCK_KEY, request=request)
    response = mocked_live(handler).post(ROUTES, json=REQ)
    assert_error(response, 504, "provider_timeout")
    assert "mock private address" not in response.text and MOCK_KEY not in caplog.text


def test_partial_live_result():
    def handler(request):
        if json.loads(request.content)["round_trip.seed"] == 0:
            return httpx.Response(200, json=mock_path(0))
        return httpx.Response(503, json={})
    data = mocked_live(handler).post(ROUTES, json=REQ).json()
    validate(data, schema("RecommendationResponse"))
    assert data["data_mode"] == "live" and data["status"] == "ok" and len(data["routes"]) == 1
    assert data["partial"] and data["warnings"] == ["some_candidates_unavailable"]


def test_genuine_empty_live_result():
    data = mocked_live(lambda _: httpx.Response(200, json={"paths": []})).post(ROUTES, json=REQ).json()
    validate(data, schema("RecommendationResponse"))
    assert data["status"] == "no_results" and data["reason"] == "no_eligible_routes"


def test_unsupported_area_when_provider_explicitly_reports_it():
    response = mocked_live(lambda _: httpx.Response(400, json={"hints": [{"details": "com.graphhopper.util.exceptions.PointNotFoundException"}]})).post(ROUTES, json=REQ)
    data = response.json()
    validate(data, schema("RecommendationResponse"))
    assert data["status"] == "no_results" and data["reason"] == "unsupported_area"


def test_provider_empty_plus_failure_is_not_genuine_no_results():
    def handler(request):
        seed = json.loads(request.content)["round_trip.seed"]
        return httpx.Response(503 if seed == 0 else 200, json={"paths": []})
    assert_error(mocked_live(handler).post(ROUTES, json=REQ), 503, "provider_unavailable")


@pytest.mark.parametrize("bad", [None, {"paths": [{"time": 1, "distance": "fake-key", "points": {}}]}, {"paths": [{"profile": "car"}]}])
def test_malformed_geometry_is_provider_error(bad):
    response = mocked_live(lambda _: httpx.Response(200, json=bad)).post(ROUTES, json=REQ)
    assert_error(response, 502, "provider_invalid_response")


def test_missing_provider_rate_header_has_positive_service_retry_after():
    response = mocked_live(lambda _: httpx.Response(429)).post(ROUTES, json=REQ)
    assert_error(response, 429, "rate_limited")
    assert int(response.headers["Retry-After"]) > 0


def test_global_live_limit():
    client = mocked_live(lambda _: httpx.Response(200, json={"hits": []}), limit=1)
    assert client.post(SEARCH, json={"q": "public place"}).status_code == 200
    response = client.post(ROUTES, json=REQ)
    assert_error(response, 429, "rate_limited")
    assert int(response.headers["Retry-After"]) > 0


@pytest.mark.parametrize("seconds,expected", [(959, False), (960, True), (1200, True), (1440, True), (1441, False)])
def test_boundary_eta_inclusive(seconds, expected):
    request = RecommendationRequest.model_validate(REQ)
    candidate = replace(demo_candidates(request)[0], seconds=float(seconds))
    assert (validate_candidate(candidate, request, "synthetic") is not None) == expected


def test_validation_offsets_and_duplicate_reverse():
    request = RecommendationRequest.model_validate(REQ)
    cand = demo_candidates(request)[0]
    outside = replace(cand, points=tuple((x + 0.002, y) for x, y in cand.points))
    assert validate_candidate(outside, request, "synthetic") is None
    with pytest.raises(CandidateInvalid):
        validate_candidate(replace(cand, mode="driving"), request, "synthetic")
    with pytest.raises(CandidateInvalid):
        validate_candidate(cand, request, "live")
    a = validate_candidate(cand, request, "synthetic")
    b = validate_candidate(replace(cand, id="reverse", points=tuple(reversed(cand.points))), request, "synthetic")
    assert len(rank_routes([a, b], request)) == 1


def test_model_feature_constraints():
    with pytest.raises(ValidationError):
        Evidence(kind="park", status="verified")
    with pytest.raises(ValidationError):
        Evidence(kind="low_incline", status="not_present")
    request = RecommendationRequest.model_validate(REQ)
    route = validate_candidate(demo_candidates(request)[0], request, "synthetic").model_dump()
    invalid = copy.deepcopy(route)
    invalid["evidence"][1]["kind"] = "park"
    with pytest.raises(ValidationError):
        Route.model_validate(invalid)
