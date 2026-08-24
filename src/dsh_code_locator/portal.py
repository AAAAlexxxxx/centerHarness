"""FastAPI control plane and launch portal for managed Harness sessions."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from urllib.parse import urlencode

import uvicorn
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict

from .platform_config import CatalogError, PlatformCatalog, load_catalog
from .platform_orchestrator import LaunchRequest, PlatformOrchestrator
from .session_store import SessionStore

PACKAGE_ROOT = Path(__file__).parent


class LaunchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str


def _catalog_view(catalog: PlatformCatalog) -> dict[str, object]:
    return {
        "modes": [
            {
                "id": item.id,
                "display_name": item.display_name,
                "description": item.description,
            }
            for item in catalog.modes.values()
        ],
    }


def create_app(
    catalog_path: str | Path | None = None,
    *,
    orchestrator: PlatformOrchestrator | None = None,
) -> FastAPI:
    """Create the portal with injectable orchestration for tests."""
    resolved_catalog_path = Path(catalog_path or os.environ.get("PLATFORM_CONFIG", "config/platform.json"))
    catalog = orchestrator.catalog if orchestrator is not None else load_catalog(resolved_catalog_path)
    if orchestrator is None:
        store_path = Path(os.environ.get("PLATFORM_DATABASE", str(catalog.runtime.session_state_root / "platform.sqlite3")))
        orchestrator = PlatformOrchestrator(catalog, SessionStore(store_path))

    app = FastAPI(title="DeepSeek Harness Workspace Platform", version="0.3.0")
    templates = Jinja2Templates(directory=str(PACKAGE_ROOT / "templates"))
    app.mount("/static", StaticFiles(directory=str(PACKAGE_ROOT / "static")), name="static")
    app.state.catalog = catalog
    app.state.orchestrator = orchestrator

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/catalog")
    def catalog_api() -> dict[str, object]:
        return _catalog_view(catalog)

    @app.get("/api/sessions")
    def list_sessions() -> list[dict[str, object]]:
        return [record.to_dict() for record in orchestrator.store.list()]

    @app.post("/api/sessions", status_code=201)
    async def launch_api(body: LaunchBody) -> dict[str, object]:
        try:
            record = await asyncio.to_thread(orchestrator.launch, LaunchRequest(**body.model_dump()))
        except (CatalogError, ValueError, OSError, RuntimeError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        return record.to_dict()

    @app.delete("/api/sessions/{session_id}")
    async def stop_api(session_id: str, remove_workspace: bool = False) -> dict[str, object]:
        try:
            record = await asyncio.to_thread(orchestrator.stop, session_id, remove_workspace=remove_workspace)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="session not found") from error
        except (ValueError, OSError, RuntimeError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        return record.to_dict()

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request, error: str = "") -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "catalog": _catalog_view(catalog),
                "sessions": orchestrator.store.list(),
                "error": error,
            },
        )

    @app.post("/sessions")
    async def launch_form(
        mode: str = Form(),
    ) -> RedirectResponse:
        try:
            record = await asyncio.to_thread(
                orchestrator.launch,
                LaunchRequest(mode=mode),
            )
        except (CatalogError, ValueError, OSError, RuntimeError) as error:
            return RedirectResponse(url=f"/?{urlencode({'error': str(error)})}", status_code=303)
        return RedirectResponse(url=record.url, status_code=303)

    @app.post("/sessions/{session_id}/stop")
    async def stop_form(session_id: str) -> RedirectResponse:
        try:
            await asyncio.to_thread(orchestrator.stop, session_id)
        except (KeyError, ValueError, OSError, RuntimeError) as error:
            return RedirectResponse(url=f"/?{urlencode({'error': str(error)})}", status_code=303)
        return RedirectResponse(url="/", status_code=303)

    return app


def main() -> None:
    """Serve the control-plane API and portal."""
    if not sys.platform.startswith("linux"):
        raise SystemExit("the platform service is supported only inside Linux or WSL2")
    app = create_app()
    uvicorn.run(
        app,
        host=os.environ.get("PLATFORM_HOST", "127.0.0.1"),
        port=int(os.environ.get("PLATFORM_PORT", "8090")),
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
