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


def expected_edges_for_scenario(api, scenario_id):
    tags_by_claim = {c["id"]: {t["id"] for t in c["scenarios"]} for c in api["claims"]}
    out = []
    for edge in api["edges"]["source_method"]:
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
    for edge in api["edges"]["source_method"]:
        ids = [cid for cid in edge["claim_ids"] if cid in wanted]
        if ids:
            out.append({"source": edge["source"], "method": edge["method"], "weight": len(ids)})
    return out


def verify_graph(cdp, chk, base, api, out_dir):
    methods = api["methods"]
    method_by_id = {m["id"]: m for m in methods}
    sources = {s["id"]: s for s in api["sources"]}
    counts = api["meta"]["counts"]
    present_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] > 0]

    navigate(cdp, base + "/graph")
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: method nodes", s["methodCount"] == len(methods) and s["methodIds"] == [m["id"] for m in methods], (s["methodCount"], len(methods)))
    chk.check("graph: source nodes", s["sourceCount"] == len(api["sources"]) and sorted(s["sourceIds"]) == sorted(sources.keys()), (s["sourceCount"], len(api["sources"])))
    expected_edges = {(e["source"], e["method"]): e["weight"] for e in api["edges"]["source_method"]}
    actual_edges = {(e["source"], e["method"]): e["weight"] for e in s["edgeSummary"]}
    chk.check("graph: edges and weights match contract", actual_edges == expected_edges and s["edgeCount"] == len(expected_edges), (s["edgeCount"], len(expected_edges)))
    chk.check("graph: no horizontal overflow", s["overflowX"] <= 1, s["overflowX"])
    bad_res = resource_origin_ok(s["resources"], base)
    chk.check("graph: all requests stay on local server", not bad_res, bad_res[:5])
    chk.check("graph: count subtitle from data", all(x in s["countSub"] for x in ["%d 个方法" % counts["methods"], "%d 个来源" % counts["sources"], "%d 条主张" % counts["claims"], "%d 个临时场景" % len(present_scenarios)]), s["countSub"])

    dot_by_id = {d["id"]: d for d in s["dots"]}
    chk.check("graph: source main labels use clean base_label", all(dot_by_id[sid]["label"] == src["base_label"] for sid, src in sources.items()), [sid for sid, src in sources.items() if dot_by_id[sid]["label"] != src["base_label"]][:5])
    chk.check("graph: disambiguated sources show short title subtitle", all(dot_by_id[sid]["sub"] == (src["short_title"] if src["label_disambiguated"] else "") for sid, src in sources.items()) and all(dot_by_id[src["id"]]["sub"] for src in sources.values() if src["label_disambiguated"]), [sid for sid, src in sources.items() if dot_by_id[sid]["sub"] != (src["short_title"] if src["label_disambiguated"] else "")][:5])
    chk.check("graph: source labels and aria labels unique", len({(d["label"], d["sub"]) for d in s["dots"]}) == len(s["dots"]) and len({d["ariaLabel"] for d in s["dots"]}) == len(s["dots"]) and all(src["label"] in dot_by_id[src["id"]]["ariaLabel"] for src in sources.values()), sorted([d["ariaLabel"] for d in s["dots"]])[:5])
    for id_prefix, clean_label in (("andrew-ng-", "吴恩达"), ("addy-osmani-", "Addy Osmani"), ("claude-dev-", "Claude")):
        same_author = [src for src in sources.values() if src["id"].startswith(id_prefix)]
        chk.check("graph: %s sources share clean main label" % id_prefix.rstrip("-"), bool(same_author) and all(dot_by_id[src["id"]]["label"] == clean_label and src["base_label"] == clean_label and "·" not in dot_by_id[src["id"]]["label"] and "2024" not in dot_by_id[src["id"]]["label"] and "2026" not in dot_by_id[src["id"]]["label"] for src in same_author), [(src["id"], dot_by_id[src["id"]]["label"]) for src in same_author][:4])
    labels_norm = {"".join(m["text"].split()): m["id"] for m in s["methodLabels"]}
    chk.check("graph: method hub labels match contract", all("".join(method_by_id[mid]["label"].split()) in labels_norm for mid in method_by_id), s["methodLabels"])
    radii = {d["id"]: d["r"] for d in s["dots"]}
    max_src = max(api["sources"], key=lambda x: x["claim_count"])
    min_src = min(api["sources"], key=lambda x: x["claim_count"])
    chk.check("graph: node size follows claim count", radii[max_src["id"]] > radii[min_src["id"]] and radii[min_src["id"]] > 0, (radii[max_src["id"]], radii[min_src["id"]]))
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
    connected_edges = sum(1 for e in api["edges"]["source_method"] if e["method"] == method_with_claims["id"])
    chk.check("graph: hover method highlights neighborhood", s["state"]["hovered"] == {"type": "method", "id": method_with_claims["id"]} and s["hotMethods"] == 1 and s["hotSources"] == method_with_claims["source_count"] and s["hotEdges"] == connected_edges, (s["state"]["hovered"], s["hotMethods"], s["hotSources"], s["hotEdges"]))
    chk.check("graph: hover method shows tooltip", s["tooltipVisible"] and method_with_claims["label"] in s["tooltipText"], s["tooltipText"][:80])
    mouse_move(cdp, 5, 5)
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: hover clears away", s["state"]["hovered"] is None and s["hotNodes"] == 0 and not s["tooltipVisible"], (s["state"]["hovered"], s["hotNodes"]))

    # Hover source
    source_with_claims = next(src for src in api["sources"] if src["claim_count"] > 0 and len(src["method_counts"]) > 1)
    hover_el(cdp, js_find(".node-source", "id", source_with_claims["id"]) + ".querySelector('.dot')")
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    n_methods = len(source_with_claims["method_counts"])
    chk.check("graph: hover source highlights neighborhood", s["state"]["hovered"] == {"type": "source", "id": source_with_claims["id"]} and s["hotMethods"] == n_methods and s["hotEdges"] == n_methods and s["hotSources"] == 1, (s["state"]["hovered"], s["hotMethods"], s["hotEdges"], s["hotSources"]))
    chk.check("graph: hover source tooltip", s["tooltipVisible"] and s["tooltipBold"] == source_with_claims["base_label"] and source_with_claims["base_label"] not in s["tooltipSub"] and source_with_claims["label"] not in s["tooltipText"], (s["tooltipBold"], s["tooltipSub"]))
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

    # Click source
    dup_pick = next((src for src in api["sources"] if src["label_disambiguated"] and src["claim_count"] > 0), source_with_claims)
    click_el(cdp, js_find(".node-source", "id", dup_pick["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: click source selects", s["state"]["selected"] == {"type": "source", "id": dup_pick["id"]}, s["state"]["selected"])
    chk.check("graph: source detail title uses clean base label", s["detail"]["title"] == dup_pick["base_label"], s["detail"]["title"])
    chk.check("graph: source detail shows title, org, url", dup_pick["title"] in s["detail"]["text"] and dup_pick["org"] in s["detail"]["text"] and dup_pick["url"] in s["detail"]["text"], s["detail"]["text"][:100])
    chk.check("graph: source detail claims count", len(s["detail"]["claims"]) == dup_pick["claim_count"], (len(s["detail"]["claims"]), dup_pick["claim_count"]))
    s_claims = [c for c in api["claims"] if c["source_id"] == dup_pick["id"]]
    sc = s_claims[0]
    for field in ("quote", "meaning", "applies_when", "limits"):
        chk.check("graph: source detail shows %s" % field, sc[field] in s["detail"]["text"], sc[field][:50])
    click_el(cdp, js_find("[data-clear-selection]"))
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: clear selection restores overview", s["state"]["selected"] is None and s["detail"]["title"] == "从一个节点开始探索", s["detail"]["title"])

    # Author labels stay clean; article short titles distinguish duplicate authors.
    ng_sources = [src for src in api["sources"] if src["id"].startswith("andrew-ng-") and src["claim_count"] > 0]
    chk.check("graph: andrew-ng clean source available", bool(ng_sources), len(ng_sources))
    ng_source = ng_sources[0]
    hover_el(cdp, js_find(".node-source", "id", ng_source["id"]) + ".querySelector('.dot')")
    time.sleep(0.2)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: andrew-ng tooltip shows clean author once", s["tooltipVisible"] and s["tooltipBold"] == "吴恩达" and s["tooltipSub"] == ng_source["org"] and s["tooltipText"].count("吴恩达") == 1 and s["tooltipText"].count("Snowflake") == 1, (s["tooltipBold"], s["tooltipSub"]))
    mouse_move(cdp, 5, 5)
    time.sleep(0.15)
    click_el(cdp, js_find(".node-source", "id", ng_source["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: andrew-ng source detail title is clean author", s["detail"]["title"] == "吴恩达" and "2024" not in s["detail"]["title"] and "2026" not in s["detail"]["title"], s["detail"]["title"])
    chk.check("graph: andrew-ng claim cards use clean source name", len(s["detail"]["claims"]) == ng_source["claim_count"] and all("吴恩达" in c and "2024-06" not in c and "2026-06" not in c for c in s["detail"]["claims"]), [c[:50] for c in s["detail"]["claims"][:2]])
    click_el(cdp, js_find("[data-clear-selection]"))
    time.sleep(0.2)
    box = element_box(cdp, "document.getElementById('search')", scroll=False)
    click(cdp, box["x"], box["y"])
    type_text(cdp, ng_source["base_label"])
    time.sleep(0.25)
    hot_sources = cdp.evaluate("Array.from(document.querySelectorAll('.node-source:not(.faded)')).map(function(n){return n.dataset.id;})")
    chk.check("graph: search matches clean base label", all(src["id"] in hot_sources for src in ng_sources) and ng_source["id"] in hot_sources, hot_sources[:5])
    press_escape(cdp)
    time.sleep(0.2)
    box = element_box(cdp, "document.getElementById('search')", scroll=False)
    click(cdp, box["x"], box["y"])
    type_text(cdp, ng_source["short_title"])
    time.sleep(0.25)
    hot_sources = cdp.evaluate("Array.from(document.querySelectorAll('.node-source:not(.faded)')).map(function(n){return n.dataset.id;})")
    chk.check("graph: search matches short title", ng_source["id"] in hot_sources, hot_sources[:5])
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
        expected_fills = {sid: expected_color(dim, src["dominant_scenario"] if dim == "scenario" else src[dim]) for sid, src in sources.items()}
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
    type_text(cdp, dup_pick["id"])
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    hot_sources = cdp.evaluate("Array.from(document.querySelectorAll('.node-source:not(.faded)')).map(function(n){return n.dataset.id;})")
    chk.check("graph: search matches expected node", dup_pick["id"] in hot_sources and s["fadedNodes"] > 0 and s["searchCount"].startswith("匹配"), (hot_sources[:5], s["searchCount"]))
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
    single_sources = {c["source_id"] for c in single_claims}
    single_methods = {c["method_id"] for c in single_claims}
    click_el(cdp, js_find("[data-group-filter]", "groupFilter", single_group["value"]))
    time.sleep(0.3)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    actual = edge_map(s["edgeSummary"])
    matched = edge_map(single_edges)
    chk.check("graph: single group keeps matching edges and weights", actual == matched and s["edgeCount"] == len(single_edges), (s["edgeCount"], len(single_edges)))
    chk.check("graph: single group state and chip", s["state"]["groups"] == [single_group["value"]] and [c["id"] for c in s["groupChips"] if c["active"]] == [single_group["value"]] and all(c["pressed"] == "true" for c in s["groupChips"] if c["id"] == single_group["value"]), (s["state"]["groups"], [(c["id"], c["active"], c["pressed"]) for c in s["groupChips"]]))
    expected_faded_sources = {sid for sid in sources if sid not in single_sources}
    chk.check("graph: single group fades non-group sources", set(s["fadedSourceIds"]) == expected_faded_sources and all(sid not in s["fadedSourceIds"] for sid in single_sources) and not any(sid in s["fadedSourceIds"] for sid, src in sources.items() if src["group"] == single_group["value"] and src["claim_count"] > 0), (len(s["fadedSourceIds"]), len(expected_faded_sources)))
    expected_faded_methods = {m["id"] for m in methods if m["id"] not in single_methods}
    chk.check("graph: single group fades methods without matching claims", set(s["fadedMethodIds"]) == expected_faded_methods, (len(s["fadedMethodIds"]), len(expected_faded_methods)))
    chk.check("graph: single group filter banner", s["filterBannerVisible"] and "来源分组" in s["filterBannerText"] and single_group["label"] in s["filterBannerText"] and str(len(single_edges)) in s["filterBannerText"] and ("%d 个来源" % len(single_sources)) in s["filterBannerText"] and ("%d 条主张" % len(single_claims)) in s["filterBannerText"], s["filterBannerText"][:140])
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
    outside_source = next(src for src in api["sources"] if src["group"] != single_group["value"] and src["claim_count"] > 0)
    click_el(cdp, js_find(".node-source", "id", outside_source["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("graph: source outside group shows filtered empty message", s["detail"]["title"] == outside_source["base_label"] and len(s["detail"]["claims"]) == 0 and "当前筛选下暂无命中的主张" in s["detail"]["text"], (s["detail"]["title"], len(s["detail"]["claims"])))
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


def verify_extra(cdp, chk, extra_base, api, out_dir):
    methods = api["methods"]
    sources = {s["id"]: s for s in api["sources"]}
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
    chk.check("extra graph: renders all method and source nodes", s["methodCount"] == len(methods) and s["sourceCount"] == len(sources), (s["methodCount"], s["sourceCount"]))
    chk.check("extra graph: new method node present", extra_method["id"] in s["methodIds"], s["methodIds"])
    labels_norm = {"".join(m["text"].split()): m["id"] for m in s["methodLabels"]}
    chk.check("extra graph: new method label rendered", "".join(extra_method["label"].split()) in labels_norm, s["methodLabels"])
    extra_source_ids = [sid for sid in sources if sid.startswith("extra-verification")]
    chk.check("extra graph: new source node present", all(sid in s["sourceIds"] for sid in extra_source_ids), (extra_source_ids, s["sourceIds"][:5]))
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
    counts = api["meta"]["counts"]
    present_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] > 0]
    absent_scenarios = [sc for sc in api["scenarios"] if sc["claim_count"] == 0]
    zero_method = next(m for m in methods if m["claim_count"] == 0)
    zero_source = next(s for s in sources.values() if s["claim_count"] == 0)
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
    expected_edges = {(e["source"], e["method"]): e["weight"] for e in api["edges"]["source_method"]}
    actual_edges = {(e["source"], e["method"]): e["weight"] for e in s["edgeSummary"]}
    chk.check("edge graph: node and edge counts", s["methodCount"] == len(methods) and s["sourceCount"] == len(sources) and actual_edges == expected_edges, (s["methodCount"], s["sourceCount"], s["edgeCount"]))
    chk.check("edge graph: zero-claim nodes marked", cdp.evaluate(
        "(function(){var m=Array.from(document.querySelectorAll('.node-method')).find(function(n){return n.dataset.id===%s;});"
        "var src=Array.from(document.querySelectorAll('.node-source')).find(function(n){return n.dataset.id===%s;});"
        "return !!(m && m.classList.contains('zero-claim') && src && src.classList.contains('zero-claim'));})()"
        % (json.dumps(zero_method["id"]), json.dumps(zero_source["id"]))
    ), zero_method["id"])
    chk.check("edge graph: zero-claim node smaller than claimed", dot_by_id[zero_source["id"]]["r"] < min(d["r"] for sid, d in dot_by_id.items() if sid != zero_source["id"]), (dot_by_id[zero_source["id"]]["r"], [d["r"] for d in s["dots"]]))
    edge_dupes = [src for src in api["sources"] if src["label_disambiguated"]]
    chk.check("edge graph: duplicate names disambiguated with short title", bool(edge_dupes) and len({dot_by_id[src["id"]]["label"] for src in edge_dupes}) == 1 and len({dot_by_id[src["id"]]["sub"] for src in edge_dupes}) == len(edge_dupes) and all(dot_by_id[src["id"]]["label"] == src["base_label"] and dot_by_id[src["id"]]["sub"] == src["short_title"] and src["label"] == f"{src['base_label']} · {src['short_title']}" for src in edge_dupes) and len({(d["label"], d["sub"]) for d in s["dots"]}) == len(s["dots"]) and len({d["ariaLabel"] for d in s["dots"]}) == len(s["dots"]), [(d["label"], d["sub"]) for d in s["dots"]])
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
    expected_fills = {sid: exp_scenario(src["dominant_scenario"]) for sid, src in sources.items()}
    chk.check("edge graph[scenario]: untagged and zero-claim sources use neutral color", fills == expected_fills and fills[zero_source["id"]] == palette["neutral"], fills)

    # Click zero-claim method, zero-claim source, untagged source
    click_el(cdp, js_find(".node-method", "id", zero_method["id"]))
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph: zero-claim method detail", s["detail"]["title"] == zero_method["label"] and len(s["detail"]["claims"]) == 0 and "暂无主张" in s["detail"]["text"], (s["detail"]["title"], len(s["detail"]["claims"])))
    click_el(cdp, js_find(".node-source", "id", zero_source["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph: zero-claim source detail", s["detail"]["title"] == zero_source["base_label"] and len(s["detail"]["claims"]) == 0 and "暂无主张" in s["detail"]["text"], (s["detail"]["title"], len(s["detail"]["claims"])))
    untagged_source = next(src for src in api["sources"] if src["dominant_scenario"] is None and src["claim_count"] > 0)
    click_el(cdp, js_find(".node-source", "id", untagged_source["id"]) + ".querySelector('.dot')")
    time.sleep(0.25)
    s = cdp.evaluate(GRAPH_SNAPSHOT_JS)
    chk.check("edge graph: untagged claim shows 未标记场景 chip", s["detail"]["title"] == untagged_source["base_label"] and len(s["detail"]["claims"]) == 1 and "未标记场景" in s["detail"]["text"], s["detail"]["text"][:100])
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
