"""The Yoraito Labs brand files are served by the app and are what the desktop shell and the app icon use."""

from pathlib import Path

import pytest

from test_insights_api import client, env  # noqa: F401  (pytest fixtures)

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "src" / "yoraito_reporting" / "web" / "static" / "insights" / "brand"
FILES = ("reporting-lockup-ink-transparent.svg", "reporting-lockup-paper-transparent.svg", "mark-ink.svg", "mark-paper.svg", "app-icon.svg")


@pytest.mark.parametrize("name", FILES)
def test_each_brand_file_is_served_as_svg(client, name):
    r = client.get(f"/insights/brand/{name}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml") and r.text.lstrip().startswith("<svg")
    assert "<script" not in r.text and "onload" not in r.text                       # artwork only


@pytest.mark.parametrize("name", ["..%2Fapp.js", "..%5Capp.js", "app.js", "nope.svg", "app-icon.png", "APP-ICON.svg", "%2e%2e%2fapp-icon.svg"])
def test_only_existing_plain_svg_names_are_served(client, name):
    assert client.get(f"/insights/brand/{name}").status_code in (404, 422)


def test_the_page_uses_the_brand(client):
    page = client.get("/insights").text
    assert "/insights/brand/app-icon.svg" in page and 'content="#10192E"' in page
    js = client.get("/insights/app.js").text
    assert "/insights/brand/reporting-lockup-paper-transparent.svg" in js and "/insights/brand/mark-paper.svg" in js
    assert "#4361ee" not in js.lower()                                              # the old blue is gone from the charts
    css = client.get("/insights/app.css").text
    for colour in ("#10192E", "#FAF8F3", "#D9A441"):
        assert colour in css
    assert "#4361ee" not in css.lower() and "#14172b" not in css.lower()


def test_the_brand_colours_are_the_lockup_colours():
    ink = (BRAND / "reporting-lockup-ink-transparent.svg").read_text()
    paper = (BRAND / "reporting-lockup-paper-transparent.svg").read_text()
    assert "#10192E" in ink and "#FAF8F3" in paper and "#D9A441" in paper


def test_the_desktop_shell_is_on_brand():
    loading = (ROOT / "desktop" / "loading.html").read_text(encoding="utf-8")
    assert "#10192E" in loading and "#D9A441" in loading and "#4361ee" not in loading.lower() and "<svg" in loading
    assert "default-src 'none'" in loading and "http://" not in loading and "https://" not in loading and "<script" not in loading      # still no network, file or script access
    assert 'backgroundColor: "#10192E"' in (ROOT / "desktop" / "main.js").read_text(encoding="utf-8")


def test_the_desktop_icon_files_are_the_brand_icon():
    from PIL import Image
    png = Image.open(ROOT / "desktop" / "assets" / "icon.png").convert("RGBA")
    assert png.size == (512, 512) and png.getpixel((8, 256))[:3] == (16, 25, 46)               # ink tile
    assert any(abs(png.getpixel((x, 256))[0] - 217) < 12 and abs(png.getpixel((x, 256))[2] - 65) < 25 for x in range(40, 120))   # the gold ring
    assert Image.open(ROOT / "desktop" / "assets" / "icon.ico").info["sizes"] >= {(16, 16), (32, 32), (256, 256)}
