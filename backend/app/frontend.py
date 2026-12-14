import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


def mount_frontend(app: FastAPI, directory: str | os.PathLike | None = None) -> bool:
    """Serve the built React app from the API server, so one free host runs everything.

    Does nothing (returns False) when there is no build, e.g. in local development
    where Vite serves the frontend. Call this after every API route is registered.
    """
    path = Path(directory or os.getenv("FRONTEND_DIR", Path(__file__).resolve().parent.parent / "static"))
    if not (path / "index.html").is_file():
        return False
    app.mount("/", StaticFiles(directory=path, html=True), name="frontend")
    return True
