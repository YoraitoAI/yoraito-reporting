"""Branded reports: customise cover pages and reports to match your brand."""

from __future__ import annotations

from typing import Any

from .board_pack import build_pdf, build_pptx


def branded_pdf(title: str, lines: list[str], brand: dict[str, Any] | None = None,
                commentary: str | None = None) -> bytes:
    brand = brand or {}
    cover_title = brand.get("cover_title", title)
    # Prepend brand header to lines
    branded_lines = [f"[{brand.get('company_name', '')}]", cover_title] + lines
    return build_pdf(cover_title, branded_lines, commentary=commentary)


def branded_pptx(title: str, slides: list[str], brand: dict[str, Any] | None = None,
                 commentary: str | None = None) -> bytes:
    brand = brand or {}
    cover_title = brand.get("cover_title", title)
    return build_pptx(cover_title, slides, commentary=commentary)