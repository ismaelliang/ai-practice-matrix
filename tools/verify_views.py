#!/usr/bin/env python3
"""Live headless-Chrome verification for the timeline and graph views.

Run with Windows Python next to Windows Chrome (WSL cannot reach Chrome's
127.0.0.1 debugging port). The views server can run in WSL bound to 0.0.0.0.

    python3 -m matrix views serve --host 0.0.0.0 --port 8790
    python3 tools/make_extra_method_data.py --out /tmp/extra-data
    python3 tools/make_edge_case_data.py --out /tmp/edge-data
    python3 -m matrix views serve --host 0.0.0.0 --port 8790 &
    python3 -m matrix views serve --host 0.0.0.0 --port 8791 --data /tmp/extra-data &
    python3 -m matrix views serve --host 0.0.0.0 --port 8782 --data /tmp/edge-data &
    "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new \
      --remote-debugging-port=9222 --user-data-dir="$(wslpath -w /tmp/chrome-profile)" about:blank &
    "/mnt/c/Users/Lyc/AppData/Local/Programs/Python/Python312/python.exe" \
      "$(wslpath -w tools/verify_views.py)" --base http://localhost:8790 \
      --extra-base http://localhost:8791 --edge-base http://localhost:8782 \
      --out-dir "$(wslpath -w docs/verification)"

If Windows cannot reach one of the WSL localhost ports, pass the WSL IP
(for example http://172.21.21.20:8790) instead of localhost.

After the desktop checks, the base URL is re-run under mobile emulation
(412x783 CSS px, dpr 2.625, touch enabled) with real CDP touch events for the
compact graph shell: canvas size, fit camera, labels, tap/drag/pinch/全览,
search/filter/legend/detail overlays, resize and breakpoint crossing. Mobile
screenshots are written to the output directory as graph-mobile*.png.
"""
import argparse
import base64
import json
import math
import os
import socket
import statistics
import struct
import sys
import time
import urllib.request
import urllib.parse
from urllib.parse import urlparse

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class WebSocket:
    def __init__(self, url, timeout=30):
        u = urlparse(url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        path = u.path + ("?" + u.query if u.query else "")
        req = (
            "GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
            % (path, u.hostname, u.port, key)
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("websocket handshake closed")
            buf += chunk
        header, rest = buf.split(b"\r\n\r\n", 1)
        if b"101" not in header.split(b"\r\n")[0]:
            raise RuntimeError("websocket handshake failed: %r" % header[:200])
        self.buf = bytearray(rest)

    def _read_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("websocket closed")
            self.buf.extend(chunk)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def send(self, text):
        data = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def send_pong(self, payload):
        mask = os.urandom(4)
        header = bytearray([0x8A])
        n = len(payload)
        header.append(0x80 | n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def recv(self):
        fragments = b""
        while True:
            b1, b2 = self._read_exact(2)
            fin = b1 & 0x80
            opcode = b1 & 0x0F
            masked = b2 & 0x80
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:
                self.send_pong(payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x8:
                raise RuntimeError("websocket close frame")
            fragments += payload
            if fin:
                return fragments.decode("utf-8")


class CDP:
    def __init__(self, ws_url):
        self.ws = WebSocket(ws_url)
        self.next_id = 0
        self.console_errors = []
        self.exceptions = []
        self.log_errors = []

    def call(self, method, params=None, timeout=30):
        self.next_id += 1
        mid = self.next_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = json.loads(self.ws.recv())
            if "id" in msg and msg["id"] == mid:
                if "error" in msg:
                    raise RuntimeError("%s failed: %s" % (method, msg["error"]))
                return msg.get("result", {})
            self._handle_event(msg)
        raise RuntimeError("timeout waiting for %s" % method)

    def _handle_event(self, msg):
        method = msg.get("method", "")
        params = msg.get("params", {})
        if method == "Runtime.exceptionThrown":
            details = params.get("exceptionDetails", {})
            text = details.get("text", "")
            exc = details.get("exception", {}).get("description", "")
            self.exceptions.append((text + " " + exc).strip())
        elif method == "Runtime.consoleAPICalled":
            if params.get("type") == "error":
                args = [str(a.get("value", a.get("description", ""))) for a in params.get("args", [])]
                self.console_errors.append(" ".join(args))
        elif method == "Log.entryAdded":
            entry = params.get("entry", {})
            if entry.get("level") == "error":
                self.log_errors.append(entry.get("text", ""))

    def evaluate(self, expression):
        res = self.call(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
        )
        if "exceptionDetails" in res:
            raise RuntimeError("JS exception: %s" % json.dumps(res["exceptionDetails"])[:600])
        return res.get("result", {}).get("value")


def http_json(url):
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


NAV_COUNTER = [0]


def wait_for_page(cdp, marker, timeout=20):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            state = cdp.evaluate(
                """(function(){
                  var box = document.getElementById('app-error');
                  return {
                    href: location.href,
                    ready: window.__viewsReady === true,
                    error: window.__viewsError || null,
                    appError: box && !box.hidden ? box.textContent : null,
                    readyAt: typeof window.__readyAt === 'number' ? window.__readyAt : null
                  };
                })()"""
            )
        except RuntimeError:
            time.sleep(0.05)
            continue
        last = state
        if marker in state.get("href", ""):
            if state.get("error") or state.get("appError"):
                raise RuntimeError("page load error: %s" % (state.get("error") or state.get("appError")))
            if state.get("ready") and state.get("readyAt") is not None:
                return state["readyAt"]
        time.sleep(0.02)
    raise RuntimeError("page did not become ready (%s): %r" % (marker, last))


def navigate(cdp, url):
    NAV_COUNTER[0] += 1
    marker = "_nav=%d" % NAV_COUNTER[0]
    target = url + ("&" if "?" in url else "?") + marker
    cdp.call("Page.navigate", {"url": target})
    time.sleep(0.08)
    ready_at = wait_for_page(cdp, marker)
    time.sleep(0.12)
    return ready_at


def js_find(selector, attr=None, value=None):
    if attr is None:
        return "document.querySelector(%s)" % json.dumps(selector)
    return (
        "Array.from(document.querySelectorAll(%s)).find(function(el){return el.dataset[%s]===%s;})"
        % (json.dumps(selector), json.dumps(attr), json.dumps(value))
    )


def element_box(cdp, finder, scroll=True):
    if scroll:
        cdp.evaluate(
            "(function(){var el=%s; if(el) el.scrollIntoView({block:'center', inline:'center'}); return !!el;})()"
            % finder
        )
        time.sleep(0.06)
    box = cdp.evaluate(
        "(function(){var el=%s; if(!el) return null; var r=el.getBoundingClientRect();"
        "return {x:r.left+r.width/2, y:r.top+r.height/2, left:r.left, top:r.top, width:r.width, height:r.height};})()"
        % finder
    )
    if not box:
        raise RuntimeError("element not found: " + finder)
    return box


def mouse_move(cdp, x, y):
    cdp.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})


def click(cdp, x, y):
    cdp.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    cdp.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
    cdp.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})


def click_el(cdp, finder, scroll=True):
    box = element_box(cdp, finder, scroll=scroll)
    click(cdp, box["x"], box["y"])
    return box


def hover_el(cdp, finder):
    box = element_box(cdp, finder)
    mouse_move(cdp, box["x"], box["y"])
    return box


def press_escape(cdp):
    cdp.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
    cdp.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})


def type_text(cdp, text):
    cdp.call("Input.insertText", {"text": text})


def screenshot(cdp, path, full_page=False):
    if full_page:
        metrics = cdp.call("Page.getLayoutMetrics")
        size = metrics.get("cssContentSize") or metrics.get("contentSize") or {}
        width = int(math.ceil(size.get("width", 1440)))
        height = int(math.ceil(size.get("height", 1100)))
        res = cdp.call(
            "Page.captureScreenshot",
            {
                "format": "png",
                "fromSurface": True,
                "captureBeyondViewport": True,
                "clip": {"x": 0, "y": 0, "width": width, "height": height, "scale": 1},
            },
            timeout=60,
        )
    else:
        res = cdp.call("Page.captureScreenshot", {"format": "png", "fromSurface": True}, timeout=60)
    data = base64.b64decode(res["data"])
    with open(path, "wb") as handle:
        handle.write(data)
    return len(data)


def summarize(samples):
    return {
        "runs_ms": [round(v, 1) for v in samples],
        "median_ms": round(statistics.median(samples), 1),
        "min_ms": round(min(samples), 1),
        "max_ms": round(max(samples), 1),
        "count": len(samples),
    }


class Checker:
    def __init__(self):
        self.checks = []

    def check(self, name, cond, detail=""):
        ok = bool(cond)
        self.checks.append({"name": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (" :: " + str(detail) if detail != "" else ""))
        if not ok:
            raise AssertionError(name + " :: " + str(detail))


def resource_origin_ok(resources, base):
    origin = "{0.scheme}://{0.netloc}".format(urlparse(base))
    bad = []
    for name in resources:
        if name.startswith("data:") or name.startswith("blob:"):
            continue
        if not name.startswith(origin + "/"):
            bad.append(name)
    return bad


TIMELINE_SNAPSHOT_JS = r"""(function(){
  var rows = function(sel){ return Array.from(document.querySelectorAll(sel)); };
  var cards = rows('.stage-card').map(function(card){
    var chart = card.querySelector('svg[data-chart-method]');
    var cum = chart ? Array.from(chart.querySelectorAll('.chart-cum')).map(function(t){return t.textContent;}) : [];
    return {
      methodId: card.dataset.methodId,
      text: card.textContent,
      stageItems: Array.from(card.querySelectorAll('.stage-item')).map(function(el){
        return {sourceId: el.dataset.sourceId, methodId: el.dataset.methodId, group: el.dataset.group, active: el.classList.contains('active')};
      }),
      hasChart: !!chart,
      cumLabels: cum,
      emptyChart: !!card.querySelector('.chart-empty')
    };
  });
  return {
    summaryIds: rows('#methodStrip .method-summary').map(function(el){ return el.dataset.methodId; }),
    summaryTexts: rows('#methodStrip .method-summary').map(function(el){ return {id: el.dataset.methodId, text: el.textContent}; }),
    cardIds: cards.map(function(c){ return c.methodId; }),
    cards: cards,
    chartCount: rows('svg[data-chart-method]').length,
    stageItems: rows('.stage-item').map(function(el){ return {sourceId: el.dataset.sourceId, methodId: el.dataset.methodId, group: el.dataset.group, active: el.classList.contains('active')}; }),
    activeStages: rows('.stage-item.active').length,
    stageDetail: (function(){
      var d = document.querySelector('.stage-detail');
      if (!d) return null;
      return {
        sourceId: d.dataset.sourceId,
        methodId: d.dataset.methodId,
        text: d.textContent,
        links: Array.from(d.querySelectorAll('a')).map(function(a){ return a.getAttribute('href'); }),
        claims: Array.from(d.querySelectorAll('.claim-card')).map(function(c){ return c.textContent; })
      };
    })(),
    undatedRows: rows('.undated-row').map(function(el){ return el.dataset.sourceId; }),
    undatedOpen: rows('.undated-row.open').map(function(el){ return {id: el.dataset.sourceId, bodyText: (el.querySelector('.row-body')||{}).textContent || '', claims: el.querySelectorAll('.claim-card').length}; }),
    yearRows: rows('.year-only-row').map(function(el){ return el.dataset.sourceId; }),
    metaText: document.getElementById('metaRow').textContent,
    footerText: document.getElementById('pageFooter').textContent,
    filterGroups: rows('[data-filter-type="group"]').map(function(el){ return el.dataset.filterValue; }),
    filterMethods: rows('[data-filter-type="method"]').map(function(el){ return el.dataset.filterValue; }),
    filterEvidence: rows('[data-filter-type="evidence"]').map(function(el){ return el.dataset.filterValue; }),
    resultText: (document.querySelector('#filters .result-line')||{}).textContent || '',
    errorVisible: !document.getElementById('app-error').hidden,
    errorText: document.getElementById('app-error').textContent,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    state: window.__timelineState ? {
      filterValues: window.__timelineState.filterValues,
      openStage: window.__timelineState.openStage,
      visibleMethodIds: window.__timelineState.visibleMethodIds,
      quarters: window.__timelineState.quarters
    } : null,
    resources: performance.getEntriesByType('resource').map(function(e){ return e.name; })
  };
})()"""


ENTITY_SNAPSHOT_JS = r"""(function(){
  var rows = function(sel, root){ return Array.from((root || document).querySelectorAll(sel)); };
  var app = document.getElementById('entityApp');
  var side = app ? app.querySelector('.entity-side') : null;
  var main = app ? app.querySelector('.entity-main') : null;
  return {
    dim: window.__timelineState ? window.__timelineState.dim : null,
    selectedEntity: window.__timelineState ? window.__timelineState.selectedEntity : null,
    visibleEntityIds: window.__timelineState ? (window.__timelineState.visibleEntityIds || []).slice() : [],
    openEntitySources: window.__timelineState ? Array.from(window.__timelineState.openEntitySources || []) : [],
    entityQuery: window.__timelineState ? window.__timelineState.entityQuery : '',
    entityInvalid: window.__timelineState ? !!window.__timelineState.entityInvalid : false,
    entityAppHidden: document.getElementById('entityApp').hidden,
    timelineAppHidden: document.getElementById('timelineApp').hidden,
    summaryHidden: document.getElementById('summarySection').hidden,
    switchButtons: rows('#dimensionSwitch button[data-dim]').map(function(b){ return {dim: b.dataset.dim, active: b.classList.contains('active'), selected: b.getAttribute('aria-selected'), text: b.textContent}; }),
    note: document.getElementById('dimensionNote').textContent,
    groups: side ? rows('.entity-group', side).map(function(g){
      return {
        group: g.dataset.group,
        label: (g.querySelector('.entity-group-head h3') || {}).textContent || '',
        count: g.querySelectorAll('.entity-item').length,
        headerCount: (g.querySelector('.entity-group-count') || {}).textContent || '',
        empty: !!g.querySelector('.empty-state')
      };
    }) : [],
    items: side ? rows('.entity-item', side).map(function(b){
      return {id: b.dataset.entityId, active: b.classList.contains('active'), text: b.textContent, title: b.title};
    }) : [],
    searchPresent: !!(side && document.getElementById('entity-search')),
    searchValue: (document.getElementById('entity-search') || {}).value || '',
    listEmpty: !!(side && side.querySelector('[data-entity-list-empty]')),
    mainEmpty: !!(main && main.querySelector('[data-entity-main-empty]')),
    mainText: main ? main.textContent : '',
    title: main && main.querySelector('.entity-title') ? main.querySelector('.entity-title').textContent : '',
    headerText: main && main.querySelector('.entity-header') ? main.querySelector('.entity-header').textContent : '',
    badges: main ? rows('.entity-badges .badge', main).map(function(b){ return b.textContent; }) : [],
    datedSourceIds: main ? rows('.entity-dated-section .entity-source-card', main).map(function(c){ return c.dataset.sourceId; }) : [],
    undatedSourceIds: main ? rows('.entity-undated-bucket .entity-source-card', main).map(function(c){ return c.dataset.sourceId; }) : [],
    datedCards: main ? rows('.entity-dated-section .entity-source-card', main).map(function(c){
      return {
        id: c.dataset.sourceId, text: c.textContent,
        date: (c.querySelector('.date-pill') || {}).textContent || '',
        title: (c.querySelector('.entity-source-title') || {}).textContent || '',
        chips: rows('.mchip', c).map(function(m){ return m.textContent; })
      };
    }) : [],
    undatedCards: main ? rows('.entity-undated-bucket .entity-source-card', main).map(function(c){
      return {
        id: c.dataset.sourceId, text: c.textContent,
        date: (c.querySelector('.date-pill') || {}).textContent || '',
        title: (c.querySelector('.entity-source-title') || {}).textContent || '',
        chips: rows('.mchip', c).map(function(m){ return m.textContent; })
      };
    }) : [],
    openCards: main ? rows('.entity-source-card.open', main).map(function(c){
      var body = c.querySelector('.entity-source-body');
      return {
        id: c.dataset.sourceId,
        claims: c.querySelectorAll('.claim-card').length,
        text: body ? body.textContent : '',
        links: rows('a', c).map(function(a){ return a.getAttribute('href'); })
      };
    }) : [],
    appText: app ? app.textContent : '',
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    errorVisible: !document.getElementById('app-error').hidden,
    resources: performance.getEntriesByType('resource').map(function(e){ return e.name; }),
    url: location.search
  };
})()"""


def expected_stage_map(api):
    """group -> expected first source id per method, mirroring the contract."""
    source_by_id = {s["id"]: s for s in api["sources"]}
    result = {}
    for method in api["methods"]:
        stages = {}
        for arrival in method["group_arrivals"]:
            stages[arrival["group"]] = arrival["source_id"]
        for group in method["undated_groups"]:
            for sid in method["source_ids"]:
                src = source_by_id[sid]
                if src["published"] is None and src["group"] == group:
                    stages[group] = sid
                    break
        result[method["id"]] = stages
    return result


def verify_timeline(cdp, chk, base, api, out_dir):
    methods = api["methods"]
    sources = {s["id"]: s for s in api["sources"]}
    method_by_id = {m["id"]: m for m in methods}
    counts = api["meta"]["counts"]
    quarters = api["quarters"]
    dated_ids = api["dated_source_ids"]
    undated_ids = api["undated_source_ids"]
    year_ids = api["year_only_source_ids"]

    navigate(cdp, base + "/timeline")
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: no load error", not s["errorVisible"], s["errorText"][:80])
    chk.check("timeline: method summary cards in derived order", s["summaryIds"] == [m["id"] for m in methods], (s["summaryIds"], [m["id"] for m in methods]))
    chk.check("timeline: method stage cards in derived order", s["cardIds"] == [m["id"] for m in methods], s["cardIds"])
    chk.check("timeline: no horizontal overflow", s["overflowX"] <= 1, s["overflowX"])
    bad_res = resource_origin_ok(s["resources"], base)
    chk.check("timeline: all requests stay on local server", not bad_res, bad_res[:5])
    chk.check("timeline: filter chips come from data", s["filterGroups"] == [it["value"] for it in api["dimensions"]["group"]["items"]] and s["filterMethods"] == [m["id"] for m in methods] and s["filterEvidence"] == [it["value"] for it in api["dimensions"]["evidence"]["items"]], (s["filterGroups"], len(s["filterMethods"]), s["filterEvidence"]))
    chk.check("timeline: undated rows match data", sorted(s["undatedRows"]) == sorted(undated_ids), (s["undatedRows"], undated_ids))
    chk.check("timeline: year-only rows match data", sorted(s["yearRows"]) == sorted(year_ids), (s["yearRows"], year_ids))
    chk.check("timeline: provisional caveat shown", "待负责人确认" in s["footerText"], s["footerText"][:80])

    meta_text = s["metaText"]
    chk.check("timeline: header totals present", all(x in meta_text for x in [
        "%d 个方法" % counts["methods"], "%d 个来源" % counts["sources"],
        "%d 条主张" % counts["claims"], "%d 个有日期" % counts["dated_sources"],
        "%d 个未注明日期" % counts["undated_sources"],
    ]), meta_text[:140])
    if api["meta"]["date_range"]:
        chk.check("timeline: header date range", api["meta"]["date_range"]["min"] in meta_text and api["meta"]["date_range"]["max"] in meta_text, meta_text[:160])
    else:
        chk.check("timeline: header shows no date range", "暂无" in meta_text, meta_text[:120])

    expected_stages = expected_stage_map(api)
    for card in s["cards"]:
        mid = card["methodId"]
        method = method_by_id[mid]
        actual = {st["group"]: st["sourceId"] for st in card["stageItems"]}
        chk.check("timeline[%s]: stage cards match contract" % mid, actual == expected_stages[mid], (actual, expected_stages[mid]))
        chk.check("timeline[%s]: at most four stages" % mid, len(card["stageItems"]) <= 4 and len(actual) == len(card["stageItems"]), len(card["stageItems"]))
        chk.check("timeline[%s]: stage cards show label, method text, counts" % mid, method["label"] in card["text"] and method["method"] in card["text"] and str(method["claim_count"]) in card["text"], card["text"][:100])
        expected_chart = method["quarter_source_count"] > 0 and len(quarters) > 0
        chk.check("timeline[%s]: chart matches dated sources" % mid, card["hasChart"] == expected_chart, (card["hasChart"], card["emptyChart"], method["quarter_source_count"]))
        if expected_chart:
            chk.check("timeline[%s]: cumulative label matches quarter sources" % mid, any(("累计 %d" % method["quarter_source_count"]) in label for label in card["cumLabels"]), card["cumLabels"])

    for summary in s["summaryTexts"]:
        method = method_by_id[summary["id"]]
        text = summary["text"]
        ok = method["label"] in text and str(method["source_count"]) in text and str(method["claim_count"]) in text and str(method["group_count"]) in text
        chk.check("timeline summary[%s]: stats" % method["id"], ok, text[:120])
        if method["first_dated"]:
            chk.check("timeline summary[%s]: first dated" % method["id"], method["first_dated"]["date"] in text, method["first_dated"])
        else:
            chk.check("timeline summary[%s]: no dated source state" % method["id"], "暂无" in text, text[:120])
        for arrival in method["group_arrivals"]:
            if arrival["quarter"]:
                chk.check("timeline summary[%s]: arrival quarter %s" % (method["id"], arrival["group"]), arrival["quarter"] in text, text[:160])
        if method["undated_groups"]:
            chk.check("timeline summary[%s]: undated group marker" % method["id"], "未注明日期" in text, text[:160])

    # Stage expand
    stage_items = s["stageItems"]
    chk.check("timeline: has stage items", len(stage_items) > 0, len(stage_items))
    chosen = None
    for item in stage_items:
        if any(c["source_id"] == item["sourceId"] and c["method_id"] == item["methodId"] for c in api["claims"]):
            chosen = item
            break
    chk.check("timeline: found stage with claims", chosen is not None, chosen)
    expected_claims = [c for c in api["claims"] if c["source_id"] == chosen["sourceId"] and c["method_id"] == chosen["methodId"]]
    finder = ("Array.from(document.querySelectorAll('.stage-item')).find(function(el){return el.dataset.sourceId===%s && el.dataset.methodId===%s;})"
              % (json.dumps(chosen["sourceId"]), json.dumps(chosen["methodId"])))
    click_el(cdp, finder)
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: stage expands", s["stageDetail"] is not None and s["stageDetail"]["sourceId"] == chosen["sourceId"] and s["stageDetail"]["methodId"] == chosen["methodId"], s["stageDetail"] and s["stageDetail"]["sourceId"])
    chk.check("timeline: active stage marked", s["activeStages"] == 1, s["activeStages"])
    chk.check("timeline: stage detail claim cards count", len(s["stageDetail"]["claims"]) == len(expected_claims), (len(s["stageDetail"]["claims"]), len(expected_claims)))
    detail_text = s["stageDetail"]["text"]
    first_claim = expected_claims[0]
    src = sources[chosen["sourceId"]]
    for field in ("quote", "meaning", "applies_when", "limits"):
        chk.check("timeline: stage detail shows %s" % field, first_claim[field] in detail_text, first_claim[field][:50])
    chk.check("timeline: stage detail shows locator or fallback", (first_claim["locator"] in detail_text) if first_claim["locator"] else ("未提供" in detail_text), first_claim["locator"])
    chk.check("timeline: stage detail shows translation or fallback", (first_claim["translation"] in detail_text) if first_claim["translation"] else ("未提供" in detail_text), "")
    chk.check("timeline: stage detail links source", src["url"] in s["stageDetail"]["links"], s["stageDetail"]["links"][:3])
    chk.check("timeline: state tracks open stage", s["state"]["openStage"] == chosen["sourceId"] + "|" + chosen["methodId"], s["state"]["openStage"])

    # collapse stage
    click_el(cdp, finder)
    time.sleep(0.2)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: stage collapses", s["stageDetail"] is None and s["state"]["openStage"] is None, s["state"]["openStage"])

    # Reset baseline counts
    base_stage_count = len(s["stageItems"])
    base_chart_count = s["chartCount"]

    # Group filter
    group_items = [it for it in api["dimensions"]["group"]["items"] if it["source_count"] > 0]
    g = group_items[0]["value"]
    click_el(cdp, js_find('[data-filter-type="group"]', "filterValue", g))
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: group filter active", s["state"]["filterValues"]["group"] == [g], s["state"]["filterValues"])
    chk.check("timeline: group filter restricts stages", all(st["group"] == g for st in s["stageItems"]) and len(s["stageItems"]) > 0, [st["group"] for st in s["stageItems"]][:5])
    chk.check("timeline: group filter restricts undated rows", all(sources[sid]["group"] == g for sid in s["undatedRows"]), s["undatedRows"])
    for card in s["cards"]:
        mid = card["methodId"]
        method = method_by_id[mid]
        expected = sum(1 for sid in api["quarter_source_ids"] if sources[sid]["group"] == g and sources[sid]["method_counts"].get(mid))
        if expected > 0:
            chk.check("timeline[%s]: filtered cumulative %d" % (mid, expected), card["hasChart"] and any(("当前筛选 %d" % expected) in card["text"] for _ in [0]) or any(("累计 %d" % expected) in x for x in card["cumLabels"]), card["cumLabels"])
        else:
            chk.check("timeline[%s]: filtered chart empty" % mid, card["emptyChart"] and not card["hasChart"], (card["emptyChart"], card["hasChart"]))
        chk.check("timeline[%s]: filtered stage groups" % mid, all(st["group"] == g for st in card["stageItems"]), [st["group"] for st in card["stageItems"]])

    # Evidence filter combined; choose evidence present for this group? Click an evidence chip; then reset.
    ev_items = [it for it in api["dimensions"]["evidence"]["items"] if it["source_count"] > 0]
    ev = ev_items[0]["value"]
    click_el(cdp, js_find('[data-filter-type="evidence"]', "filterValue", ev))
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: evidence filter active", s["state"]["filterValues"]["evidence"] == [ev] and s["state"]["filterValues"]["group"] == [g], s["state"]["filterValues"])
    for card in s["cards"]:
        mid = card["methodId"]
        for st in card["stageItems"]:
            src = sources[st["sourceId"]]
            chk.check("timeline: filtered stage source matches filters", src["group"] == g and src["evidence"] == ev, (st["sourceId"], src["group"], src["evidence"]))
        expected = sum(
            1 for sid in api["quarter_source_ids"]
            if sources[sid]["group"] == g and sources[sid]["evidence"] == ev and sources[sid]["method_counts"].get(mid)
        )
        if expected == 0:
            chk.check("timeline[%s]: combined filter chart empty" % mid, card["emptyChart"] and not card["hasChart"], card["cumLabels"])
        else:
            chk.check("timeline[%s]: combined filter cumulative %d" % (mid, expected), any(("累计 %d" % expected) in x for x in card["cumLabels"]), card["cumLabels"])

    # Find a group+evidence pair with zero sources to test empty state
    empty_pair = None
    for g_item in api["dimensions"]["group"]["items"]:
        for e_item in api["dimensions"]["evidence"]["items"]:
            if not any(src["group"] == g_item["value"] and src["evidence"] == e_item["value"] for src in api["sources"]):
                empty_pair = (g_item["value"], e_item["value"])
                break
        if empty_pair:
            break
    click_el(cdp, js_find("[data-reset]"))
    time.sleep(0.2)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: reset clears filters", s["state"]["filterValues"] == {"group": [], "method": [], "evidence": []} and len(s["stageItems"]) == base_stage_count and s["chartCount"] == base_chart_count, s["state"]["filterValues"])
    if empty_pair:
        click_el(cdp, js_find('[data-filter-type="group"]', "filterValue", empty_pair[0]))
        time.sleep(0.15)
        click_el(cdp, js_find('[data-filter-type="evidence"]', "filterValue", empty_pair[1]))
        time.sleep(0.25)
        s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
        chk.check("timeline: empty filter state", len(s["stageItems"]) == 0 and "empty-state" in cdp.evaluate("document.getElementById('stagesRoot').innerHTML"), empty_pair)
        click_el(cdp, js_find("[data-reset]"))
        time.sleep(0.2)

    # Method filter
    first_mid = methods[0]["id"]
    click_el(cdp, js_find('[data-filter-type="method"]', "filterValue", first_mid))
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: method filter leaves one card", s["cardIds"] == [first_mid] and s["state"]["visibleMethodIds"] == [first_mid], s["cardIds"])
    chk.check("timeline: method filter result line", ("1</b> / %d" % len(methods)) in cdp.evaluate("document.querySelector('#filters .result-line').innerHTML"), s["resultText"])
    click_el(cdp, js_find("[data-reset]"))
    time.sleep(0.2)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("timeline: reset after method filter", len(s["cardIds"]) == len(methods), len(s["cardIds"]))

    # Undated expand
    if undated_ids:
        uid = undated_ids[0]
        src = sources[uid]
        finder = "(function(){var row=%s; return row && row.querySelector('.expand-toggle');})()" % (
            "Array.from(document.querySelectorAll('.undated-row')).find(function(el){return el.dataset.sourceId===%s;})" % json.dumps(uid)
        )
        # evaluate finder function directly (js_find expects selector)
        finder = "Array.from(document.querySelectorAll('.undated-row')).find(function(el){return el.dataset.sourceId===%s;}).querySelector('.expand-toggle')" % json.dumps(uid)
        click_el(cdp, finder)
        time.sleep(0.25)
        s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
        chk.check("timeline: undated row expands", any(o["id"] == uid for o in s["undatedOpen"]), s["undatedOpen"])
        opened = next(o for o in s["undatedOpen"] if o["id"] == uid)
        chk.check("timeline: undated claims count", opened["claims"] == src["claim_count"], (opened["claims"], src["claim_count"]))
        undated_claims = [c for c in api["claims"] if c["source_id"] == uid]
        if undated_claims:
            chk.check("timeline: undated detail shows claim fields", undated_claims[0]["quote"] in opened["bodyText"] and undated_claims[0]["meaning"] in opened["bodyText"] and undated_claims[0]["limits"] in opened["bodyText"], opened["bodyText"][:80])
        chk.check("timeline: undated detail links source", src["url"] in cdp.evaluate(
            "(function(){var row=Array.from(document.querySelectorAll('.undated-row')).find(function(el){return el.dataset.sourceId===%s;}); return Array.from(row.querySelectorAll('a')).map(function(a){return a.getAttribute('href');});})()" % json.dumps(uid)
        ), uid)
        click_el(cdp, finder)
        time.sleep(0.2)
        s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
        chk.check("timeline: undated row collapses", not any(o["id"] == uid for o in s["undatedOpen"]), s["undatedOpen"])

    # Reset scroll & clean default screenshot
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "timeline.png"), full_page=True)
    chk.check("timeline: screenshot saved", size > 30000, size)

    # Render timing: 5 runs
    render_samples = []
    for i in range(5):
        at = navigate(cdp, base + "/timeline")
        render_samples.append(at)
    render = summarize(render_samples)
    chk.check("timeline: median render under fail line 3000ms", render["median_ms"] <= 3000, render)
    return render


def _entity_for_source(api, source_id):
    return next(
        (entity for entity in api["entities"] if source_id in entity["source_ids"]),
        None,
    )


def _assert_claim_fields(chk, prefix, text, claim, source):
    for field in ("quote", "meaning", "applies_when", "limits"):
        chk.check("%s shows %s" % (prefix, field), claim[field] in text, claim[field][:50])
    chk.check("%s shows locator or fallback" % prefix,
              (claim["locator"] in text) if claim["locator"] else ("未提供" in text),
              claim["locator"])
    chk.check("%s shows translation or fallback" % prefix,
              (claim["translation"] in text) if claim["translation"] else ("未提供" in text), "")
    chk.check("%s shows source link" % prefix, source["url"] in text or source["title"] in text, source["url"])


def verify_timeline_entities(cdp, chk, base, api, out_dir):
    entities = api["entities"]
    entity_by_id = {entity["id"]: entity for entity in entities}
    sources = {source["id"]: source for source in api["sources"]}
    claims_by_source = {}
    for claim in api["claims"]:
        claims_by_source.setdefault(claim["source_id"], []).append(claim)
    group_items = api["dimensions"]["group"]["items"]
    group_labels = {item["value"]: item["label"] for item in group_items}

    lauren = _entity_for_source(api, "poteto-pstack")
    ng = _entity_for_source(api, "andrew-ng-snowflake-talk")
    meta = _entity_for_source(api, "meta-tribal-knowledge")
    tencent = _entity_for_source(api, "tencent-codebuddy")
    chk.check("entities: required real entities exist", all(e is not None for e in (lauren, ng, meta, tencent)),
              [bool(lauren), bool(ng), bool(meta), bool(tencent)])
    chk.check("entities: contract counts match", len(entities) == api["meta"]["counts"]["entities"] and len(entities) > 0, len(entities))

    # Enter entity mode via the dimension switch from the default page.
    navigate(cdp, base + "/timeline")
    click_el(cdp, js_find("#dimensionSwitch button[data-dim]", "dim", "entity"))
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: dimension switch activates entity mode", s["dim"] == "entity" and any(b["dim"] == "entity" and b["active"] for b in s["switchButtons"]) and not s["entityAppHidden"] and s["timelineAppHidden"] and s["summaryHidden"], (s["dim"], s["switchButtons"], s["entityAppHidden"], s["timelineAppHidden"]))
    chk.check("entity timeline: rule note from data", api["meta"]["entity_rule_note"][:20] in s["note"], s["note"][:80])
    chk.check("entity timeline: search field present", s["searchPresent"], s["searchPresent"])
    chk.check("entity timeline: all entities listed", [item["id"] for item in s["items"]] == [entity["id"] for entity in entities], (len(s["items"]), len(entities)))
    expected_groups = [item["value"] for item in group_items]
    chk.check("entity timeline: grouped under the four roles from data", [g["group"] for g in s["groups"]] == expected_groups and all(g["label"] == group_labels[g["group"]] for g in s["groups"]), s["groups"])
    for group in expected_groups:
        expected = [entity for entity in entities if entity["primary_group"] == group]
        actual = next(g for g in s["groups"] if g["group"] == group)
        chk.check("entity timeline[%s]: role count" % group, actual["count"] == len(expected) and actual["headerCount"] == str(len(expected)), (actual["count"], len(expected)))
    chk.check("entity timeline: first entity selected and shown", s["selectedEntity"] == entities[0]["id"] and s["title"] == entities[0]["name"] and any(item["active"] and item["id"] == entities[0]["id"] for item in s["items"]), (s["selectedEntity"], s["title"]))
    chk.check("entity timeline: no overflow or load error", s["overflowX"] <= 1 and not s["errorVisible"], (s["overflowX"], s["errorVisible"]))
    bad_res = resource_origin_ok(s["resources"], base)
    chk.check("entity timeline: all requests local", not bad_res, bad_res[:5])
    for entity in entities[:6]:
        item = next(item for item in s["items"] if item["id"] == entity["id"])
        ok = entity["name"] in item["text"] and str(entity["source_count"]) in item["text"] and str(entity["claim_count"]) in item["text"]
        chk.check("entity timeline list: stats for %s" % entity["name"], ok, item["text"][:100])

    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "timeline-entities.png"), full_page=True)
    chk.check("entity timeline: overview screenshot saved", size > 30000, size)

    # Search: filter, auto-select, empty state, clear, Escape.
    box = element_box(cdp, "document.getElementById('entity-search')", scroll=True)
    click(cdp, box["x"], box["y"])
    type_text(cdp, "Meta")
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: search filters list", s["visibleEntityIds"] == [meta["id"]] and len(s["items"]) == 1 and s["items"][0]["id"] == meta["id"], (s["visibleEntityIds"], [i["id"] for i in s["items"]]))
    chk.check("entity timeline: search auto-selects match", s["selectedEntity"] == meta["id"] and s["title"] == meta["name"], (s["selectedEntity"], s["title"]))
    chk.check("entity timeline: search hides unrelated role sections", [g["group"] for g in s["groups"]] == [meta["primary_group"]], [g["group"] for g in s["groups"]])
    type_text(cdp, "zzzzzz")
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: no-match search shows empty states", s["listEmpty"] and s["mainEmpty"] and not s["items"] and not s["visibleEntityIds"] and "没有匹配" in s["mainText"], (s["listEmpty"], s["mainEmpty"], s["visibleEntityIds"]))
    press_escape(cdp)
    time.sleep(0.25)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: Escape clears search", s["entityQuery"] == "" and len(s["items"]) == len(entities) and not s["listEmpty"] and s["searchValue"] == "", (s["entityQuery"], len(s["items"])))
    # Search no-match then clear button
    box = element_box(cdp, "document.getElementById('entity-search')", scroll=True)
    click(cdp, box["x"], box["y"])
    type_text(cdp, "zzzzzz")
    time.sleep(0.25)
    click_el(cdp, "Array.from(document.querySelectorAll('[data-entity-clear-search]')).find(function(b){return b.offsetParent !== null;})")
    time.sleep(0.25)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: clear-search button restores list", s["entityQuery"] == "" and len(s["items"]) == len(entities) and not s["listEmpty"], (s["entityQuery"], len(s["items"])))
    # Case-insensitive search
    box = element_box(cdp, "document.getElementById('entity-search')", scroll=True)
    click(cdp, box["x"], box["y"])
    type_text(cdp, "lauren")
    time.sleep(0.25)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: search is case-insensitive", lauren["id"] in s["visibleEntityIds"] and s["selectedEntity"] == lauren["id"], (s["visibleEntityIds"], s["selectedEntity"]))
    click_el(cdp, "document.getElementById('entity-search-clear')")
    time.sleep(0.25)

    # Lauren Tan: one undated source, honest undated bucket, expandable full claims.
    click_el(cdp, js_find(".entity-item", "entityId", lauren["id"]))
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    pstack = sources["poteto-pstack"]
    chk.check("entity timeline[lauren]: selected and URL updated", s["selectedEntity"] == lauren["id"] and ("entity=" + lauren["id"]) in s["url"] and "dim=entity" in s["url"], s["url"])
    chk.check("entity timeline[lauren]: header name, group, orgs", s["title"] == lauren["name"] and group_labels[lauren["primary_group"]] in s["badges"] and "Cursor" in s["badges"], (s["title"], s["badges"]))
    chk.check("entity timeline[lauren]: header counts and date range", str(lauren["source_count"]) in s["headerText"] and str(lauren["claim_count"]) in s["headerText"] and "暂无有日期来源" in s["headerText"], s["headerText"][:160])
    chk.check("entity timeline[lauren]: no dated sources", s["datedSourceIds"] == [] and "没有有日期来源" in s["mainText"], s["datedSourceIds"])
    chk.check("entity timeline[lauren]: undated bucket holds pstack", s["undatedSourceIds"] == ["poteto-pstack"] and len(s["undatedCards"]) == 1, s["undatedSourceIds"])
    card = s["undatedCards"][0]
    chk.check("entity timeline[lauren]: undated card shows no invented date", "未注明日期" in card["date"] and not any(str(y) in card["date"] for y in range(2000, 2100)), card["date"])
    chk.check("entity timeline[lauren]: source card has title, format, evidence, method chips", pstack["title"] in card["text"] and api["labels"]["formats"][pstack["format"]] in card["text"] and api["labels"]["evidence"][pstack["evidence"]] in card["text"] and len(card["chips"]) == len(pstack["method_ids"]), card["chips"])
    toggle_finder = ("Array.from(document.querySelectorAll('.entity-source-card')).find(function(c){return c.dataset.sourceId===%s;}).querySelector('.expand-toggle')"
                     % json.dumps("poteto-pstack"))
    click_el(cdp, toggle_finder)
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    opened = next((c for c in s["openCards"] if c["id"] == "poteto-pstack"), None)
    pstack_claims = claims_by_source["poteto-pstack"]
    chk.check("entity timeline[lauren]: pstack claims expand", opened is not None and opened["claims"] == pstack["claim_count"], opened and (opened["claims"], pstack["claim_count"]))
    first_claim = pstack_claims[0]
    _assert_claim_fields(chk, "entity timeline[lauren] claim", opened["text"], first_claim, pstack)
    chk.check("entity timeline[lauren]: claim links source", pstack["url"] in opened["links"], pstack["url"])
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "timeline-entity-lauren.png"), full_page=True)
    chk.check("entity timeline[lauren]: screenshot saved", size > 30000, size)
    click_el(cdp, toggle_finder)
    time.sleep(0.2)

    # 吴恩达: two dated sources in chronological order, full claims.
    click_el(cdp, js_find(".entity-item", "entityId", ng["id"]))
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline[ng]: selected and URL updated", s["selectedEntity"] == ng["id"] and ("entity=" + ng["id"]) in s["url"], s["url"])
    chk.check("entity timeline[ng]: header name, key, group, orgs", s["title"] == ng["name"] and ng["key"] in s["headerText"] and group_labels[ng["primary_group"]] in s["badges"] and all(org in s["badges"] for org in ng["orgs"]), (s["title"], s["badges"]))
    chk.check("entity timeline[ng]: two sources in chronological order", s["datedSourceIds"] == ng["source_ids"] == ["andrew-ng-snowflake-talk", "andrew-ng-three-key-loops"], s["datedSourceIds"])
    chk.check("entity timeline[ng]: date range in header", ng["first_date"] in s["headerText"] and ng["last_date"] in s["headerText"], s["headerText"][:160])
    first_card, second_card = s["datedCards"]
    chk.check("entity timeline[ng]: first card date 2024", first_card["date"].startswith("2024-06-11") and sources[first_card["id"]]["title"] in first_card["text"], first_card["date"])
    chk.check("entity timeline[ng]: second card date 2026", second_card["date"].startswith("2026-06-26") and sources[second_card["id"]]["title"] in second_card["text"], second_card["date"])
    chk.check("entity timeline[ng]: card method chips", len(first_card["chips"]) == len(sources[first_card["id"]]["method_ids"]) and len(second_card["chips"]) == len(sources[second_card["id"]]["method_ids"]), (first_card["chips"], second_card["chips"]))
    chk.check("entity timeline[ng]: empty undated bucket note", s["undatedSourceIds"] == [] and "没有未注明日期的来源" in s["mainText"], s["undatedSourceIds"])
    ng_toggle = ("Array.from(document.querySelectorAll('.entity-source-card')).find(function(c){return c.dataset.sourceId===%s;}).querySelector('.expand-toggle')"
                 % json.dumps("andrew-ng-snowflake-talk"))
    click_el(cdp, ng_toggle)
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    opened = next((c for c in s["openCards"] if c["id"] == "andrew-ng-snowflake-talk"), None)
    ng_src = sources["andrew-ng-snowflake-talk"]
    first_ng_claim = claims_by_source["andrew-ng-snowflake-talk"][0]
    chk.check("entity timeline[ng]: first source claims expand", opened is not None and opened["claims"] == ng_src["claim_count"], opened and (opened["claims"], ng_src["claim_count"]))
    _assert_claim_fields(chk, "entity timeline[ng] claim", opened["text"], first_ng_claim, ng_src)
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "timeline-entity-ng.png"), full_page=True)
    chk.check("entity timeline[ng]: screenshot saved", size > 30000, size)
    click_el(cdp, ng_toggle)
    time.sleep(0.2)

    # Meta: two dated sources.
    click_el(cdp, js_find(".entity-item", "entityId", meta["id"]))
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline[meta]: selects Meta and shows two sources", s["title"] == meta["name"] and s["datedSourceIds"] == meta["source_ids"] == ["meta-tribal-knowledge", "meta-forum-ai-native"], (s["title"], s["datedSourceIds"]))
    chk.check("entity timeline[meta]: undated bucket empty", s["undatedSourceIds"] == [] and "没有未注明日期的来源" in s["mainText"], s["undatedSourceIds"])

    # 腾讯: two dated sources.
    click_el(cdp, js_find(".entity-item", "entityId", tencent["id"]))
    time.sleep(0.3)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline[tencent]: selects 腾讯 and shows two sources", s["title"] == tencent["name"] and s["datedSourceIds"] == tencent["source_ids"] == ["tencent-codebuddy", "tencent-testmate"], (s["title"], s["datedSourceIds"]))

    # Deep link restore on reload.
    deep_url = base + "/timeline?dim=entity&entity=" + urllib.parse.quote(ng["id"])
    navigate(cdp, deep_url)
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: deep link restores entity selection", s["dim"] == "entity" and s["selectedEntity"] == ng["id"] and s["title"] == ng["name"] and s["datedSourceIds"] == ng["source_ids"], (s["dim"], s["selectedEntity"], s["title"]))
    chk.check("entity timeline: deep link mode visible", not s["entityAppHidden"] and s["timelineAppHidden"] and s["summaryHidden"], (s["entityAppHidden"], s["timelineAppHidden"], s["summaryHidden"]))

    # Invalid entity id: empty state, no crash.
    navigate(cdp, base + "/timeline?dim=entity&entity=no-such-entity")
    s = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: unknown entity shows empty state", s["mainEmpty"] and "未找到该来源主体" in s["mainText"] and len(s["items"]) == len(entities), (s["mainEmpty"], s["mainText"][:60]))

    # Switch back to question mode; existing view still renders.
    click_el(cdp, js_find("#dimensionSwitch button[data-dim]", "dim", "question"))
    time.sleep(0.3)
    s2 = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("entity timeline: switching back restores question mode", es["dim"] == "question" and es["entityAppHidden"] and not es["timelineAppHidden"] and not es["summaryHidden"] and s2["cardIds"] == [m["id"] for m in api["methods"]], (es["dim"], len(s2["cardIds"])))
    chk.check("entity timeline: question mode URL clean", "dim=entity" not in es["url"] and "entity=" not in es["url"], es["url"])


GRAPH_SNAPSHOT_JS = r"""(function(){
  var rows = function(sel){ return Array.from(document.querySelectorAll(sel)); };
  var srcNodes = rows('.node-source');
  var methNodes = rows('.node-method');
  var edges = rows('.edge');
  var svg = document.getElementById('graph');
  var vb = (svg.getAttribute('viewBox') || '0 0 0 0').split(/\s+/).map(Number);
  var labelBoxes = srcNodes.map(function(n){
    var texts = Array.from(n.querySelectorAll('.b-label,.b-sub')).map(function(t){ return t.getBBox(); });
    if (!texts.length) return null;
    var x1 = Math.min.apply(null, texts.map(function(b){ return b.x; }));
    var y1 = Math.min.apply(null, texts.map(function(b){ return b.y; }));
    var x2 = Math.max.apply(null, texts.map(function(b){ return b.x + b.width; }));
    var y2 = Math.max.apply(null, texts.map(function(b){ return b.y + b.height; }));
    return {id: n.dataset.id, x1: x1, y1: y1, x2: x2, y2: y2};
  }).filter(Boolean);
  var overlaps = 0;
  var overlapPairs = [];
  for (var i = 0; i < labelBoxes.length; i++) {
    for (var j = i + 1; j < labelBoxes.length; j++) {
      var a = labelBoxes[i], b = labelBoxes[j];
      var ox = Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1);
      var oy = Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1);
      if (ox > 0.8 && oy > 1.2) { overlaps++; if (overlapPairs.length < 8) overlapPairs.push([a.id, b.id, Math.round(ox), Math.round(oy)]); }
    }
  }
  var dots = srcNodes.map(function(n){
    var c = n.querySelector('.dot');
    return {id: n.dataset.id, cx: parseFloat(c.getAttribute('cx')), cy: parseFloat(c.getAttribute('cy')), r: parseFloat(c.getAttribute('r')), fill: c.getAttribute('fill'), label: (n.querySelector('.b-label')||{}).textContent || '', sub: (n.querySelector('.b-sub')||{}).textContent || '', ariaLabel: n.getAttribute('aria-label') || ''};
  });
  var dotOverlaps = 0;
  var dotPairs = [];
  for (var di = 0; di < dots.length; di++) {
    for (var dj = di + 1; dj < dots.length; dj++) {
      var p = dots[di], q = dots[dj];
      var dist = Math.hypot(p.cx - q.cx, p.cy - q.cy);
      if (dist < p.r + q.r - 0.3) { dotOverlaps++; if (dotPairs.length < 8) dotPairs.push([p.id, q.id, Math.round(dist), Math.round(p.r + q.r)]); }
    }
  }
  var outside = dots.filter(function(d){ return d.cx - d.r < 0 || d.cy - d.r < 0 || d.cx + d.r > vb[2] || d.cy + d.r > vb[3]; }).map(function(d){ return d.id; });
  var methodLabels = methNodes.map(function(n){ return {id: n.dataset.id, text: (n.querySelector('.b-m-title')||{}).textContent || ''}; });
  var detail = document.getElementById('detail');
  var emptyBox = document.getElementById('graphEmpty');
  return {
    methodCount: methNodes.length,
    sourceCount: srcNodes.length,
    edgeCount: edges.length,
    methodIds: methNodes.map(function(n){ return n.dataset.id; }),
    sourceIds: srcNodes.map(function(n){ return n.dataset.id; }),
    methodLabels: methodLabels,
    dots: dots,
    dotOverlaps: dotOverlaps,
    dotPairs: dotPairs,
    labelOverlaps: overlaps,
    labelOverlapPairs: overlapPairs,
    outside: outside,
    edgeSummary: edges.map(function(e){ return {source: e.dataset.source, method: e.dataset.method, weight: parseInt(e.dataset.weight, 10)}; }),
    viewBox: vb,
    legendText: document.getElementById('legendBar').textContent,
    countSub: document.getElementById('countSub').textContent,
    dimButtons: rows('#dimSeg button[data-dim]').map(function(b){ return {dim: b.dataset.dim, active: b.classList.contains('active'), text: b.textContent}; }),
    groupLabel: (document.querySelector('#groupFilterBar .filter-label')||{}).textContent || '',
    groupChips: rows('#groupFilterBar [data-group-filter]').map(function(b){ return {id: b.dataset.groupFilter, active: b.classList.contains('active'), pressed: b.getAttribute('aria-pressed'), text: b.textContent, title: b.getAttribute('title') || ''}; }),
    scenarioChips: rows('#scenarioFilterBar [data-scenario-filter]').map(function(b){ return {id: b.dataset.scenarioFilter, active: b.classList.contains('active'), text: b.textContent}; }),
    filterBannerVisible: !document.getElementById('filterBanner').hidden,
    filterBannerText: document.getElementById('filterBanner').textContent,
    emptyVisible: !emptyBox.hidden,
    emptyTitle: document.getElementById('emptyTitle').textContent,
    emptySub: document.getElementById('emptySub').textContent,
    emptyButton: document.getElementById('emptyClear').textContent,
    emptyAction: emptyBox.dataset.action || '',
    methodMetas: methNodes.map(function(n){ return {id: n.dataset.id, meta: (n.querySelector('.b-m-meta')||{}).textContent || ''}; }),
    fadedSourceIds: rows('.node-source.faded').map(function(n){ return n.dataset.id; }),
    fadedMethodIds: rows('.node-method.faded').map(function(n){ return n.dataset.id; }),
    searchCount: document.getElementById('searchCount').textContent,
    searchValue: document.getElementById('search').value,
    fadedNodes: rows('.node.faded').length,
    hotNodes: rows('.node.hot').length,
    hotMethods: rows('.node-method.hot').length,
    hotSources: rows('.node-source.hot').length,
    hotEdges: rows('.edge.hot').length,
    fadedEdges: rows('.edge.faded').length,
    selectedNodes: rows('.node.selected').map(function(n){ return {type: n.dataset.type, id: n.dataset.id}; }),
    tooltipVisible: document.getElementById('tooltip').style.display === 'block',
    tooltipText: document.getElementById('tooltip').textContent,
    tooltipBold: (document.querySelector('#tooltip b')||{}).textContent || '',
    tooltipSub: (document.querySelector('#tooltip .tip-sub')||{}).textContent || '',
    detail: {
      title: (detail.querySelector('.d-title')||{}).textContent || '',
      text: detail.textContent,
      claims: Array.from(detail.querySelectorAll('.claim-card')).map(function(c){ return c.textContent; }),
      links: Array.from(detail.querySelectorAll('a')).map(function(a){ return a.getAttribute('href'); }),
      banner: detail.querySelector('.detail-banner') ? detail.querySelector('.detail-banner').textContent : ''
    },
    state: window.__graphState ? {
      dim: window.__graphState.dim,
      query: window.__graphState.query,
      selected: window.__graphState.selected,
      filter: window.__graphState.filter,
      groups: window.__graphState.groups,
      hovered: window.__graphState.hovered,
      matchCount: window.__graphState.matchCount
    } : null,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    resources: performance.getEntriesByType('resource').map(function(e){ return e.name; })
  };
})()"""


def graph_nodes(api):
    """Merged source nodes rendered by the graph view (falls back to raw sources)."""
    graph = api.get("graph") or {}
    return graph.get("sources", api["sources"])


def graph_node_map(api):
    return {node["id"]: node for node in graph_nodes(api)}


def graph_source_edges(api):
    graph = api.get("graph") or {}
    edges = (graph.get("edges") or {}).get("source_method")
    return edges if edges is not None else api["edges"]["source_method"]


def node_of_source(api, source_id):
    graph = api.get("graph") or {}
    return (graph.get("source_to_node") or {}).get(source_id, source_id)


def expected_edges_for_scenario(api, scenario_id):
    tags_by_claim = {c["id"]: {t["id"] for t in c["scenarios"]} for c in api["claims"]}
    out = []
    for edge in graph_source_edges(api):
        ids = [cid for cid in edge["claim_ids"] if scenario_id in tags_by_claim[cid]]
        if ids:
            out.append({"source": edge["source"], "method": edge["method"], "weight": len(ids)})
    return out


def filtered_claims(api, scenario_id=None, groups=None):
    sources = {s["id"]: s for s in api["sources"]}
    out = []
    for claim in api["claims"]:
        if scenario_id is not None and not any(t["id"] == scenario_id for t in claim["scenarios"]):
            continue
        if groups is not None:
            source = sources.get(claim["source_id"])
            if not source or source.get("group") not in groups:
                continue
        out.append(claim)
    return out


def expected_edges_for_claims(api, claim_ids):
    wanted = set(claim_ids)
    out = []
    for edge in graph_source_edges(api):
        ids = [cid for cid in edge["claim_ids"] if cid in wanted]
        if ids:
            out.append({"source": edge["source"], "method": edge["method"], "weight": len(ids)})
    return out


def verify_graph(cdp, chk, base, api, out_dir):
    methods = api["methods"]
    method_by_id = {m["id"]: m for m in methods}
    raw_sources = {s["id"]: s for s in api["sources"]}
    nodes = graph_node_map(api)
    graph_edges_list = graph_source_edges(api)
    counts = api["meta"]["counts"]
    present_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] > 0]

    def node_of(source_id):
        return node_of_source(api, source_id)

    navigate(cdp, base + "/graph")
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: method nodes", s["methodCount"] == len(methods) and s["methodIds"] == [m["id"] for m in methods], (s["methodCount"], len(methods)))
    chk.check("graph: source nodes", s["sourceCount"] == len(nodes) and sorted(s["sourceIds"]) == sorted(nodes.keys()), (s["sourceCount"], len(nodes)))
    expected_edges = {(e["source"], e["method"]): e["weight"] for e in graph_edges_list}
    actual_edges = {(e["source"], e["method"]): e["weight"] for e in s["edgeSummary"]}
    chk.check("graph: edges and weights match contract", actual_edges == expected_edges and s["edgeCount"] == len(expected_edges), (s["edgeCount"], len(expected_edges)))
    chk.check("graph: no horizontal overflow", s["overflowX"] <= 1, s["overflowX"])
    bad_res = resource_origin_ok(s["resources"], base)
    chk.check("graph: all requests stay on local server", not bad_res, bad_res[:5])
    chk.check("graph: count subtitle from data", all(x in s["countSub"] for x in ["%d 个方法" % counts["methods"], "%d 个作者/机构" % len(nodes), "%d 个来源" % counts["sources"], "%d 条主张" % counts["claims"], "%d 个临时场景" % len(present_scenarios)]), s["countSub"])

    dot_by_id = {d["id"]: d for d in s["dots"]}
    chk.check("graph: source main labels use clean base_label", all(dot_by_id[nid]["label"] == node["base_label"] for nid, node in nodes.items()), [nid for nid, node in nodes.items() if dot_by_id[nid]["label"] != node["base_label"]][:5])
    chk.check("graph: disambiguated sources show short title subtitle", all(dot_by_id[nid]["sub"] == (node["short_title"] if node["label_disambiguated"] else "") for nid, node in nodes.items()) and all(dot_by_id[node["id"]]["sub"] for node in nodes.values() if node["label_disambiguated"]), [nid for nid, node in nodes.items() if dot_by_id[nid]["sub"] != (node["short_title"] if node["label_disambiguated"] else "")][:5])
    chk.check("graph: source labels and aria labels unique", len({(d["label"], d["sub"]) for d in s["dots"]}) == len(s["dots"]) and len({d["ariaLabel"] for d in s["dots"]}) == len(s["dots"]) and all(node["label"] in dot_by_id[nid]["ariaLabel"] for nid, node in nodes.items()), sorted([d["ariaLabel"] for d in s["dots"]])[:5])
    for id_prefix, clean_label in (("andrew-ng-", "吴恩达"), ("addy-osmani-", "Addy Osmani"), ("claude-dev-", "Claude")):
        same_author = [node for node in nodes.values() if any(sid.startswith(id_prefix) for sid in node.get("source_ids", []))]
        chk.check("graph: %s sources share clean main label" % id_prefix.rstrip("-"), bool(same_author) and all(node["base_label"] == clean_label and node["label"] == clean_label and "·" not in node["label"] and "2024" not in node["label"] and "2026" not in node["label"] for node in same_author), [(node["id"], node["label"]) for node in same_author][:4])
    labels_norm = {"".join(m["text"].split()): m["id"] for m in s["methodLabels"]}
    chk.check("graph: method hub labels match contract", all("".join(method_by_id[mid]["label"].split()) in labels_norm for mid in method_by_id), s["methodLabels"])
    radii = {d["id"]: d["r"] for d in s["dots"]}
    max_node = max(nodes.values(), key=lambda x: x["claim_count"])
    min_node = min(nodes.values(), key=lambda x: x["claim_count"])
    chk.check("graph: node size follows claim count", radii[max_node["id"]] > radii[min_node["id"]] and radii[min_node["id"]] > 0, (radii[max_node["id"]], radii[min_node["id"]]))
    chk.check("graph: source labels do not overlap", s["labelOverlaps"] == 0, (s["labelOverlaps"], s["labelOverlapPairs"]))
    chk.check("graph: source dots do not overlap", s["dotOverlaps"] == 0, (s["dotOverlaps"], s["dotPairs"]))
    chk.check("graph: all source nodes inside viewBox", not s["outside"], s["outside"])
    chk.check("graph: dimension buttons labelled from data", [b["text"] for b in s["dimButtons"]] == [api["dimensions"][d]["label"] for d in ("group", "evidence", "scenario")] and [b["dim"] for b in s["dimButtons"]] == ["group", "evidence", "scenario"] and s["dimButtons"][0]["active"], s["dimButtons"])
    chk.check("graph: scenario chips only present scenarios plus all", [c["id"] for c in s["scenarioChips"]] == [""] + [sc["id"] for sc in present_scenarios], [c["id"] for c in s["scenarioChips"]])
    group_items = api["dimensions"]["group"]["items"]
    chk.check("graph: group chips only present groups plus all", [c["id"] for c in s["groupChips"]] == [""] + [it["value"] for it in group_items], [c["id"] for c in s["groupChips"]])
    chk.check("graph: group filter label from dimension", s["groupLabel"] == api["dimensions"]["group"]["label"] + "筛选", s["groupLabel"])
    expected_group_texts = ["全部" + str(counts["sources"])] + [it["label"] + str(it["source_count"]) for it in group_items]
    chk.check("graph: group chip labels and counts from contract", [c["text"] for c in s["groupChips"]] == expected_group_texts, [c["text"] for c in s["groupChips"]])
    chk.check("graph: group chip titles include long label and counts", all((it["long_label"] or it["label"]) in s["groupChips"][i + 1]["title"] and str(it["source_count"]) in s["groupChips"][i + 1]["title"] and str(it["claim_count"]) in s["groupChips"][i + 1]["title"] for i, it in enumerate(group_items)), [c["title"] for c in s["groupChips"][1:]][:2])
    chk.check("graph: group chips initial state", s["state"]["groups"] == [] and [(c["id"], c["pressed"]) for c in s["groupChips"]] == [("", "true")] + [(it["value"], "false") for it in group_items] and [c["id"] for c in s["groupChips"] if c["active"]] == [""], [(c["id"], c["active"], c["pressed"]) for c in s["groupChips"]])
    chk.check("graph: legend shows group dimension from data", api["dimensions"]["group"]["label"] in s["legendText"] and all(it["label"] in s["legendText"] for it in api["dimensions"]["group"]["items"]), s["legendText"][:120])
    chk.check("graph: provisional caveat shown", "待负责人确认" in s["legendText"] and api["meta"]["provisional_note"][:12] in s["legendText"], s["legendText"][-120:])
    chk.check("graph: desktop overview keeps desktop 怎么读 copy", all(x in s["detail"]["text"] for x in ("悬停节点", "在右侧查看统计", "上方" + api["dimensions"]["group"]["label"])), s["detail"]["text"][:120])

    size = screenshot(cdp, os.path.join(out_dir, "graph.png"))
    chk.check("graph: screenshot saved", size > 30000, size)

    # palette helper from the page (verification only)
    palette = cdp.evaluate("({palette: window.MatrixViews.PALETTE, neutral: window.MatrixViews.NEUTRAL})")
    def expected_color(dim, value):
        if dim == "scenario":
            if value is None:
                return palette["neutral"]
            idx = next(i for i, sc in enumerate(api["scenarios"]) if sc["id"] == value)
        else:
            idx = next(i for i, it in enumerate(api["dimensions"][dim]["items"]) if it["value"] == value)
        return palette["palette"][idx % len(palette["palette"])]

    # Hover method
    method_with_claims = next(m for m in methods if m["claim_count"] > 0)
    hover_el(cdp, js_find(".node-method", "id", method_with_claims["id"]))
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    connected_edges = sum(1 for e in graph_edges_list if e["method"] == method_with_claims["id"])
    connected_sources = len({e["source"] for e in graph_edges_list if e["method"] == method_with_claims["id"]})
    chk.check("graph: hover method highlights neighborhood", s["state"]["hovered"] == {"type": "method", "id": method_with_claims["id"]} and s["hotMethods"] == 1 and s["hotSources"] == connected_sources and s["hotEdges"] == connected_edges, (s["state"]["hovered"], s["hotMethods"], s["hotSources"], s["hotEdges"]))
    chk.check("graph: hover method shows tooltip", s["tooltipVisible"] and method_with_claims["label"] in s["tooltipText"], s["tooltipText"][:80])
    mouse_move(cdp, 5, 5)
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: hover clears away", s["state"]["hovered"] is None and s["hotNodes"] == 0 and not s["tooltipVisible"], (s["state"]["hovered"], s["hotNodes"]))

    # Hover source
    source_with_claims = next(node for node in nodes.values() if node["claim_count"] > 0 and len(node["method_counts"]) > 1)
    hover_el(cdp, js_find(".node-source", "id", source_with_claims["id"]) + ".querySelector('.dot')")
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    n_methods = len(source_with_claims["method_counts"])
    chk.check("graph: hover source highlights neighborhood", s["state"]["hovered"] == {"type": "source", "id": source_with_claims["id"]} and s["hotMethods"] == n_methods and s["hotEdges"] == n_methods and s["hotSources"] == 1, (s["state"]["hovered"], s["hotMethods"], s["hotEdges"], s["hotSources"]))
    chk.check("graph: hover source tooltip", s["tooltipVisible"] and s["tooltipBold"] == source_with_claims["base_label"] and s["tooltipText"].count(source_with_claims["base_label"]) == 1 and (not source_with_claims["label_disambiguated"] or source_with_claims["label"] not in s["tooltipText"]), (s["tooltipBold"], s["tooltipSub"]))
    mouse_move(cdp, 5, 5)
    time.sleep(0.15)

    # Click method
    click_el(cdp, js_find(".node-method", "id", method_with_claims["id"]))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: click method selects", s["state"]["selected"] == {"type": "method", "id": method_with_claims["id"]} and s["selectedNodes"] == [{"type": "method", "id": method_with_claims["id"]}], s["state"]["selected"])
    chk.check("graph: selected method detail title", s["detail"]["title"] == method_with_claims["label"], s["detail"]["title"])
    chk.check("graph: method detail shows problem and method", method_with_claims["problem"] in s["detail"]["text"] and method_with_claims["method"] in s["detail"]["text"], s["detail"]["text"][:120])
    chk.check("graph: method detail claim cards count", len(s["detail"]["claims"]) == method_with_claims["claim_count"], (len(s["detail"]["claims"]), method_with_claims["claim_count"]))
    m_claims = [c for c in api["claims"] if c["method_id"] == method_with_claims["id"]]
    first_c = m_claims[0]
    for field in ("quote", "meaning", "applies_when", "limits"):
        chk.check("graph: method detail shows %s" % field, first_c[field] in s["detail"]["text"], first_c[field][:50])
    chk.check("graph: method detail shows locator or fallback", (first_c["locator"] in s["detail"]["text"]) if first_c["locator"] else ("未提供" in s["detail"]["text"]), "")
    chk.check("graph: method detail shows translation or fallback", (first_c["translation"] in s["detail"]["text"]) if first_c["translation"] else ("未提供" in s["detail"]["text"]), "")
    chk.check("graph: method detail links claim source", any(c["url"] in s["detail"]["links"] for c in api["sources"] if c["id"] == first_c["source_id"]), first_c["source_id"])

    # Click source (prefer a merged node so multiple titles and member articles are covered)
    pick_node = next((node for node in nodes.values() if node.get("source_count", 1) > 1 and node["claim_count"] > 0), source_with_claims)
    click_el(cdp, js_find(".node-source", "id", pick_node["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: click source selects", s["state"]["selected"] == {"type": "source", "id": pick_node["id"]}, s["state"]["selected"])
    chk.check("graph: source detail title uses clean base label", s["detail"]["title"] == pick_node["base_label"], s["detail"]["title"])
    pick_orgs = pick_node.get("orgs") or ([pick_node["org"]] if pick_node.get("org") else [])
    pick_members = [raw_sources[sid] for sid in pick_node.get("source_ids", []) if sid in raw_sources]
    pick_titles = pick_node.get("titles") or []
    chk.check("graph: source detail shows title, org, url", all(t in s["detail"]["text"] for t in pick_titles) and all(org in s["detail"]["text"] for org in pick_orgs) and all(member["url"] in s["detail"]["links"] for member in pick_members), s["detail"]["text"][:100])
    chk.check("graph: source detail claims count", len(s["detail"]["claims"]) == pick_node["claim_count"], (len(s["detail"]["claims"]), pick_node["claim_count"]))
    pick_claims = [c for c in api["claims"] if node_of(c["source_id"]) == pick_node["id"]]
    sc = pick_claims[0]
    for field in ("quote", "meaning", "applies_when", "limits"):
        chk.check("graph: source detail shows %s" % field, sc[field] in s["detail"]["text"], sc[field][:50])
    click_el(cdp, js_find("[data-clear-selection]"))
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: clear selection restores overview", s["state"]["selected"] is None and s["detail"]["title"] == "从一个节点开始探索", s["detail"]["title"])

    # Author labels stay clean; merged author nodes keep one label and list each article.
    ng_raw_ids = [sid for sid in raw_sources if sid.startswith("andrew-ng-") and raw_sources[sid]["claim_count"] > 0]
    ng_nodes = [node for node in nodes.values() if any(sid in ng_raw_ids for sid in node.get("source_ids", []))]
    chk.check("graph: andrew-ng clean source available", len(ng_nodes) == 1 and ng_nodes[0]["claim_count"] > 0, [n["id"] for n in ng_nodes])
    ng_node = ng_nodes[0]
    hover_el(cdp, js_find(".node-source", "id", ng_node["id"]) + ".querySelector('.dot')")
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: andrew-ng tooltip shows clean author once", s["tooltipVisible"] and s["tooltipBold"] == "吴恩达" and "Snowflake" in s["tooltipSub"] and s["tooltipText"].count("吴恩达") == 1 and s["tooltipText"].count("Snowflake") == 1, (s["tooltipBold"], s["tooltipSub"]))
    mouse_move(cdp, 5, 5)
    time.sleep(0.15)
    click_el(cdp, js_find(".node-source", "id", ng_node["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: andrew-ng source detail title is clean author", s["detail"]["title"] == "吴恩达" and "2024" not in s["detail"]["title"] and "2026" not in s["detail"]["title"], s["detail"]["title"])
    chk.check("graph: andrew-ng claim cards use clean source name", len(s["detail"]["claims"]) == ng_node["claim_count"] and all("吴恩达" in c and "2024-06" not in c and "2026-06" not in c for c in s["detail"]["claims"]), [c[:50] for c in s["detail"]["claims"][:2]])
    click_el(cdp, js_find("[data-clear-selection]"))
    time.sleep(0.2)
    box = element_box(cdp, "document.getElementById('search')", scroll=False)
    click(cdp, box["x"], box["y"])
    type_text(cdp, ng_node["base_label"])
    time.sleep(0.25)
    hot_sources = cdp.evaluate("Array.from(document.querySelectorAll('.node-source:not(.faded)')).map(function(n){return n.dataset.id;})")
    chk.check("graph: search matches clean base label", ng_node["id"] in hot_sources and all(node_of(sid) in hot_sources for sid in ng_raw_ids), hot_sources[:5])
    press_escape(cdp)
    time.sleep(0.2)
    box = element_box(cdp, "document.getElementById('search')", scroll=False)
    click(cdp, box["x"], box["y"])
    ng_title_fragment = " ".join(raw_sources[ng_node["source_ids"][0]]["title"].split()[:3])
    type_text(cdp, ng_title_fragment)
    time.sleep(0.25)
    hot_sources = cdp.evaluate("Array.from(document.querySelectorAll('.node-source:not(.faded)')).map(function(n){return n.dataset.id;})")
    chk.check("graph: search matches merged article title", ng_node["id"] in hot_sources, (ng_title_fragment, hot_sources[:5]))
    press_escape(cdp)
    time.sleep(0.2)

    # Dimension toggles
    for dim in ("evidence", "scenario", "group"):
        click_el(cdp, js_find("#dimSeg button[data-dim]", "dim", dim))
        time.sleep(0.25)
        s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
        chk.check("graph[%s]: dimension active" % dim, s["state"]["dim"] == dim and [b["dim"] for b in s["dimButtons"] if b["active"]] == [dim], s["state"]["dim"])
        if dim == "scenario":
            chk.check("graph[scenario]: legend regenerated from present scenarios", all(sc["label"] in s["legendText"] for sc in present_scenarios) and api["dimensions"]["scenario"]["label"] in s["legendText"], s["legendText"][:120])
            absent = [sc["label"] for sc in api["scenarios"] if sc["claim_count"] == 0]
            chk.check("graph[scenario]: absent scenarios not in legend", all(label not in s["legendText"] for label in absent), absent)
        else:
            chk.check("graph[%s]: legend regenerated from data" % dim, api["dimensions"][dim]["label"] in s["legendText"] and all(it["label"] in s["legendText"] for it in api["dimensions"][dim]["items"]), s["legendText"][:120])
        fill_map = {d["id"]: d["fill"] for d in s["dots"]}
        expected_fills = {
            nid: expected_color(dim, node.get("dominant_scenario") if dim == "scenario" else node[dim])
            for nid, node in nodes.items()
        }
        chk.check("graph[%s]: node colors follow data palette" % dim, fill_map == expected_fills, [(sid, fill_map.get(sid), expected_fills[sid]) for sid in fill_map if fill_map.get(sid) != expected_fills[sid]][:5])

    # Search: empty state, clear, match, Escape
    box = element_box(cdp, "document.getElementById('search')", scroll=False)
    click(cdp, box["x"], box["y"])
    type_text(cdp, "zzzzzz")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: search no-match empty state", s["emptyVisible"] and "没有匹配" in s["emptyTitle"] and s["searchCount"] == "无匹配节点", (s["emptyTitle"], s["searchCount"]))
    chk.check("graph: search no-match fades nodes", s["fadedNodes"] == s["methodCount"] + s["sourceCount"], s["fadedNodes"])
    click_el(cdp, "document.getElementById('emptyClear')", scroll=False)
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: clear empty state restores", not s["emptyVisible"] and s["state"]["query"] == "" and s["fadedNodes"] == 0 and s["searchValue"] == "", (s["emptyVisible"], s["state"]["query"], s["fadedNodes"]))
    box = element_box(cdp, "document.getElementById('search')", scroll=False)
    click(cdp, box["x"], box["y"])
    type_text(cdp, pick_node["id"])
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    hot_sources = cdp.evaluate("Array.from(document.querySelectorAll('.node-source:not(.faded)')).map(function(n){return n.dataset.id;})")
    chk.check("graph: search matches expected node", pick_node["id"] in hot_sources and s["fadedNodes"] > 0 and s["searchCount"].startswith("匹配"), (hot_sources[:5], s["searchCount"]))
    press_escape(cdp)
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: Escape clears search", s["state"]["query"] == "" and s["fadedNodes"] == 0 and s["searchValue"] == "", (s["state"]["query"], s["fadedNodes"]))

    # Scenario filter chips
    scenario = next(sc for sc in present_scenarios if 0 < sc["claim_count"] < counts["claims"])
    expected = expected_edges_for_scenario(api, scenario["id"])
    click_el(cdp, js_find("[data-scenario-filter]", "scenarioFilter", scenario["id"]))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    actual = {(e["source"], e["method"]): e["weight"] for e in s["edgeSummary"]}
    expected_map = {(e["source"], e["method"]): e["weight"] for e in expected}
    chk.check("graph: scenario chip active", s["state"]["filter"] == scenario["id"] and any(c["id"] == scenario["id"] and c["active"] for c in s["scenarioChips"]), s["state"]["filter"])
    chk.check("graph: scenario filter keeps matching edges and weights", actual == expected_map and s["edgeCount"] == len(expected), (s["edgeCount"], len(expected)))
    chk.check("graph: scenario filter banner", s["filterBannerVisible"] and scenario["label"] in s["filterBannerText"] and str(len(expected)) in s["filterBannerText"], s["filterBannerText"][:80])
    chk.check("graph: scenario filter opens scenario detail", s["detail"]["title"] == scenario["label"] and "待负责人确认" in s["detail"]["text"], s["detail"]["title"])
    chk.check("graph: scenario detail claims count", len(s["detail"]["claims"]) == scenario["claim_count"], (len(s["detail"]["claims"]), scenario["claim_count"]))
    chk.check("graph: scenario detail shows rule patterns", all(p in s["detail"]["text"] for p in scenario["patterns"]), scenario["patterns"][:3])
    tagged_methods = [mid for mid, n in scenario["method_counts"].items() if n > 0]
    hit_method = tagged_methods[0]
    click_el(cdp, js_find(".node-method", "id", hit_method))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    expected_hit_claims = [c for c in api["claims"] if c["method_id"] == hit_method and any(t["id"] == scenario["id"] for t in c["scenarios"])]
    chk.check("graph: filtered method detail claims", s["detail"]["title"] == method_by_id[hit_method]["label"] and len(s["detail"]["claims"]) == len(expected_hit_claims) and "筛选" in s["detail"]["banner"], (s["detail"]["title"], len(s["detail"]["claims"]), s["detail"]["banner"][:40]))
    click_el(cdp, js_find("[data-scenario-filter]", "scenarioFilter", ""))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: all chip resets filter and edges", s["state"]["filter"] is None and s["edgeCount"] == len(expected_edges) and any(c["id"] == "" and c["active"] for c in s["scenarioChips"]), (s["state"]["filter"], s["edgeCount"]))
    chk.check("graph: filter banner hidden after reset", not s["filterBannerVisible"], s["filterBannerText"])
    chk.check("graph: all chip restores full method claims", len(s["detail"]["claims"]) == method_by_id[hit_method]["claim_count"], (len(s["detail"]["claims"]), method_by_id[hit_method]["claim_count"]))
    press_escape(cdp)
    time.sleep(0.15)

    # Source-group filter: initial state (from earlier snapshot) and single group.
    def edge_map(edges):
        return {(e["source"], e["method"]): e["weight"] for e in edges}

    single_group = next(
        (it for it in group_items if 0 < it["claim_count"] < counts["claims"] and any(
            not any(c["method_id"] == m["id"] for c in filtered_claims(api, groups={it["value"]}))
            for m in methods
        )),
        group_items[0],
    )
    single_claims = filtered_claims(api, groups={single_group["value"]})
    single_edges = expected_edges_for_claims(api, [c["id"] for c in single_claims])
    single_node_ids = {node_of(c["source_id"]) for c in single_claims}
    single_methods = {c["method_id"] for c in single_claims}
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", single_group["value"]))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    actual = edge_map(s["edgeSummary"])
    matched = edge_map(single_edges)
    chk.check("graph: single group keeps matching edges and weights", actual == matched and s["edgeCount"] == len(single_edges), (s["edgeCount"], len(single_edges)))
    chk.check("graph: single group state and chip", s["state"]["groups"] == [single_group["value"]] and [c["id"] for c in s["groupChips"] if c["active"]] == [single_group["value"]] and all(c["pressed"] == "true" for c in s["groupChips"] if c["id"] == single_group["value"]), (s["state"]["groups"], [(c["id"], c["active"], c["pressed"]) for c in s["groupChips"]]))
    expected_faded_sources = {nid for nid in nodes if nid not in single_node_ids}
    group_members = {nid for nid, node in nodes.items() if single_group["value"] in (node.get("groups") or [node.get("group")]) and node["claim_count"] > 0}
    chk.check("graph: single group fades non-group sources", set(s["fadedSourceIds"]) == expected_faded_sources and all(nid not in s["fadedSourceIds"] for nid in single_node_ids) and not any(nid in s["fadedSourceIds"] for nid in group_members), (len(s["fadedSourceIds"]), len(expected_faded_sources)))
    expected_faded_methods = {m["id"] for m in methods if m["id"] not in single_methods}
    chk.check("graph: single group fades methods without matching claims", set(s["fadedMethodIds"]) == expected_faded_methods, (len(s["fadedMethodIds"]), len(expected_faded_methods)))
    chk.check("graph: single group filter banner", s["filterBannerVisible"] and "来源分组" in s["filterBannerText"] and single_group["label"] in s["filterBannerText"] and str(len(single_edges)) in s["filterBannerText"] and ("%d 个来源" % len(single_node_ids)) in s["filterBannerText"] and ("%d 条主张" % len(single_claims)) in s["filterBannerText"], s["filterBannerText"][:140])
    hit_mid = next(mid for mid in single_methods)
    miss_mid = next((m["id"] for m in methods if m["id"] not in single_methods), None)
    hit_count = sum(1 for c in single_claims if c["method_id"] == hit_mid)
    meta_by_id = {m["id"]: m["meta"] for m in s["methodMetas"]}
    chk.check("graph: single group method meta shows filtered counts", meta_by_id[hit_mid] == "筛选命中 %d 条" % hit_count and (miss_mid is None or meta_by_id[miss_mid] == "筛选下无命中"), (meta_by_id[hit_mid], miss_mid and meta_by_id[miss_mid]))
    hover_el(cdp, js_find(".node-method", "id", hit_mid))
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: filtered tooltip reports combined hits", s["tooltipVisible"] and ("筛选中：命中 %d 条" % hit_count) in s["tooltipText"], s["tooltipText"][:100])
    mouse_move(cdp, 5, 5)
    time.sleep(0.15)
    outside_node = next(node for node in nodes.values() if single_group["value"] not in (node.get("groups") or [node.get("group")]) and node["claim_count"] > 0)
    click_el(cdp, js_find(".node-source", "id", outside_node["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: source outside group shows filtered empty message", s["detail"]["title"] == outside_node["base_label"] and len(s["detail"]["claims"]) == 0 and "当前筛选下暂无命中的主张" in s["detail"]["text"], (s["detail"]["title"], len(s["detail"]["claims"])))
    click_el(cdp, js_find("[data-clear-selection]"))
    time.sleep(0.2)
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", ""))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: group all chip resets group filter", s["state"]["groups"] == [] and edge_map(s["edgeSummary"]) == expected_edges and s["edgeCount"] == len(expected_edges) and [c["id"] for c in s["groupChips"] if c["active"]] == [""], (s["state"]["groups"], s["edgeCount"]))

    # Multi-select groups, clicked in reverse to prove dimension order is kept.
    multi_groups = group_items[-2:] if len(group_items) >= 2 else group_items
    multi_values = [it["value"] for it in multi_groups]
    multi_claims = filtered_claims(api, groups=set(multi_values))
    multi_edges = expected_edges_for_claims(api, [c["id"] for c in multi_claims])
    for it in reversed(multi_groups):
        click_el(cdp, js_find("[data-group-filter]", "groupFilter", it["value"]))
        time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: multi-select group edges equal union", edge_map(s["edgeSummary"]) == edge_map(multi_edges) and s["edgeCount"] == len(multi_edges), (s["edgeCount"], len(multi_edges)))
    chk.check("graph: multi-select keeps dimension order and chips active", s["state"]["groups"] == multi_values and sorted(c["id"] for c in s["groupChips"] if c["active"]) == sorted(multi_values) and all(c["pressed"] == "true" for c in s["groupChips"] if c["id"] in multi_values), (s["state"]["groups"], [c["id"] for c in s["groupChips"] if c["active"]]))
    chk.check("graph: multi-select banner lists both group labels", s["filterBannerVisible"] and all(it["label"] in s["filterBannerText"] for it in multi_groups) and str(len(multi_edges)) in s["filterBannerText"], s["filterBannerText"][:140])
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", ""))
    time.sleep(0.25)

    # Combined scenario + group filter.
    combo = None
    for sc in present_scenarios:
        for it in group_items:
            n = len(filtered_claims(api, scenario_id=sc["id"], groups={it["value"]}))
            if 0 < n < sc["claim_count"] and 0 < n < it["claim_count"]:
                combo = (sc, it)
                break
        if combo:
            break
    chk.check("graph: combined filter has non-trivial scenario and group", combo is not None, "no non-zero partial overlap")
    combo_sc, combo_group = combo
    combo_claims = filtered_claims(api, scenario_id=combo_sc["id"], groups={combo_group["value"]})
    combo_edges = expected_edges_for_claims(api, [c["id"] for c in combo_claims])
    click_el(cdp, js_find("[data-scenario-filter]", "scenarioFilter", combo_sc["id"]))
    time.sleep(0.25)
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", combo_group["value"]))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: combined scenario and group edges intersect", edge_map(s["edgeSummary"]) == edge_map(combo_edges) and s["edgeCount"] == len(combo_edges), (s["edgeCount"], len(combo_edges)))
    chk.check("graph: combined filter banner mentions both facets", s["filterBannerVisible"] and combo_sc["label"] in s["filterBannerText"] and combo_group["label"] in s["filterBannerText"] and "来源分组" in s["filterBannerText"] and "临时场景" in s["filterBannerText"] and str(len(combo_edges)) in s["filterBannerText"], s["filterBannerText"][:160])
    chk.check("graph: scenario detail respects group filter", s["detail"]["title"] == combo_sc["label"] and len(s["detail"]["claims"]) == len(combo_claims) and s["state"]["filter"] == combo_sc["id"] and s["state"]["groups"] == [combo_group["value"]], (s["detail"]["title"], len(s["detail"]["claims"]), len(combo_claims)))
    chk.check("graph: scenario detail banner mentions both facets", "来源分组" in s["detail"]["banner"] and combo_group["label"] in s["detail"]["banner"] and combo_sc["label"] in s["detail"]["banner"], s["detail"]["banner"][:120])
    combo_mid = next(m["id"] for m in methods if any(c["method_id"] == m["id"] for c in combo_claims))
    click_el(cdp, js_find(".node-method", "id", combo_mid))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    combo_method_claims = [c for c in combo_claims if c["method_id"] == combo_mid]
    chk.check("graph: combined filter method detail shows intersected claims", s["detail"]["title"] == method_by_id[combo_mid]["label"] and len(s["detail"]["claims"]) == len(combo_method_claims) and combo_group["label"] in s["detail"]["banner"] and combo_sc["label"] in s["detail"]["banner"], (s["detail"]["title"], len(s["detail"]["claims"]), len(combo_method_claims)))
    click_el(cdp, js_find("[data-scenario-filter]", "scenarioFilter", ""))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    group_only_claims = filtered_claims(api, groups={combo_group["value"]})
    group_only_edges = expected_edges_for_claims(api, [c["id"] for c in group_only_claims])
    chk.check("graph: scenario all chip keeps group filter", s["state"]["filter"] is None and s["state"]["groups"] == [combo_group["value"]] and edge_map(s["edgeSummary"]) == edge_map(group_only_edges) and s["edgeCount"] == len(group_only_edges) and [c["id"] for c in s["groupChips"] if c["active"]] == [combo_group["value"]], (s["state"]["filter"], s["state"]["groups"], s["edgeCount"]))
    click_el(cdp, js_find("[data-scenario-filter]", "scenarioFilter", combo_sc["id"]))
    time.sleep(0.25)
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", ""))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    scenario_only_claims = filtered_claims(api, scenario_id=combo_sc["id"])
    scenario_only_edges = expected_edges_for_claims(api, [c["id"] for c in scenario_only_claims])
    chk.check("graph: group all chip keeps scenario filter", s["state"]["filter"] == combo_sc["id"] and s["state"]["groups"] == [] and edge_map(s["edgeSummary"]) == edge_map(scenario_only_edges) and s["edgeCount"] == len(scenario_only_edges) and [c["id"] for c in s["scenarioChips"] if c["active"]] == [combo_sc["id"]] and [c["id"] for c in s["groupChips"] if c["active"]] == [""], (s["state"]["filter"], s["state"]["groups"], s["edgeCount"]))
    click_el(cdp, "document.querySelector('#filterBanner [data-clear-filter]')", scroll=False)
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: banner clear restores full graph and both chip rows", s["state"]["filter"] is None and s["state"]["groups"] == [] and edge_map(s["edgeSummary"]) == expected_edges and s["edgeCount"] == len(expected_edges) and not s["filterBannerVisible"] and [c["id"] for c in s["groupChips"] if c["active"]] == [""] and [c["id"] for c in s["scenarioChips"] if c["active"]] == [""], (s["state"]["filter"], s["state"]["groups"], s["edgeCount"]))

    # Zero-overlap combination shows the empty state and its clear button restores everything.
    zero_pair = None
    for sc in present_scenarios:
        for it in group_items:
            if not filtered_claims(api, scenario_id=sc["id"], groups={it["value"]}):
                zero_pair = (sc, it)
                break
        if zero_pair:
            break
    chk.check("graph: zero-overlap scenario and group available", zero_pair is not None, "no zero-overlap pair in data")
    zero_sc, zero_group = zero_pair
    click_el(cdp, js_find("[data-scenario-filter]", "scenarioFilter", zero_sc["id"]))
    time.sleep(0.25)
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", zero_group["value"]))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: zero matching shows empty state", s["emptyVisible"] and s["emptyAction"] == "filter" and s["emptyButton"] == "清除筛选" and "当前筛选下没有命中的节点" in s["emptyTitle"] and s["edgeCount"] == 0 and s["state"]["filter"] == zero_sc["id"] and s["state"]["groups"] == [zero_group["value"]], (s["emptyVisible"], s["emptyTitle"], s["edgeCount"]))
    chk.check("graph: zero matching banner describes both facets", s["filterBannerVisible"] and zero_sc["label"] in s["filterBannerText"] and zero_group["label"] in s["filterBannerText"] and "0 条主张" in s["filterBannerText"], s["filterBannerText"][:140])
    click_el(cdp, "document.getElementById('emptyClear')", scroll=False)
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: empty state clear restores full graph and resets both filters", not s["emptyVisible"] and s["state"]["filter"] is None and s["state"]["groups"] == [] and edge_map(s["edgeSummary"]) == expected_edges and s["edgeCount"] == len(expected_edges) and [c["id"] for c in s["groupChips"] if c["active"]] == [""] and [c["id"] for c in s["scenarioChips"] if c["active"]] == [""], (s["emptyVisible"], s["state"]["filter"], s["state"]["groups"], s["edgeCount"]))

    # Escape clears selection before filters, then filters.
    if s["state"]["selected"]:
        click_el(cdp, js_find("[data-clear-selection]"))
        time.sleep(0.2)
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", single_group["value"]))
    time.sleep(0.25)
    press_escape(cdp)
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: Escape clears active filters", s["state"]["groups"] == [] and s["state"]["filter"] is None and s["edgeCount"] == len(expected_edges), (s["state"]["groups"], s["state"]["filter"], s["edgeCount"]))

    # Render timing: 5 runs
    render_samples = []
    for i in range(5):
        at = navigate(cdp, base + "/graph")
        render_samples.append(at)
    render = summarize(render_samples)
    chk.check("graph: median render under fail line 3000ms", render["median_ms"] <= 3000, render)
    return render


MOBILE_SNAPSHOT_JS = r"""(function(){
  var r = function(el){
    if (!el) return null;
    var b = el.getBoundingClientRect();
    return {x: +b.left.toFixed(2), y: +b.top.toFixed(2), left: +b.left.toFixed(2), top: +b.top.toFixed(2), w: +b.width.toFixed(2), h: +b.height.toFixed(2), right: +b.right.toFixed(2), bottom: +b.bottom.toFixed(2)};
  };
  var svg = document.getElementById('graph');
  var svgRect = svg.getBoundingClientRect();
  var vb = (svg.getAttribute('viewBox') || '0 0 0 0').split(/\s+/).map(Number);
  var scale = vb[2] > 0 ? svgRect.width / vb[2] : 0;
  var rectOf = function(el){
    var b = el.getBoundingClientRect();
    return {x1: b.left, y1: b.top, x2: b.right, y2: b.bottom, cx: b.left + b.width / 2, cy: b.top + b.height / 2, w: b.width, h: b.height};
  };
  var viewport = {w: innerWidth, h: innerHeight};
  var inViewport = function(b){ return b.x1 >= -0.5 && b.y1 >= -0.5 && b.x2 <= viewport.w + 0.5 && b.y2 <= viewport.h + 0.5; };
  var inCanvas = function(b){ return b.x1 >= svgRect.left - 0.5 && b.y1 >= svgRect.top - 0.5 && b.x2 <= svgRect.right + 0.5 && b.y2 <= svgRect.bottom + 0.5; };
  var methods = Array.from(document.querySelectorAll('.node-method')).map(function(n){
    var pill = n.querySelector('.pill');
    var title = n.querySelector('.b-m-title');
    var box = rectOf(pill);
    var font = title ? parseFloat(getComputedStyle(title).fontSize) : 0;
    return {
      id: n.dataset.id,
      ariaLabel: n.getAttribute('aria-label') || '',
      text: title ? title.textContent : '',
      lines: title ? title.querySelectorAll('tspan').length : 0,
      fontPx: font,
      fontCss: +(font * scale).toFixed(2),
      pill: box,
      x: parseFloat(pill.getAttribute('x')),
      y: parseFloat(pill.getAttribute('y')),
      w: parseFloat(pill.getAttribute('width')),
      h: parseFloat(pill.getAttribute('height')),
      inViewport: inViewport(box),
      inCanvas: inCanvas(box),
      selected: n.classList.contains('selected'),
      faded: n.classList.contains('faded'),
      hot: n.classList.contains('hot')
    };
  });
  var sources = Array.from(document.querySelectorAll('.node-source')).map(function(n){
    var dot = n.querySelector('.dot');
    var hit = n.querySelector('.hit');
    var lbl = n.querySelector('.b-label');
    var sub = n.querySelector('.b-sub');
    var box = rectOf(dot);
    var labelBoxes = [lbl, sub].filter(function(el){ return el && getComputedStyle(el).visibility === 'visible'; }).map(rectOf);
    var labelBox = null;
    if (labelBoxes.length) {
      labelBox = {
        x1: Math.min.apply(null, labelBoxes.map(function(b){ return b.x1; })),
        y1: Math.min.apply(null, labelBoxes.map(function(b){ return b.y1; })),
        x2: Math.max.apply(null, labelBoxes.map(function(b){ return b.x2; })),
        y2: Math.max.apply(null, labelBoxes.map(function(b){ return b.y2; }))
      };
    }
    return {
      id: n.dataset.id,
      cx: parseFloat(dot.getAttribute('cx')),
      cy: parseFloat(dot.getAttribute('cy')),
      r: parseFloat(dot.getAttribute('r')),
      hitR: parseFloat(hit.getAttribute('r')),
      fill: dot.getAttribute('fill'),
      labelText: lbl ? lbl.textContent : '',
      subText: sub ? sub.textContent : '',
      dot: box,
      inViewport: inViewport(box),
      inCanvas: inCanvas(box),
      labelShown: n.classList.contains('label-shown'),
      labelVisible: !!(lbl && getComputedStyle(lbl).visibility === 'visible'),
      labelBox: labelBox,
      selected: n.classList.contains('selected'),
      faded: n.classList.contains('faded'),
      hot: n.classList.contains('hot')
    };
  });
  var methodOverlaps = [];
  for (var i = 0; i < methods.length; i++) {
    for (var j = i + 1; j < methods.length; j++) {
      var a = methods[i].pill, b = methods[j].pill;
      if (a.x1 < b.x2 - 0.5 && a.x2 > b.x1 + 0.5 && a.y1 < b.y2 - 0.5 && a.y2 > b.y1 + 0.5) methodOverlaps.push([methods[i].id, methods[j].id]);
    }
  }
  var dotOverlaps = [];
  for (var di = 0; di < sources.length; di++) {
    for (var dj = di + 1; dj < sources.length; dj++) {
      var p = sources[di], q = sources[dj];
      if (Math.hypot(p.dot.cx - q.dot.cx, p.dot.cy - q.dot.cy) < (p.dot.w + q.dot.w) / 2 - 0.5) dotOverlaps.push([p.id, q.id]);
    }
  }
  var hubDotOverlaps = [];
  for (var mi = 0; mi < methods.length; mi++) {
    for (var sj = 0; sj < sources.length; sj++) {
      var mp = methods[mi].pill, sb = sources[sj].dot;
      var rad = sb.w / 2;
      var nx = Math.max(mp.x1, Math.min(mp.x2, sb.cx));
      var ny = Math.max(mp.y1, Math.min(mp.y2, sb.cy));
      if (Math.hypot(sb.cx - nx, sb.cy - ny) < rad - 0.5) hubDotOverlaps.push([methods[mi].id, sources[sj].id]);
    }
  }
  var labelled = sources.filter(function(s){ return s.labelBox; });
  var labelOverlaps = [];
  for (var li = 0; li < labelled.length; li++) {
    for (var lj = li + 1; lj < labelled.length; lj++) {
      var la = labelled[li].labelBox, lb = labelled[lj].labelBox;
      if (la.x1 < lb.x2 - 0.5 && la.x2 > lb.x1 + 0.5 && la.y1 < lb.y2 - 0.5 && la.y2 > lb.y1 + 0.5) labelOverlaps.push([labelled[li].id, labelled[lj].id]);
    }
  }
  var labelPillOverlaps = [];
  var labelDotOverlaps = [];
  labelled.forEach(function(src){
    var box = src.labelBox;
    methods.forEach(function(m){
      var p = m.pill;
      if (box.x1 < p.x2 - 0.5 && box.x2 > p.x1 + 0.5 && box.y1 < p.y2 - 0.5 && box.y2 > p.y1 + 0.5) {
        labelPillOverlaps.push([src.id, m.id]);
      }
    });
    sources.forEach(function(other){
      if (other.id === src.id) return;
      var cx = other.dot.cx, cy = other.dot.cy, r = other.dot.w / 2;
      var nx = Math.max(box.x1, Math.min(cx, box.x2));
      var ny = Math.max(box.y1, Math.min(cy, box.y2));
      if (Math.hypot(cx - nx, cy - ny) < r - 0.5) labelDotOverlaps.push([src.id, other.id]);
    });
  });
  var detail = document.getElementById('detail');
  var st = window.__graphState || {};
  var toolbarButtons = Array.from(document.querySelectorAll('.mobile-toolbar [data-toolbar]')).map(function(b){
    return {key: b.dataset.toolbar, text: b.textContent.trim(), box: r(b), active: b.classList.contains('active'), expanded: b.getAttribute('aria-expanded'), label: b.getAttribute('aria-label')};
  });
  return {
    viewport: viewport,
    dpr: devicePixelRatio,
    scrollH: document.documentElement.scrollHeight,
    bodyH: document.body.scrollHeight,
    scrollY: scrollY,
    overflowX: document.documentElement.scrollWidth - innerWidth,
    topbar: r(document.querySelector('.topbar')),
    toolbar: r(document.getElementById('mobileToolbar')),
    toolbarButtons: toolbarButtons,
    layoutRect: r(document.querySelector('.layout')),
    graphPanel: r(document.querySelector('.graph-panel')),
    graphWrap: r(document.getElementById('graphWrap')),
    svg: r(svg),
    controls: r(document.getElementById('filterPanel')),
    controlsDisplay: getComputedStyle(document.getElementById('filterPanel')).display,
    legend: r(document.getElementById('legendBar')),
    legendDisplay: getComputedStyle(document.getElementById('legendBar')).display,
    searchPanel: r(document.getElementById('searchPanel')),
    searchDisplay: getComputedStyle(document.getElementById('searchPanel')).display,
    filterBanner: r(document.getElementById('filterBanner')),
    filterBannerHidden: document.getElementById('filterBanner').hidden,
    filterBannerText: document.getElementById('filterBanner').textContent,
    detail: (function(){
      var box = r(detail);
      var close = detail.querySelector('#detailClose');
      return {
        open: detail.dataset.open || '',
        detent: detail.dataset.detent || '',
        dragging: detail.dataset.dragging || 'false',
        visibility: getComputedStyle(detail).visibility,
        rect: box,
        sheetBar: r(detail.querySelector('.sheet-bar')),
        handle: r(detail.querySelector('.sheet-handle')),
        title: (detail.querySelector('.d-title') || {}).textContent || '',
        text: detail.textContent,
        close: r(close),
        closeVisible: !!(close && getComputedStyle(close).visibility === 'visible' && close.getBoundingClientRect().width > 0),
        scrollTop: detail.scrollTop,
        scrollH: detail.scrollHeight,
        clientH: detail.clientHeight
      };
    })(),
    searchFocused: document.activeElement && document.activeElement.id === 'search',
    searchValue: document.getElementById('search').value,
    searchHint: document.getElementById('searchHint').textContent,
    searchResults: Array.from(document.querySelectorAll('#searchResults .search-result')).map(function(b){
      return {type: b.dataset.resultType, id: b.dataset.resultId, text: b.textContent};
    }),
    badge: (function(){ var b = document.getElementById('filterBadge'); return {text: b.textContent, hidden: b.hidden}; })(),
    emptyVisible: !document.getElementById('graphEmpty').hidden,
    emptyTitle: document.getElementById('emptyTitle').textContent,
    emptyButton: document.getElementById('emptyClear').textContent,
    emptyAction: document.getElementById('graphEmpty').dataset.action || '',
    overlayAttr: document.body.dataset.overlay || '',
    viewBox: vb,
    scale: +scale.toFixed(4),
    viewBoxAspect: vb[3] > 0 ? vb[2] / vb[3] : 0,
    canvasAspect: svgRect.height > 0 ? svgRect.width / svgRect.height : 0,
    mode: st.mode || '',
    camera: st.camera ? {k: st.camera.k, x: st.camera.x, y: st.camera.y} : null,
    fitK: st.fitK,
    overlay: st.overlay || null,
    labelsShown: st.labelsShown || 0,
    sheetDetent: st.sheetDetent || 'collapsed',
    state: {dim: st.dim, query: st.query, selected: st.selected, filter: st.filter, groups: st.groups, hovered: st.hovered, matchCount: st.matchCount},
    counts: {methods: methods.length, sources: sources.length, edges: document.querySelectorAll('.edge').length, faded: document.querySelectorAll('.node.faded').length, hot: document.querySelectorAll('.node.hot').length},
    methods: methods,
    sources: sources,
    methodOverlaps: methodOverlaps,
    dotOverlaps: dotOverlaps,
    hubDotOverlaps: hubDotOverlaps,
    labelOverlaps: labelOverlaps,
    labelPillOverlaps: labelPillOverlaps,
    labelDotOverlaps: labelDotOverlaps,
    edges: Array.from(document.querySelectorAll('.edge')).map(function(e){ return {source: e.dataset.source, method: e.dataset.method, weight: parseInt(e.dataset.weight, 10)}; }),
    legendText: document.getElementById('legendBar').textContent,
    filterNoteText: document.getElementById('filterNote').textContent,
    dimButtons: Array.from(document.querySelectorAll('#dimSeg button[data-dim]')).map(function(b){ return {dim: b.dataset.dim, active: b.classList.contains('active'), text: b.textContent}; }),
    groupChips: Array.from(document.querySelectorAll('#groupFilterBar [data-group-filter]')).map(function(b){ return {id: b.dataset.groupFilter, active: b.classList.contains('active'), text: b.textContent}; }),
    scenarioChips: Array.from(document.querySelectorAll('#scenarioFilterBar [data-scenario-filter]')).map(function(b){ return {id: b.dataset.scenarioFilter, active: b.classList.contains('active'), text: b.textContent}; }),
    tooltipDisplay: getComputedStyle(document.getElementById('tooltip')).display,
    resources: performance.getEntriesByType('resource').map(function(e){ return e.name; })
  };
})()"""


def mobile_snapshot(cdp):
    return cdp.evaluate(MOBILE_SNAPSHOT_JS)


def touch_event(cdp, kind, points):
    cdp.call("Input.dispatchTouchEvent", {
        "type": kind,
        "touchPoints": [
            {"x": round(p[0], 2), "y": round(p[1], 2), "id": i, "radiusX": 6, "radiusY": 6, "force": 1}
            for i, p in enumerate(points)
        ],
    })


def touch_tap(cdp, x, y, hold=0.05, settle=0.14):
    touch_event(cdp, "touchStart", [(x, y)])
    time.sleep(hold)
    touch_event(cdp, "touchEnd", [])
    time.sleep(settle)


def touch_drag(cdp, x0, y0, x1, y1, steps=6, settle=0.22):
    touch_event(cdp, "touchStart", [(x0, y0)])
    time.sleep(0.02)
    for i in range(1, steps + 1):
        t = i / steps
        touch_event(cdp, "touchMove", [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)])
        time.sleep(0.02)
    touch_event(cdp, "touchEnd", [])
    time.sleep(settle)


def touch_pinch(cdp, cx, cy, d0, d1, steps=6, settle=0.25):
    touch_event(cdp, "touchStart", [(cx - d0, cy), (cx + d0, cy)])
    time.sleep(0.03)
    for i in range(1, steps + 1):
        d = d0 + (d1 - d0) * (i / steps)
        touch_event(cdp, "touchMove", [(cx - d, cy), (cx + d, cy)])
        time.sleep(0.02)
    touch_event(cdp, "touchEnd", [])
    time.sleep(settle)


def mobile_center(cdp, finder, scroll=False):
    if scroll:
        cdp.evaluate("(function(){var el=%s; if(el) el.scrollIntoView({block:'center', inline:'nearest'});})()" % finder)
        time.sleep(0.12)
    res = cdp.evaluate(
        "(function(){var el=%s; if(!el) return null; var r=el.getBoundingClientRect();"
        "return {x:r.left+r.width/2, y:r.top+r.height/2, left:r.left, top:r.top, right:r.right, bottom:r.bottom, width:r.width, height:r.height};})()"
        % finder
    )
    if not res:
        raise RuntimeError("mobile element not found: " + finder)
    return res


def mobile_empty_point(cdp, min_y=None, max_y=None, margin=30):
    point = cdp.evaluate(
        r"""(function(minY, maxY, margin){
          var svg = document.getElementById('graph');
          var sr = svg.getBoundingClientRect();
          var top = minY == null ? sr.top + 8 : Math.max(sr.top + 8, minY);
          var bottom = maxY == null ? sr.bottom - 8 : Math.min(sr.bottom - 8, maxY);
          var dots = Array.from(document.querySelectorAll('.node-source .dot')).map(function(d){
            var r = d.getBoundingClientRect();
            return {x: r.left + r.width / 2, y: r.top + r.height / 2, r: Math.max(r.width, r.height) / 2};
          });
          var pills = Array.from(document.querySelectorAll('.node-method .pill')).map(function(d){
            var r = d.getBoundingClientRect();
            return {x1: r.left, y1: r.top, x2: r.right, y2: r.bottom};
          });
          for (var y = top + 6; y < bottom - 6; y += 6) {
            for (var x = sr.left + 12; x < sr.right - 12; x += 6) {
              var ok = true;
              for (var i = 0; i < dots.length; i++) {
                if (Math.hypot(dots[i].x - x, dots[i].y - y) < dots[i].r + margin) { ok = false; break; }
              }
              if (!ok) continue;
              for (var j = 0; j < pills.length; j++) {
                var p = pills[j];
                if (x > p.x1 - margin && x < p.x2 + margin && y > p.y1 - margin && y < p.y2 + margin) { ok = false; break; }
              }
              if (ok) return {x: x, y: y};
            }
          }
          return null;
        })(%s, %s, %d)""" % ("null" if min_y is None else str(min_y), "null" if max_y is None else str(max_y), margin)
    )
    if not point:
        raise RuntimeError("no empty canvas point found (y range %s..%s)" % (min_y, max_y))
    return point


def wait_sheet(cdp, want_open=None, want_detent=None, timeout=3.0):
    """Wait until the compact detail sheet finishes its transform/snap transition."""
    deadline = time.time() + timeout
    started = time.time()
    last = None
    stable = 0
    st = None
    while time.time() < deadline:
        st = cdp.evaluate(
            "(function(){var d=document.getElementById('detail');var r=d.getBoundingClientRect();"
            "return {open:d.dataset.open||'',vis:getComputedStyle(d).visibility,top:+r.top.toFixed(1),"
            "h:+r.height.toFixed(1),innerH:innerHeight,detent:d.dataset.detent||'',dragging:d.dataset.dragging||'',"
            "inlineTop:d.style.top||'',inlineH:d.style.height||''};})()"
        )
        ok = True
        if st["inlineTop"] or st["inlineH"]:
            ok = False
        if want_open is True and not (st["open"] == "true" and st["vis"] == "visible" and st["top"] < st["innerH"] - 20):
            ok = False
        if want_open is False and not (st["open"] == "false" and st["vis"] == "hidden"):
            ok = False
        if want_detent and st["detent"] != want_detent:
            ok = False
        if ok and last and st["top"] == last["top"] and st["h"] == last["h"]:
            stable += 1
        else:
            stable = 0
        last = st
        if stable >= 6 and (time.time() - started) >= 0.3:
            return st
        time.sleep(0.05)
    return st


def mobile_compact_layout(cdp, api):
    mini = {
        "methods": [
            {key: m[key] for key in ("id", "label", "source_count", "claim_count") if key in m}
            for m in api["methods"]
        ],
        "graph": {
            "sources": [
                {key: node[key] for key in ("id", "base_label", "label", "label_disambiguated", "short_title", "claim_count", "method_counts") if key in node}
                for node in graph_nodes(api)
            ]
        },
    }
    return cdp.evaluate(
        r"""(function(){
          var data = %s;
          var c = window.__graphLayoutFor(data, {compact: true});
          var d = window.__graphLayoutFor(data);
          var mboxes = c.methods.map(function(m){ return {id: m.id, x1: m.x - m.w / 2, x2: m.x + m.w / 2, y1: m.y - m.h / 2, y2: m.y + m.h / 2}; });
          var sboxes = c.sources.map(function(s){ return {id: s.id, x1: s.x - s.r, x2: s.x + s.r, y1: s.y - s.r, y2: s.y + s.r, cx: s.x, cy: s.y, r: s.r}; });
          var methodOverlaps = [];
          for (var i = 0; i < mboxes.length; i++) {
            for (var j = i + 1; j < mboxes.length; j++) {
              var a = mboxes[i], b = mboxes[j];
              if (a.x1 < b.x2 - 0.01 && a.x2 > b.x1 + 0.01 && a.y1 < b.y2 - 0.01 && a.y2 > b.y1 + 0.01) methodOverlaps.push([a.id, b.id]);
            }
          }
          var dotOverlaps = [];
          for (var i = 0; i < sboxes.length; i++) {
            for (var j = i + 1; j < sboxes.length; j++) {
              var p = sboxes[i], q = sboxes[j];
              if (Math.hypot(p.cx - q.cx, p.cy - q.cy) < p.r + q.r - 0.3) dotOverlaps.push([p.id, q.id]);
            }
          }
          var hubDotOverlaps = [];
          for (var i = 0; i < mboxes.length; i++) {
            for (var j = 0; j < sboxes.length; j++) {
              var m = mboxes[i], s = sboxes[j];
              var nx = Math.max(m.x1, Math.min(m.x2, s.cx));
              var ny = Math.max(m.y1, Math.min(m.y2, s.cy));
              if (Math.hypot(s.cx - nx, s.cy - ny) < s.r - 0.01) hubDotOverlaps.push([m.id, s.id]);
            }
          }
          var outside = [];
          mboxes.forEach(function(m){ if (m.x1 < 0 || m.y1 < 0 || m.x2 > c.width || m.y2 > c.height) outside.push(m.id); });
          sboxes.forEach(function(s){ if (s.x1 < 0 || s.y1 < 0 || s.x2 > c.width || s.y2 > c.height) outside.push(s.id); });
          var finite = c.methods.concat(c.sources).every(function(p){ return isFinite(p.x) && isFinite(p.y); }) && isFinite(c.width) && isFinite(c.height);
          return {
            finite: finite,
            compact: !!c.compact,
            desktopCompact: !!d.compact,
            width: c.width,
            height: c.height,
            desktopWidth: d.width,
            desktopHeight: d.height,
            methodCount: c.methods.length,
            sourceCount: c.sources.length,
            methodOverlaps: methodOverlaps,
            dotOverlaps: dotOverlaps,
            hubDotOverlaps: hubDotOverlaps,
            outside: outside,
            methods: c.methods.map(function(m){ return {id: m.id, x: m.x, y: m.y, w: m.w, h: m.h, lines: m.lines.slice()}; }),
            sources: c.sources.map(function(s){ return {id: s.id, x: s.x, y: s.y, r: s.r, lw: s.lw, lh: s.lh, lx: s.lx, anchor: s.anchor}; })
          };
        })()""" % json.dumps(mini)
    )


def projected_label_box(source, cam, cw, ch):
    pad = 3
    y1 = source["y"] - source["lh"] / 2 - 3
    y2 = source["y"] + source["lh"] / 2 + 4
    if source["anchor"] == "end":
        x1 = source["lx"] - source["lw"] - pad
        x2 = source["lx"] + 2
    else:
        x1 = source["lx"] - 2
        x2 = source["lx"] + source["lw"] + pad
    def sx(x):
        return (x - cam["x"]) * cam["k"] + cw / 2
    def sy(y):
        return (y - cam["y"]) * cam["k"] + ch / 2
    return (sx(x1), sy(y1), sx(x2), sy(y2))


def expected_overview_label_ids(layout, cam, cw, ch):
    cands = []
    for index, source in enumerate(layout["sources"]):
        box = projected_label_box(source, cam, cw, ch)
        dist = math.hypot((source["x"] - cam["x"]) * cam["k"], (source["y"] - cam["y"]) * cam["k"])
        cands.append((dist, index, source["id"], box))
    cands.sort(key=lambda item: (item[0], item[1]))
    def sx(x):
        return (x - cam["x"]) * cam["k"] + cw / 2
    def sy(y):
        return (y - cam["y"]) * cam["k"] + ch / 2
    occupied = [
        (sx(m["x"] - m["w"] / 2 - 2), sy(m["y"] - m["h"] / 2 - 2), sx(m["x"] + m["w"] / 2 + 2), sy(m["y"] + m["h"] / 2 + 2))
        for m in layout["methods"]
    ]
    dots = [
        (src["id"], sx(src["x"]), sy(src["y"]), src["r"] * cam["k"] + 2)
        for src in layout["sources"]
    ]
    def hits_dot(box, dot_id):
        x1, y1, x2, y2 = box
        for (did, cx, cy, r) in dots:
            if did == dot_id:
                continue
            nx = max(x1, min(cx, x2))
            ny = max(y1, min(cy, y2))
            if math.hypot(cx - nx, cy - ny) < r:
                return True
        return False
    shown = set()
    for dist, index, source_id, box in cands:
        x1, y1, x2, y2 = box
        if x1 < 2 or y1 < 2 or x2 > cw - 2 or y2 > ch - 2:
            continue
        if any(x1 < ox2 and x2 > ox1 and y1 < oy2 and y2 > oy1 for (ox1, oy1, ox2, oy2) in occupied):
            continue
        if hits_dot(box, source_id):
            continue
        occupied.append(box)
        shown.add(source_id)
    return shown


def verify_mobile(cdp, chk, base, api, out_dir):
    methods = api["methods"]
    method_by_id = {m["id"]: m for m in methods}
    nodes = graph_node_map(api)
    node_list = list(nodes.values())
    graph_edges_list = graph_source_edges(api)
    graph_edges_map = {(e["source"], e["method"]): e["weight"] for e in graph_edges_list}
    counts = api["meta"]["counts"]
    present_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] > 0]
    group_items = api["dimensions"]["group"]["items"]

    def edge_map(edges):
        return {(e["source"], e["method"]): e["weight"] for e in edges}

    def snapshot_edges_map(snap):
        return {(e["source"], e["method"]): e["weight"] for e in snap["edges"]}

    def method_center(snap, method_id):
        return next(m["pill"] for m in snap["methods"] if m["id"] == method_id)

    def source_center(snap, source_id):
        return next(s["dot"] for s in snap["sources"] if s["id"] == source_id)

    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 412, "height": 783, "deviceScaleFactor": 2.625, "mobile": True})
    cdp.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    navigate(cdp, base + "/graph")
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    summary = {}

    # 1. Compact app shell and fit camera.
    chk.check("graph mobile: compact mode active", s["mode"] == "compact" and s["viewport"] == {"w": 412, "h": 783} and abs(s["dpr"] - 2.625) < 0.01, (s["mode"], s["viewport"], s["dpr"]))
    chk.check("graph mobile: canvas height >= 620 and inside viewport", s["svg"]["h"] >= 620 and s["svg"]["top"] >= s["topbar"]["bottom"] - 0.5 and s["svg"]["bottom"] <= s["toolbar"]["top"] + 0.5 and s["svg"]["x"] >= -0.5 and s["svg"]["right"] <= s["viewport"]["w"] + 0.5, (s["svg"], s["topbar"], s["toolbar"]))
    chk.check("graph mobile: no page scroll or horizontal overflow", s["scrollH"] <= 784 and s["bodyH"] <= 784 and s["scrollY"] == 0 and s["overflowX"] <= 1, (s["scrollH"], s["bodyH"], s["scrollY"], s["overflowX"]))
    chk.check("graph mobile: compact topbar <= 56px", 0 < s["topbar"]["h"] <= 56.5, s["topbar"])
    toolbar_keys = [b["key"] for b in s["toolbarButtons"]]
    chk.check("graph mobile: bottom toolbar has four 44px+ targets", toolbar_keys == ["search", "filter", "legend", "fit"] and all(b["box"]["w"] >= 44 and b["box"]["h"] >= 44 for b in s["toolbarButtons"]) and s["toolbar"]["bottom"] <= s["viewport"]["h"] + 0.5, [(b["key"], b["box"]["w"], b["box"]["h"]) for b in s["toolbarButtons"]])
    chk.check("graph mobile: toolbar labels are Chinese UI", all(x in " ".join(b["text"] for b in s["toolbarButtons"]) for x in ("搜索", "筛选", "图例", "全览")), [b["text"] for b in s["toolbarButtons"]])
    chk.check("graph mobile: nothing open over canvas by default", s["controlsDisplay"] == "none" and s["legendDisplay"] == "none" and s["searchDisplay"] == "none" and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden" and s["overlay"] is None and s["overlayAttr"] == "" and not s["emptyVisible"] and s["tooltipDisplay"] == "none", (s["controlsDisplay"], s["legendDisplay"], s["searchDisplay"], s["detail"]["open"], s["detail"]["visibility"], s["overlay"]))

    layout = mobile_compact_layout(cdp, api)
    chk.check("graph mobile: compact layout box about 420x660", layout["compact"] and not layout["desktopCompact"] and layout["width"] == 420 and layout["height"] == 660 and layout["desktopWidth"] == 1462 and layout["desktopHeight"] == 1150, (layout["width"], layout["height"], layout["desktopWidth"], layout["desktopHeight"]))
    chk.check("graph mobile: compact layout has 11 methods and 26 sources inside the box", layout["finite"] and layout["methodCount"] == len(methods) and layout["sourceCount"] == len(nodes) and not layout["outside"] and not layout["methodOverlaps"] and not layout["dotOverlaps"] and not layout["hubDotOverlaps"], (layout["methodCount"], layout["sourceCount"], layout["outside"], layout["methodOverlaps"], layout["dotOverlaps"], layout["hubDotOverlaps"]))
    line_counts = [len(m["lines"]) for m in layout["methods"]]
    chk.check("graph mobile: method labels wrap to 1-3 lines with meta", all(1 <= c <= 3 for c in line_counts) and all(m["h"] >= 34 for m in layout["methods"]) and all(sr["lw"] > 0 and sr["lh"] > 0 for sr in layout["sources"]), (line_counts, [(m["id"], m["w"], m["h"]) for m in layout["methods"]][:3]))
    layout_methods = {m["id"]: m for m in layout["methods"]}
    layout_sources = {sr["id"]: sr for sr in layout["sources"]}
    dom_methods_match = all(
        abs((m["x"] + m["w"] / 2) - layout_methods[m["id"]]["x"]) < 0.15 and abs((m["y"] + m["h"] / 2) - layout_methods[m["id"]]["y"]) < 0.15 and
        abs(m["w"] - layout_methods[m["id"]]["w"]) < 0.15 and abs(m["h"] - layout_methods[m["id"]]["h"]) < 0.15
        for m in s["methods"] if m["id"] in layout_methods
    ) and len(s["methods"]) == len(layout_methods)
    dom_sources_match = all(
        abs(sr["cx"] - layout_sources[sr["id"]]["x"]) < 0.15 and abs(sr["cy"] - layout_sources[sr["id"]]["y"]) < 0.15 and
        abs(sr["r"] - layout_sources[sr["id"]]["r"]) < 0.15
        for sr in s["sources"] if sr["id"] in layout_sources
    ) and len(s["sources"]) == len(layout_sources)
    chk.check("graph mobile: rendered nodes match compact layout coordinates", dom_methods_match and dom_sources_match, (dom_methods_match, dom_sources_match))

    chk.check("graph mobile: fit camera scale >= 0.85 and centered", s["camera"] is not None and abs(s["camera"]["k"] - s["fitK"]) < 0.001 and s["fitK"] >= 0.85 and abs(s["camera"]["x"] - 210) < 0.5 and abs(s["camera"]["y"] - 330) < 0.5, (s["camera"], s["fitK"]))
    chk.check("graph mobile: viewBox aspect matches canvas and 1 unit = k css px", abs(s["viewBoxAspect"] - s["canvasAspect"]) < 0.01 and abs(s["scale"] - s["camera"]["k"]) < 0.01, (s["viewBox"], s["viewBoxAspect"], s["canvasAspect"], s["scale"]))
    chk.check("graph mobile: 11 method and 26 source nodes inside first screen", s["counts"]["methods"] == len(methods) and s["counts"]["sources"] == len(nodes) and s["counts"]["edges"] == len(graph_edges_list) and all(m["inViewport"] and m["inCanvas"] for m in s["methods"]) and all(sr["inViewport"] and sr["inCanvas"] for sr in s["sources"]), (s["counts"], [m["id"] for m in s["methods"] if not m["inViewport"]], [sr["id"] for sr in s["sources"] if not sr["inViewport"]]))
    chk.check("graph mobile: rendered method title >= 10 css px", all(m["fontCss"] >= 10 for m in s["methods"]), [(m["id"], m["fontCss"]) for m in s["methods"]])
    chk.check("graph mobile: rendered nodes do not overlap", not s["methodOverlaps"] and not s["dotOverlaps"] and not s["hubDotOverlaps"] and not s["labelOverlaps"], (s["methodOverlaps"], s["dotOverlaps"], s["hubDotOverlaps"], s["labelOverlaps"]))
    chk.check("graph mobile: source hit circle >= 18px at fit", all(sr["hitR"] * s["scale"] >= 18 for sr in s["sources"]), [(sr["id"], round(sr["hitR"] * s["scale"], 1)) for sr in s["sources"]][:5])
    chk.check("graph mobile: source labels hidden at overview", s["labelsShown"] == 0 and not any(sr["labelShown"] or sr["labelVisible"] for sr in s["sources"]), (s["labelsShown"], [sr["id"] for sr in s["sources"] if sr["labelVisible"]][:5]))
    chk.check("graph mobile: tooltip stays hidden", s["tooltipDisplay"] == "none" and s["state"]["hovered"] is None, (s["tooltipDisplay"], s["state"]["hovered"]))
    chk.check("graph mobile: all requests stay local", not resource_origin_ok(s["resources"], base), resource_origin_ok(s["resources"], base)[:5])

    summary["canvas_height"] = round(s["svg"]["h"], 1)
    summary["fit_k"] = round(s["fitK"], 4)
    summary["title_font_css_min"] = round(min(m["fontCss"] for m in s["methods"]), 2)
    summary["methods_in_viewport"] = sum(1 for m in s["methods"] if m["inViewport"])
    summary["sources_in_viewport"] = sum(1 for sr in s["sources"] if sr["inViewport"])

    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile.png"))
    chk.check("graph mobile: overview screenshot saved", size > 20000, size)

    # 2. Tap method -> expanded bottom sheet (near topbar); close button clears.
    fit_btn = mobile_center(cdp, "document.querySelector('[data-toolbar=\"fit\"]')")
    fit_cam = s["camera"]
    method_tap = method_by_id.get("verify-inside-loop") or methods[0]
    box = method_center(s, method_tap["id"])
    touch_tap(cdp, box["cx"], box["cy"] - 0.0)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    expected_exp_top = s["topbar"]["bottom"] + 6
    chk.check("graph mobile: tap method selects node", s["state"]["selected"] == {"type": "method", "id": method_tap["id"]} and any(m["id"] == method_tap["id"] and m["selected"] for m in s["methods"]), (s["state"]["selected"], [m["id"] for m in s["methods"] if m["selected"]]))
    chk.check("graph mobile: tap method opens expanded sheet just below topbar", s["detail"]["open"] == "true" and s["detail"]["visibility"] == "visible" and s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5 and s["detail"]["rect"]["h"] >= 0.8 * s["viewport"]["h"] and s["detail"]["title"] == method_tap["label"], (s["detail"]["open"], s["detail"]["visibility"], s["sheetDetent"], s["detail"]["rect"], expected_exp_top, s["detail"]["title"]))
    chk.check("graph mobile: expanded sheet keeps topbar visible and covers toolbar", s["topbar"]["h"] > 0 and s["topbar"]["top"] >= -0.5 and s["detail"]["rect"]["top"] >= s["topbar"]["bottom"] + 3 and s["detail"]["rect"]["bottom"] >= s["toolbar"]["bottom"] - 1.5, (s["topbar"], s["toolbar"], s["detail"]["rect"]))
    chk.check("graph mobile: detail close button >= 44px and visible", s["detail"]["closeVisible"] and s["detail"]["close"]["w"] >= 44 and s["detail"]["close"]["h"] >= 44 and s["detail"]["close"]["top"] >= s["detail"]["rect"]["top"] - 0.5 and s["detail"]["close"]["bottom"] <= s["viewport"]["h"], s["detail"]["close"])
    chk.check("graph mobile: expanded selection skips auto-reveal pan", abs(s["camera"]["k"] - fit_cam["k"]) < 0.002 and abs(s["camera"]["x"] - fit_cam["x"]) < 0.6 and abs(s["camera"]["y"] - fit_cam["y"]) < 0.6, (fit_cam, s["camera"]))
    chk.check("graph mobile: selection highlights ego network without tooltip", s["counts"]["hot"] > 0 and s["state"]["hovered"] is None and s["tooltipDisplay"] == "none", (s["counts"]["hot"], s["tooltipDisplay"]))
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: close button clears selection and sheet", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden" and not any(m["selected"] for m in s["methods"]), (s["state"]["selected"], s["detail"]["open"], s["detail"]["visibility"]))
    chk.check("graph mobile: closing selection clears focus", s["counts"]["hot"] == 0 and s["counts"]["faded"] == 0, (s["counts"]["hot"], s["counts"]["faded"]))
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 3. Tap source at fit -> expanded sheet; collapse to see label + dot; empty tap closes.
    pick_source = next(n for n in node_list if n["claim_count"] > 0 and n["id"] == "claude-f60dab43") if "claude-f60dab43" in nodes else next(n for n in node_list if n["claim_count"] > 0)
    dot = source_center(s, pick_source["id"])
    cam_before = s["camera"]
    touch_tap(cdp, dot["cx"], dot["cy"])
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    picked = next(sr for sr in s["sources"] if sr["id"] == pick_source["id"])
    chk.check("graph mobile: tap source selects clean base label", s["state"]["selected"] == {"type": "source", "id": pick_source["id"]} and s["detail"]["open"] == "true" and s["detail"]["title"] == pick_source["base_label"], (s["state"]["selected"], s["detail"]["title"]))
    chk.check("graph mobile: source selection opens expanded sheet without panning", s["sheetDetent"] == "expanded" and abs(s["detail"]["rect"]["top"] - (s["topbar"]["bottom"] + 6)) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5 and abs(s["camera"]["k"] - cam_before["k"]) < 0.002 and abs(s["camera"]["x"] - cam_before["x"]) < 0.6 and abs(s["camera"]["y"] - cam_before["y"]) < 0.6, (s["sheetDetent"], s["detail"]["rect"], cam_before, s["camera"]))
    chk.check("graph mobile: source detail lists merged articles and claims", all(t in s["detail"]["text"] for t in (pick_source.get("titles") or [])) and len(s["detail"]["text"]) > 80, (len(pick_source.get("titles") or []), len(s["detail"]["text"])))
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-detail.png"))
    chk.check("graph mobile: detail screenshot saved", size > 20000, size)
    # Drag down to collapsed to expose the canvas and check the selected label/dot.
    handle = s["detail"]["handle"]
    touch_drag(cdp, handle["x"], handle["y"], handle["x"], handle["y"] + 320, steps=8, settle=0.1)
    wait_sheet(cdp, want_open=True, want_detent="collapsed")
    s = mobile_snapshot(cdp)
    picked = next(sr for sr in s["sources"] if sr["id"] == pick_source["id"])
    chk.check("graph mobile: selected source label always shown above collapsed sheet", picked["selected"] and picked["labelShown"] and picked["labelVisible"] and picked["labelBox"] is not None and picked["labelText"] == pick_source["base_label"] and picked["labelBox"]["x1"] >= s["svg"]["x"] and picked["labelBox"]["x2"] <= s["svg"]["right"] and picked["labelBox"]["y1"] >= s["svg"]["y"] and picked["labelBox"]["y2"] <= s["detail"]["rect"]["top"] - 2, (picked["labelShown"], picked["labelVisible"], picked["labelText"], picked["labelBox"], s["detail"]["rect"]["top"]))
    chk.check("graph mobile: selected source visible above collapsed sheet", picked["dot"]["y2"] <= s["detail"]["rect"]["top"] - 2 and picked["dot"]["y1"] >= s["svg"]["top"], (picked["dot"], s["detail"]["rect"]["top"]))
    empty = mobile_empty_point(cdp, max_y=s["detail"]["rect"]["top"] - 12)
    touch_tap(cdp, empty["x"], empty["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: tapping empty canvas closes sheet", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden" and s["labelsShown"] == 0 and not any(sr["labelVisible"] for sr in s["sources"]), (s["state"]["selected"], s["detail"]["open"], s["detail"]["visibility"], s["labelsShown"]))
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 3b. Expanded default sheet: owner case screenshot, scroll, drag detents, handle toggle, reset, overlay yield, Escape.
    sheet_method = next((m for m in methods if m["label"] == "把工作拆成一个个可验证的小单元"), None) or method_by_id.get("small-verifiable-increments") or methods[0]
    sheet_collapsed_h = min(783 * 0.46, 380)
    cam_fit = s["camera"]
    touch_tap(cdp, method_center(s, sheet_method["id"])["cx"], method_center(s, sheet_method["id"])["cy"])
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    collapsed_top = s["layoutRect"]["bottom"] - sheet_collapsed_h
    expected_exp_top = s["topbar"]["bottom"] + 6
    chk.check("graph mobile: sheet opens expanded by default near topbar (owner case)", s["state"]["selected"] == {"type": "method", "id": sheet_method["id"]} and s["detail"]["title"] == sheet_method["label"] and s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5 and s["detail"]["rect"]["h"] >= 0.8 * s["viewport"]["h"] and s["detail"]["rect"]["top"] >= s["topbar"]["bottom"] + 3, (s["sheetDetent"], s["detail"]["detent"], s["detail"]["rect"], expected_exp_top, s["detail"]["title"]))
    chk.check("graph mobile: default expanded sheet keeps topbar visible and close button reachable", s["topbar"]["h"] > 0 and s["topbar"]["top"] >= -0.5 and s["detail"]["closeVisible"] and s["detail"]["close"]["w"] >= 44 and s["detail"]["close"]["h"] >= 44 and s["detail"]["close"]["top"] >= s["detail"]["rect"]["top"] - 1 and s["detail"]["close"]["bottom"] <= s["detail"]["rect"]["top"] + 58, (s["topbar"], s["detail"]["close"], s["detail"]["rect"]))
    chk.check("graph mobile: default expanded open does not pan camera", abs(s["camera"]["k"] - cam_fit["k"]) < 0.002 and abs(s["camera"]["x"] - cam_fit["x"]) < 0.6 and abs(s["camera"]["y"] - cam_fit["y"]) < 0.6, (cam_fit, s["camera"]))
    handle = s["detail"]["handle"]
    chk.check("graph mobile: sheet handle and bar are present", handle is not None and s["detail"]["sheetBar"] is not None and handle["w"] >= 20 and s["detail"]["sheetBar"]["h"] >= 40, (handle, s["detail"]["sheetBar"]))
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-sheet-expanded.png"))
    chk.check("graph mobile: expanded sheet screenshot saved", size > 20000, size)
    # Content scrolls inside the expanded sheet.
    scroll_before = s["detail"]["scrollTop"]
    scroll_x = 206
    scroll_y = expected_exp_top + 180
    touch_drag(cdp, scroll_x, scroll_y, scroll_x, scroll_y - 140, steps=8, settle=0.45)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: expanded sheet content scrolls", s["detail"]["scrollH"] > s["detail"]["clientH"] and s["detail"]["scrollTop"] > scroll_before + 15 and s["sheetDetent"] == "expanded" and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0, (s["detail"]["scrollTop"], scroll_before, s["detail"]["scrollH"], s["detail"]["clientH"], s["sheetDetent"], s["detail"]["rect"]["top"]))
    # Drag the bar down to return to the collapsed detent.
    bar = s["detail"]["sheetBar"]
    drag_down_x = bar["left"] + 80
    drag_down_y = bar["top"] + bar["h"] * 0.5
    touch_drag(cdp, drag_down_x, drag_down_y, drag_down_x, drag_down_y + 300, steps=8, settle=0.1)
    wait_sheet(cdp, want_open=True, want_detent="collapsed")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: dragging sheet bar down returns collapsed", s["sheetDetent"] == "collapsed" and s["detail"]["detent"] == "collapsed" and abs(s["detail"]["rect"]["h"] - sheet_collapsed_h) <= 1.5 and abs(s["detail"]["rect"]["top"] - collapsed_top) <= 1.5 and s["detail"]["rect"]["bottom"] <= s["toolbar"]["top"] + 1, (s["sheetDetent"], s["detail"]["detent"], s["detail"]["rect"], collapsed_top))
    # Content scrolls in the collapsed state too.
    cdp.evaluate("document.getElementById('detail').scrollTop = 0")
    time.sleep(0.12)
    s = mobile_snapshot(cdp)
    touch_drag(cdp, 206, s["detail"]["rect"]["top"] + 180, 206, s["detail"]["rect"]["top"] + 40, steps=8, settle=0.45)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: collapsed sheet content scrolls", s["detail"]["scrollTop"] > 15 and s["sheetDetent"] == "collapsed" and abs(s["detail"]["rect"]["top"] - collapsed_top) <= 1.5, (s["detail"]["scrollTop"], s["sheetDetent"], s["detail"]["rect"], collapsed_top))
    # Drag the bar up to return to expanded.
    handle = s["detail"]["handle"]
    touch_drag(cdp, handle["x"], handle["y"], handle["x"], handle["y"] - 320, steps=8, settle=0.1)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    sheet_expanded_top = s["detail"]["rect"]["top"]
    chk.check("graph mobile: dragging sheet bar up expands to near topbar", s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and abs(sheet_expanded_top - expected_exp_top) <= 2.0 and s["detail"]["rect"]["top"] >= s["topbar"]["bottom"] + 3, (s["sheetDetent"], s["detail"]["detent"], s["detail"]["rect"], s["topbar"]["bottom"], expected_exp_top))
    chk.check("graph mobile: expanded sheet stays under topbar and covers canvas + toolbar", s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5 and s["detail"]["rect"]["h"] >= 0.8 * s["viewport"]["h"] and s["detail"]["rect"]["top"] >= s["topbar"]["bottom"] and s["detail"]["rect"]["top"] <= s["topbar"]["bottom"] + 9 and s["topbar"]["h"] > 0 and s["topbar"]["top"] >= -0.5, (s["detail"]["rect"], s["topbar"], s["toolbar"]))
    chk.check("graph mobile: expanded sheet close button reachable", s["detail"]["closeVisible"] and s["detail"]["close"]["w"] >= 44 and s["detail"]["close"]["h"] >= 44 and s["detail"]["close"]["top"] >= s["detail"]["rect"]["top"] - 1 and s["detail"]["close"]["bottom"] <= s["detail"]["rect"]["top"] + 58 and s["detail"]["close"]["bottom"] <= s["viewport"]["h"], (s["detail"]["close"], s["detail"]["rect"]))
    # Tap the handle toggles collapsed <-> expanded.
    handle = s["detail"]["handle"]
    touch_tap(cdp, handle["x"], handle["y"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="collapsed")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: tapping sheet handle collapses", s["sheetDetent"] == "collapsed" and s["detail"]["detent"] == "collapsed" and abs(s["detail"]["rect"]["top"] - collapsed_top) <= 1.5 and s["detail"]["rect"]["bottom"] <= s["toolbar"]["top"] + 1, (s["sheetDetent"], s["detail"]["rect"], collapsed_top))
    handle = s["detail"]["handle"]
    touch_tap(cdp, handle["x"], handle["y"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: tapping sheet handle expands again", s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5, (s["sheetDetent"], s["detail"]["rect"], expected_exp_top))
    # Close button works while expanded and clears selection.
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: close button works while expanded", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden" and s["sheetDetent"] == "expanded", (s["state"]["selected"], s["detail"]["open"], s["detail"]["visibility"], s["sheetDetent"]))
    # New selection opens expanded; selecting another node from a collapsed sheet resets to expanded.
    touch_tap(cdp, method_center(s, sheet_method["id"])["cx"], method_center(s, sheet_method["id"])["cy"])
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    handle = s["detail"]["handle"]
    touch_drag(cdp, handle["x"], handle["y"], handle["x"], handle["y"] + 320, steps=8, settle=0.1)
    wait_sheet(cdp, want_open=True, want_detent="collapsed")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: sheet collapsed before selecting another node", s["sheetDetent"] == "collapsed", s["sheetDetent"])
    cam_before_row = s["camera"]
    row_selector = "document.querySelector('#detail .src-head[data-select-source]')"
    row = cdp.evaluate(
        "(function(){var el=%s; if(!el) return null; el.scrollIntoView({block:'center'}); var r=el.getBoundingClientRect(); return {x:r.left+r.width/2, y:r.top+r.height/2, id:el.getAttribute('data-select-source')};})()" % row_selector
    )
    chk.check("graph mobile: collapsed detail exposes a source row", row is not None, row)
    for attempt in range(3):
        time.sleep(0.2)
        point = cdp.evaluate(
            "(function(){var el=%s; var b=el.getBoundingClientRect(); var x=b.left+b.width/2, y=b.top+b.height/2;"
            "var e=document.elementFromPoint(x,y); return {x:x, y:y, id:el.getAttribute('data-select-source'), inside:!!(e&&el.contains(e))};})()" % row_selector
        )
        row = point
        if point["inside"]:
            touch_tap(cdp, point["x"], point["y"], settle=0.15)
        else:
            cdp.evaluate("(function(){var el=%s; el.scrollIntoView({block:'center'});})()" % row_selector)
        time.sleep(0.15)
        if cdp.evaluate("(function(){var sel=window.__graphState.selected; return !!(sel && sel.type==='source');})()"):
            break
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: every new selection opens the sheet expanded", s["state"]["selected"] == {"type": "source", "id": row["id"]} and s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5, (s["state"]["selected"], s["sheetDetent"], s["detail"]["detent"], s["detail"]["rect"], expected_exp_top))
    chk.check("graph mobile: new selection while expanded does not pan camera", abs(s["camera"]["k"] - cam_before_row["k"]) < 0.002 and abs(s["camera"]["x"] - cam_before_row["x"]) < 0.6 and abs(s["camera"]["y"] - cam_before_row["y"]) < 0.6, (cam_before_row, s["camera"]))
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    # Overlay yields the expanded sheet and returns it expanded on close.
    s = mobile_snapshot(cdp)
    touch_tap(cdp, method_center(s, sheet_method["id"])["cx"], method_center(s, sheet_method["id"])["cy"])
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: sheet expanded before overlay yield", s["sheetDetent"] == "expanded", s["sheetDetent"])
    cdp.evaluate("document.querySelector('.mobile-toolbar [data-toolbar=\"search\"]').click()")
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: opening overlay hides expanded sheet", s["overlay"] == "search" and s["detail"]["open"] == "false" and s["sheetDetent"] == "expanded", (s["overlay"], s["detail"]["open"], s["sheetDetent"]))
    search_close = mobile_center(cdp, "document.querySelector('#searchClose')")
    touch_tap(cdp, search_close["x"], search_close["y"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: closing overlay returns sheet expanded", s["overlay"] is None and s["detail"]["open"] == "true" and s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5, (s["overlay"], s["detail"]["open"], s["sheetDetent"], s["detail"]["detent"], s["detail"]["rect"], expected_exp_top))
    # Escape clears selection and hides the expanded sheet.
    press_escape(cdp)
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: Escape clears expanded selection and sheet", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden", (s["state"]["selected"], s["detail"]["open"], s["detail"]["visibility"]))
    # Tap-outside still closes the sheet when it is collapsed.
    touch_tap(cdp, method_center(s, sheet_method["id"])["cx"], method_center(s, sheet_method["id"])["cy"])
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    handle = s["detail"]["handle"]
    touch_drag(cdp, handle["x"], handle["y"], handle["x"], handle["y"] + 320, steps=8, settle=0.1)
    wait_sheet(cdp, want_open=True, want_detent="collapsed")
    s = mobile_snapshot(cdp)
    empty = mobile_empty_point(cdp, max_y=s["detail"]["rect"]["top"] - 12)
    touch_tap(cdp, empty["x"], empty["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: tap outside still closes collapsed sheet", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden", (s["state"]["selected"], s["detail"]["open"], s["detail"]["visibility"]))
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 4. Source hit radius: offset tap 16px from a small dot still selects it.
    small_source = min((n for n in node_list if n["claim_count"] > 0), key=lambda n: n["claim_count"])
    small_snap = next(sr for sr in s["sources"] if sr["id"] == small_source["id"])
    offset_point = cdp.evaluate(
        r"""(function(sourceId){
          var dot = Array.from(document.querySelectorAll('.node-source')).find(function(n){ return n.dataset.id === sourceId; }).querySelector('.dot');
          var r = dot.getBoundingClientRect();
          var cx = r.left + r.width / 2, cy = r.top + r.height / 2;
          var others = Array.from(document.querySelectorAll('.node-source .dot')).filter(function(d){ return d !== dot; }).map(function(d){
            var b = d.getBoundingClientRect();
            return {x: b.left + b.width / 2, y: b.top + b.height / 2, r: Math.max(b.width, b.height) / 2};
          });
          var pills = Array.from(document.querySelectorAll('.node-method .pill')).map(function(p){
            var b = p.getBoundingClientRect();
            return {x1: b.left, y1: b.top, x2: b.right, y2: b.bottom};
          });
          var dirs = [[1,0],[-1,0],[0,1],[0,-1]];
          for (var k = 0; k < dirs.length; k++) {
            var x = cx + dirs[k][0] * 16, y = cy + dirs[k][1] * 16;
            var ok = x > 4 && x < innerWidth - 4 && y > 54 && y < innerHeight - 60;
            for (var i = 0; ok && i < others.length; i++) {
              if (Math.hypot(others[i].x - x, others[i].y - y) < others[i].r + 22) ok = false;
            }
            for (var j = 0; ok && j < pills.length; j++) {
              var p = pills[j];
              if (x > p.x1 - 8 && x < p.x2 + 8 && y > p.y1 - 8 && y < p.y2 + 8) ok = false;
            }
            if (ok) return {x: x, y: y, cx: cx, cy: cy};
          }
          return {x: cx + 16, y: cy, cx: cx, cy: cy};
        })(%s)""" % json.dumps(small_source["id"])
    )
    chk.check("graph mobile: source hit radius >= 18px measured", small_snap["hitR"] * s["scale"] >= 18, round(small_snap["hitR"] * s["scale"], 1))
    touch_tap(cdp, offset_point["x"], offset_point["y"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: enlarged hit radius taps source reliably", s["state"]["selected"] == {"type": "source", "id": small_source["id"]}, (offset_point, s["state"]["selected"]))
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 5. One-finger drag pans without selecting; dragging from a node never selects.
    before_cam = s["camera"]
    empty = mobile_empty_point(cdp)
    touch_drag(cdp, empty["x"], empty["y"], empty["x"] - 55, empty["y"] - 35)
    s = mobile_snapshot(cdp)
    moved = abs(s["camera"]["x"] - before_cam["x"]) + abs(s["camera"]["y"] - before_cam["y"])
    chk.check("graph mobile: one-finger drag pans camera", moved > 10 and s["camera"]["k"] == before_cam["k"], (before_cam, s["camera"]))
    chk.check("graph mobile: drag never selects and leaves no tooltip", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["tooltipDisplay"] == "none" and s["state"]["hovered"] is None, (s["state"]["selected"], s["detail"]["open"], s["tooltipDisplay"]))
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)
    drag_method = method_by_id.get("align-goal-before-building") or methods[0]
    pill = method_center(s, drag_method["id"])
    before_cam = s["camera"]
    touch_drag(cdp, pill["cx"], pill["cy"], pill["cx"] - 60, pill["cy"] + 25)
    s = mobile_snapshot(cdp)
    moved = abs(s["camera"]["x"] - before_cam["x"]) + abs(s["camera"]["y"] - before_cam["y"])
    chk.check("graph mobile: drag starting on a node pans instead of selecting", moved > 10 and s["state"]["selected"] is None and s["detail"]["open"] == "false", (before_cam, s["camera"], s["state"]["selected"]))
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 6. Two-finger pinch zooms around the midpoint and clamps to [fitK, 2.2].
    fit_k = s["fitK"]
    svg = s["svg"]
    cx = svg["x"] + svg["w"] / 2
    cy = svg["y"] + svg["h"] / 2
    # Off-centre pinch: the SVG point under the midpoint must stay fixed.
    px, py = svg["x"] + svg["w"] * 0.72, svg["y"] + svg["h"] * 0.36
    cam0 = s["camera"]
    lx, ly = px - svg["x"], py - svg["y"]
    anchor_before = (cam0["x"] + (lx - svg["w"] / 2) / cam0["k"], cam0["y"] + (ly - svg["h"] / 2) / cam0["k"])
    touch_pinch(cdp, px, py, 40, 60)
    s = mobile_snapshot(cdp)
    cam1 = s["camera"]
    anchor_after = (cam1["x"] + (lx - svg["w"] / 2) / cam1["k"], cam1["y"] + (ly - svg["h"] / 2) / cam1["k"])
    anchor_err = math.hypot(anchor_before[0] - anchor_after[0], anchor_before[1] - anchor_after[1])
    chk.check("graph mobile: two-finger pinch zooms around midpoint", cam1["k"] > fit_k + 0.05 and cam1["k"] <= 2.2 + 1e-6 and anchor_err < 1.5, (cam0, cam1, anchor_before, anchor_after, anchor_err))
    touch_pinch(cdp, cx, cy, 30, 130)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: pinch zoom clamps at 2.2", abs(s["camera"]["k"] - 2.2) < 0.001, s["camera"])
    touch_pinch(cdp, cx, cy, 160, 20)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: pinch out clamps at fit and recentres", abs(s["camera"]["k"] - s["fitK"]) < 0.001 and abs(s["camera"]["x"] - 210) < 0.5 and abs(s["camera"]["y"] - 330) < 0.5, (s["camera"], s["fitK"]))
    chk.check("graph mobile: pinch never selects or shows tooltip", s["state"]["selected"] is None and s["tooltipDisplay"] == "none", (s["state"]["selected"], s["tooltipDisplay"]))

    # 7. 全览 resets a zoomed/panned camera to fit.
    touch_pinch(cdp, px, py, 40, 70)
    empty = mobile_empty_point(cdp)
    touch_drag(cdp, empty["x"], empty["y"], empty["x"] - 40, empty["y"] - 30)
    zoomed = mobile_snapshot(cdp)
    chk.check("graph mobile: camera moved before reset", zoomed["camera"]["k"] > fit_k + 0.05 or abs(zoomed["camera"]["x"] - 210) > 2 or abs(zoomed["camera"]["y"] - 330) > 2, zoomed["camera"])
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: 全览 resets camera to fit", abs(s["camera"]["k"] - s["fitK"]) < 0.001 and abs(s["camera"]["x"] - 210) < 0.5 and abs(s["camera"]["y"] - 330) < 0.5 and s["overlay"] is None and s["labelsShown"] == 0, (s["camera"], s["fitK"], s["labelsShown"]))

    # 8. Search overlay: focus, live results, tap result -> centred + detail + closed panel + retained highlight.
    search_btn = mobile_center(cdp, "document.querySelector('[data-toolbar=\"search\"]')")
    touch_tap(cdp, search_btn["x"], search_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: 搜索 opens top overlay with focused input", s["overlay"] == "search" and s["overlayAttr"] == "search" and s["searchDisplay"] == "flex" and s["searchFocused"] and s["searchPanel"]["top"] >= s["topbar"]["bottom"] - 0.5 and s["searchPanel"]["bottom"] <= s["svg"]["bottom"] and s["svg"]["h"] >= 620, (s["overlay"], s["searchDisplay"], s["searchFocused"], s["searchPanel"], s["svg"]["h"]))
    chk.check("graph mobile: 搜索 toolbar button reports expanded", next(b for b in s["toolbarButtons"] if b["key"] == "search")["expanded"] == "true", [b for b in s["toolbarButtons"] if b["key"] == "search"])
    type_text(cdp, "吴恩达")
    time.sleep(0.3)
    s = mobile_snapshot(cdp)
    expected_ng = next(n for n in node_list if any(sid.startswith("andrew-ng-") for sid in n.get("source_ids", [])))
    chk.check("graph mobile: live search lists matching source", s["searchValue"] == "吴恩达" and any(r["type"] == "source" and r["id"] == expected_ng["id"] for r in s["searchResults"]) and s["state"]["matchCount"] == len(s["searchResults"]) and "匹配" in s["searchHint"], (s["searchValue"], s["searchResults"], s["state"]["matchCount"], s["searchHint"]))
    chk.check("graph mobile: search highlights and fades non-matches", s["counts"]["faded"] == s["counts"]["methods"] + s["counts"]["sources"] - s["state"]["matchCount"] and s["counts"]["faded"] > 0, (s["counts"]["faded"], s["state"]["matchCount"]))
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-search.png"))
    chk.check("graph mobile: search screenshot saved", size > 20000, size)
    cam_before_result = s["camera"]
    result_box = mobile_center(cdp, "document.querySelector('#searchResults [data-result-id=\"%s\"]')" % expected_ng["id"], scroll=True)
    touch_tap(cdp, result_box["x"], result_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    ng_snap = next(sr for sr in s["sources"] if sr["id"] == expected_ng["id"])
    expected_exp_top = s["topbar"]["bottom"] + 6
    chk.check("graph mobile: search result selects, opens expanded detail and closes panel", s["state"]["selected"] == {"type": "source", "id": expected_ng["id"]} and s["overlay"] is None and s["searchDisplay"] == "none" and s["detail"]["open"] == "true" and s["sheetDetent"] == "expanded" and s["detail"]["detent"] == "expanded" and s["detail"]["title"] == expected_ng["base_label"] and abs(s["detail"]["rect"]["top"] - expected_exp_top) <= 2.0 and s["detail"]["rect"]["bottom"] >= s["viewport"]["h"] - 1.5, (s["state"]["selected"], s["overlay"], s["searchDisplay"], s["sheetDetent"], s["detail"]["rect"], expected_exp_top, s["detail"]["title"]))
    chk.check("graph mobile: search result skips auto-reveal while sheet is expanded", abs(s["camera"]["k"] - cam_before_result["k"]) < 0.002 and abs(s["camera"]["x"] - cam_before_result["x"]) < 0.6 and abs(s["camera"]["y"] - cam_before_result["y"]) < 0.6, (cam_before_result, s["camera"]))
    chk.check("graph mobile: search query and fade persist after result tap", s["state"]["query"] == "吴恩达" and s["state"]["matchCount"] == 1 and s["counts"]["faded"] == s["counts"]["methods"] + s["counts"]["sources"] - 1, (s["state"]["query"], s["state"]["matchCount"], s["counts"]["faded"]))
    press_escape(cdp)
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    ng_connected_methods = sum(1 for value in expected_ng["method_counts"].values() if value > 0)
    ng_faded_focus = s["counts"]["methods"] + s["counts"]["sources"] - 1 - ng_connected_methods
    chk.check("graph mobile: Escape clears search query before selection", s["state"]["query"] == "" and s["state"]["selected"] == {"type": "source", "id": expected_ng["id"]} and s["detail"]["open"] == "true" and s["counts"]["faded"] == ng_faded_focus, (s["state"]["query"], s["state"]["selected"], s["counts"]["faded"], ng_faded_focus))
    press_escape(cdp)
    wait_sheet(cdp, want_open=False)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: second Escape closes selection and sheet", s["state"]["selected"] is None and s["detail"]["open"] == "false" and s["detail"]["visibility"] == "hidden", (s["state"]["selected"], s["detail"]["open"], s["detail"]["visibility"]))
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 9. Filter overlay: chips, multi-select, intersection, badge, banner, row clears, empty state, Escape.
    filter_btn = mobile_center(cdp, "document.querySelector('[data-toolbar=\"filter\"]')")
    touch_tap(cdp, filter_btn["x"], filter_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: 筛选 opens overlay with existing controls", s["overlay"] == "filter" and s["controlsDisplay"] == "flex" and s["controls"]["top"] >= s["topbar"]["bottom"] - 0.5 and s["controls"]["bottom"] <= s["toolbar"]["top"] + 0.5 and [b["dim"] for b in s["dimButtons"]] == ["group", "evidence", "scenario"] and all(api["dimensions"][d]["label"] == s["dimButtons"][i]["text"] for i, d in enumerate(("group", "evidence", "scenario"))), (s["overlay"], s["controls"], s["dimButtons"]))
    chk.check("graph mobile: filter overlay lists chips and provisional caveat", [c["id"] for c in s["groupChips"]] == [""] + [it["value"] for it in group_items] and [c["id"] for c in s["scenarioChips"]] == [""] + [sc["id"] for sc in present_scenarios] and api["meta"]["provisional_note"][:12] in s["filterNoteText"] and api["meta"]["scenario_rule_note"][:10] in s["filterNoteText"], ([c["id"] for c in s["groupChips"]], [c["id"] for c in s["scenarioChips"]], s["filterNoteText"][:40]))
    chk.check("graph mobile: filter overlay keeps canvas height and hidden badge", abs(s["svg"]["h"] - summary["canvas_height"]) < 0.6 and s["badge"]["hidden"] and s["svg"]["h"] >= 620, (s["svg"]["h"], s["badge"]))
    scenario_m = next(sc for sc in present_scenarios if 0 < sc["claim_count"] < counts["claims"])
    combo_groups = None
    scenario_only_claim_ids = {c["id"] for c in filtered_claims(api, scenario_id=scenario_m["id"])}
    for i in range(len(group_items)):
        for j in range(i + 1, len(group_items)):
            inter = filtered_claims(api, scenario_id=scenario_m["id"], groups={group_items[i]["value"], group_items[j]["value"]})
            if inter and len(inter) < len(scenario_only_claim_ids):
                combo_groups = [group_items[i], group_items[j]]
                break
        if combo_groups:
            break
    if not combo_groups:
        combo_groups = group_items[:2]
    g1, g2 = combo_groups
    g1_claims = filtered_claims(api, groups={g1["value"]})
    g1_edges = expected_edges_for_claims(api, [c["id"] for c in g1_claims])
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", g1["value"]), scroll=True))))
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: group chip filters edges and updates badge", s["state"]["groups"] == [g1["value"]] and s["badge"]["text"] == "1" and not s["badge"]["hidden"] and snapshot_edges_map(s) == edge_map(g1_edges) and s["filterBannerHidden"] is False and "来源分组" in s["filterBannerText"] and g1["label"] in s["filterBannerText"], (s["state"]["groups"], s["badge"], len(s["edges"]), len(g1_edges), s["filterBannerText"][:60]))
    groups_only_claims = filtered_claims(api, groups={g1["value"], g2["value"]})
    groups_only_edges = expected_edges_for_claims(api, [c["id"] for c in groups_only_claims])
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", g2["value"]), scroll=True))))
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: multi-select groups keep dimension order", s["state"]["groups"] == [g1["value"], g2["value"]] and s["badge"]["text"] == "2" and snapshot_edges_map(s) == edge_map(groups_only_edges) and s["overlay"] == "filter", (s["state"]["groups"], s["badge"], len(s["edges"]), len(groups_only_edges)))
    combo_claims = filtered_claims(api, scenario_id=scenario_m["id"], groups={g1["value"], g2["value"]})
    combo_edges = expected_edges_for_claims(api, [c["id"] for c in combo_claims])
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-scenario-filter]", "scenarioFilter", scenario_m["id"]), scroll=True))))
    time.sleep(0.4)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: scenario chip intersects with groups", s["state"]["filter"] == scenario_m["id"] and s["state"]["groups"] == [g1["value"], g2["value"]] and s["badge"]["text"] == "3" and snapshot_edges_map(s) == edge_map(combo_edges) and len(combo_edges) > 0 and scenario_m["label"] in s["filterBannerText"] and g1["label"] in s["filterBannerText"], (s["state"]["filter"], s["state"]["groups"], s["badge"], len(s["edges"]), len(combo_edges), s["filterBannerText"][:80]))
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-filter.png"))
    chk.check("graph mobile: filter screenshot saved", size > 20000, size)
    close_filter = mobile_center(cdp, "document.querySelector('#filterPanel .panel-close')")
    touch_tap(cdp, close_filter["x"], close_filter["y"])
    time.sleep(0.3)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: closing filter overlay keeps state and badge", s["overlay"] is None and s["controlsDisplay"] == "none" and s["state"]["filter"] == scenario_m["id"] and s["state"]["groups"] == [g1["value"], g2["value"]] and s["badge"]["text"] == "3" and not s["filterBannerHidden"] and s["filterBanner"]["top"] >= s["svg"]["y"] and s["filterBanner"]["bottom"] <= s["svg"]["y"] + 140 and abs(s["svg"]["h"] - summary["canvas_height"]) < 0.6, (s["overlay"], s["state"], s["badge"], s["filterBanner"], s["svg"]["h"]))
    if s["detail"]["open"] == "true" and s["detail"]["closeVisible"]:
        close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
        touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
        wait_sheet(cdp, want_open=False)
        s = mobile_snapshot(cdp)
    chk.check("graph mobile: filter banner stays over canvas without shrinking it", not s["filterBannerHidden"] and abs(s["svg"]["h"] - summary["canvas_height"]) < 0.6 and s["svg"]["h"] >= 620, (s["filterBanner"], s["svg"]["h"]))
    touch_tap(cdp, filter_btn["x"], filter_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", ""), scroll=True))))
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    scenario_only_edges = expected_edges_for_claims(api, [c["id"] for c in filtered_claims(api, scenario_id=scenario_m["id"])])
    chk.check("graph mobile: group 全部 clears only the group row", s["state"]["groups"] == [] and s["state"]["filter"] == scenario_m["id"] and s["badge"]["text"] == "1" and snapshot_edges_map(s) == edge_map(scenario_only_edges), (s["state"]["groups"], s["state"]["filter"], s["badge"], len(s["edges"]), len(scenario_only_edges)))
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-scenario-filter]", "scenarioFilter", ""), scroll=True))))
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: scenario 全部 clears only the scenario row", s["state"]["filter"] is None and s["state"]["groups"] == [] and s["badge"]["hidden"] and s["filterBannerHidden"] and snapshot_edges_map(s) == graph_edges_map, (s["state"]["filter"], s["state"]["groups"], s["badge"], len(s["edges"])))
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", g1["value"]), scroll=True))))
    time.sleep(0.3)
    close_filter = mobile_center(cdp, "document.querySelector('#filterPanel .panel-close')")
    touch_tap(cdp, close_filter["x"], close_filter["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    banner_clear = mobile_center(cdp, "document.querySelector('#filterBanner [data-clear-filter]')", scroll=True)
    touch_tap(cdp, banner_clear["x"], banner_clear["y"])
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: banner clear resets filters and badge", s["state"]["groups"] == [] and s["state"]["filter"] is None and s["badge"]["hidden"] and s["filterBannerHidden"] and snapshot_edges_map(s) == graph_edges_map, (s["state"], s["badge"], s["filterBannerHidden"]))
    zero_pair = None
    for sc in present_scenarios:
        for it in group_items:
            if not filtered_claims(api, scenario_id=sc["id"], groups={it["value"]}):
                zero_pair = (sc, it)
                break
        if zero_pair:
            break
    chk.check("graph mobile: zero-overlap pair available", zero_pair is not None, "no zero-overlap pair")
    zero_sc, zero_group = zero_pair
    touch_tap(cdp, filter_btn["x"], filter_btn["y"])
    time.sleep(0.25)
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-scenario-filter]", "scenarioFilter", zero_sc["id"]), scroll=True))))
    time.sleep(0.3)
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", zero_group["value"]), scroll=True))))
    time.sleep(0.35)
    close_filter = mobile_center(cdp, "document.querySelector('#filterPanel .panel-close')")
    touch_tap(cdp, close_filter["x"], close_filter["y"])
    time.sleep(0.3)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: zero matches show empty state over sheet", s["emptyVisible"] and s["emptyAction"] == "filter" and s["emptyButton"] == "清除筛选" and "当前筛选下没有命中的节点" in s["emptyTitle"] and s["counts"]["edges"] == 0 and s["badge"]["text"] == "2" and s["filterBannerHidden"] is False, (s["emptyVisible"], s["emptyTitle"], s["counts"]["edges"], s["badge"], s["filterBannerText"][:80]))
    empty_clear = mobile_center(cdp, "document.getElementById('emptyClear')")
    touch_tap(cdp, empty_clear["x"], empty_clear["y"])
    time.sleep(0.4)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: empty state clear restores full graph", not s["emptyVisible"] and s["state"]["filter"] is None and s["state"]["groups"] == [] and s["badge"]["hidden"] and s["filterBannerHidden"] and snapshot_edges_map(s) == graph_edges_map and s["detail"]["open"] == "false", (s["emptyVisible"], s["state"], s["badge"], s["detail"]["open"]))
    touch_tap(cdp, filter_btn["x"], filter_btn["y"])
    time.sleep(0.25)
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", g1["value"]), scroll=True))))
    time.sleep(0.3)
    press_escape(cdp)
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: Escape closes filter overlay and keeps filter", s["overlay"] is None and s["controlsDisplay"] == "none" and s["state"]["groups"] == [g1["value"]] and s["badge"]["text"] == "1", (s["overlay"], s["state"]["groups"], s["badge"]))
    press_escape(cdp)
    time.sleep(0.3)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: Escape then clears filters", s["state"]["groups"] == [] and s["state"]["filter"] is None and s["badge"]["hidden"] and snapshot_edges_map(s) == graph_edges_map, (s["state"], s["badge"]))

    # 10. Legend overlay: content, help bullets, close by button and tap outside.
    legend_btn = mobile_center(cdp, "document.querySelector('[data-toolbar=\"legend\"]')")
    touch_tap(cdp, legend_btn["x"], legend_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    dim_now = s["state"]["dim"]
    dim_labels = list(api["dimensions"][dim_now]["items"])
    chk.check("graph mobile: 图例 opens legend overlay card", s["overlay"] == "legend" and s["legendDisplay"] == "flex" and s["legend"]["top"] >= s["topbar"]["bottom"] - 0.5 and s["legend"]["bottom"] <= s["toolbar"]["top"] + 0.5 and abs(s["svg"]["h"] - summary["canvas_height"]) < 0.6, (s["overlay"], s["legendDisplay"], s["legend"], s["svg"]["h"]))
    group_label_text = api["dimensions"]["group"]["label"]
    scenario_label_text = api["dimensions"]["scenario"]["label"]
    touch_help_ok = all(x in s["legendText"] for x in ("怎么读", "点按节点", "底部", "拖动平移", "双指缩放", "全览", "搜索与筛选", group_label_text, scenario_label_text)) and all(x not in s["legendText"] for x in ("悬停节点", "在右侧", "上方", "点击上方"))
    chk.check("graph mobile: legend carries colors, edge widths, node size, caveat and touch help", api["dimensions"][dim_now]["label"] in s["legendText"] and all(it["label"] in s["legendText"] for it in dim_labels) and "≥3 条" in s["legendText"] and "节点大小" in s["legendText"] and "待负责人确认" in s["legendText"] and api["meta"]["provisional_note"][:12] in s["legendText"] and touch_help_ok, s["legendText"][:200])
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-legend.png"))
    chk.check("graph mobile: legend screenshot saved", size > 20000, size)
    legend_close = mobile_center(cdp, "document.querySelector('#legendBar .panel-close')")
    touch_tap(cdp, legend_close["x"], legend_close["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: legend close button closes overlay", s["overlay"] is None and s["legendDisplay"] == "none", (s["overlay"], s["legendDisplay"]))
    touch_tap(cdp, legend_btn["x"], legend_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    outside = mobile_empty_point(cdp, min_y=s["legend"]["bottom"] + 12)
    touch_tap(cdp, outside["x"], outside["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: tapping outside closes legend without selecting", s["overlay"] is None and s["legendDisplay"] == "none" and s["state"]["selected"] is None and s["detail"]["open"] == "false", (s["overlay"], s["legendDisplay"], s["state"]["selected"]))

    # 11. Zoomed source labels: greedy collision hiding, selected label wins, hidden at fit.
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)
    anchor_source = next(sr for sr in s["sources"] if sr["id"] == next(n["id"] for n in node_list if n["claim_count"] >= 4))
    dot = anchor_source["dot"]
    touch_pinch(cdp, dot["cx"], dot["cy"], 30, 60)
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    zoom_k = s["camera"]["k"]
    shown_ids = {sr["id"] for sr in s["sources"] if sr["labelShown"]}
    expected_ids = expected_overview_label_ids(layout, s["camera"], s["svg"]["w"], s["svg"]["h"])
    in_bounds_candidates = sum(
        1 for src in layout["sources"]
        if (lambda b: b[0] >= 2 and b[1] >= 2 and b[2] <= s["svg"]["w"] - 2 and b[3] <= s["svg"]["h"] - 2)(projected_label_box(src, s["camera"], s["svg"]["w"], s["svg"]["h"]))
    )
    chk.check("graph mobile: zoom past threshold reveals source labels", zoom_k >= 1.35 and s["labelsShown"] > 0 and len(shown_ids) > 0 and all(sr["labelVisible"] for sr in s["sources"] if sr["labelShown"]), (zoom_k, s["labelsShown"], sorted(shown_ids)))
    chk.check("graph mobile: revealed source labels do not overlap and stay in canvas", not s["labelOverlaps"] and all(sr["labelBox"]["x1"] >= s["svg"]["x"] - 1 and sr["labelBox"]["x2"] <= s["svg"]["right"] + 1 and sr["labelBox"]["y1"] >= s["svg"]["y"] - 1 and sr["labelBox"]["y2"] <= s["svg"]["bottom"] + 1 for sr in s["sources"] if sr["labelShown"]), (s["labelOverlaps"], [sr["id"] for sr in s["sources"] if sr["labelShown"]]))
    chk.check("graph mobile: revealed source labels avoid method pills and source dots", not s["labelPillOverlaps"] and not s["labelDotOverlaps"], (s["labelPillOverlaps"], s["labelDotOverlaps"]))
    chk.check("graph mobile: greedy collision hiding matches projected layout boxes", shown_ids == expected_ids and len(shown_ids) < in_bounds_candidates, (sorted(shown_ids), sorted(expected_ids), in_bounds_candidates))
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-zoom.png"))
    chk.check("graph mobile: zoom screenshot saved", size > 20000, size)
    anchor_now = next(sr for sr in s["sources"] if sr["id"] == anchor_source["id"])
    touch_tap(cdp, anchor_now["dot"]["cx"], anchor_now["dot"]["cy"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    selected_snap = next((sr for sr in s["sources"] if s["state"]["selected"] and sr["id"] == s["state"]["selected"]["id"]), None)
    chk.check("graph mobile: selected source label wins collisions when zoomed", s["state"]["selected"] == {"type": "source", "id": anchor_source["id"]} and selected_snap is not None and selected_snap["labelShown"] and selected_snap["labelVisible"] and not s["labelOverlaps"] and s["detail"]["open"] == "true" and s["sheetDetent"] == "expanded", (s["state"]["selected"], selected_snap and selected_snap["labelShown"], s["labelOverlaps"], s["sheetDetent"]))
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: source labels hide again after 全览", s["labelsShown"] == 0 and not any(sr["labelVisible"] for sr in s["sources"]), (s["labelsShown"], [sr["id"] for sr in s["sources"] if sr["labelVisible"]][:4]))

    # 11b. Crowded selected source (Thorsten Ball at bottom left): collapse the sheet and pan it into view to check label avoidance.
    crowded_node = next((n for n in node_list if any(sid.startswith("thorsten-ball-") for sid in n.get("source_ids", []))), None)
    if crowded_node is None:
        crowded_node = next(n for n in node_list if n["claim_count"] > 0)
    crowded_dot = next(sr["dot"] for sr in s["sources"] if sr["id"] == crowded_node["id"])
    cam_before = s["camera"]
    touch_tap(cdp, crowded_dot["cx"], crowded_dot["cy"], settle=0.05)
    wait_sheet(cdp, want_open=True, want_detent="expanded")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: crowded selected source opens expanded sheet without panning", s["state"]["selected"] == {"type": "source", "id": crowded_node["id"]} and s["detail"]["open"] == "true" and s["sheetDetent"] == "expanded" and abs(s["detail"]["rect"]["top"] - (s["topbar"]["bottom"] + 6)) <= 2.0 and abs(s["camera"]["x"] - cam_before["x"]) < 0.6 and abs(s["camera"]["y"] - cam_before["y"]) < 0.6, (s["state"]["selected"], s["sheetDetent"], s["detail"]["rect"], cam_before, s["camera"]))
    handle = s["detail"]["handle"]
    touch_drag(cdp, handle["x"], handle["y"], handle["x"], handle["y"] + 320, steps=8, settle=0.1)
    wait_sheet(cdp, want_open=True, want_detent="collapsed")
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: crowded selection sheet collapses by drag", s["sheetDetent"] == "collapsed" and s["detail"]["detent"] == "collapsed", (s["sheetDetent"], s["detail"]["detent"]))
    for _ in range(4):
        s = mobile_snapshot(cdp)
        cur = next(sr for sr in s["sources"] if sr["id"] == crowded_node["id"])
        if cur["dot"]["y2"] <= s["detail"]["rect"]["top"] - 24:
            break
        ep = mobile_empty_point(cdp, min_y=max(s["svg"]["y"] + 40, s["detail"]["rect"]["top"] - 60), max_y=s["detail"]["rect"]["top"] - 12)
        end_y = max(20, ep["y"] - 340)
        touch_drag(cdp, ep["x"], ep["y"], ep["x"], end_y, steps=8, settle=0.35)
    s = mobile_snapshot(cdp)
    crowded_snap = next(sr for sr in s["sources"] if sr["id"] == crowded_node["id"])
    verify_method = next((m for m in s["methods"] if m["id"] == "verify-inside-loop"), None)
    verify_pill = verify_method["pill"] if verify_method else None
    selected_label = crowded_snap["labelBox"]
    pill_overlap = bool(selected_label and verify_pill and
                        selected_label["x1"] < verify_pill["x2"] and selected_label["x2"] > verify_pill["x1"] and
                        selected_label["y1"] < verify_pill["y2"] and selected_label["y2"] > verify_pill["y1"])
    chk.check("graph mobile: crowded selected source label stays visible above collapsed sheet", s["state"]["selected"] == {"type": "source", "id": crowded_node["id"]} and s["detail"]["open"] == "true" and crowded_snap["labelShown"] and crowded_snap["labelVisible"] and selected_label is not None and selected_label["x1"] >= s["svg"]["x"] - 1 and selected_label["x2"] <= s["svg"]["right"] + 1 and selected_label["y1"] >= s["svg"]["y"] - 1 and selected_label["y2"] <= s["detail"]["rect"]["top"] - 1, (s["state"]["selected"], crowded_snap["labelShown"], selected_label, s["detail"]["rect"]["top"], crowded_snap["dot"]))
    chk.check("graph mobile: crowded selected source label avoids pills and dots", not pill_overlap and not s["labelPillOverlaps"] and not s["labelDotOverlaps"], (verify_method and verify_method["id"], selected_label, verify_pill, s["labelPillOverlaps"], s["labelDotOverlaps"]))
    chk.check("graph mobile: crowded selected dot visible above collapsed sheet", crowded_snap["dot"]["y2"] <= s["detail"]["rect"]["top"] - 2 and crowded_snap["dot"]["y1"] >= s["svg"]["top"], (crowded_snap["dot"], s["detail"]["rect"]["top"]))
    size = screenshot(cdp, os.path.join(out_dir, "graph-mobile-selected-label.png"))
    chk.check("graph mobile: crowded selected label screenshot saved", size > 20000, size)
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.25)
    s = mobile_snapshot(cdp)

    # 12. Camera survives re-renders (dimension switch and filter changes).
    touch_pinch(cdp, dot["cx"], dot["cy"], 30, 55)
    time.sleep(0.2)
    s = mobile_snapshot(cdp)
    cam_keep = s["camera"]
    touch_tap(cdp, filter_btn["x"], filter_btn["y"])
    time.sleep(0.25)
    cdp.evaluate("(function(){var el=document.querySelector('#dimSeg button[data-dim=\"evidence\"]'); if(el) el.scrollIntoView({block:'center'});})()")
    time.sleep(0.1)
    dim_btn = mobile_center(cdp, "document.querySelector('#dimSeg button[data-dim=\"evidence\"]')")
    touch_tap(cdp, dim_btn["x"], dim_btn["y"])
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: dimension switch keeps camera", s["state"]["dim"] == "evidence" and abs(s["camera"]["k"] - cam_keep["k"]) < 0.002 and abs(s["camera"]["x"] - cam_keep["x"]) < 0.6 and abs(s["camera"]["y"] - cam_keep["y"]) < 0.6 and any(b["dim"] == "evidence" and b["active"] for b in s["dimButtons"]), (s["state"]["dim"], cam_keep, s["camera"]))
    touch_tap(cdp, *((lambda b: (b["x"], b["y"]))(mobile_center(cdp, js_find("[data-group-filter]", "groupFilter", g1["value"]), scroll=True))))
    time.sleep(0.35)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: filter change keeps camera", s["state"]["groups"] == [g1["value"]] and abs(s["camera"]["k"] - cam_keep["k"]) < 0.002 and abs(s["camera"]["x"] - cam_keep["x"]) < 0.6 and abs(s["camera"]["y"] - cam_keep["y"]) < 0.6, (s["state"]["groups"], cam_keep, s["camera"]))
    close_filter = mobile_center(cdp, "document.querySelector('#filterPanel .panel-close')")
    touch_tap(cdp, close_filter["x"], close_filter["y"])
    time.sleep(0.25)
    press_escape(cdp)
    time.sleep(0.25)
    touch_tap(cdp, fit_btn["x"], fit_btn["y"])
    time.sleep(0.2)
    s = mobile_snapshot(cdp)

    # 13. Resize, orientation and breakpoint crossing.
    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 783, "height": 412, "deviceScaleFactor": 2.625, "mobile": True})
    time.sleep(0.6)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: landscape orientation keeps shell fitted", s["mode"] == "compact" and s["scrollH"] <= 413 and s["overflowX"] <= 1 and abs(s["viewBoxAspect"] - s["canvasAspect"]) < 0.01 and s["svg"]["bottom"] <= s["toolbar"]["top"] + 0.5 and s["svg"]["top"] >= s["topbar"]["bottom"] - 0.5, (s["mode"], s["scrollH"], s["overflowX"], s["viewBox"], s["svg"], s["toolbar"]))
    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 412, "height": 783, "deviceScaleFactor": 2.625, "mobile": True})
    time.sleep(0.6)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: returning to portrait refits", s["mode"] == "compact" and s["fitK"] >= 0.85 and abs(s["camera"]["k"] - s["fitK"]) < 0.001 and abs(s["camera"]["x"] - 210) < 0.5 and abs(s["camera"]["y"] - 330) < 0.5 and s["svg"]["h"] >= 620 and s["scrollH"] <= 784, (s["camera"], s["fitK"], s["svg"]["h"], s["scrollH"]))
    cdp.call("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1200, "height": 800, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.7)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: crossing above 980px restores desktop layout", s["mode"] == "desktop" and [round(v, 2) for v in s["viewBox"]] == [0, 0, layout["desktopWidth"], layout["desktopHeight"]] and s["toolbar"]["h"] == 0 and s["controlsDisplay"] == "flex" and s["detail"]["visibility"] == "visible" and s["detail"]["open"] == "" and s["overlayAttr"] == "" and all(sr["labelVisible"] for sr in s["sources"]), (s["mode"], s["viewBox"], s["toolbar"], s["controlsDisplay"], s["detail"]["visibility"], s["detail"]["open"]))
    cdp.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 412, "height": 783, "deviceScaleFactor": 2.625, "mobile": True})
    time.sleep(0.7)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: crossing back below 980px restores compact shell and fit", s["mode"] == "compact" and s["fitK"] >= 0.85 and abs(s["camera"]["k"] - s["fitK"]) < 0.001 and abs(s["camera"]["x"] - 210) < 0.5 and abs(s["camera"]["y"] - 330) < 0.5 and s["svg"]["h"] >= 620 and s["toolbar"]["h"] >= 56 and s["detail"]["visibility"] == "hidden" and s["labelsShown"] == 0, (s["mode"], s["camera"], s["fitK"], s["svg"]["h"], s["toolbar"], s["detail"]["visibility"]))
    tap_method = method_center(s, method_tap["id"])
    touch_tap(cdp, tap_method["cx"], tap_method["cy"])
    time.sleep(0.4)
    s = mobile_snapshot(cdp)
    chk.check("graph mobile: touch still selects after breakpoint crossing", s["state"]["selected"] == {"type": "method", "id": method_tap["id"]} and s["detail"]["open"] == "true" and s["sheetDetent"] == "expanded", (s["state"]["selected"], s["sheetDetent"]))
    close_box = mobile_center(cdp, "document.querySelector('#detailClose')")
    touch_tap(cdp, close_box["x"], close_box["y"], settle=0.05)
    wait_sheet(cdp, want_open=False)

    summary["zoom_k"] = round(zoom_k, 3)
    summary["zoom_labels_shown"] = len(shown_ids)
    summary["zoom_label_overlaps"] = len(s["labelOverlaps"])
    summary["checks_prefix"] = "graph mobile:"
    # Restore the desktop emulation used by the rest of the verification suite.
    cdp.call("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1100, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.2)
    return summary


def verify_extra(cdp, chk, extra_base, api, out_dir):
    methods = api["methods"]
    nodes = graph_node_map(api)
    extra_method = methods[-1] if methods else None
    chk.check("extra: api has additional method", len(methods) >= 7 and extra_method is not None, len(methods))
    navigate(cdp, extra_base + "/timeline")
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("extra timeline: renders all methods", len(s["cardIds"]) == len(methods) and len(s["summaryIds"]) == len(methods), (len(s["cardIds"]), len(methods)))
    chk.check("extra timeline: new method visible with derived label", extra_method["id"] in s["cardIds"] and extra_method["label"] in s["metaText"] + "".join(c["text"] for c in s["cards"]), extra_method["label"])
    extra_card = next(c for c in s["cards"] if c["methodId"] == extra_method["id"])
    chk.check("extra timeline: new method has stage and chart", len(extra_card["stageItems"]) >= 1 and extra_card["hasChart"], (len(extra_card["stageItems"]), extra_card["hasChart"]))
    if api["meta"]["date_range"]:
        chk.check("extra timeline: date range extends to new data", api["meta"]["date_range"]["max"] in s["metaText"], api["meta"]["date_range"]["max"])
    extra_stage = extra_card["stageItems"][0]
    finder = ("Array.from(document.querySelectorAll('.stage-item')).find(function(el){return el.dataset.sourceId===%s && el.dataset.methodId===%s;})"
              % (json.dumps(extra_stage["sourceId"]), json.dumps(extra_stage["methodId"])))
    click_el(cdp, finder)
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("extra timeline: new method stage expands claims", s["stageDetail"] is not None and len(s["stageDetail"]["claims"]) >= 1 and "Extra verification quote." in s["stageDetail"]["text"], (s["stageDetail"] and len(s["stageDetail"]["claims"])))
    click_el(cdp, finder)
    time.sleep(0.15)
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "timeline-extra-method.png"), full_page=True)
    chk.check("extra timeline: screenshot saved", size > 30000, size)

    extra_entity = next(
        (entity for entity in api["entities"] if "extra-verification-source" in entity["source_ids"]),
        None,
    )
    chk.check("extra entities: new entity derived without code change", extra_entity is not None and api["meta"]["counts"]["entities"] == len(api["entities"]), extra_entity and extra_entity["name"])
    navigate(cdp, extra_base + "/timeline?dim=entity&entity=" + urllib.parse.quote(extra_entity["id"]))
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("extra entities: deep link renders new entity", es["dim"] == "entity" and es["selectedEntity"] == extra_entity["id"] and es["title"] == extra_entity["name"] and es["datedSourceIds"] == ["extra-verification-source"], (es["title"], es["datedSourceIds"]))
    chk.check("extra entities: new source date and claims visible", "2027-02-15" in es["mainText"] and extra_entity["name"] in next(i["text"] for i in es["items"] if i["id"] == extra_entity["id"]), es["mainText"][:100])
    extra_toggle = ("Array.from(document.querySelectorAll('.entity-source-card')).find(function(c){return c.dataset.sourceId===%s;}).querySelector('.expand-toggle')"
                    % json.dumps("extra-verification-source"))
    click_el(cdp, extra_toggle)
    time.sleep(0.25)
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("extra entities: new claim expands", any(c["id"] == "extra-verification-source" and c["claims"] == 1 and "Extra verification quote." in c["text"] for c in es["openCards"]), es["openCards"])

    navigate(cdp, extra_base + "/graph")
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("extra graph: renders all method and source nodes", s["methodCount"] == len(methods) and s["sourceCount"] == len(nodes) and sorted(s["sourceIds"]) == sorted(nodes.keys()), (s["methodCount"], s["sourceCount"], len(nodes)))
    chk.check("extra graph: new method node present", extra_method["id"] in s["methodIds"], s["methodIds"])
    labels_norm = {"".join(m["text"].split()): m["id"] for m in s["methodLabels"]}
    chk.check("extra graph: new method label rendered", "".join(extra_method["label"].split()) in labels_norm, s["methodLabels"])
    extra_node_ids = [nid for nid, node in nodes.items() if any(sid.startswith("extra-verification") for sid in node.get("source_ids", []))]
    chk.check("extra graph: new source node present", bool(extra_node_ids) and all(nid in s["sourceIds"] for nid in extra_node_ids), (extra_node_ids, s["sourceIds"][:5]))
    click_el(cdp, js_find(".node-method", "id", extra_method["id"]))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("extra graph: new method detail opens", s["detail"]["title"] == extra_method["label"] and len(s["detail"]["claims"]) == extra_method["claim_count"], (s["detail"]["title"], len(s["detail"]["claims"])))
    chk.check("extra graph: new claim text visible", any("Extra verification quote." in c for c in s["detail"]["claims"]), s["detail"]["claims"][:1])
    press_escape(cdp)
    time.sleep(0.15)
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "graph-extra-method.png"))
    chk.check("extra graph: screenshot saved", size > 30000, size)


def verify_edge(cdp, chk, edge_base, api, out_dir):
    methods = api["methods"]
    sources = {s["id"]: s for s in api["sources"]}
    nodes = graph_node_map(api)
    counts = api["meta"]["counts"]
    present_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] > 0]
    absent_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] == 0]
    zero_method = next(m for m in methods if m["claim_count"] == 0)
    zero_source = next(s for s in sources.values() if s["claim_count"] == 0)
    zero_node_id = node_of_source(api, zero_source["id"])
    year_sources = [s for s in api["sources"] if s["date_precision"] == "year"]
    undated_sources = [s for s in api["sources"] if s["published"] is None]

    navigate(cdp, edge_base + "/timeline")
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("edge timeline: renders all methods", s["cardIds"] == [m["id"] for m in methods] and s["summaryIds"] == [m["id"] for m in methods], (s["cardIds"], s["summaryIds"]))
    chk.check("edge timeline: no quarter chart when only year-only dates", s["chartCount"] == 0 and all(c["emptyChart"] and not c["hasChart"] for c in s["cards"]), [(c["methodId"], c["hasChart"], c["emptyChart"]) for c in s["cards"]])
    chk.check("edge timeline: year-only sources listed separately", sorted(s["yearRows"]) == sorted(src["id"] for src in year_sources), (s["yearRows"], [src["id"] for src in year_sources]))
    chk.check("edge timeline: undated sources listed separately", sorted(s["undatedRows"]) == sorted(src["id"] for src in undated_sources), (s["undatedRows"], [src["id"] for src in undated_sources]))
    chk.check("edge timeline: header shows year-only and no-range-safe totals", all(x in s["metaText"] for x in ["%d 个方法" % counts["methods"], "%d 个来源" % counts["sources"], "%d 条主张" % counts["claims"], "仅注明年份 %d" % counts["year_only_sources"], api["meta"]["date_range"]["min"], api["meta"]["date_range"]["max"]]), s["metaText"][:180])
    chk.check("edge timeline: no overflow or load error", s["overflowX"] <= 1 and not s["errorVisible"], (s["overflowX"], s["errorText"][:60]))
    empty_card = next(c for c in s["cards"] if c["methodId"] == zero_method["id"])
    main_card = next(c for c in s["cards"] if c["methodId"] != zero_method["id"])
    chk.check("edge timeline: zero-claim method renders empty states", len(empty_card["stageItems"]) == 0 and empty_card["emptyChart"] and "暂无来源" in next(t["text"] for t in s["summaryTexts"] if t["id"] == zero_method["id"]), empty_card["text"][:100])
    chk.check("edge timeline: year-only and undated stages present", len(main_card["stageItems"]) == 3 and all(st["group"] in {st["group"] for st in main_card["stageItems"]} for st in main_card["stageItems"]), main_card["stageItems"])
    year_stage = next((st for st in main_card["stageItems"] if st["sourceId"] in {src["id"] for src in year_sources}), None)
    chk.check("edge timeline: year-only stage exists", year_stage is not None, main_card["stageItems"])
    finder = ("Array.from(document.querySelectorAll('.stage-item')).find(function(el){return el.dataset.sourceId===%s && el.dataset.methodId===%s;})"
              % (json.dumps(year_stage["sourceId"]), json.dumps(year_stage["methodId"])))
    click_el(cdp, finder)
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("edge timeline: year-only stage expands with 仅年份 label", s["stageDetail"] is not None and "仅年份" in s["stageDetail"]["text"] and len(s["stageDetail"]["claims"]) == 1, s["stageDetail"] and s["stageDetail"]["text"][:80])
    chk.check("edge timeline: year-only stage shows full claim fields", any(k in s["stageDetail"]["text"] for k in ["迁移验证的原话。", "测试通过时。"]) and "代价" in s["stageDetail"]["text"], s["stageDetail"]["text"][:120])
    click_el(cdp, finder)
    time.sleep(0.15)
    zero_row_finder = ("Array.from(document.querySelectorAll('.undated-row')).find(function(el){return el.dataset.sourceId===%s;}).querySelector('.expand-toggle')"
                       % json.dumps(zero_source["id"]))
    click_el(cdp, zero_row_finder)
    time.sleep(0.25)
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    opened = next((o for o in s["undatedOpen"] if o["id"] == zero_source["id"]), None)
    chk.check("edge timeline: zero-claim undated source expands without crash", opened is not None and opened["claims"] == 0 and "没有可显示" in opened["bodyText"], opened and opened["bodyText"][:80])
    click_el(cdp, zero_row_finder)
    time.sleep(0.15)
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "timeline-edge-cases.png"), full_page=True)
    chk.check("edge timeline: screenshot saved", size > 20000, size)

    navigate(cdp, edge_base + "/graph")
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    dot_by_id = {d["id"]: d for d in s["dots"]}
    expected_edges = {(e["source"], e["method"]): e["weight"] for e in graph_source_edges(api)}
    actual_edges = {(e["source"], e["method"]): e["weight"] for e in s["edgeSummary"]}
    chk.check("edge graph: node and edge counts", s["methodCount"] == len(methods) and s["sourceCount"] == len(nodes) and actual_edges == expected_edges, (s["methodCount"], s["sourceCount"], s["edgeCount"]))
    chk.check("edge graph: zero-claim nodes marked", cdp.evaluate(
        "(function(){var m=Array.from(document.querySelectorAll('.node-method')).find(function(n){return n.dataset.id===%s;});"
        "var src=Array.from(document.querySelectorAll('.node-source')).find(function(n){return n.dataset.id===%s;});"
        "return !!(m && m.classList.contains('zero-claim') && src && src.classList.contains('zero-claim'));})()"
        % (json.dumps(zero_method["id"]), json.dumps(zero_node_id))
    ), zero_method["id"])
    chk.check("edge graph: zero-claim node smaller than claimed", dot_by_id[zero_node_id]["r"] < min(d["r"] for sid, d in dot_by_id.items() if sid != zero_node_id), (dot_by_id[zero_node_id]["r"], [d["r"] for d in s["dots"]]))
    edge_raw_dupes = [src for src in api["sources"] if src["label_disambiguated"]]
    dup_raw_ids = {src["id"] for src in edge_raw_dupes}
    dup_nodes = [node for node in nodes.values() if any(sid in dup_raw_ids for sid in node.get("source_ids", []))]
    labels_match = all(dot_by_id[nid]["label"] == node["base_label"] and dot_by_id[nid]["sub"] == (node["short_title"] if node["label_disambiguated"] else "") for nid, node in nodes.items())
    chk.check("edge graph: duplicate names merge into one clean label", bool(edge_raw_dupes) and len(dup_nodes) == 1 and dup_nodes[0]["base_label"] == edge_raw_dupes[0]["base_label"] and dup_nodes[0]["source_count"] == len(edge_raw_dupes) and labels_match and len({(d["label"], d["sub"]) for d in s["dots"]}) == len(s["dots"]) and len({d["ariaLabel"] for d in s["dots"]}) == len(s["dots"]), [(d["label"], d["sub"]) for d in s["dots"]])
    chk.check("edge graph: no label or dot overlap", s["labelOverlaps"] == 0 and s["dotOverlaps"] == 0, (s["labelOverlaps"], s["labelOverlapPairs"], s["dotOverlaps"]))
    chk.check("edge graph: scenario chips omit absent scenarios", [c["id"] for c in s["scenarioChips"]] == [""] + [sc["id"] for sc in present_scenarios] and all(sc["id"] not in [c["id"] for c in s["scenarioChips"]] for sc in absent_scenarios), [c["id"] for c in s["scenarioChips"]])
    chk.check("edge graph: header counts present scenarios from data", "%d 个临时场景" % len(present_scenarios) in s["countSub"], s["countSub"])

    # Scenario dimension legend and neutral coloring for untagged / zero-claim sources
    click_el(cdp, js_find("#dimSeg button[data-dim]", "dim", "scenario"))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph[scenario]: legend lists only present scenarios", all(sc["label"] in s["legendText"] for sc in present_scenarios) and all(sc["label"] not in s["legendText"] for sc in absent_scenarios), absent_scenarios[:2])
    chk.check("edge graph[scenario]: untagged legend item present", api["dimensions"]["scenario"]["untagged"]["label"] in s["legendText"], s["legendText"][:120])
    palette = cdp.evaluate("({palette: window.MatrixViews.PALETTE, neutral: window.MatrixViews.NEUTRAL})")
    def exp_scenario(value):
        if value is None:
            return palette["neutral"]
        idx = next(i for i, sc in enumerate(api["scenarios"]) if sc["id"] == value)
        return palette["palette"][idx % len(palette["palette"])]
    fills = {d["id"]: d["fill"] for d in s["dots"]}
    expected_fills = {nid: exp_scenario(node.get("dominant_scenario")) for nid, node in nodes.items()}
    chk.check("edge graph[scenario]: untagged and zero-claim sources use neutral color", fills == expected_fills and fills[zero_node_id] == palette["neutral"], fills)

    # Click zero-claim method, zero-claim source, untagged claim node
    click_el(cdp, js_find(".node-method", "id", zero_method["id"]))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph: zero-claim method detail", s["detail"]["title"] == zero_method["label"] and len(s["detail"]["claims"]) == 0 and "暂无主张" in s["detail"]["text"], (s["detail"]["title"], len(s["detail"]["claims"])))
    click_el(cdp, js_find(".node-source", "id", zero_node_id) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph: zero-claim source detail", s["detail"]["title"] == nodes[zero_node_id]["base_label"] and len(s["detail"]["claims"]) == 0 and "暂无主张" in s["detail"]["text"], (s["detail"]["title"], len(s["detail"]["claims"])))
    claims_by_id = {c["id"]: c for c in api["claims"]}
    untagged_node = next(node for node in nodes.values() if any(not claims_by_id[cid]["scenarios"] for cid in node.get("claim_ids", []) if cid in claims_by_id))
    click_el(cdp, js_find(".node-source", "id", untagged_node["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph: untagged claim shows 未标记场景 chip", s["detail"]["title"] == untagged_node["base_label"] and len(s["detail"]["claims"]) == untagged_node["claim_count"] and "未标记场景" in s["detail"]["text"], s["detail"]["text"][:100])
    press_escape(cdp)
    time.sleep(0.15)
    cdp.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    size = screenshot(cdp, os.path.join(out_dir, "graph-edge-cases.png"))
    chk.check("edge graph: screenshot saved", size > 20000, size)

    # Entity mode on edge cases: multi-group year-only entity, zero-claim and undated entities.
    edge_entities = {source_id: _entity_for_source(api, source_id) for source_id in ("edge-year", "edge-undated", "edge-undated-zero")}
    chk.check("edge entities: expected entities derived", all(edge_entities.values()) and edge_entities["edge-year"]["primary_group"] == "ai-vendor" and edge_entities["edge-year"]["groups"] == ["ai-vendor", "global-company"], {k: v and (v["primary_group"], v["groups"]) for k, v in edge_entities.items()})
    navigate(cdp, edge_base + "/timeline?dim=entity")
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("edge entity timeline: layers render with empty role section", len(es["items"]) == len(api["entities"]) and [g["group"] for g in es["groups"]] == [it["value"] for it in api["dimensions"]["group"]["items"]] and any(g["group"] == "global-company" and g["count"] == 0 and g["empty"] for g in es["groups"]), (len(es["items"]), es["groups"]))
    org_entity = edge_entities["edge-year"]
    click_el(cdp, js_find(".entity-item", "entityId", org_entity["id"]))
    time.sleep(0.25)
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("edge entity timeline: multi-group year-only entity", es["title"] == org_entity["name"] and set(es["badges"]) >= set(api["labels"]["group_short"][g] for g in org_entity["groups"]) and es["datedSourceIds"] == ["edge-year", "edge-year-duplicate"], (es["title"], es["badges"], es["datedSourceIds"]))
    chk.check("edge entity timeline: year-only cards show 仅年份", all("仅年份" in card["text"] for card in es["datedCards"]) and es["datedCards"][0]["date"].startswith("2024") and es["datedCards"][1]["date"].startswith("2026"), [c["date"] for c in es["datedCards"]])
    zero_entity = edge_entities["edge-undated-zero"]
    click_el(cdp, js_find(".entity-item", "entityId", zero_entity["id"]))
    time.sleep(0.25)
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("edge entity timeline: zero-claim undated entity renders empty bucket card", es["title"] == zero_entity["name"] and es["undatedSourceIds"] == ["edge-undated-zero"] and es["datedSourceIds"] == [], (es["title"], es["undatedSourceIds"]))
    zero_toggle = ("Array.from(document.querySelectorAll('.entity-source-card')).find(function(c){return c.dataset.sourceId===%s;}).querySelector('.expand-toggle')"
                   % json.dumps("edge-undated-zero"))
    click_el(cdp, zero_toggle)
    time.sleep(0.25)
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    opened_zero = next((c for c in es["openCards"] if c["id"] == "edge-undated-zero"), None)
    chk.check("edge entity timeline: zero-claim source expands with empty message", opened_zero is not None and opened_zero["claims"] == 0 and "暂无主张" in opened_zero["text"], opened_zero and opened_zero["text"][:80])

    # Layout scaling: 20 methods / 70 sources evaluated in the browser
    navigate(cdp, edge_base + "/graph")
    scale = cdp.evaluate(r"""(function(){
      var methods = [];
      for (var i = 0; i < 20; i++) methods.push({id: 'sm' + i, label: '扩展方法标签' + i, source_count: 2 + (i % 4), claim_count: 3 + (i % 7)});
      var sources = [];
      for (var j = 0; j < 70; j++) {
        var mc = {};
        mc['sm' + (j % 20)] = 1 + (j % 3);
        if (j % 3 === 0) mc['sm' + ((j + 1) % 20)] = 1;
        sources.push({id: 'ss' + j, label: '扩展来源 ' + j, claim_count: j % 6, method_counts: mc});
      }
      var layout = window.__graphLayoutFor({methods: methods, sources: sources});
      var empty = window.__graphLayoutFor({methods: [], sources: []});
      var finite = layout.methods.concat(layout.sources).every(function(p){ return isFinite(p.x) && isFinite(p.y); }) && isFinite(layout.width) && isFinite(layout.height);
      var outside = layout.sources.filter(function(p){ return p.x < 0 || p.y < 0 || p.x > layout.width || p.y > layout.height; }).length;
      var overlaps = 0;
      for (var a = 0; a < layout.sources.length; a++) {
        for (var b = a + 1; b < layout.sources.length; b++) {
          var p = layout.sources[a], q = layout.sources[b];
          if (Math.sqrt(Math.pow(p.x - q.x, 2) + Math.pow(p.y - q.y, 2)) < p.r + q.r - 0.5) overlaps++;
        }
      }
      return {
        finite: finite,
        methods: layout.methods.length,
        sources: layout.sources.length,
        width: Math.round(layout.width),
        height: Math.round(layout.height),
        outside: outside,
        overlaps: overlaps,
        emptyFinite: isFinite(empty.width) && isFinite(empty.height) && empty.width > 0 && empty.height > 0
      };
    })()""")
    chk.check("edge graph: deterministic layout scales to 20 methods and 70 sources", scale["finite"] and scale["methods"] == 20 and scale["sources"] == 70 and scale["outside"] == 0 and scale["overlaps"] == 0 and scale["emptyFinite"], scale)

def verify_empty(cdp, chk, empty_base, out_dir):
    api = http_json(empty_base.rstrip("/") + "/api/matrix.json")
    chk.check("empty data: no methods, sources or entities", api["meta"]["counts"]["methods"] == 0 and api["meta"]["counts"]["sources"] == 0 and api["meta"]["counts"]["entities"] == 0 and api["entities"] == [], api["meta"]["counts"])
    navigate(cdp, empty_base + "/timeline?dim=entity")
    es = cdp.evaluate(ENTITY_SNAPSHOT_JS)
    chk.check("empty entity timeline: empty state shown", not es["errorVisible"] and not es["entityAppHidden"] and es["items"] == [] and "数据中还没有来源主体" in es["appText"], (es["entityAppHidden"], es["items"], es["appText"][:80]))
    chk.check("empty entity timeline: no overflow or external requests", es["overflowX"] <= 1 and not resource_origin_ok(es["resources"], empty_base), (es["overflowX"], resource_origin_ok(es["resources"], empty_base)[:3]))
    navigate(cdp, empty_base + "/timeline")
    s = cdp.evaluate(TIMELINE_SNAPSHOT_JS)
    chk.check("empty question timeline: renders empty state without error", not s["errorVisible"] and s["cardIds"] == [] and s["overflowX"] <= 1, (s["errorVisible"], s["cardIds"], s["overflowX"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, help="views server base URL for repo data")
    parser.add_argument("--extra-base", default=None, help="views server base URL for extra-method data dir")
    parser.add_argument("--edge-base", default=None, help="views server base URL for edge-case data dir")
    parser.add_argument("--empty-base", default=None, help="views server base URL for an empty data dir")
    parser.add_argument("--cdp", default="http://127.0.0.1:9222")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    targets = http_json(args.cdp + "/json/list")
    page = next((t for t in targets if t.get("type") == "page"), None)
    if page is None:
        raise RuntimeError("no page target")
    cdp = CDP(page["webSocketDebuggerUrl"])
    cdp.call("Page.enable")
    cdp.call("Runtime.enable")
    cdp.call("Log.enable")
    cdp.call("Network.enable")
    cdp.call("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1100, "deviceScaleFactor": 1, "mobile": False})
    cdp.call(
        "Page.addScriptToEvaluateOnNewDocument",
        {
            "source": (
                "(function(){ window.__readyAt = null;"
                " function poll(){"
                "  if (window.__viewsReady === true && window.__readyAt === null) { window.__readyAt = performance.now(); return; }"
                "  if (window.__viewsError) return;"
                "  setTimeout(poll, 10);"
                " }"
                " setTimeout(poll, 10); })();"
            )
        },
    )

    api = http_json(args.base.rstrip("/") + "/api/matrix.json")
    chk = Checker()
    result = {"base": args.base, "counts": api["meta"]["counts"], "checks": chk.checks}
    timeline_render = verify_timeline(cdp, chk, args.base, api, args.out_dir)
    verify_timeline_entities(cdp, chk, args.base, api, args.out_dir)
    graph_render = verify_graph(cdp, chk, args.base, api, args.out_dir)
    extra_render = None
    if args.extra_base:
        extra_api = http_json(args.extra_base.rstrip("/") + "/api/matrix.json")
        result["extra_counts"] = extra_api["meta"]["counts"]
        if extra_api["meta"]["counts"]["methods"] >= 7:
            verify_extra(cdp, chk, args.extra_base, extra_api, args.out_dir)
        else:
            raise RuntimeError("extra data dir does not have an additional method")
    if args.edge_base:
        edge_api = http_json(args.edge_base.rstrip("/") + "/api/matrix.json")
        result["edge_counts"] = edge_api["meta"]["counts"]
        verify_edge(cdp, chk, args.edge_base, edge_api, args.out_dir)
    if args.empty_base:
        empty_api = http_json(args.empty_base.rstrip("/") + "/api/matrix.json")
        result["empty_counts"] = empty_api["meta"]["counts"]
        verify_empty(cdp, chk, args.empty_base, args.out_dir)
    result["mobile"] = verify_mobile(cdp, chk, args.base, api, args.out_dir)
    cdp.evaluate("1")
    errors = list(cdp.console_errors) + list(cdp.exceptions) + list(cdp.log_errors)
    chk.check("no console errors, log errors, or JS exceptions", not errors, errors[:5])

    result["render"] = {
        "timeline": timeline_render,
        "graph": graph_render,
        "fail_line_ms": 3000,
    }
    result["checks"] = chk.checks
    result["total_checks"] = len(chk.checks)
    result["passed"] = sum(1 for c in chk.checks if c["ok"])
    result["console_errors"] = cdp.console_errors
    result["exceptions"] = cdp.exceptions
    result["log_errors"] = cdp.log_errors
    with open(os.path.join(args.out_dir, "views-verification.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print("ALL %d CHECKS PASSED" % len(chk.checks))


if __name__ == "__main__":
    main()
