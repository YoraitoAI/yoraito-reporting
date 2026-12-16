"""Report editor: drag-and-drop report builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .content_library import get_content, list_content


@dataclass
class ReportSection:
    id: str
    content_id: str
    position: int = 0
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class Report:
    id: str
    title: str
    sections: list[ReportSection] = field(default_factory=list)
    template_id: str | None = None
    brand: dict[str, Any] = field(default_factory=dict)
    orientation: str = "portrait"  # portrait or landscape
    page_size: str = "A4"  # A4 or Letter


def create_report(report_id: str, title: str, template_id: str | None = None) -> Report:
    r = Report(id=report_id, title=title, template_id=template_id)
    if template_id:
        from .templates import get_template
        t = get_template(template_id)
        if t:
            for i, sid in enumerate(t.get("sections", [])):
                r.sections.append(ReportSection(id=f"{report_id}_{i}", content_id=sid, position=i))
    return r


def add_section(report: Report, content_id: str, position: int | None = None) -> ReportSection:
    if position is None:
        position = len(report.sections)
    sec = ReportSection(id=f"{report.id}_{len(report.sections)}", content_id=content_id, position=position)
    report.sections.append(sec)
    report.sections.sort(key=lambda s: s.position)
    return sec


def remove_section(report: Report, section_id: str) -> bool:
    before = len(report.sections)
    report.sections = [s for s in report.sections if s.id != section_id]
    return len(report.sections) < before


def move_section(report: Report, section_id: str, new_position: int) -> bool:
    idx = None
    for i, s in enumerate(report.sections):
        if s.id == section_id:
            idx = i
            break
    if idx is None:
        return False
    sec = report.sections.pop(idx)
    new_position = max(0, min(new_position, len(report.sections)))
    report.sections.insert(new_position, sec)
    for i, s in enumerate(report.sections):
        s.position = i
    return True


def reorder_sections(report: Report, section_ids: list[str]) -> None:
    for i, sid in enumerate(section_ids):
        for s in report.sections:
            if s.id == sid:
                s.position = i
    report.sections.sort(key=lambda s: s.position)


def duplicate_section(report: Report, section_id: str) -> ReportSection | None:
    for s in report.sections:
        if s.id == section_id:
            new = ReportSection(id=f"{report.id}_{len(report.sections)}", content_id=s.content_id,
                               position=s.position + 1, config=dict(s.config))
            report.sections.append(new)
            report.sections.sort(key=lambda s: s.position)
            return new
    return None


def render_report(report: Report, data: dict[str, Any] | None = None) -> dict[str, Any]:
    sections = []
    for s in report.sections:
        content = get_content(s.content_id)
        sections.append({"section_id": s.id, "content_id": s.content_id,
                        "content": content, "config": s.config, "position": s.position})
    return {"report_id": report.id, "title": report.title, "orientation": report.orientation,
            "page_size": report.page_size, "brand": report.brand, "sections": sections,
            "data": data or {}}