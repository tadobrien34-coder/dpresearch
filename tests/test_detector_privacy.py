"""The detector must never send user input over the network (quality gate). Two checks:
1. Static: the pure core has no network API at all; the UI only fetches same-origin JSON and the pinned CDN library.
2. Dynamic: in a real browser, with every external request recorded (and blocked), we submit marked text and a marked
   file and assert no request URL, header or body contains the marker and no request other than GET is made."""
import re, struct, zlib
from conftest import ROOT

MARK = "ZQXJ-PRIVATE-7731"
NET = re.compile(r"\b(fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|RTCPeerConnection|navigator\.share|import\s*\()")


def test_core_has_no_network_api():
    src = (ROOT / "assets/detector-core.js").read_text()
    assert not NET.findall(src)


def test_ui_fetches_only_known_targets():
    src = (ROOT / "assets/detector.js").read_text()
    calls = re.findall(r"fetch\(([^)]*)\)", src)
    assert calls == ["ROOT + 'data/detector_eval.json', { cache: 'no-cache' }"], calls
    assert re.findall(r"import\(([^)]*)\)", src) == ["TJS"]
    assert not re.search(r"\b(XMLHttpRequest|sendBeacon|WebSocket|EventSource)\b", src)


def _png(text):
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"\x00\xff\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + ch(b"tEXt", b"parameters\x00" + text.encode()) \
        + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


def test_no_user_input_leaves_the_browser(site_url, browser, tmp_path):
    reqs = []
    page = browser.new_page()

    def on_route(route):
        r = route.request
        reqs.append({"url": r.url, "method": r.method, "body": r.post_data or "", "headers": str(r.headers)})
        if r.url.startswith(site_url):
            route.continue_()
        else:
            route.abort()  # CDN/model hosts are blocked here; the detector must degrade to "uncertain"
    page.route("**/*", on_route)
    page.goto(site_url + "pages/detector/")
    page.fill("#text", f"This is a test paragraph written for the privacy check {MARK}. It has a second sentence for statistics.")
    page.click("button[type=submit]")
    page.wait_for_selector(".verdict", timeout=30000)
    assert page.inner_text(".verdict") == "Uncertain"
    assert "non-native" in page.inner_text("#out")
    f = tmp_path / f"{MARK}.png"
    f.write_bytes(_png(f"a prompt {MARK}"))
    page.check("input[value=image]")
    page.set_input_files("#file", str(f))
    page.click("button[type=submit]")
    page.wait_for_selector("#status:has-text('Done')", timeout=30000)
    assert "Metadata declares AI involvement" in page.inner_text("#out")
    page.close()
    assert reqs, "no requests recorded"
    for r in reqs:
        assert r["method"] == "GET", r
        assert MARK not in r["url"] and MARK not in r["body"] and MARK not in r["headers"], r
