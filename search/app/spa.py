"""Serve the compiled SPA with a history-mode fallback.

The webapp uses clean URLs (e.g. `/create`). On a reload the browser asks the server for that path,
which is no file: the SPA's `index.html` must answer it so the client-side router can take over.
"""

from pathlib import Path, PurePosixPath

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope


class SPAStaticFiles(StaticFiles):
    """StaticFiles that returns `index.html` for unknown extension-less paths.

    - an existing file is served as is;
    - a missing path **without** a file extension (a client-side route) -> `index.html`, 200;
    - a missing path **with** an extension (e.g. `/missing.js`) stays 404, so a broken asset
      fails loudly instead of being answered with HTML.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or not is_client_route(path):
                raise
            return await super().get_response("index.html", scope)
        if response.status_code == 404 and is_client_route(path):  # html=True may serve a 404.html
            return await super().get_response("index.html", scope)
        return response


def is_client_route(path: str) -> bool:
    """True if `path` looks like a client-side route (its last segment has no file extension)."""
    return PurePosixPath(path).suffix == ""


def mount_spa(app: FastAPI, static_dir: Path) -> bool:
    """Mount the SPA at `/` if `static_dir` exists. Call it last so API routes win.

    :returns: True if mounted, False if the build does not exist (e.g. before `npm run build`).
    """
    if not static_dir.is_dir():
        return False
    app.mount("/", SPAStaticFiles(directory=static_dir, html=True), name="static")
    return True
