"""Tests of the view. As in LibreChat, it runs in a frame without an origin, and a CSP limits what it loads.

They do not use the internet: map images are replaced with an image of one color.
Run them with "uv run --group browser pytest". CHROMIUM_PATH can point to another Chromium.
"""

import base64
import json
import os
import re

import pytest

from pinmap_mcp.geo import in_japan
from pinmap_mcp.server import LINK_ORIGINS, OSM_META, TILE_ORIGIN, load_html
from pinmap_mcp.tiles import DETAILS, cut_out

sync_api = pytest.importorskip("playwright.sync_api")

HOST = "http://host.test/"
CSP = (
    f"default-src 'none'; connect-src 'none'; img-src 'self' data: {TILE_ORIGIN}; "
    f"script-src 'self' 'unsafe-inline' {TILE_ORIGIN}; style-src 'self' 'unsafe-inline' {TILE_ORIGIN}"
)
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
# Stands in for the host (the chat page)
HOST_PAGE = """<!doctype html><meta name="referrer" content="no-referrer"><body><script>
window.log = [];
window.start = (html, result, width) => {
  const frame = document.createElement("iframe");
  frame.setAttribute("sandbox", "allow-scripts allow-forms");
  frame.style.cssText = `width:${width}px;height:440px;border:0`;
  frame.srcdoc = html;
  addEventListener("message", ({ source, data }) => {
    if (source !== frame.contentWindow) return;
    log.push(data);
    const post = (message) => source.postMessage({ jsonrpc: "2.0", ...message }, "*");
    if (data.method === "ui/initialize") {
      const hostContext = window.hostContext ?? {};
      post({ id: data.id, result: { protocolVersion: "2026-01-26", hostContext, hostCapabilities: {} } });
    } else if (data.method === "ui/notifications/initialized") {
      post({ method: "ui/notifications/tool-input", params: { arguments: {} } });
      post({ method: "ui/notifications/tool-result", params: result });
    } else if (data.method === "ui/open-link" && window.linkAnswer) {
      post({ id: data.id, ...window.linkAnswer });
    }
    else if (data.id !== undefined) post({ id: data.id, result: {} });
  });
  document.body.append(frame);
};
</script>"""

TOKYO = {"name": "東京駅", "lat": 35.681236, "lng": 139.767125, "note": ""}
SENSOJI = {"name": "浅草寺", "lat": 35.714835, "lng": 139.79671, "note": ""}
PARIS = {"name": "Paris", "lat": 48.8566, "lng": 2.3522, "note": ""}
SEOUL = {"name": "Seoul", "lat": 37.5665, "lng": 126.978, "note": ""}
BUSAN = {"name": "Busan", "lat": 35.1151, "lng": 129.041, "note": ""}
TSUSHIMA = {"name": "対馬", "lat": 34.2036, "lng": 129.2886, "note": ""}


@pytest.fixture(scope="session")
def browser():
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        except sync_api.Error as error:
            # In CI, these tests must not be left out
            if os.environ.get("CI"):
                raise
            pytest.skip(f"Chromium is not available: {error}")
        yield browser
        browser.close()


class View:
    def __init__(self, browser, result, phone, locale, host_locale):
        self.requests = []
        self.errors = []
        options = {"viewport": {"width": 380, "height": 470}, "is_mobile": True, "has_touch": True}
        self.page = browser.new_page(locale=locale, **(options if phone else {}))
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("console", lambda item: item.type == "error" and self.errors.append(item.text))
        self.page.route("**/*", self.answer)
        self.page.goto(HOST)
        if host_locale:
            self.page.evaluate("(locale) => { window.hostContext = { locale }; }", host_locale)
        html = load_html().replace(
            "<head>", f'<head><meta http-equiv="Content-Security-Policy" content="{CSP}">', 1
        )
        width = 360 if phone else 720
        self.page.evaluate("([html, result, width]) => start(html, result, width)", [html, result, width])
        self.frame = self.page.frame_locator("iframe")

    def answer(self, route):
        url = route.request.url
        if url == HOST:
            return route.fulfill(content_type="text/html", body=HOST_PAGE)
        self.requests.append(url)
        return route.fulfill(content_type="image/png", body=PIXEL)

    def sent(self, method):
        return [item["params"] for item in self.page.evaluate("log") if item.get("method") == method]

    def run(self, script, argument=None):
        """Run a script inside the view."""
        return self.page.frames[1].evaluate(script, argument)

    def zooms(self):
        return {int(url.split("/")[5]) for url in self.requests}


@pytest.fixture
def show(browser):
    views = []

    def open_view(*places, connect=False, phone=False, osm=None, locale="ja-JP", host_locale=None, **extra):
        result = {"content": [], "structuredContent": {"places": list(places), "connect": connect}, **extra}
        if osm:
            result["_meta"] = {OSM_META: osm}
        views.append(View(browser, result, phone, locale, host_locale))
        return views[-1]

    yield open_view
    for view in views:
        assert view.errors == []
        assert all(url.startswith(f"{TILE_ORIGIN}/xyz/") for url in view.requests)
        view.page.close()


def test_pins_and_tiles(show):
    view = show(TOKYO, SENSOJI, connect=True)
    sync_api.expect(view.frame.locator(".pin")).to_have_text(["1", "2"])
    sync_api.expect(view.frame.locator(".leaflet-tile-loaded").first).to_be_visible()
    sync_api.expect(view.frame.locator("path.leaflet-interactive")).to_have_count(1)
    sync_api.expect(view.frame.locator(".notice")).to_have_count(0)
    sync_api.expect(view.frame.locator(".leaflet-control-attribution")).to_contain_text("地理院タイル")
    assert view.sent("ui/notifications/size-changed")[-1] == {"height": 440}
    assert max(view.zooms()) > 8


def test_links_are_opened_by_the_host(show):
    view = show(TOKYO)
    view.frame.locator(".pin").click()
    view.frame.get_by_text("Google マップで開く").click()
    view.frame.get_by_text("Apple マップで開く").click()
    view.frame.get_by_text("地理院タイル").click()
    view.page.wait_for_function("log.filter((m) => m.method === 'ui/open-link').length === 3")
    assert [params["url"] for params in view.sent("ui/open-link")] == [
        "https://www.google.com/maps/search/?api=1&query=35.681236,139.767125",
        "https://maps.apple.com/?ll=35.681236,139.767125&q=%E6%9D%B1%E4%BA%AC%E9%A7%85",
        "https://maps.gsi.go.jp/development/ichiran.html",
    ]
    sync_api.expect(view.frame.locator(".blocked")).to_have_count(0)


def test_every_link_is_declared(show, cut):
    """LibreChat refuses links to sites that are not in the CSP of the view."""
    found = set()
    for view in (show(TOKYO), show(PARIS, osm=cut(PARIS))):
        view.frame.locator(".pin").click()
        sync_api.expect(view.frame.locator(".popup")).to_be_visible()
        found |= set(view.run("[...document.querySelectorAll('a[href^=https]')].map((a) => a.origin)"))
    assert found == set(LINK_ORIGINS)


@pytest.mark.parametrize(
    "answer", [{"result": {"isError": True}}, {"error": {"code": -32000, "message": "no"}}]
)
def test_refused_links_are_explained(show, answer):
    view = show(TOKYO)
    view.page.evaluate("(answer) => { window.linkAnswer = answer; }", answer)
    view.frame.locator(".pin").click()
    for name in ("Google マップで開く", "Apple マップで開く"):
        view.frame.get_by_text(name).click()
        sync_api.expect(view.frame.locator(".blocked")).to_contain_text("リンクを開けませんでした")
    view.page.evaluate("window.linkAnswer = null")
    view.frame.get_by_text("Google マップで開く").click()
    sync_api.expect(view.frame.locator(".blocked")).to_have_count(0)


def test_text_from_the_model_is_not_html(show):
    evil = "<img src=x onerror=\"document.title='bad'\"><script>1</script>"
    view = show({**TOKYO, "name": evil, "note": evil})
    view.frame.locator(".pin").click()
    popup = view.frame.locator(".popup")
    sync_api.expect(popup.locator("b")).to_have_text(f"1. {evil}")
    sync_api.expect(popup.locator("img, script")).to_have_count(0)


@pytest.mark.parametrize("place", [PARIS, SEOUL])
def test_abroad_uses_the_world_map(show, place):
    view = show(place)
    sync_api.expect(view.frame.locator(".notice")).to_be_visible()
    sync_api.expect(view.frame.locator(".leaflet-tile-loaded").first).to_be_visible()
    sync_api.expect(view.frame.locator(".leaflet-control-attribution")).to_contain_text("Shoreline data")
    assert view.zooms() and max(view.zooms()) <= 8


@pytest.fixture
def cut(store):
    """The overseas map that the server puts in the result."""
    return lambda *places, japan=False: cut_out(
        store.archive(), [(place["lat"], place["lng"]) for place in places], DETAILS["standard"], japan
    )


# The share of the map that is drawn in the color of roads (white)
ROAD_PIXELS = """() => {
  let roads = 0, all = 0;
  for (const canvas of document.querySelectorAll("canvas.leaflet-tile-loaded")) {
    const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
    for (let i = 0; i < data.length; i += 4) {
      all++;
      if (data[i] > 250 && data[i + 1] > 250 && data[i + 2] > 250) roads++;
    }
  }
  return roads / all;
}"""


@pytest.mark.parametrize("phone", [False, True])
def test_overseas_map_is_drawn_without_requests(show, cut, phone):
    view = show(PARIS, osm=cut(PARIS), phone=phone)
    sync_api.expect(view.frame.locator("canvas.leaflet-tile-loaded").first).to_be_visible()
    credit = view.frame.locator(".leaflet-control-attribution")
    sync_api.expect(credit).to_contain_text("© OpenStreetMap contributors")
    sync_api.expect(credit).not_to_contain_text("地理院タイル")
    sync_api.expect(view.frame.locator(".notice")).to_contain_text("細かい道は省いています")
    view.page.wait_for_timeout(500)
    assert 0.0001 < view.run(ROAD_PIXELS) < 0.2
    # Tiles that are not in the result are made from larger ones
    view.run("map.setZoom(map.getMaxZoom(), { animate: false })")
    view.page.wait_for_timeout(500)
    assert view.run("document.querySelectorAll('canvas.leaflet-tile-loaded').length") > 0
    assert view.requests == []


def test_overseas_map_shows_only_the_surroundings(show, cut):
    osm = cut(PARIS)
    view = show(PARIS, osm=osm)
    sync_api.expect(view.frame.locator("canvas.leaflet-tile-loaded").first).to_be_visible()
    view.run("map.setZoom(0, { animate: false })")
    zoom, bounds = view.run("[map.getZoom(), map.options.maxBounds.toBBoxString()]")
    (south, west), (north, east) = osm["bounds"]
    assert zoom >= osm["firstZoom"] - 3
    assert [float(number) for number in bounds.split(",")] == pytest.approx([west, south, east, north])


def test_near_the_border_both_maps_are_used(show, cut):
    view = show(BUSAN, TSUSHIMA, osm=cut(BUSAN, TSUSHIMA))
    sync_api.expect(view.frame.locator("canvas.leaflet-tile-loaded").first).to_be_visible()
    assert view.requests == []
    view.run("map.setView([34.2036, 129.2886], 12, { animate: false })")
    sync_api.expect(view.frame.locator("img.leaflet-tile-loaded").first).to_be_visible()
    assert view.zooms() == {12}
    before = len(view.requests)
    view.run("map.setView([35.1151, 129.041], 13, { animate: false })")
    view.page.wait_for_timeout(500)
    assert 13 not in view.zooms() and len(view.requests) == before


def test_openstreetmap_replaces_gsi_in_japan(show, cut):
    view = show(TOKYO, SENSOJI, osm=cut(TOKYO, SENSOJI, japan=True))
    sync_api.expect(view.frame.locator("canvas.leaflet-tile-loaded").first).to_be_visible()
    credit = view.frame.locator(".leaflet-control-attribution")
    sync_api.expect(credit).to_contain_text("© OpenStreetMap contributors")
    sync_api.expect(credit).not_to_contain_text("地理院タイル")
    view.run("map.setZoom(map.getMaxZoom(), { animate: false })")
    view.page.wait_for_timeout(500)
    assert view.requests == []


def test_gsi_is_used_in_japan_until_the_data_is_ready(show):
    view = show(TOKYO, osm={"progress": 42})
    sync_api.expect(view.frame.locator(".notice")).to_contain_text("準備中です（42%）。今は国土地理院")
    sync_api.expect(view.frame.locator(".leaflet-tile-loaded").first).to_be_visible()
    assert max(view.zooms()) > 8


def test_download_progress_is_shown(show):
    view = show(PARIS, osm={"progress": 42})
    sync_api.expect(view.frame.locator(".notice")).to_contain_text("準備中です（42%）")
    sync_api.expect(view.frame.locator(".leaflet-tile-loaded").first).to_be_visible()
    assert max(view.zooms()) <= 8


def test_japan_is_the_same_in_python_and_in_the_view(show):
    view = show(TOKYO)
    points = [(lat / 2, lng / 2) for lat in range(38, 94) for lng in range(240, 312)]
    script = "(points) => points.map(([lat, lng]) => inJapan({ lat, lng }))"
    assert view.run(script, points) == [in_japan(*point) for point in points]


def test_buttons_are_large_enough_for_fingers(show):
    view = show({**TOKYO, "note": "9:00-18:00"}, phone=True)
    sizes = {
        ".leaflet-control-zoom-in": 44,
        ".leaflet-popup-close-button": 44,
        "a.button.google": 44,
        "a.button.apple": 44,
    }
    view.frame.locator(".pin").tap()
    for selector, size in sizes.items():
        box = view.frame.locator(selector).evaluate("(e) => [e.offsetWidth, e.offsetHeight]")
        assert min(box) >= size, selector
    # The popup would cover the buttons at the top
    sync_api.expect(view.frame.locator(".leaflet-control-zoom")).to_be_hidden()
    close = view.frame.get_by_role("button", name="閉じる")
    # The edge of the area also works
    close.tap(position={"x": 3, "y": 40})
    sync_api.expect(view.frame.locator(".popup")).to_have_count(0)
    sync_api.expect(view.frame.locator(".leaflet-control-zoom")).to_be_visible()


def test_photo_layer(show):
    view = show(TOKYO)
    view.frame.get_by_text("写真").click()
    view.page.wait_for_timeout(300)
    assert any("/seamlessphoto/" in url and url.endswith(".jpg") for url in view.requests), json.dumps(
        view.requests[-3:]
    )


def test_error_is_shown(show):
    view = show(isError=True)
    sync_api.expect(view.frame.locator("#message")).to_have_text("地図を表示できませんでした")


def test_split_is_explained(show):
    view = show(isError=True, structuredContent={"split": True})
    sync_api.expect(view.frame.locator("#message")).to_contain_text("地図を分けて")


@pytest.mark.parametrize("locale", ["en-US", "fr-FR"])
def test_english(show, locale):
    view = show({**TOKYO, "name": "Tokyo Station"}, osm={"progress": 42}, locale=locale)
    view.frame.locator(".pin").click()
    sync_api.expect(view.frame.locator("a.button")).to_have_text(
        ["Open in Google Maps", "Open in Apple Maps"]
    )
    sync_api.expect(view.frame.get_by_role("button", name="Close")).to_be_visible()
    sync_api.expect(view.frame.locator(".notice")).to_contain_text("Preparing OpenStreetMap (42%)")
    assert re.search("[ぁ-んァ-ヶ一-龠]", view.frame.locator("body").inner_text()) is None


def test_host_decides_the_language(show):
    view = show(TOKYO, locale="en-US", host_locale="ja")
    sync_api.expect(view.frame.locator(".leaflet-control-layers")).to_contain_text("写真")


def test_texts_are_complete(show):
    keys = show(TOKYO).run("Object.values(TEXTS).map((texts) => Object.keys(texts))")
    assert keys[0] == keys[1]
