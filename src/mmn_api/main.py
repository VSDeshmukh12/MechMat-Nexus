"""FastAPI application factory.   Start (from the project folder):  python -m uvicorn mmn_api.main:app --app-dir src --host 127.0.0.1 --port 8000"""
import logging, time, uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from . import API_VERSION
from .config import Settings
from .state import AppState
from .services.common import ApiError
from .routers import health, materials, properties, predict, recommend, compare, performance

log = logging.getLogger("mmn.api")
DESCRIPTION = """MechMat Nexus - AI-Powered Engineering Material Intelligence Platform (API).
All values come from the supplied handbook dataset or from validated models trained on it. Predictions are model estimates, not measurements.
Su/Sy minimum-vs-typical status is not established by the dataset; units are provisional."""

def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO), format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.mmn = AppState(settings); log.info("MMN API %s started", API_VERSION); yield
    app = FastAPI(title="MechMat Nexus API", version=API_VERSION, description=DESCRIPTION, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type", "Accept"], allow_credentials=False)

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        t0 = time.perf_counter()
        response = await call_next(request)
        log.info("%s %s -> %d (%.0f ms)", request.method, request.url.path, response.status_code, (time.perf_counter() - t0) * 1000)
        return response

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        log.warning("%s %s -> %d %s", request.method, request.url.path, exc.status, exc.message)
        return JSONResponse(status_code=exc.status, content=dict(detail=exc.message, **exc.extra))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # FastAPI's default echoes the offending input, which can be NaN/Infinity and then cannot be serialised as JSON. Report only where/why.
        errs = [dict(loc=[str(x) for x in e.get("loc", ())], msg=str(e.get("msg", "")), type=str(e.get("type", ""))) for e in exc.errors()]
        log.warning("%s %s -> 422 %s", request.method, request.url.path, errs[:3])
        return JSONResponse(status_code=422, content=dict(detail=errs))

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        eid = uuid.uuid4().hex[:8]; log.exception("unhandled error %s on %s %s", eid, request.method, request.url.path)
        return JSONResponse(status_code=500, content=dict(detail="Internal server error. Please report the error_id.", error_id=eid))

    for r in (health, materials, properties, predict, recommend, compare, performance): app.include_router(r.router)

    @app.get("/", include_in_schema=False)
    def root(): return dict(name="MechMat Nexus API", version=API_VERSION, docs="/docs", health="/api/health")
    return app

app = create_app()
