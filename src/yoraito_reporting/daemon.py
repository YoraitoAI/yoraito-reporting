"""FastAPI daemon for yoraito-reporting."""

from __future__ import annotations

import os

from fastapi import FastAPI

from yoraito_reporting import __version__
from yoraito_reporting.web.app import app as web_app

DEFAULT_PORT = 17922


def create_app() -> FastAPI:
    return web_app


def run(host: str = "127.0.0.1", port: int = DEFAULT_PORT) -> None:
    import uvicorn

    uvicorn.run(create_app(), host=host, port=port)