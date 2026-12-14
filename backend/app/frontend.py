import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException


def mount_frontend(app: FastAPI, directory: str | os.PathLike | None = None) -> bool:
    """Serve the built React app from the API server, so one free host runs everything.

    Does nothing (returns False) when there is no build, e.g. in local development
    where Vite serves the frontend.

    The site is not mounted at "/": a root mount would swallow every path and break the
    API's own 404/405 and trailing-slash redirects. Instead, hashed assets are mounted at
    /assets, "/" returns index.html, and a browser (Accept: text/html) that hits an unknown
    GET path gets index.html so deep links and refreshes work. API clients still get JSON 404s.
    """
    root = Path(directory or os.getenv("FRONTEND_DIR", Path(__file__).resolve().parent.parent / "static")).resolve()
    index = root / "index.html"
    if not index.is_file():
        return False

    if (root / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def site_root() -> FileResponse:
        return FileResponse(index)

    @app.exception_handler(StarletteHTTPException)
    async def spa_fallback(request: Request, exc: StarletteHTTPException):
        is_get = request.method == "GET"
        wants_page = is_get and "text/html" in request.headers.get("accept", "")
        if exc.status_code == 404 and is_get and not request.url.path.startswith("/assets/"):
            # Real files from the build (manifest, icons) are served whatever the Accept header says.
            candidate = (root / request.url.path.lstrip("/")).resolve()
            if candidate.is_file() and root in candidate.parents:
                return FileResponse(candidate)
            # A missing hashed asset must stay a real 404, or a broken script tag would "load" HTML.
            if wants_page:
                return FileResponse(index)
        return await http_exception_handler(request, exc)

    return True
