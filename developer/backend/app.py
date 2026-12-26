"""GilMate local/static web + API entrypoint.

Run from the repository root with:
    python -m uvicorn developer.backend.app:app --host 127.0.0.1 --port 8000
"""

import asyncio
import json
import logging
import os
import time
from collections import deque
from math import ceil
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .models import ErrorResponse, PlaceSearchRequest, PlaceSearchResponse, RecommendationRequest, RecommendationResponse
from .providers import GraphHopperProvider, ProviderError, choose_failure, demo_candidates, demo_search
from .routing import CandidateInvalid, rank_routes, validate_candidate

# Disable default access logs: URI queries and provider URLs may contain a location/key.
for name in ("uvicorn.access", "httpx", "httpcore"):
    logging.getLogger(name).disabled = True
    logging.getLogger(name).setLevel(logging.CRITICAL + 1)

RECOMMENDATION_DEADLINE_SECONDS = 4.5
SEARCH_DEADLINE_SECONDS = 3.0
LIVE_SEEDS = ((0, 0.9), (1, 1.0), (2, 1.1))


class ProcessRateLimit:
    """A small initial global live request budget; stores timestamps, not IP/address/user."""
    def __init__(self, limit: int = 12, window: float = 60.0):
        self.limit, self.window = limit, window
        self.timestamps: deque[float] = deque()

    def check(self):
        now = time.monotonic()
        while self.timestamps and now - self.timestamps[0] >= self.window:
            self.timestamps.popleft()
        if len(self.timestamps) >= self.limit:
            remaining = max(1, ceil(self.window - (now - self.timestamps[0])))
            raise ProviderError(429, remaining)
        self.timestamps.append(now)


def _error(request: Request, status: int, code: str, message: str, retry_after: int | None = None):
    headers = {"Cache-Control": "no-store"}
    if retry_after is not None:
        headers["Retry-After"] = str(max(1, retry_after))
    return JSONResponse(status_code=status, headers=headers, content=ErrorResponse(
        code=code, message=message, request_id=getattr(request.state, "request_id", uuid4().hex)
    ).model_dump(mode="json"))


async def _live_candidates(provider: GraphHopperProvider, request: RecommendationRequest):
    """At most 3 concurrent provider requests, no retry in this first implementation."""
    tasks = [asyncio.create_task(provider.round_trip(request, seed, factor)) for seed, factor in LIVE_SEEDS]
    errors: list[ProviderError] = []
    routes = []
    unsupported = 0
    try:
        done, pending = await asyncio.wait(tasks, timeout=RECOMMENDATION_DEADLINE_SECONDS)
        for task in pending:
            errors.append(ProviderError(504))
            task.cancel()
        # Preserve seed order regardless of provider completion order.
        for task in tasks:
            if task not in done:
                continue
            try:
                outcome = task.result()
                if outcome.unsupported:
                    unsupported += 1
                if outcome.candidate is not None:
                    route = validate_candidate(outcome.candidate, request, "live")
                    if route is not None:
                        routes.append(route)
            except ProviderError as e:
                errors.append(e)
            except (CandidateInvalid, ValueError, TypeError):
                errors.append(ProviderError(502))
            except Exception:
                errors.append(ProviderError(503))
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    return rank_routes(routes, request), errors, "unsupported_area" if unsupported == len(tasks) else "no_eligible_routes"


def create_app(*, mode: str | None = None, environment: str | None = None, api_key: str | None = None,
               provider: GraphHopperProvider | None = None, live_request_limit: int = 12) -> FastAPI:
    chosen_mode = (mode if mode is not None else os.environ.get("GILMATE_MODE", "synthetic")).strip().lower()
    env = (environment if environment is not None else os.environ.get("GILMATE_ENV", "development")).strip().lower()
    key = (api_key if api_key is not None else os.environ.get("GRAPHHOPPER_API_KEY", "")).strip()
    if env not in {"development", "test", "staging", "production"}:
        raise RuntimeError("GILMATE_ENV must be development, test, staging or production.")
    if chosen_mode not in {"synthetic", "live"}:
        raise RuntimeError("GILMATE_MODE must be synthetic or live.")
    if env in {"production", "staging"} and chosen_mode != "live":
        raise RuntimeError("Synthetic mode is forbidden in staging/production.")
    if env in {"production", "staging"} and not key:
        raise RuntimeError("The live provider is not configured.")
    live_ready = chosen_mode == "live" and bool(key)
    live_provider = provider if provider is not None else GraphHopperProvider(key)
    limiter = ProcessRateLimit(limit=live_request_limit)
    app = FastAPI(title="GilMate", version="0.3.0")

    @app.middleware("http")
    async def request_boundary(request: Request, call_next):
        request.state.request_id = uuid4().hex
        if request.url.path.startswith("/api/"):
            try:
                content_length = request.headers.get("Content-Length")
                if content_length is not None and int(content_length) > 16_384:
                    return _error(request, 400, "invalid_request", "요청 크기가 너무 커요.")
                response = await call_next(request)
            except Exception:
                # Do not propagate raw exceptions (may contain provider URLs, keys, addresses).
                return _error(request, 503, "provider_unavailable", ProviderError.MESSAGES[503][1])
            response.headers["Cache-Control"] = "no-store"
            return response
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, _exc: RequestValidationError):
        # Do not echo Pydantic's input or request body.
        return _error(request, 422, "invalid_request", "입력 조건을 확인해 주세요.")

    @app.exception_handler(ProviderError)
    async def provider_error(request: Request, exc: ProviderError):
        return _error(request, exc.status, exc.code, exc.message, exc.retry_after if exc.status == 429 else None)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/api/v1/config")
    async def config():
        # live_ready means credentials configured, not successful live routing validation.
        return {"data_mode": chosen_mode, "live_ready": live_ready}

    @app.post("/api/v1/places/search", response_model=PlaceSearchResponse, response_model_exclude_none=True)
    async def search_places(body: PlaceSearchRequest, request: Request):
        if chosen_mode == "synthetic":
            places = demo_search(body.q)
        else:
            if not live_ready:
                raise ProviderError(503)
            limiter.check()
            try:
                places = await asyncio.wait_for(live_provider.search(body.q), SEARCH_DEADLINE_SECONDS)
            except TimeoutError:
                raise ProviderError(504) from None
        return PlaceSearchResponse(request_id=request.state.request_id, data_mode=chosen_mode, places=places)

    @app.post("/api/v1/recommendations", response_model=RecommendationResponse, response_model_exclude_none=True)
    async def recommendations(body: RecommendationRequest, request: Request):
        if chosen_mode == "synthetic":
            candidates = demo_candidates(body)
            routes = rank_routes([r for c in candidates if (r := validate_candidate(c, body, "synthetic")) is not None], body)
            errors = []
            reason = "no_eligible_routes" if candidates else "unsupported_area"
        else:
            if not live_ready:
                raise ProviderError(503)
            limiter.check()
            routes, errors, reason = await _live_candidates(live_provider, body)
        if routes:
            return RecommendationResponse(request_id=request.state.request_id, data_mode=chosen_mode,
                status="ok", routes=routes, partial=bool(errors),
                warnings=["some_candidates_unavailable"] if errors else [])
        if errors:
            raise choose_failure(errors)
        return RecommendationResponse(request_id=request.state.request_id, data_mode=chosen_mode,
            status="no_results", routes=[], partial=False, warnings=[], reason=reason)

    # The checked-in shared OpenAPI contract is authoritative; FastAPI model generation
    # alone does not capture cross-field runtime requirements and upstream error cases.
    contract_path = Path(__file__).resolve().parents[2] / "shared" / "contracts" / "openapi.json"
    if contract_path.is_file():
        app.openapi = lambda: json.loads(contract_path.read_text(encoding="utf-8-sig"))

    # Register API and docs before the catch-all frontend mount (same origin, no CORS needed).
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
    return app


app = create_app()
