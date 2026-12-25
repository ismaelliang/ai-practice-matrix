/* Knowledge-graph view: method hubs in an inner ring, sources on an outer
   ellipse, source-method edges weighted by claim count. All labels, counts,
   colors and scenario rules come from /api/matrix.json. */
(function () {
  'use strict';

  var MV = window.MatrixViews;

  var DATA = null;
  var IDX = null;
  var LAYOUT = null;
  var PRESENT = [];
  var SOURCE_RANK = new Map();
  var METHOD_RANK = new Map();
  var GROUP_RANK = new Map();
  var FILTER_CACHE = new Map();
  var BASE_MODEL = null;
  var NODES = null;

  var COMPACT_MAX_WIDTH = 980;
  var MAX_K = 2.2;
  var LABEL_ZOOM_K = 1.35;
  var SHEET_TOP_GAP = 6;

  var state = {
    dim: 'group',
    query: '',
    selected: null,
    filter: null,
    groups: [],
    hovered: null,
    matches: null,
    overlay: null,
    mode: 'desktop',
    camera: { k: 1, x: 0, y: 0 },
    fitK: 1,
    labelsShown: 0,
    sheetDetent: 'expanded'
  };
  window.__graphState = state;

  var compactQuery = window.matchMedia ? window.matchMedia('(max-width: ' + COMPACT_MAX_WIDTH + 'px)') : null;
  var resizeObserver = null;
  var resizeRaf = null;
  var cameraAnim = null;
  var sheetAnim = null;
  var sheetDrag = null;
  var gesture = null;
  var pointers = new Map();

  function isCompact() {
    if (compactQuery) return compactQuery.matches;
    return window.innerWidth <= COMPACT_MAX_WIDTH;
  }

  function prefersReducedMotion() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function $(id) {
    return document.getElementById(id);
  }

  function esc(value) {
    return MV.esc(value);
  }

  function num(value) {
    return (Math.round(value * 10) / 10).toFixed(1);
  }

  function clamp(value, lo, hi) {
    return Math.max(lo, Math.min(hi, value));
  }

  function rankOf(map, key) {
    return map.has(key) ? map.get(key) : 9999;
  }

  /* ---------- Layout (pure and deterministic) ---------- */

  function textWidth(text, size) {
    var str = String(text == null ? '' : text);
    var width = 0;
    for (var i = 0; i < str.length; i++) {
      var code = str.codePointAt(i);
      if (code > 0xffff) i++;
      if (code > 0x2e80) width += size;
      else if (code === 32) width += size * 0.3;
      else if (code === 0xb7) width += size * 0.45;
      else width += size * 0.59;
    }
    return width;
  }

  function wrapLabel(text, size, maxWidth) {
    var str = String(text == null ? '' : text);
    if (textWidth(str, size) <= maxWidth) return [str];
    var chars = Array.from(str);
    if (chars.length < 2) return [str];
    var best = null;
    for (var i = 1; i < chars.length; i++) {
      var left = chars.slice(0, i).join('');
      var right = chars.slice(i).join('');
      var wl = textWidth(left, size);
      var wr = textWidth(right, size);
      var score = Math.max(wl, wr);
      var prev = chars[i - 1];
      var cur = chars[i];
      if (/[A-Za-z0-9]/.test(prev) && /[A-Za-z0-9]/.test(cur)) score += size * 1.2;
      if (cur === '，' || cur === '。' || cur === '、' || cur === '）' || cur === '；' || cur === '：') score += size * 0.8;
      if (prev === '，' || prev === '。' || prev === '、' || prev === '；' || prev === '：') score -= size * 1.4;
      if (cur === ' ' || prev === ' ') score -= size * 0.1;
      if (!best || score < best.score) {
        var lines = [left.replace(/\s+$/, ''), right.replace(/^\s+/, '')];
        if (lines[0] && lines[1]) best = { lines: lines, score: score };
      }
    }
    return best ? best.lines : [str];
  }

  function nodeRadius(claimCount) {
    return 5 + Math.sqrt(Math.max(0, claimCount || 0)) * 2;
  }

  function labelBox(item, cx) {
    var lh = item.lh || 9;
    if (item.x < cx) {
      return { x1: item.x - item.r - 7 - item.lw, x2: item.x - item.r - 7, y1: item.y - lh, y2: item.y + lh, side: -1 };
    }
    return { x1: item.x + item.r + 7, x2: item.x + item.r + 7 + item.lw, y1: item.y - lh, y2: item.y + lh, side: 1 };
  }

  function itemYMin(item, pad) {
    return pad + Math.max(item.r, item.lh || 9);
  }

  function itemYMax(item, height, pad) {
    return height - pad - Math.max(item.r, item.lh || 9);
  }

  function relaxSources(items, methods, cx, cy, width, height, pad) {
    var count = items.length;
    if (!count) return;
    var iterations = Math.min(720, 260 + count * 8);
    var hubs = methods.map(function (m) {
      return { x1: m.x - m.w / 2, x2: m.x + m.w / 2, y1: m.y - m.h / 2, y2: m.y + m.h / 2 };
    });
    for (var iter = 0; iter < iterations; iter++) {
      var i, j, p, q;
      for (i = 0; i < count; i++) {
        p = items[i];
        p.x += (p.tx - p.x) * 0.014;
        p.y += (p.ty - p.y) * 0.014;
      }
      for (i = 0; i < count; i++) {
        p = items[i];
        for (j = i + 1; j < count; j++) {
          q = items[j];
          var dx = p.x - q.x;
          var dy = p.y - q.y;
          var minD = p.r + q.r + 16;
          var d2 = dx * dx + dy * dy;
          if (d2 < minD * minD && d2 > 0.0001) {
            var d = Math.sqrt(d2);
            var push = (minD - d) / d * 0.24;
            p.x += dx * push;
            p.y += dy * push;
            q.x -= dx * push;
            q.y -= dy * push;
          }
        }
      }
      for (i = 0; i < count; i++) {
        p = items[i];
        var pb = labelBox(p, cx);
        for (j = 0; j < count; j++) {
          if (i === j) continue;
          q = items[j];
          var qb = labelBox(q, cx);
          if (pb.side === qb.side) {
            var ox = Math.min(pb.x2, qb.x2) - Math.max(pb.x1, qb.x1);
            if (ox > 0) {
              var oy = Math.min(pb.y2, qb.y2) - Math.max(pb.y1, qb.y1);
              if (oy > 0) {
                var dir = p.y - q.y;
                if (Math.abs(dir) < 0.01) dir = i < j ? -1 : 1;
                p.y += (dir > 0 ? 1 : -1) * Math.min(oy * 0.18, 4.5);
                pb = labelBox(p, cx);
              }
            }
          }
          var lox = Math.min(pb.x2, q.x + q.r + 2) - Math.max(pb.x1, q.x - q.r - 2);
          if (lox > 0) {
            var loy = Math.min(pb.y2, q.y + q.r + 2) - Math.max(pb.y1, q.y - q.r - 2);
            if (loy > 0) {
              var ldir = p.y - q.y;
              if (Math.abs(ldir) < 0.01) ldir = i < j ? -1 : 1;
              p.y += (ldir > 0 ? 1 : -1) * Math.min(loy * 0.2, 3.5);
              pb = labelBox(p, cx);
            }
          }
        }
        for (j = 0; j < hubs.length; j++) {
          var hb = hubs[j];
          var expand = p.r + 10;
          if (p.x > hb.x1 - expand && p.x < hb.x2 + expand && p.y > hb.y1 - expand && p.y < hb.y2 + expand) {
            var overL = p.x - (hb.x1 - expand);
            var overR = (hb.x2 + expand) - p.x;
            var overT = p.y - (hb.y1 - expand);
            var overB = (hb.y2 + expand) - p.y;
            var minOver = Math.min(overL, overR, overT, overB);
            if (minOver === overL) p.x -= overL * 0.5;
            else if (minOver === overR) p.x += overR * 0.5;
            else if (minOver === overT) p.y -= overT * 0.5;
            else p.y += overB * 0.5;
          }
          var hx = Math.min(pb.x2, hb.x2 + 4) - Math.max(pb.x1, hb.x1 - 4);
          if (hx > 0) {
            var hy = Math.min(pb.y2, hb.y2 + 4) - Math.max(pb.y1, hb.y1 - 4);
            if (hy > 0) {
              var hdir = p.y - (hb.y1 + hb.y2) / 2;
              if (Math.abs(hdir) < 0.01) hdir = p.y < cy ? -1 : 1;
              p.y += (hdir > 0 ? 1 : -1) * Math.min(hy * 0.3, 4);
            }
          }
        }
        if (p.x < cx) p.x = clamp(p.x, pad + p.r + 7 + p.lw, cx - 6);
        else p.x = clamp(p.x, cx + 6, width - pad - p.r - 7 - p.lw);
        p.y = clamp(p.y, itemYMin(p, pad), itemYMax(p, height, pad));
      }
    }
  }

  function settleLabels(items, methods, cx, width, height, pad) {
    var count = items.length;
    if (!count) return;
    var hubs = methods.map(function (m) {
      return { x1: m.x - m.w / 2 - 4, x2: m.x + m.w / 2 + 4, y1: m.y - m.h / 2 - 4, y2: m.y + m.h / 2 + 4 };
    });
    for (var pass = 0; pass < 200; pass++) {
      var moved = false;
      var i, j, k, p, q, pb, qb;
      for (i = 0; i < count; i++) {
        p = items[i];
        var minY = itemYMin(p, pad);
        var maxY = itemYMax(p, height, pad);
        for (j = 0; j < count; j++) {
          if (i === j) continue;
          q = items[j];
          pb = labelBox(p, cx);
          qb = labelBox(q, cx);
          if (pb.side === qb.side) {
            var ox = Math.min(pb.x2, qb.x2) - Math.max(pb.x1, qb.x1);
            if (ox > -1) {
              var dy = p.y - q.y;
              var need = Math.max(24, (p.lh || 9) + (q.lh || 9) + 4);
              if (Math.abs(dy) < need) {
                var gap = need - Math.abs(dy);
                if (dy <= 0) {
                  var capUp = p.y - minY;
                  var capDown = itemYMax(q, height, pad) - q.y;
                  var up = Math.min(gap / 2, capUp);
                  var down = Math.min(gap - up, capDown);
                  up += Math.min(gap - up - down, capUp - up);
                  p.y -= up;
                  q.y += down;
                  if (up + down > 0.01) moved = true;
                } else {
                  var capDownP = maxY - p.y;
                  var capUpQ = q.y - itemYMin(q, pad);
                  var downP = Math.min(gap / 2, capDownP);
                  var upQ = Math.min(gap - downP, capUpQ);
                  downP += Math.min(gap - downP - upQ, capDownP - downP);
                  p.y += downP;
                  q.y -= upQ;
                  if (downP + upQ > 0.01) moved = true;
                }
              }
            }
          }
          pb = labelBox(p, cx);
          var lox = Math.min(pb.x2, q.x + q.r + 2) - Math.max(pb.x1, q.x - q.r - 2);
          if (lox > 0) {
            if (q.x >= cx) {
              var qMaxX = width - pad - q.r - 7 - q.lw;
              var needRight = (pb.x2 + 2) - (q.x - q.r);
              if (needRight > 0 && qMaxX > q.x) {
                q.x = Math.min(qMaxX, q.x + needRight);
                moved = true;
              }
            } else {
              var qMinX = pad + q.r + 7 + q.lw;
              var needLeft = (q.x + q.r) - (pb.x1 - 2);
              if (needLeft > 0 && qMinX < q.x) {
                q.x = Math.max(qMinX, q.x - needLeft);
                moved = true;
              }
            }
            var stillOverlap = Math.min(pb.x2, q.x + q.r + 2) - Math.max(pb.x1, q.x - q.r - 2);
            if (stillOverlap > 0) {
              var ny1 = q.y - q.r - 2;
              var ny2 = q.y + q.r + 2;
              if (pb.y2 > ny1 && pb.y1 < ny2) {
                var above = ny1 - 10;
                var below = ny2 + 10;
                var canAbove = above >= minY;
                var canBelow = below <= maxY;
                var target = null;
                if (canAbove && canBelow) target = Math.abs(p.y - above) <= Math.abs(p.y - below) ? above : below;
                else if (canAbove) target = above;
                else if (canBelow) target = below;
                if (target !== null && Math.abs(target - p.y) > 0.01) {
                  p.y = target;
                  moved = true;
                }
              }
            }
          }
          pb = labelBox(p, cx);
          for (k = 0; k < hubs.length; k++) {
            var hb = hubs[k];
            var hx = Math.min(pb.x2, hb.x2) - Math.max(pb.x1, hb.x1);
            if (hx > 0) {
              var hy = Math.min(pb.y2, hb.y2) - Math.max(pb.y1, hb.y1);
              if (hy > 0) {
                var hubAbove = hb.y1 - (p.lh || 9) - 1;
                var hubBelow = hb.y2 + (p.lh || 9) + 1;
                if (hubAbove >= minY) { p.y = hubAbove; moved = true; }
                else if (hubBelow <= maxY) { p.y = hubBelow; moved = true; }
                pb = labelBox(p, cx);
              }
            }
          }
        }
        p.y = clamp(p.y, minY, maxY);
      }
      if (!moved) break;
    }
  }

  /* ---------- Compact (phone) layout ---------- */

  var COMPACT_LAYOUT = {
    width: 420,
    height: 660,
    rxM: 100,
    ryM: 250,
    rxS: 184,
    ryS: 304,
    pad: 8,
    titleSize: 12,
    metaSize: 9.5,
    titleMaxWidth: 100,
    titleMaxLines: 3,
    labelSize: 12.5,
    subSize: 10
  };

  function tokenizeLabel(str) {
    var chars = Array.from(str);
    var tokens = [];
    var i = 0;
    while (i < chars.length) {
      var ch = chars[i];
      if (/[A-Za-z0-9]/.test(ch)) {
        var j = i;
        while (j < chars.length && /[A-Za-z0-9]/.test(chars[j])) j++;
        tokens.push(chars.slice(i, j).join(''));
        i = j;
      } else {
        tokens.push(ch);
        i++;
      }
    }
    return tokens;
  }

  // Balanced 2-3 line wrap for narrow method pills. ASCII words stay whole.
  function wrapCompactLabel(text, size, maxWidth, maxLines) {
    var str = String(text == null ? '' : text).trim();
    if (textWidth(str, size) <= maxWidth) return [str];
    var tokens = tokenizeLabel(str);
    var n = tokens.length;
    if (n < 2) return [str];
    function lineText(a, b) {
      return tokens.slice(a, b).join('').trim();
    }
    var punctAfter = '，。、）；：';
    var punctBefore = ' ，。、；：';
    var prev = new Array(n + 1);
    prev[0] = { maxW: 0, penalty: 0, cuts: [] };
    var results = [];
    for (var l = 1; l <= maxLines; l++) {
      var cur = new Array(n + 1);
      for (var i = 1; i <= n; i++) {
        for (var j = 0; j < i; j++) {
          if (!prev[j]) continue;
          var line = lineText(j, i);
          if (!line) continue;
          var w = textWidth(line, size);
          var pen = 0;
          if (j > 0) {
            var prevCh = tokens[j - 1].slice(-1);
            var curCh = tokens[j].charAt(0);
            if (punctAfter.indexOf(prevCh) !== -1) pen -= size * 1.4;
            if (punctBefore.indexOf(curCh) !== -1) pen += size * 0.8;
            if (curCh === ' ') pen -= size * 0.1;
          }
          var maxW = Math.max(prev[j].maxW, w);
          var penalty = prev[j].penalty + pen;
          var cand = { maxW: maxW, penalty: penalty, cuts: prev[j].cuts.concat([{ j: j, i: i }]) };
          var best = cur[i];
          if (!best || maxW < best.maxW - 0.01 || (Math.abs(maxW - best.maxW) <= 0.01 && penalty < best.penalty)) {
            cur[i] = cand;
          }
        }
      }
      prev = cur;
      if (cur[n]) {
        results.push({
          lines: cur[n].cuts.map(function (cut) { return lineText(cut.j, cut.i); }).filter(Boolean),
          maxW: cur[n].maxW
        });
      }
    }
    for (var r = 0; r < results.length; r++) {
      if (results[r].maxW <= maxWidth + 0.01) return results[r].lines;
    }
    return results.length ? results[results.length - 1].lines : [str];
  }

  // Slide hubs around the inner ellipse until no two pills overlap. Deterministic.
  function relaxHubAngles(angles, specs, rxM, ryM, cx, cy) {
    var n = angles.length;
    if (n <= 1) return;
    function pos(i) {
      return { x: cx + rxM * Math.cos(angles[i]), y: cy + ryM * Math.sin(angles[i]) };
    }
    function overlap(i, j, gap) {
      var p = pos(i);
      var q = pos(j);
      var ox = (specs[i].w + specs[j].w) / 2 + gap - Math.abs(p.x - q.x);
      var oy = (specs[i].h + specs[j].h) / 2 + gap - Math.abs(p.y - q.y);
      return { ox: ox, oy: oy, hit: ox > 0 && oy > 0 };
    }
    var maxAxis = Math.max(rxM, ryM);
    for (var iter = 0; iter < 3000; iter++) {
      var i, j;
      if (iter % 10 === 0) {
        for (i = 0; i < n; i++) {
          var prevA = i === 0 ? angles[n - 1] - Math.PI * 2 : angles[i - 1];
          var nextA = i === n - 1 ? angles[0] + Math.PI * 2 : angles[i + 1];
          angles[i] += ((prevA + nextA) / 2 - angles[i]) * 0.04;
        }
      }
      for (i = 0; i < n; i++) {
        for (j = i + 1; j < n; j++) {
          var dIdx = Math.min(j - i, n - (j - i));
          if (dIdx > 2) continue;
          var o = overlap(i, j, 8);
          if (!o.hit) continue;
          var push = Math.min(o.ox, o.oy) / maxAxis * 0.35 + 0.0008;
          if (i === 0 && j === n - 1) {
            angles[0] += push;
            angles[n - 1] -= push;
          } else {
            angles[i] -= push;
            angles[j] += push;
          }
        }
      }
    }
  }

  function computeCompactLayout(data) {
    var methods = (data && data.methods) || [];
    var sources = (data && data.graph && data.graph.sources) || (data && data.sources) || [];
    var W = COMPACT_LAYOUT.width;
    var H = COMPACT_LAYOUT.height;
    var cx = W / 2;
    var cy = H / 2;
    var rxM = COMPACT_LAYOUT.rxM;
    var ryM = COMPACT_LAYOUT.ryM;
    var rxS = COMPACT_LAYOUT.rxS;
    var ryS = COMPACT_LAYOUT.ryS;
    var pad = COMPACT_LAYOUT.pad;

    var specs = methods.map(function (m) {
      var lines = wrapCompactLabel(m.label || m.id || '', COMPACT_LAYOUT.titleSize, COMPACT_LAYOUT.titleMaxWidth, COMPACT_LAYOUT.titleMaxLines);
      var metaNormal = (m.source_count || 0) + ' 来源 · ' + (m.claim_count || 0) + ' 主张';
      var metaFiltered = '筛选命中 ' + (m.claim_count || 0) + ' 条';
      var maxLine = Math.max(
        textWidth(metaNormal, COMPACT_LAYOUT.metaSize),
        textWidth(metaFiltered, COMPACT_LAYOUT.metaSize),
        textWidth('筛选下无命中', COMPACT_LAYOUT.metaSize)
      );
      lines.forEach(function (line) {
        maxLine = Math.max(maxLine, textWidth(line, COMPACT_LAYOUT.titleSize));
      });
      return {
        lines: lines,
        w: Math.max(84, Math.ceil(maxLine + 12)),
        h: lines.length * 14 + 20
      };
    });

    var angles = [];
    if (methods.length) {
      var start = Math.PI / 2;
      for (var i = 0; i < methods.length; i++) {
        angles.push(start + i * 2 * Math.PI / methods.length);
      }
      if (methods.length > 1) relaxHubAngles(angles, specs, rxM, ryM, cx, cy);
    }

    var methodLayouts = methods.map(function (m, i) {
      return {
        id: m.id,
        x: cx + rxM * Math.cos(angles[i]),
        y: cy + ryM * Math.sin(angles[i]),
        w: specs[i].w,
        h: specs[i].h,
        lines: specs[i].lines
      };
    });

    var labelSpecs = sources.map(function (s) {
      var main = s.base_label || s.label || s.id || '';
      var sub = s.label_disambiguated && s.short_title ? s.short_title : '';
      var lw = Math.max(textWidth(main, COMPACT_LAYOUT.labelSize), sub ? textWidth(sub, COMPACT_LAYOUT.subSize) : 0);
      return { main: main, sub: sub, lw: lw, lh: sub ? 17 : 12 };
    });

    var targets = sources.map(function (s) {
      var vx = 0;
      var vy = 0;
      var total = 0;
      var counts = s.method_counts || {};
      methods.forEach(function (m, i) {
        var weight = counts[m.id] || 0;
        if (weight > 0 && angles.length) {
          vx += Math.cos(angles[i]) * weight;
          vy += Math.sin(angles[i]) * weight;
          total += weight;
        }
      });
      if (total === 0 || Math.hypot(vx, vy) < 0.16 * total) return null;
      return Math.atan2(vy, vx);
    });

    var broad = [];
    targets.forEach(function (target, index) {
      if (target === null) broad.push(index);
    });
    var broadStep = broad.length ? (2 * Math.PI / broad.length) : 0;
    broad.forEach(function (index, i) {
      targets[index] = -Math.PI / 2 + (26 * Math.PI / 180) + i * broadStep;
    });

    var jitters = [0, 14, -14, 26, -24, 8, -8, 20, -20, 31, -31, 16];
    var items = sources.map(function (s, index) {
      var angle = targets[index] || 0;
      var jitter = jitters[index % jitters.length];
      var tx = cx + (rxS + jitter) * Math.cos(angle);
      var ty = cy + (ryS + jitter * 0.75) * Math.sin(angle);
      var meta = labelSpecs[index];
      var r = nodeRadius(s.claim_count);
      return {
        id: s.id,
        label: meta.main,
        sub: meta.sub,
        x: tx,
        y: ty,
        tx: tx,
        ty: ty,
        r: r,
        lw: meta.lw,
        lh: meta.lh
      };
    });

    if (items.length) {
      var hubBoxes = methodLayouts.map(function (m) {
        return { x1: m.x - m.w / 2 - 6, x2: m.x + m.w / 2 + 6, y1: m.y - m.h / 2 - 6, y2: m.y + m.h / 2 + 6 };
      });
      for (var iter = 0; iter < 800; iter++) {
        var any = false;
        var a, b;
        for (a = 0; a < items.length; a++) {
          var p0 = items[a];
          p0.x += (p0.tx - p0.x) * 0.02;
          p0.y += (p0.ty - p0.y) * 0.02;
        }
        for (a = 0; a < items.length; a++) {
          var p = items[a];
          for (b = a + 1; b < items.length; b++) {
            var q = items[b];
            var dx = p.x - q.x;
            var dy = p.y - q.y;
            var minD = p.r + q.r + 14;
            var d2 = dx * dx + dy * dy;
            if (d2 < minD * minD && d2 > 0.0001) {
              var d = Math.sqrt(d2);
              var push = (minD - d) / d * 0.22;
              p.x += dx * push;
              p.y += dy * push;
              q.x -= dx * push;
              q.y -= dy * push;
              any = true;
            }
          }
        }
        for (a = 0; a < items.length; a++) {
          var pp = items[a];
          for (b = 0; b < hubBoxes.length; b++) {
            var hb = hubBoxes[b];
            if (pp.x > hb.x1 - pp.r && pp.x < hb.x2 + pp.r && pp.y > hb.y1 - pp.r && pp.y < hb.y2 + pp.r) {
              var overL = pp.x - (hb.x1 - pp.r);
              var overR = (hb.x2 + pp.r) - pp.x;
              var overT = pp.y - (hb.y1 - pp.r);
              var overB = (hb.y2 + pp.r) - pp.y;
              var edge = Math.min(overL, overR, overT, overB);
              if (edge === overL) pp.x -= overL * 0.4;
              else if (edge === overR) pp.x += overR * 0.4;
              else if (edge === overT) pp.y -= overT * 0.4;
              else pp.y += overB * 0.4;
              any = true;
            }
          }
          pp.x = clamp(pp.x, pad + pp.r, W - pad - pp.r);
          pp.y = clamp(pp.y, pad + pp.r, H - pad - pp.r);
        }
        if (!any && iter > 100) break;
      }
    }

    var sourceLayouts = items.map(function (item) {
      // Labels sit inward from the outer ring so they stay inside the viewBox.
      var left = item.x < cx;
      return {
        id: item.id,
        x: item.x,
        y: item.y,
        r: item.r,
        lw: item.lw,
        lh: item.lh,
        label: item.label,
        sub: item.sub,
        lx: left ? item.x + item.r + 6 : item.x - item.r - 6,
        anchor: left ? 'start' : 'end'
      };
    });

    var methodMap = new Map();
    methodLayouts.forEach(function (item) { methodMap.set(item.id, item); });
    var sourceMap = new Map();
    sourceLayouts.forEach(function (item) { sourceMap.set(item.id, item); });

    return {
      width: W,
      height: H,
      cx: cx,
      cy: cy,
      rxM: rxM,
      ryM: ryM,
      rxS: rxS,
      ryS: ryS,
      methods: methodLayouts,
      sources: sourceLayouts,
      methodMap: methodMap,
      sourceMap: sourceMap,
      compact: true
    };
  }

  function computeLayout(data, options) {
    if (options && options.compact) return computeCompactLayout(data);
    var methods = (data && data.methods) || [];
    var sources = (data && data.graph && data.graph.sources) || (data && data.sources) || [];
    var methodCount = methods.length;
    var sourceCount = sources.length;
    var pad = 24;

    var hubSpecs = methods.map(function (m) {
      var lines = wrapLabel(m.label || m.id || '', 12, 120);
      var metaSample = (m.source_count || 0) + ' 来源 · ' + (m.claim_count || 0) + ' 主张';
      var maxLineWidth = textWidth(metaSample, 9.5);
      lines.forEach(function (line) {
        maxLineWidth = Math.max(maxLineWidth, textWidth(line, 12));
      });
      return {
        lines: lines,
        w: Math.max(96, Math.ceil(maxLineWidth + 30)),
        h: lines.length > 1 ? 62 : 46
      };
    });

    var maxHubW = 110;
    var maxHubH = 46;
    hubSpecs.forEach(function (spec) {
      maxHubW = Math.max(maxHubW, spec.w);
      maxHubH = Math.max(maxHubH, spec.h);
    });

    var ringR = methodCount > 0 ? Math.max(140, (methodCount * (maxHubW + 26)) / (2 * Math.PI)) : 0;
    var rxM = methodCount > 0 ? Math.max(160, ringR * 1.18) : 0;
    var ryM = methodCount > 0 ? Math.max(120, ringR * 0.92) : 0;

    var maxR = 5;
    var maxLabelW = 0;
    var labelSpecs = sources.map(function (s) {
      var main = s.base_label || s.label || s.id || '';
      var sub = s.label_disambiguated && s.short_title ? s.short_title : '';
      var lw = Math.max(textWidth(main, 11.5), sub ? textWidth(sub, 9) : 0);
      maxLabelW = Math.max(maxLabelW, lw);
      return { main: main, sub: sub, lw: lw, lh: sub ? 13 : 9 };
    });
    var radii = sources.map(function (s) {
      var r = nodeRadius(s.claim_count);
      maxR = Math.max(maxR, r);
      return r;
    });

    var rxS = 0;
    var ryS = 0;
    if (sourceCount > 0) {
      var rxBase = methodCount > 0 ? rxM + 145 : 260;
      var ryBase = methodCount > 0 ? ryM + 205 : 240;
      var minRFromM = sourceCount > 1 ? (sourceCount * (2 * maxR + 18)) / (2 * Math.PI) : 0;
      var minRyFromLabels = sourceCount * 6.5;
      rxS = Math.max(rxBase, minRFromM * 1.15);
      ryS = Math.max(ryBase, minRFromM, minRyFromLabels);
    }

    var halfW = pad + maxHubW / 2 + 20;
    var halfH = pad + maxHubH / 2 + 20;
    if (methodCount > 0) {
      halfW = Math.max(halfW, rxM + maxHubW / 2 + 24);
      halfH = Math.max(halfH, ryM + maxHubH / 2 + 24);
    }
    if (sourceCount > 0) {
      halfW = Math.max(halfW, rxS + maxR + 7 + maxLabelW + pad);
      halfH = Math.max(halfH, ryS + maxR + 28);
    }
    if (methodCount === 0 && sourceCount === 0) {
      halfW = 400;
      halfH = 300;
    }

    var width = Math.ceil(halfW * 2);
    var height = Math.ceil(halfH * 2);
    var cx = width / 2;
    var cy = height / 2;

    var angles = [];
    var methodLayouts = methods.map(function (m, i) {
      var angle = methodCount > 0 ? (-Math.PI / 2 + i * 2 * Math.PI / methodCount) : 0;
      angles.push(angle);
      var spec = hubSpecs[i];
      return {
        id: m.id,
        x: cx + rxM * Math.cos(angle),
        y: cy + ryM * Math.sin(angle),
        w: spec.w,
        h: spec.h,
        lines: spec.lines
      };
    });

    var targets = sources.map(function (s) {
      var vx = 0;
      var vy = 0;
      var total = 0;
      var counts = s.method_counts || {};
      methods.forEach(function (m, i) {
        var weight = counts[m.id] || 0;
        if (weight > 0) {
          vx += Math.cos(angles[i]) * weight;
          vy += Math.sin(angles[i]) * weight;
          total += weight;
        }
      });
      if (total === 0 || Math.hypot(vx, vy) < 0.16 * total) return null;
      return Math.atan2(vy, vx);
    });

    var broad = [];
    targets.forEach(function (target, index) {
      if (target === null) broad.push(index);
    });
    var broadStep = broad.length ? (2 * Math.PI / broad.length) : 0;
    broad.forEach(function (index, i) {
      targets[index] = -Math.PI / 2 + (26 * Math.PI / 180) + i * broadStep;
    });

    var jitters = [0, 14, -14, 26, -24, 8, -8, 20, -20, 31, -31, 16];
    var items = sources.map(function (s, index) {
      var angle = targets[index] || 0;
      var jitter = jitters[index % jitters.length];
      var tx = cx + (rxS + jitter) * Math.cos(angle);
      var ty = cy + (ryS + jitter * 0.75) * Math.sin(angle);
      var meta = labelSpecs[index];
      return {
        id: s.id,
        label: meta.main,
        sub: meta.sub,
        x: tx,
        y: ty,
        tx: tx,
        ty: ty,
        r: radii[index],
        lw: meta.lw,
        lh: meta.lh
      };
    });

    relaxSources(items, methodLayouts, cx, cy, width, height, pad);
    settleLabels(items, methodLayouts, cx, width, height, pad);

    var sourceLayouts = items.map(function (item) {
      var left = item.x < cx;
      return {
        id: item.id,
        x: item.x,
        y: item.y,
        r: item.r,
        lw: item.lw,
        lh: item.lh,
        label: item.label,
        sub: item.sub,
        lx: left ? item.x - item.r - 7 : item.x + item.r + 7,
        anchor: left ? 'end' : 'start'
      };
    });

    var methodMap = new Map();
    methodLayouts.forEach(function (item) { methodMap.set(item.id, item); });
    var sourceMap = new Map();
    sourceLayouts.forEach(function (item) { sourceMap.set(item.id, item); });

    return {
      width: width,
      height: height,
      cx: cx,
      cy: cy,
      rxM: rxM,
      ryM: ryM,
      rxS: rxS,
      ryS: ryS,
      methods: methodLayouts,
      sources: sourceLayouts,
      methodMap: methodMap,
      sourceMap: sourceMap
    };
  }

  window.__graphLayoutFor = computeLayout;

  /* ---------- Data helpers ---------- */

  function dimensionLabel(dim) {
    var def = DATA.dimensions && DATA.dimensions[dim];
    return (def && def.label) || dim;
  }

  function dimensionItems(dim) {
    var def = DATA.dimensions && DATA.dimensions[dim];
    return (def && def.items) || [];
  }

  function groupLabel(value) {
    return (DATA.labels && DATA.labels.groups && DATA.labels.groups[value]) || value;
  }

  function groupFilterLabel(value) {
    var items = dimensionItems('group');
    for (var i = 0; i < items.length; i++) {
      if (items[i].value === value) return items[i].label || value;
    }
    return groupLabel(value);
  }

  function evidenceLabel(value) {
    return (DATA.labels && DATA.labels.evidence && DATA.labels.evidence[value]) || value;
  }

  function formatLabel(value) {
    return (DATA.labels && DATA.labels.formats && DATA.labels.formats[value]) || value;
  }

  function scenarioLabel(id) {
    var scenario = IDX.scenarios.get(id);
    return scenario ? scenario.label : id;
  }

  function untaggedScenarioLabel() {
    var def = DATA.dimensions && DATA.dimensions.scenario;
    return (def && def.untagged && def.untagged.label) || '';
  }

  function graphSources() {
    if (DATA && DATA.graph && DATA.graph.sources) return DATA.graph.sources;
    return (DATA && DATA.sources) || [];
  }

  function graphEdges() {
    if (DATA && DATA.graph && DATA.graph.edges && DATA.graph.edges.source_method) {
      return DATA.graph.edges.source_method;
    }
    return (DATA && DATA.edges && DATA.edges.source_method) || [];
  }

  function nodeOfSource(sourceId) {
    if (DATA && DATA.graph && DATA.graph.source_to_node && DATA.graph.source_to_node[sourceId]) {
      return DATA.graph.source_to_node[sourceId];
    }
    return sourceId;
  }

  function getFilterModel() {
    var filterId = state.filter && IDX.scenarios.has(state.filter) ? state.filter : null;
    var groupItems = dimensionItems('group');
    var selectedGroups = state.groups || [];
    var groups = groupItems.map(function (item) { return item.value; }).filter(function (value) {
      return selectedGroups.indexOf(value) !== -1;
    });
    if (!filterId && !groups.length) {
      if (!BASE_MODEL) {
        BASE_MODEL = {
          active: false,
          scenarioActive: false,
          groups: [],
          groupSet: null,
          edges: graphEdges(),
          claims: DATA.claims || [],
          claimSet: new Set((DATA.claims || []).map(function (c) { return c.id; })),
          methodHits: null,
          sourceHits: null
        };
      }
      return BASE_MODEL;
    }
    var key = (filterId || '') + '::' + groups.join(',');
    if (FILTER_CACHE.has(key)) return FILTER_CACHE.get(key);
    var groupSet = groups.length ? new Set(groups) : null;
    var claims = (DATA.claims || []).filter(function (claim) {
      if (filterId && !(claim.scenarios || []).some(function (tag) { return tag.id === filterId; })) {
        return false;
      }
      if (groupSet) {
        var source = IDX.sources.get(claim.source_id);
        if (!source || !groupSet.has(source.group)) return false;
      }
      return true;
    });
    var claimSet = new Set(claims.map(function (claim) { return claim.id; }));
    var methodHits = new Map();
    var sourceHits = new Map();
    claims.forEach(function (claim) {
      methodHits.set(claim.method_id, (methodHits.get(claim.method_id) || 0) + 1);
      var nodeId = nodeOfSource(claim.source_id);
      sourceHits.set(nodeId, (sourceHits.get(nodeId) || 0) + 1);
    });
    var edges = [];
    graphEdges().forEach(function (edge) {
      var ids = (edge.claim_ids || []).filter(function (id) { return claimSet.has(id); });
      if (ids.length) {
        edges.push({ source: edge.source, method: edge.method, weight: ids.length, claim_ids: ids });
      }
    });
    var model = {
      active: true,
      scenarioActive: !!filterId,
      groups: groups.slice(),
      groupSet: groupSet,
      edges: edges,
      claims: claims,
      claimSet: claimSet,
      methodHits: methodHits,
      sourceHits: sourceHits
    };
    FILTER_CACHE.set(key, model);
    return model;
  }

  function filterEligibleCount(model) {
    if (!model.active) return -1;
    var total = 0;
    model.methodHits.forEach(function (value) { if (value > 0) total++; });
    model.sourceHits.forEach(function (value) { if (value > 0) total++; });
    return total;
  }

  function computeMatches(query) {
    var q = String(query || '').trim().toLowerCase();
    if (!q) return null;
    var tokens = q.split(/\s+/).filter(Boolean);
    function test(text) {
      var haystack = String(text == null ? '' : text).toLowerCase();
      for (var i = 0; i < tokens.length; i++) {
        if (haystack.indexOf(tokens[i]) === -1) return false;
      }
      return true;
    }
    var matches = new Set();
    var scenarioHits = PRESENT.filter(function (scenario) {
      return test(scenario.label + ' ' + scenario.id);
    });
    (DATA.methods || []).forEach(function (method) {
      var hit = test([method.label, method.id, method.problem, method.method].join(' '));
      if (!hit && scenarioHits.length) {
        hit = scenarioHits.some(function (scenario) {
          return ((method.scenario_counts && method.scenario_counts[scenario.id]) || 0) > 0;
        });
      }
      if (hit) matches.add('method:' + method.id);
    });
    graphSources().forEach(function (source) {
      var memberText = (source.source_ids || []).map(function (sid) {
        var member = IDX.sources.get(sid);
        return member ? [member.title, member.org, member.author].join(' ') : '';
      }).join(' ');
      var hit = test([source.base_label, source.short_title || '', source.org, (source.orgs || []).join(' '),
        source.author || '', source.id, source.label, (source.titles || []).join(' '), memberText].join(' '));
      if (!hit && scenarioHits.length) {
        hit = scenarioHits.some(function (scenario) {
          return ((source.scenario_counts && source.scenario_counts[scenario.id]) || 0) > 0;
        });
      }
      if (hit) matches.add('source:' + source.id);
    });
    return matches;
  }

  function computeFocus(entity, model) {
    if (!entity) return null;
    if (entity.type !== 'method' && entity.type !== 'source') return null;
    var nodes = new Set();
    var edges = new Set();
    nodes.add(entity.type + ':' + entity.id);
    model.edges.forEach(function (edge) {
      if (entity.type === 'method' && edge.method === entity.id) {
        nodes.add('source:' + edge.source);
        edges.add('sm:' + edge.source + '|' + edge.method);
      } else if (entity.type === 'source' && edge.source === entity.id) {
        nodes.add('method:' + edge.method);
        edges.add('sm:' + edge.source + '|' + edge.method);
      }
    });
    return { nodes: nodes, edges: edges };
  }

  function edgeStyle(weight) {
    if (weight <= 1) return { cls: 'w1', width: 1.1, dash: '1.5 4' };
    if (weight === 2) return { cls: 'w2', width: 1.7, dash: '5 3.5' };
    return { cls: 'w3', width: Math.min(4.4, 1.5 + Math.sqrt(weight) * 0.55), dash: '' };
  }

  /* ---------- SVG ---------- */

  function buildSvg() {
    var layout = LAYOUT;
    var model = getFilterModel();
    var data = DATA;
    var out = '';

    out += '<g class="guides" aria-hidden="true">';
    if (layout.rxM && layout.ryM) {
      out += '<ellipse cx="' + num(layout.cx) + '" cy="' + num(layout.cy) + '" rx="' + num(layout.rxM) + '" ry="' + num(layout.ryM) + '"/>';
    }
    if (layout.rxS && layout.ryS) {
      out += '<ellipse cx="' + num(layout.cx) + '" cy="' + num(layout.cy) + '" rx="' + num(layout.rxS) + '" ry="' + num(layout.ryS) + '"/>';
    }
    out += '</g>';

    out += '<g id="edges-sm">';
    model.edges.forEach(function (edge) {
      var sp = layout.sourceMap.get(edge.source);
      var mp = layout.methodMap.get(edge.method);
      var source = NODES.get(edge.source) || IDX.sources.get(edge.source);
      if (!sp || !mp || !source) return;
      var style = edgeStyle(edge.weight);
      var mx = (sp.x + mp.x) / 2;
      var my = (sp.y + mp.y) / 2;
      var cxp = mx + (layout.cx - mx) * 0.18;
      var cyp = my + (layout.cy - my) * 0.18;
      var d = 'M ' + num(sp.x) + ' ' + num(sp.y) + ' Q ' + num(cxp) + ' ' + num(cyp) + ' ' + num(mp.x) + ' ' + num(mp.y);
      var color = MV.sourceColor(data, source, state.dim);
      out += '<path class="edge e-sm ' + style.cls + '"' +
        ' data-ekey="sm:' + esc(edge.source) + '|' + esc(edge.method) + '"' +
        ' data-n1="source:' + esc(edge.source) + '"' +
        ' data-n2="method:' + esc(edge.method) + '"' +
        ' data-source="' + esc(edge.source) + '"' +
        ' data-method="' + esc(edge.method) + '"' +
        ' data-weight="' + edge.weight + '"' +
        ' data-basew="' + style.width.toFixed(2) + '"' +
        ' d="' + d + '"' +
        ' stroke="' + color + '"' +
        ' stroke-width="' + style.width.toFixed(2) + '"' +
        (style.dash ? ' stroke-dasharray="' + style.dash + '"' : '') +
        '/>';
    });
    out += '</g>';

    out += '<g id="nodes-methods">';
    layout.methods.forEach(function (ml) {
      var method = IDX.methods.get(ml.id);
      if (!method) return;
      var meta;
      if (model.active) {
        var hits = model.methodHits.get(method.id) || 0;
        meta = hits ? '筛选命中 ' + hits + ' 条' : '筛选下无命中';
      } else {
        meta = method.source_count + ' 来源 · ' + method.claim_count + ' 主张';
      }
      var cls = 'node node-method' + (method.claim_count === 0 ? ' zero-claim' : '');
      var x = ml.x - ml.w / 2;
      var y = ml.y - ml.h / 2;
      var rx = LAYOUT.compact ? Math.min(14, ml.h / 2) : Math.min(22, ml.h / 2);
      out += '<g class="' + cls + '" data-type="method" data-id="' + esc(method.id) + '" data-claim-count="' + method.claim_count +
        '" role="button" tabindex="0" aria-label="' + esc(method.label + '，' + method.claim_count + ' 条主张') + '">' +
        '<rect class="pill" x="' + num(x) + '" y="' + num(y) + '" width="' + num(ml.w) + '" height="' + num(ml.h) + '" rx="' + rx.toFixed(1) + '"/>';
      if (LAYOUT.compact) {
        var titleTop = ml.y - (ml.lines.length * 14 + 11) / 2;
        out += '<text class="b-m-title" text-anchor="middle">';
        ml.lines.forEach(function (line, index) {
          out += '<tspan x="' + num(ml.x) + '" y="' + num(titleTop + index * 14 + 10.5) + '">' + esc(line) + '</tspan>';
        });
        out += '</text>' +
          '<text class="b-m-meta" x="' + num(ml.x) + '" y="' + num(titleTop + ml.lines.length * 14 + 9) + '" text-anchor="middle">' + esc(meta) + '</text>';
      } else if (ml.lines.length > 1) {
        out += '<text class="b-m-title" text-anchor="middle">' +
          '<tspan x="' + num(ml.x) + '" y="' + num(ml.y - 12) + '">' + esc(ml.lines[0]) + '</tspan>' +
          '<tspan x="' + num(ml.x) + '" y="' + num(ml.y + 3) + '">' + esc(ml.lines[1]) + '</tspan>' +
          '</text>' +
          '<text class="b-m-meta" x="' + num(ml.x) + '" y="' + num(ml.y + 19) + '" text-anchor="middle">' + esc(meta) + '</text>';
      } else {
        out += '<text class="b-m-title" x="' + num(ml.x) + '" y="' + num(ml.y - 3) + '" text-anchor="middle">' + esc(ml.lines[0]) + '</text>' +
          '<text class="b-m-meta" x="' + num(ml.x) + '" y="' + num(ml.y + 12) + '" text-anchor="middle">' + esc(meta) + '</text>';
      }
      out += '</g>';
    });
    out += '</g>';

    out += '<g id="nodes-sources">';
    layout.sources.forEach(function (sl) {
      var source = NODES.get(sl.id);
      if (!source) return;
      var color = MV.sourceColor(data, source, state.dim);
      var cls = 'node node-source' + (source.claim_count === 0 ? ' zero-claim' : '');
      var labelMarkup;
      if (sl.sub) {
        labelMarkup = '<text class="b-label" x="' + num(sl.lx) + '" y="' + num(sl.y - 2) + '" text-anchor="' + sl.anchor + '">' + esc(sl.label) + '</text>' +
          '<text class="b-sub" x="' + num(sl.lx) + '" y="' + num(sl.y + 11) + '" text-anchor="' + sl.anchor + '">' + esc(sl.sub) + '</text>';
      } else {
        labelMarkup = '<text class="b-label" x="' + num(sl.lx) + '" y="' + num(sl.y + 4) + '" text-anchor="' + sl.anchor + '">' + esc(sl.label) + '</text>';
      }
      var hitR = LAYOUT.compact ? Math.max(sl.r + 12, 20) : sl.r + 10;
      out += '<g class="' + cls + '" data-type="source" data-id="' + esc(source.id) + '" data-claim-count="' + source.claim_count +
        '" role="button" tabindex="0" aria-label="' + esc(source.label + '，' + source.claim_count + ' 条主张') + '">' +
        '<circle class="hit" cx="' + num(sl.x) + '" cy="' + num(sl.y) + '" r="' + num(hitR) + '" fill="transparent"/>' +
        '<circle class="dot" cx="' + num(sl.x) + '" cy="' + num(sl.y) + '" r="' + num(sl.r) + '" fill="' + color + '"/>' +
        labelMarkup +
        '</g>';
    });
    out += '</g>';

    return out;
  }

  function renderGraph() {
    var svg = $('graph');
    if (!svg || !LAYOUT) return;
    svg.innerHTML = buildSvg();
    if (LAYOUT.compact && isCompact()) {
      applyCameraView();
    } else {
      svg.setAttribute('viewBox', '0 0 ' + LAYOUT.width + ' ' + LAYOUT.height);
    }
  }

  /* ---------- Compact camera and source labels ---------- */

  function canvasSize() {
    var svg = $('graph');
    if (!svg) return { w: 0, h: 0 };
    var rect = svg.getBoundingClientRect();
    return { w: rect.width, h: rect.height };
  }

  function fitCamera() {
    if (!LAYOUT) return;
    var canvas = canvasSize();
    var k = canvas.w > 0 && canvas.h > 0 ? Math.min(canvas.w / LAYOUT.width, canvas.h / LAYOUT.height) : 1;
    if (!isFinite(k) || k <= 0) k = 1;
    state.fitK = k;
    state.camera.k = k;
    state.camera.x = LAYOUT.width / 2;
    state.camera.y = LAYOUT.height / 2;
  }

  function clampCenter(center, view, size) {
    // Keep at least a quarter of the smaller of view/content in frame on each axis
    // so a bottom-sheet offset can still reveal edge nodes without losing the graph.
    var keep = Math.min(view, size) * 0.25;
    return clamp(center, keep - view / 2, size - keep + view / 2);
  }

  function clampCameraTo(cam) {
    if (!LAYOUT) return cam;
    var canvas = canvasSize();
    if (!canvas.w || !canvas.h) return cam;
    var fit = Math.min(canvas.w / LAYOUT.width, canvas.h / LAYOUT.height);
    if (isFinite(fit) && fit > 0) state.fitK = fit;
    cam.k = clamp(cam.k, state.fitK, MAX_K);
    var vw = canvas.w / cam.k;
    var vh = canvas.h / cam.k;
    cam.x = clampCenter(cam.x, vw, LAYOUT.width);
    cam.y = clampCenter(cam.y, vh, LAYOUT.height);
    return cam;
  }

  function stopCameraAnim() {
    if (cameraAnim) {
      cancelAnimationFrame(cameraAnim);
      cameraAnim = null;
    }
  }

  function moveCameraTo(target, immediate) {
    stopCameraAnim();
    var to = { k: target.k, x: target.x, y: target.y };
    clampCameraTo(to);
    var from = { k: state.camera.k, x: state.camera.x, y: state.camera.y };
    var unchanged = Math.abs(to.k - from.k) < 0.0005 && Math.abs(to.x - from.x) < 0.5 && Math.abs(to.y - from.y) < 0.5;
    if (immediate || unchanged || prefersReducedMotion() || typeof requestAnimationFrame !== 'function') {
      state.camera.k = to.k;
      state.camera.x = to.x;
      state.camera.y = to.y;
      applyCameraView();
      return;
    }
    var duration = 190;
    var started = performance.now();
    function step(now) {
      var t = Math.min(1, (now - started) / duration);
      var ease = 1 - Math.pow(1 - t, 3);
      state.camera.k = from.k + (to.k - from.k) * ease;
      state.camera.x = from.x + (to.x - from.x) * ease;
      state.camera.y = from.y + (to.y - from.y) * ease;
      clampCameraTo(state.camera);
      applyCameraView();
      if (t < 1) cameraAnim = requestAnimationFrame(step);
      else cameraAnim = null;
    }
    cameraAnim = requestAnimationFrame(step);
  }

  function applyCameraView() {
    var svg = $('graph');
    if (!svg || !LAYOUT || !LAYOUT.compact || !isCompact()) return;
    var canvas = canvasSize();
    if (!canvas.w || !canvas.h) return;
    var cam = state.camera;
    var w = canvas.w / cam.k;
    var h = canvas.h / cam.k;
    svg.setAttribute('viewBox', (cam.x - w / 2) + ' ' + (cam.y - h / 2) + ' ' + w + ' ' + h);
    updateSourceLabels();
    updateDebug();
  }

  function labelSvgBox(sl, placement) {
    var padX = 3;
    var dy = placement.dy || 0;
    var y1 = sl.y + dy - sl.lh / 2 - 3;
    var y2 = sl.y + dy + sl.lh / 2 + 4;
    if (placement.anchor === 'end') return { x1: placement.lx - sl.lw - padX, x2: placement.lx + 2, y1: y1, y2: y2 };
    return { x1: placement.lx - 2, x2: placement.lx + sl.lw + padX, y1: y1, y2: y2 };
  }

  function screenBoxFromSvg(x1, y1, x2, y2, cam, cw, ch) {
    return {
      x1: (x1 - cam.x) * cam.k + cw / 2,
      y1: (y1 - cam.y) * cam.k + ch / 2,
      x2: (x2 - cam.x) * cam.k + cw / 2,
      y2: (y2 - cam.y) * cam.k + ch / 2
    };
  }

  function labelScreenBoxAt(sl, placement, cam, cw, ch) {
    var b = labelSvgBox(sl, placement);
    return screenBoxFromSvg(b.x1, b.y1, b.x2, b.y2, cam, cw, ch);
  }

  function sourceLabelScreenBox(sl, cam, cw, ch) {
    return labelScreenBoxAt(sl, { lx: sl.lx, anchor: sl.anchor, dy: 0 }, cam, cw, ch);
  }

  function screenDistanceToCenter(x, y, cam, cw, ch) {
    var sx = (x - cam.x) * cam.k + cw / 2;
    var sy = (y - cam.y) * cam.k + ch / 2;
    return Math.hypot(sx - cw / 2, sy - ch / 2);
  }

  function boxesOverlap(a, b) {
    return a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1;
  }

  function boxHitsCircle(box, circle) {
    var nx = Math.max(box.x1, Math.min(circle.cx, box.x2));
    var ny = Math.max(box.y1, Math.min(circle.cy, box.y2));
    return Math.hypot(circle.cx - nx, circle.cy - ny) < circle.r;
  }

  function sourceDotCircle(sl, cam, cw, ch) {
    return {
      id: sl.id,
      cx: (sl.x - cam.x) * cam.k + cw / 2,
      cy: (sl.y - cam.y) * cam.k + ch / 2,
      r: sl.r * cam.k + 2
    };
  }

  function labelPlacementCandidates(sl) {
    var inward = { lx: sl.lx, anchor: sl.anchor };
    var outwardAnchor = sl.anchor === 'end' ? 'start' : 'end';
    var outwardLx = outwardAnchor === 'start' ? sl.x + sl.r + 6 : sl.x - sl.r - 6;
    var outward = { lx: outwardLx, anchor: outwardAnchor };
    var step = sl.lh + 6;
    var nudge = Math.max(6, sl.lh * 0.5 + 2);
    var offsets = [0, nudge, -nudge, step, -step, step * 2, -step * 2, step * 3, -step * 3];
    var out = [];
    for (var i = 0; i < offsets.length; i++) {
      out.push({ lx: inward.lx, anchor: inward.anchor, dy: offsets[i] });
      out.push({ lx: outward.lx, anchor: outward.anchor, dy: offsets[i] });
    }
    return out;
  }

  function chooseSelectedLabelPlacement(sl, cam, cw, ch, methodBoxes, dotCircles) {
    var detail = $('detail');
    var sheetBox = null;
    var svgEl = $('graph');
    if (detail && detail.dataset.open === 'true' && svgEl) {
      var dr = detail.getBoundingClientRect();
      var sr = svgEl.getBoundingClientRect();
      if (dr.height > 0) {
        var sheetTopRel = Math.max(0, dr.top - sr.top);
        sheetBox = { x1: 0, y1: sheetTopRel - 2, x2: cw, y2: ch };
      }
    }
    var candidates = labelPlacementCandidates(sl);
    for (var i = 0; i < candidates.length; i++) {
      var placement = candidates[i];
      var box = labelScreenBoxAt(sl, placement, cam, cw, ch);
      if (box.x1 < 0 || box.y1 < 0 || box.x2 > cw || box.y2 > ch) continue;
      if (sheetBox && boxesOverlap(box, sheetBox)) continue;
      var blocked = false;
      for (var m = 0; m < methodBoxes.length; m++) {
        if (boxesOverlap(box, methodBoxes[m])) { blocked = true; break; }
      }
      if (blocked) continue;
      for (var d = 0; d < dotCircles.length; d++) {
        if (dotCircles[d].id === sl.id) continue;
        if (boxHitsCircle(box, dotCircles[d])) { blocked = true; break; }
      }
      if (!blocked) return placement;
    }
    return { lx: sl.lx, anchor: sl.anchor, dy: 0 };
  }

  function applyLabelPlacement(group, sl, placement) {
    var key = placement.anchor + '|' + placement.lx.toFixed(2) + '|' + (placement.dy || 0).toFixed(2);
    if (group.__labelPlacementKey === key) return;
    group.__labelPlacementKey = key;
    var dy = placement.dy || 0;
    var main = group.querySelector('.b-label');
    var sub = group.querySelector('.b-sub');
    if (main) {
      main.setAttribute('x', num(placement.lx));
      main.setAttribute('y', num((sub ? sl.y - 2 : sl.y + 4) + dy));
      main.setAttribute('text-anchor', placement.anchor);
    }
    if (sub) {
      sub.setAttribute('x', num(placement.lx));
      sub.setAttribute('y', num(sl.y + 11 + dy));
      sub.setAttribute('text-anchor', placement.anchor);
    }
  }

  function updateSourceLabels() {
    var svg = $('graph');
    if (!svg || !LAYOUT) return;
    var groups = svg.querySelectorAll('.node-source');
    if (!isCompact() || !LAYOUT.compact) {
      for (var g = 0; g < groups.length; g++) groups[g].classList.remove('label-shown');
      state.labelsShown = 0;
      return;
    }
    var canvas = canvasSize();
    var cw = canvas.w;
    var ch = canvas.h;
    if (!cw || !ch) return;
    var cam = state.camera;
    var zoomed = cam.k >= LABEL_ZOOM_K;
    var model = getFilterModel();
    var focus = computeFocus(state.hovered || state.selected, model);
    var search = state.matches;
    var hasFilter = model.active;

    function sourceVisible(sl) {
      var key = 'source:' + sl.id;
      if (focus && !focus.nodes.has(key)) return false;
      if (search && !search.has(key)) return false;
      if (hasFilter && !((model.sourceHits.get(sl.id) || 0) > 0)) return false;
      return true;
    }

    var candidates = [];
    LAYOUT.sources.forEach(function (sl) {
      var selected = !!(state.selected && state.selected.type === 'source' && state.selected.id === sl.id);
      if (!selected) {
        if (!zoomed) return;
        if (!sourceVisible(sl)) return;
      }
      candidates.push({ sl: sl, selected: selected, dist: screenDistanceToCenter(sl.x, sl.y, cam, cw, ch) });
    });
    candidates.sort(function (a, b) {
      if (a.selected !== b.selected) return a.selected ? -1 : 1;
      if (a.dist !== b.dist) return a.dist - b.dist;
      return rankOf(SOURCE_RANK, a.sl.id) - rankOf(SOURCE_RANK, b.sl.id);
    });

    var methodBoxes = [];
    var allMethodBoxes = [];
    LAYOUT.methods.forEach(function (m) {
      var box = screenBoxFromSvg(m.x - m.w / 2 - 2, m.y - m.h / 2 - 2, m.x + m.w / 2 + 2, m.y + m.h / 2 + 2, cam, cw, ch);
      allMethodBoxes.push(box);
      if (focus && !focus.nodes.has('method:' + m.id)) return;
      if (search && !search.has('method:' + m.id)) return;
      if (hasFilter && !((model.methodHits.get(m.id) || 0) > 0)) return;
      methodBoxes.push(box);
    });
    var allDotCircles = LAYOUT.sources.map(function (sl) { return sourceDotCircle(sl, cam, cw, ch); });
    var visibleDots = [];
    LAYOUT.sources.forEach(function (sl, index) {
      if (sourceVisible(sl)) visibleDots.push(allDotCircles[index]);
    });

    var occupied = methodBoxes.slice();
    var shown = {};
    var placements = {};
    candidates.forEach(function (cand) {
      var placement;
      var box;
      if (cand.selected) {
        placement = chooseSelectedLabelPlacement(cand.sl, cam, cw, ch, allMethodBoxes, allDotCircles);
        box = labelScreenBoxAt(cand.sl, placement, cam, cw, ch);
      } else {
        placement = { lx: cand.sl.lx, anchor: cand.sl.anchor, dy: 0 };
        box = labelScreenBoxAt(cand.sl, placement, cam, cw, ch);
        if (box.x1 < 2 || box.y1 < 2 || box.x2 > cw - 2 || box.y2 > ch - 2) return;
        var hit = false;
        for (var i = 0; i < occupied.length; i++) {
          if (boxesOverlap(box, occupied[i])) { hit = true; break; }
        }
        if (!hit) {
          for (var d = 0; d < visibleDots.length; d++) {
            if (visibleDots[d].id === cand.sl.id) continue;
            if (boxHitsCircle(box, visibleDots[d])) { hit = true; break; }
          }
        }
        if (hit) return;
      }
      occupied.push(box);
      placements[cand.sl.id] = placement;
      shown[cand.sl.id] = true;
    });

    for (var n = 0; n < groups.length; n++) {
      var group = groups[n];
      var sl = LAYOUT.sourceMap.get(group.dataset.id);
      if (!sl) continue;
      var placement = placements[sl.id] || { lx: sl.lx, anchor: sl.anchor, dy: 0 };
      applyLabelPlacement(group, sl, placement);
      group.classList.toggle('label-shown', !!shown[sl.id]);
    }
    state.labelsShown = Object.keys(shown).length;
  }

  function nodePoint(entity) {
    if (!entity || !LAYOUT) return null;
    if (entity.type === 'method') {
      var m = LAYOUT.methodMap.get(entity.id);
      return m ? { x: m.x, y: m.y } : null;
    }
    if (entity.type === 'source') {
      var s = LAYOUT.sourceMap.get(entity.id);
      return s ? { x: s.x, y: s.y } : null;
    }
    return null;
  }

  function collapsedSheetHeight() {
    var vh = window.innerHeight || 0;
    return Math.max(120, Math.min(vh * 0.46, 380));
  }

  // Auto-reveal always measures against the collapsed detent, even while the sheet is expanded.
  function sheetHeight() {
    return collapsedSheetHeight();
  }

  function sheetGeometry() {
    var layout = document.querySelector('.layout');
    var toolbar = $('mobileToolbar');
    if (!layout) return null;
    var layoutH = layout.clientHeight || 0;
    var toolbarH = toolbar ? (toolbar.getBoundingClientRect().height || 0) : 0;
    var collapsedH = collapsedSheetHeight();
    var expTop = SHEET_TOP_GAP;
    var expHeight = Math.max(collapsedH, layoutH + toolbarH - expTop);
    var colTop = Math.max(expTop, layoutH - collapsedH);
    return { layoutH: layoutH, toolbarH: toolbarH, collapsedH: collapsedH, expTop: expTop, expHeight: expHeight, colTop: colTop };
  }

  function currentSheetFrame() {
    var detail = $('detail');
    var layout = document.querySelector('.layout');
    if (!detail || !layout) return null;
    var dr = detail.getBoundingClientRect();
    var lr = layout.getBoundingClientRect();
    return { top: dr.top - lr.top, height: dr.height };
  }

  function setSheetFrame(top, height) {
    var detail = $('detail');
    if (!detail) return;
    detail.style.top = top + 'px';
    detail.style.height = height + 'px';
    detail.style.bottom = 'auto';
  }

  function clearSheetFrame() {
    var detail = $('detail');
    if (!detail) return;
    detail.style.top = '';
    detail.style.height = '';
    detail.style.bottom = '';
    detail.style.maxHeight = '';
  }

  function stopSheetAnim() {
    if (sheetAnim) {
      cancelAnimationFrame(sheetAnim);
      sheetAnim = null;
    }
  }

  function updateSheetMetrics() {
    var detail = $('detail');
    if (!detail) return;
    if (isCompact()) {
      detail.style.setProperty('--sheet-collapsed-h', collapsedSheetHeight() + 'px');
    } else {
      detail.style.removeProperty('--sheet-collapsed-h');
    }
  }

  function resetSheetDetent(keepDomDetent) {
    stopSheetAnim();
    sheetDrag = null;
    state.sheetDetent = 'expanded';
    clearSheetFrame();
    var detail = $('detail');
    if (detail) {
      detail.dataset.dragging = 'false';
      if (!keepDomDetent && isCompact()) detail.dataset.detent = 'expanded';
    }
    updateDebug();
  }

  function animateSheetTo(detent, immediate) {
    stopSheetAnim();
    var detail = $('detail');
    var geo = sheetGeometry();
    if (!detail || !geo || !isCompact()) return;
    var target = detent === 'expanded' ? 'expanded' : 'collapsed';
    state.sheetDetent = target;
    detail.dataset.detent = target;
    var targetTop = target === 'expanded' ? geo.expTop : geo.colTop;
    var targetHeight = target === 'expanded' ? geo.expHeight : geo.collapsedH;
    var frame = currentSheetFrame();
    var startTop = frame ? frame.top : targetTop;
    var startHeight = frame ? frame.height : targetHeight;
    var finish = function () {
      clearSheetFrame();
      detail.dataset.dragging = 'false';
      detail.dataset.detent = state.sheetDetent;
      if (isCompact() && LAYOUT && LAYOUT.compact) updateSourceLabels();
      updateDebug();
    };
    if (immediate || prefersReducedMotion() || (Math.abs(startTop - targetTop) < 0.5 && Math.abs(startHeight - targetHeight) < 0.5)) {
      finish();
      return;
    }
    var started = performance.now();
    var duration = 200;
    setSheetFrame(startTop, startHeight);
    var step = function (now) {
      var t = Math.min(1, (now - started) / duration);
      var ease = 1 - Math.pow(1 - t, 3);
      var top = startTop + (targetTop - startTop) * ease;
      var height = startHeight + (targetHeight - startHeight) * ease;
      setSheetFrame(top, height);
      if (t < 1) {
        sheetAnim = requestAnimationFrame(step);
      } else {
        sheetAnim = null;
        finish();
      }
    };
    sheetAnim = requestAnimationFrame(step);
  }

  function toggleSheetDetent() {
    if (!isCompact()) return;
    var detail = $('detail');
    if (!detail || detail.dataset.open !== 'true') return;
    animateSheetTo(state.sheetDetent === 'expanded' ? 'collapsed' : 'expanded', false);
  }

  function prepareSheetForNewSelection() {
    if (!isCompact()) return;
    var detail = $('detail');
    if (detail && detail.dataset.open === 'true') {
      if (state.sheetDetent !== 'expanded') animateSheetTo('expanded', false);
    } else {
      resetSheetDetent();
    }
  }

  function detachSheetDragListeners(drag) {
    if (!drag || !drag.bar) return;
    drag.bar.removeEventListener('pointermove', onSheetPointerMove);
    drag.bar.removeEventListener('pointerup', onSheetPointerUp);
    drag.bar.removeEventListener('pointercancel', onSheetPointerUp);
  }

  function onSheetPointerDown(event) {
    if (!isCompact() || sheetDrag) return;
    var detail = $('detail');
    if (!detail || detail.dataset.open !== 'true') return;
    var bar = event.target.closest ? event.target.closest('.sheet-bar') : null;
    if (!bar) return;
    if (event.target.closest && event.target.closest('#detailClose, .sheet-close')) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    var geo = sheetGeometry();
    var frame = currentSheetFrame();
    if (!geo || !frame) return;
    stopSheetAnim();
    if (event.preventDefault) event.preventDefault();
    sheetDrag = {
      pointerId: event.pointerId,
      bar: bar,
      startY: event.clientY,
      startTop: frame.top,
      geo: geo,
      moved: false,
      samples: [{ t: performance.now(), y: event.clientY }]
    };
    setSheetFrame(frame.top, frame.height);
    detail.dataset.dragging = 'true';
    try {
      if (bar.setPointerCapture) bar.setPointerCapture(event.pointerId);
    } catch (error) { /* ignore capture errors */ }
    bar.addEventListener('pointermove', onSheetPointerMove);
    bar.addEventListener('pointerup', onSheetPointerUp);
    bar.addEventListener('pointercancel', onSheetPointerUp);
  }

  function onSheetPointerMove(event) {
    var drag = sheetDrag;
    if (!drag || event.pointerId !== drag.pointerId) return;
    if (event.preventDefault) event.preventDefault();
    var now = performance.now();
    drag.samples.push({ t: now, y: event.clientY });
    if (drag.samples.length > 6) drag.samples.shift();
    var dy = event.clientY - drag.startY;
    if (Math.abs(dy) > 8) drag.moved = true;
    var geo = drag.geo;
    var top = clamp(drag.startTop + dy, geo.expTop, geo.colTop);
    var span = Math.max(1, geo.colTop - geo.expTop);
    var progress = clamp((geo.colTop - top) / span, 0, 1);
    var height = geo.collapsedH + progress * (geo.expHeight - geo.collapsedH);
    setSheetFrame(top, height);
  }

  function onSheetPointerUp(event) {
    var drag = sheetDrag;
    if (!drag || event.pointerId !== drag.pointerId) return;
    sheetDrag = null;
    var detail = $('detail');
    if (detail) detail.dataset.dragging = 'false';
    detachSheetDragListeners(drag);
    try {
      if (drag.bar.releasePointerCapture && drag.bar.hasPointerCapture && drag.bar.hasPointerCapture(event.pointerId)) {
        drag.bar.releasePointerCapture(event.pointerId);
      }
    } catch (error) { /* ignore */ }
    if (event.type === 'pointercancel') {
      animateSheetTo(state.sheetDetent, false);
      return;
    }
    if (!drag.moved) {
      toggleSheetDetent();
      return;
    }
    var geo = drag.geo;
    var frame = currentSheetFrame();
    var top = frame ? frame.top : drag.startTop;
    var span = Math.max(1, geo.colTop - geo.expTop);
    var progress = clamp((geo.colTop - top) / span, 0, 1);
    var velocity = 0;
    if (drag.samples.length >= 2) {
      var first = drag.samples[0];
      var last = drag.samples[drag.samples.length - 1];
      var dt = last.t - first.t;
      if (dt > 0) velocity = (last.y - first.y) / dt;
    }
    var target = progress >= 0.5 ? 'expanded' : 'collapsed';
    if (Math.abs(progress - 0.5) < 0.12 && Math.abs(velocity) > 0.25) {
      target = velocity < 0 ? 'expanded' : 'collapsed';
    }
    animateSheetTo(target, false);
  }

  function nodeHalfExtent(entity) {
    if (entity && entity.type === 'method') {
      var m = LAYOUT.methodMap.get(entity.id);
      return m ? { x: m.w / 2, y: m.h / 2 } : { x: 0, y: 0 };
    }
    if (entity && entity.type === 'source') {
      var s = LAYOUT.sourceMap.get(entity.id);
      return s ? { x: s.r, y: s.r } : { x: 0, y: 0 };
    }
    return { x: 0, y: 0 };
  }

  function ensureSelectionVisible(mode) {
    if (!isCompact() || !LAYOUT || !state.selected) return;
    var point = nodePoint(state.selected);
    if (!point) return;
    var canvas = canvasSize();
    if (!canvas.w || !canvas.h) return;
    var detailEl = $('detail');
    var sheetOpen = detailEl && detailEl.dataset.open === 'true';
    var visibleH;
    if (sheetOpen && state.sheetDetent === 'expanded') {
      // The expanded sheet covers almost the whole canvas; do not pan the graph into a hidden area.
      return;
    }
    if (sheetOpen) {
      var svgEl = $('graph');
      var exposed = svgEl ? detailEl.getBoundingClientRect().top - svgEl.getBoundingClientRect().top : 0;
      if (exposed < 120) return;
      visibleH = Math.max(120, exposed);
    } else {
      visibleH = Math.max(120, canvas.h - collapsedSheetHeight());
    }
    var cam = state.camera;
    var sx = (point.x - cam.x) * cam.k + canvas.w / 2;
    var sy = (point.y - cam.y) * cam.k + canvas.h / 2;
    var half = nodeHalfExtent(state.selected);
    var margin = 16;
    var mx = margin + half.x * cam.k;
    var my = margin + half.y * cam.k;
    var tx;
    var ty;
    if (mode === 'center') {
      tx = canvas.w / 2;
      ty = visibleH / 2;
    } else {
      var loX = Math.min(mx, canvas.w / 2);
      var hiX = Math.max(loX, canvas.w - mx);
      var loY = Math.min(my, visibleH / 2);
      var hiY = Math.max(loY, visibleH - my);
      if (sx >= loX && sx <= hiX && sy >= loY && sy <= hiY) return;
      tx = clamp(sx, loX, hiX);
      ty = clamp(sy, loY, hiY);
    }
    var target = {
      k: cam.k,
      x: point.x - (tx - canvas.w / 2) / cam.k,
      y: point.y - (ty - canvas.h / 2) / cam.k
    };
    moveCameraTo(target, false);
  }

  function applyFocusClasses() {
    var svg = $('graph');
    if (!svg) return;
    var model = getFilterModel();
    var focusEntity = state.hovered || state.selected;
    var focus = computeFocus(focusEntity, model);
    var search = state.matches;
    var hasFilter = model.active;

    svg.querySelectorAll('.node').forEach(function (node) {
      var type = node.dataset.type;
      var id = node.dataset.id;
      var key = type + ':' + id;
      var inFocus = !focus || focus.nodes.has(key);
      var inSearch = !search || search.has(key);
      var inFilter = true;
      if (hasFilter) {
        if (type === 'method') inFilter = (model.methodHits.get(id) || 0) > 0;
        else inFilter = (model.sourceHits.get(id) || 0) > 0;
      }
      var selected = !!state.selected && state.selected.type === type && state.selected.id === id;
      node.classList.toggle('faded', !(inFocus && inSearch && inFilter));
      node.classList.toggle('hot', !!focus && focus.nodes.has(key) && inSearch && inFilter);
      node.classList.toggle('selected', selected);
    });

    svg.querySelectorAll('.edge').forEach(function (edge) {
      var key = edge.dataset.ekey;
      var n1 = edge.dataset.n1;
      var n2 = edge.dataset.n2;
      var inFocus = !focus || focus.edges.has(key);
      var inSearch = !search || search.has(n1) || search.has(n2);
      var hot = !!focus && focus.edges.has(key) && inSearch;
      edge.classList.toggle('faded', !(inFocus && inSearch));
      edge.classList.toggle('hot', hot);
      var baseWidth = parseFloat(edge.dataset.basew) || 1;
      edge.style.strokeWidth = (hot ? baseWidth + 0.9 : baseWidth) + '';
    });
    updateSourceLabels();
  }

  /* ---------- Chrome ---------- */

  function renderHeader() {
    var el = $('countSub');
    if (!el) return;
    var counts = (DATA.meta && DATA.meta.counts) || {};
    el.textContent = (counts.methods || 0) + ' 个方法 · ' +
      graphSources().length + ' 个作者/机构 · ' +
      (counts.sources || 0) + ' 个来源 · ' +
      (counts.claims || 0) + ' 条主张 · ' +
      PRESENT.length + ' 个临时场景';
  }

  function renderDimControls() {
    var seg = $('dimSeg');
    if (!seg) return;
    seg.querySelectorAll('button[data-dim]').forEach(function (btn) {
      var key = btn.dataset.dim;
      btn.textContent = dimensionLabel(key);
      btn.classList.toggle('active', state.dim === key);
      btn.setAttribute('aria-pressed', state.dim === key ? 'true' : 'false');
      if (key === 'scenario') {
        var meta = DATA.meta || {};
        btn.title = dimensionLabel('scenario') + '：' + (meta.provisional_note || '');
      } else {
        btn.title = '';
      }
    });
  }

  function renderSearchUi() {
    var input = $('search');
    if (input && input.value !== state.query) input.value = state.query;
    var clear = $('searchClear');
    if (clear) clear.classList.toggle('show', !!state.query);
    var countEl = $('searchCount');
    if (countEl) {
      if (state.query.trim()) {
        countEl.textContent = state.matches && state.matches.size
          ? '匹配 ' + state.matches.size + ' 个节点'
          : '无匹配节点';
      } else {
        countEl.textContent = '';
      }
    }
    renderSearchResults();
  }

  function renderSearchResults() {
    var box = $('searchResults');
    if (!box) return;
    var hint = $('searchHint');
    var q = state.query.trim();
    if (!q) {
      box.innerHTML = '';
      if (hint) hint.textContent = '输入名称、作者、机构或场景关键词';
      return;
    }
    var matches = state.matches || new Set();
    var html = '';
    (DATA.methods || []).forEach(function (method) {
      if (!matches.has('method:' + method.id)) return;
      html += '<button type="button" class="search-result" role="option" data-result-type="method" data-result-id="' + esc(method.id) + '">' +
        '<span class="sr-type">方法</span>' +
        '<span class="sr-main">' + esc(method.label) + '</span>' +
        '<span class="sr-meta">' + method.source_count + ' 来源 · ' + method.claim_count + ' 主张</span>' +
        '</button>';
    });
    graphSources().forEach(function (source) {
      if (!matches.has('source:' + source.id)) return;
      var base = source.base_label || source.label;
      var sub = source.label_disambiguated && source.short_title ? source.short_title : '';
      html += '<button type="button" class="search-result" role="option" data-result-type="source" data-result-id="' + esc(source.id) + '">' +
        '<span class="sr-type">来源</span>' +
        '<span class="sr-main">' + esc(base) + (sub ? '<small>' + esc(sub) + '</small>' : '') + '</span>' +
        '<span class="sr-meta">' + source.claim_count + ' 条主张</span>' +
        '</button>';
    });
    if (!html) html = '<div class="search-empty">没有匹配的节点</div>';
    box.innerHTML = html;
    if (hint) hint.textContent = matches.size ? ('匹配 ' + matches.size + ' 个节点') : '无匹配节点';
  }

  function renderEmptyState() {
    var box = $('graphEmpty');
    if (!box) return;
    var titleEl = $('emptyTitle');
    var subEl = $('emptySub');
    var btn = $('emptyClear');
    var q = state.query.trim();
    if (q && state.matches && state.matches.size === 0) {
      titleEl.textContent = '没有匹配“' + q + '”的节点';
      subEl.textContent = '试试名称、作者、机构、方法文本或临时场景关键词。';
      btn.textContent = '清除搜索';
      box.dataset.action = 'search';
      box.hidden = false;
      return;
    }
    if (state.filter || state.groups.length) {
      var model = getFilterModel();
      if (filterEligibleCount(model) === 0) {
        titleEl.textContent = '当前筛选下没有命中的节点';
        subEl.textContent = '清除筛选以恢复完整网络。';
        btn.textContent = '清除筛选';
        box.dataset.action = 'filter';
        box.hidden = false;
        return;
      }
    }
    box.hidden = true;
    box.dataset.action = '';
  }

  function legendItem(color, label, count, title) {
    return '<span class="legend-item" title="' + esc(title) + '">' +
      '<i class="legend-dot" style="background:' + color + '"></i>' +
      esc(label) + '<b>' + count + '</b></span>';
  }

  function renderLegend() {
    var bar = $('legendBar');
    if (!bar) return;
    var dim = state.dim;
    var meta = DATA.meta || {};
    var items = '';
    var scenarioNote = '';
    if (dim === 'scenario') {
      PRESENT.forEach(function (scenario) {
        var color = MV.colorFor(DATA, 'scenario', scenario.id);
        items += legendItem(
          color,
          scenario.label,
          scenario.source_count,
          scenario.label + '：' + scenario.claim_count + ' 条主张 · ' + scenario.source_count + ' 个来源'
        );
      });
      var scenarioDef = DATA.dimensions && DATA.dimensions.scenario;
      var untagged = scenarioDef && scenarioDef.untagged;
      if (untagged && untagged.source_count > 0) {
        items += legendItem(
          MV.NEUTRAL,
          untagged.label,
          untagged.source_count,
          untagged.label + '：' + untagged.claim_count + ' 条主张 · ' + untagged.source_count + ' 个来源'
        );
      }
      if (!items) items = '<span class="legend-note">当前数据没有临时场景标签</span>';
      scenarioNote = '<span class="legend-note">来源按主导临时场景着色，未标记用中性色</span>';
    } else {
      dimensionItems(dim).forEach(function (item) {
        var color = MV.colorFor(DATA, dim, item.value);
        items += legendItem(
          color,
          item.label || item.value,
          item.source_count,
          (item.long_label || item.label || item.value) + '：' + item.source_count + ' 个来源 · ' + item.claim_count + ' 条主张'
        );
      });
    }
    var edgeLegend = '<div class="legend-group"><span class="legend-title">连线</span>' +
      '<span class="legend-item"><i class="legend-line dotted"></i>1 条</span>' +
      '<span class="legend-item"><i class="legend-line dashed"></i>2 条</span>' +
      '<span class="legend-item"><i class="legend-line solid"></i>≥3 条（越粗越多）</span>' +
      '<span class="legend-note">节点大小 = 该作者/机构的主张数</span></div>';
    var caveat = '<div class="caveat legend-caveat"><b>临时场景：</b>' + esc(meta.provisional_note || '') +
      (meta.scenario_rule_note ? ' ' + esc(meta.scenario_rule_note) : '') + '</div>';
    var compactHead = isCompact()
      ? '<div class="panel-head legend-mobile-only"><span class="panel-title">图例与说明</span>' +
        '<button type="button" class="panel-close" data-close-overlay aria-label="关闭图例">×</button></div>'
      : '';
    var help = isCompact()
      ? '<div class="legend-help legend-mobile-only">' + compactHowToReadHtml() + '</div>'
      : '';
    bar.innerHTML = compactHead +
      '<div class="legend-group"><span class="legend-title">着色：' + esc(dimensionLabel(dim)) + '</span>' +
      items + scenarioNote + '</div>' + edgeLegend + caveat + help;
  }

  function renderCaveatNotes() {
    var note = $('filterNote');
    if (!note) return;
    var meta = DATA.meta || {};
    note.innerHTML = '<b>临时场景：</b>' + esc(meta.provisional_note || '') +
      (meta.scenario_rule_note ? ' ' + esc(meta.scenario_rule_note) : '');
  }

  function renderScenarioBar() {
    var bar = $('scenarioFilterBar');
    if (!bar) return;
    var counts = (DATA.meta && DATA.meta.counts) || {};
    var meta = DATA.meta || {};
    var html = '<span class="filter-label">' + esc(dimensionLabel('scenario')) + '筛选</span>';
    html += '<button type="button" class="chip scenario-chip' + (!state.filter ? ' active' : '') +
      '" data-scenario-filter="" aria-pressed="' + (!state.filter) + '" title="显示全部主张与连线">全部' +
      '<span class="count">' + (counts.claims || 0) + '</span></button>';
    PRESENT.forEach(function (scenario) {
      var color = MV.colorFor(DATA, 'scenario', scenario.id);
      var active = state.filter === scenario.id;
      html += '<button type="button" class="chip scenario-chip' + (active ? ' active' : '') +
        '" data-scenario-filter="' + esc(scenario.id) + '" aria-pressed="' + active + '"' +
        ' style="--chip-color:' + color + ';--chip-tint:' + color + '1c"' +
        ' title="' + esc((scenario.description || '') + ' · ' + (meta.provisional_note || '')) + '">' +
        '<i class="swatch" style="background:' + color + '"></i>' + esc(scenario.label) +
        '<span class="count">' + scenario.claim_count + '</span></button>';
    });
    bar.innerHTML = html;
  }

  function renderGroupBar() {
    var bar = $('groupFilterBar');
    if (!bar) return;
    var counts = (DATA.meta && DATA.meta.counts) || {};
    var items = dimensionItems('group');
    var allActive = state.groups.length === 0;
    var html = '<span class="filter-label">' + esc(dimensionLabel('group') + '筛选') + '</span>';
    html += '<button type="button" class="chip group-chip' + (allActive ? ' active' : '') +
      '" data-group-filter="" aria-pressed="' + allActive + '" title="显示全部来源分组与主张">全部' +
      '<span class="count">' + (counts.sources || 0) + '</span></button>';
    items.forEach(function (item) {
      var color = MV.colorFor(DATA, 'group', item.value);
      var active = state.groups.indexOf(item.value) !== -1;
      var label = item.label || item.value;
      var title = (item.long_label || label) + ' · ' + item.source_count + ' 个来源 · ' + item.claim_count + ' 条主张';
      html += '<button type="button" class="chip group-chip' + (active ? ' active' : '') +
        '" data-group-filter="' + esc(item.value) + '" aria-pressed="' + active + '"' +
        ' style="--chip-color:' + color + ';--chip-tint:' + color + '1c"' +
        ' title="' + esc(title) + '">' +
        '<i class="swatch" style="background:' + color + '"></i>' + esc(label) +
        '<span class="count">' + item.source_count + '</span></button>';
    });
    bar.innerHTML = html;
  }

  function modelSourceCount(model) {
    var total = 0;
    if (model && model.sourceHits) {
      model.sourceHits.forEach(function (value) { if (value > 0) total++; });
    }
    return total;
  }

  function filterSummaryHtml(model) {
    var parts = [];
    if (model.groups && model.groups.length) {
      parts.push('来源分组 <b>' + model.groups.map(function (value) {
        return esc(groupFilterLabel(value));
      }).join('、') + '</b>');
    }
    if (model.scenarioActive) {
      var scenario = IDX.scenarios.get(state.filter);
      if (scenario) parts.push('临时场景 <b>' + esc(scenario.label) + '</b>');
    }
    return '筛选：' + parts.join(' · ');
  }

  function renderFilterBanner() {
    var el = $('filterBanner');
    if (!el) return;
    var model = getFilterModel();
    if (!model.active) {
      el.hidden = true;
      el.innerHTML = '';
      return;
    }
    el.hidden = false;
    el.innerHTML = '<span>' + filterSummaryHtml(model) + ' · 仅显示 ' +
      modelSourceCount(model) + ' 个来源主体、' + model.claims.length + ' 条主张与 ' +
      model.edges.length + ' 条连线</span>' +
      '<button type="button" class="btn" data-clear-filter>清除筛选</button>';
  }

  /* ---------- Detail panel ---------- */

  function detailHeadHtml(eyebrow, title, warn) {
    return '<div class="detail-head"><div><div class="d-eyebrow' + (warn ? ' warn' : '') + '">' + esc(eyebrow) +
      '</div><h2 class="d-title">' + esc(title) + '</h2></div>' +
      (state.selected ? '<button type="button" class="btn detail-clear" id="clearSelection" data-clear-selection>清除选择</button>' : '') +
      '</div>';
  }

  function statGridHtml(items, three) {
    return '<div class="stat-grid' + (three ? ' three' : '') + '">' + items.map(function (item) {
      return '<div class="stat"><b>' + esc(item[0]) + '</b><span>' + esc(item[1]) + '</span></div>';
    }).join('') + '</div>';
  }

  function barRow(label, value, max, color, opts) {
    opts = opts || {};
    var pct = max > 0 ? Math.max(2, Math.round(value / max * 100)) : 0;
    var cls = opts.clickable ? 'bar-row clickable' : 'bar-row';
    var attrs = opts.clickable ? ' data-select-' + opts.clickable + '="' + esc(opts.id) + '" role="button" tabindex="0"' : '';
    return '<div class="' + cls + '"' + attrs + '>' +
      '<span class="bar-label" title="' + esc(label) + '">' + esc(label) + '</span>' +
      '<div class="bar-track"><div class="bar-fill" style="width:' + pct + '%;background:' + color + '"></div></div>' +
      '<span class="bar-num">' + value + '</span></div>';
  }

  function sourceAuthorBase(author) {
    var label = String(author || '').trim();
    if (!label) return '';
    if (label.indexOf(',') !== -1) {
      var first = label.split(',')[0].trim();
      if (first) label = first + ' 等';
    }
    var marks = [['（', '）'], ['(', ')']];
    for (var i = 0; i < marks.length; i++) {
      var start = label.indexOf(marks[i][0]);
      if (start !== -1 && label.indexOf(marks[i][1], start + 1) !== -1) {
        var head = label.slice(0, start).trim();
        if (head) {
          label = head;
          break;
        }
      }
    }
    return label;
  }

  function sourceAffiliationParts(source) {
    var base = source.base_label || source.label || '';
    var parts = [];
    if (source.org && source.org !== base) parts.push(source.org);
    if (source.author && source.author !== source.org && source.author !== base &&
        sourceAuthorBase(source.author) !== base) {
      parts.push(source.author);
    }
    return parts;
  }

  function sourceInfoHtml(source) {
    var parts = sourceAffiliationParts(source).map(esc);
    parts.push(esc(source.published || '未注明日期'));
    return parts.join(' · ');
  }

  function nodeDateLabel(node) {
    if (node.first_date && node.last_date) {
      return node.first_date === node.last_date ? node.first_date : node.first_date + ' – ' + node.last_date;
    }
    return node.published || '未注明日期';
  }

  function nodeAffiliationParts(node) {
    var base = node.base_label || node.label || '';
    var orgs = node.orgs || (node.org ? [node.org] : []);
    return orgs.filter(function (org) { return org && org !== base; });
  }

  function nodeInfoHtml(node) {
    var parts = nodeAffiliationParts(node).map(esc);
    if ((node.source_count || 1) > 1) parts.push(esc(node.source_count + ' 篇来源'));
    parts.push(esc(nodeDateLabel(node)));
    return parts.join(' · ');
  }

  function evidenceBars(counts) {
    var rows = [];
    dimensionItems('evidence').forEach(function (item, index) {
      var value = (counts && counts[item.value]) || 0;
      if (value > 0) rows.push({ label: evidenceLabel(item.value), value: value, color: MV.colorFor(DATA, 'evidence', item.value), order: index });
    });
    if (!rows.length) return '';
    var max = Math.max.apply(null, rows.map(function (row) { return row.value; }));
    return rows.map(function (row) {
      return barRow(row.label, row.value, max, row.color, {});
    }).join('');
  }

  function groupBars(counts) {
    var rows = [];
    dimensionItems('group').forEach(function (item, index) {
      var value = (counts && counts[item.value]) || 0;
      if (value > 0) rows.push({ label: groupLabel(item.value), value: value, color: MV.colorFor(DATA, 'group', item.value), order: index });
    });
    if (!rows.length) return '';
    var max = Math.max.apply(null, rows.map(function (row) { return row.value; }));
    return rows.map(function (row) {
      return barRow(row.label, row.value, max, row.color, {});
    }).join('');
  }

  function scenarioBars(counts, untaggedCount) {
    var rows = [];
    (DATA.scenarios || []).forEach(function (scenario, index) {
      var value = (counts && counts[scenario.id]) || 0;
      if (value > 0) {
        rows.push({ label: scenario.label, value: value, color: MV.colorFor(DATA, 'scenario', scenario.id), order: index });
      }
    });
    if (untaggedCount > 0) {
      rows.push({ label: untaggedScenarioLabel(), value: untaggedCount, color: MV.NEUTRAL, order: 9999 });
    }
    if (!rows.length) return '';
    var max = Math.max.apply(null, rows.map(function (row) { return row.value; }));
    rows.sort(function (a, b) { return b.value - a.value || a.order - b.order; });
    return rows.map(function (row) {
      return barRow(row.label, row.value, max, row.color, {});
    }).join('');
  }

  function filterBannerHtml(totalText) {
    var model = getFilterModel();
    if (!model.active) return '';
    return '<div class="filter-banner detail-banner"><span>' + filterSummaryHtml(model) +
      ' · 仅显示命中的 ' + model.claims.length + ' 条主张' +
      (totalText ? '（' + esc(totalText) + '）' : '') + '</span>' +
      '<button type="button" class="btn" data-clear-filter>清除筛选</button></div>';
  }

  function claimSort(a, b) {
    return rankOf(METHOD_RANK, a.method_id) - rankOf(METHOD_RANK, b.method_id) ||
      (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  }

  function groupFilterExample() {
    var items = dimensionItems('group');
    if (!items.length) return '';
    if (items.length >= 4) {
      return '例如只选' + esc(items[1].label || items[1].value) + '，或同时选' +
        esc(items[2].label || items[2].value) + '与' + esc(items[3].label || items[3].value) + '看科技大厂';
    }
    if (items.length >= 2) {
      return '例如只选' + esc(items[0].label || items[0].value) + '，或同时选' +
        esc(items[0].label || items[0].value) + '与' + esc(items[1].label || items[1].value);
    }
    return '例如只选' + esc(items[0].label || items[0].value);
  }

  function howToReadHtml() {
    return '<h3 class="section-title">怎么读</h3><ul class="hint-list">' +
      '<li><b>悬停节点</b>：高亮相邻的节点与连线，其余变淡。</li>' +
      '<li><b>点击方法、作者或机构</b>：在右侧查看统计、分布与全部主张。</li>' +
      '<li><b>搜索</b>：按名称、作者、机构、方法文本或当前临时场景筛选节点。</li>' +
      '<li><b>来源分组筛选</b>：上方' + esc(dimensionLabel('group')) + '可多选，' + groupFilterExample() +
      '；可与' + esc(dimensionLabel('scenario')) + '筛选组合，每一行的「全部」只清除本行筛选。</li>' +
      '<li><b>场景筛选</b>：点击上方临时场景，只保留命中该场景的连线与主张。</li>' +
      '</ul>';
  }

  function compactHowToReadHtml() {
    var groupLabel = esc(dimensionLabel('group'));
    var scenarioLabel = esc(dimensionLabel('scenario'));
    return '<h3 class="section-title">怎么读</h3><ul class="hint-list">' +
      '<li><b>点按节点</b>：高亮相邻节点与连线，并在底部打开详情。</li>' +
      '<li><b>点按方法、作者或机构</b>：在底部详情查看统计、分布与全部主张。</li>' +
      '<li><b>拖动平移、双指缩放</b>：放大后显示来源名称；点底栏「全览」回到整张图。</li>' +
      '<li><b>搜索与筛选</b>：从底栏打开。搜索按名称、作者、机构、方法文本或当前' + scenarioLabel + '筛选节点；' +
      groupLabel + '可多选，' + groupFilterExample() + '；可与' + scenarioLabel +
      '筛选组合，每一行的「全部」只清除本行筛选。</li>' +
      '<li><b>' + scenarioLabel + '筛选</b>：只保留命中该' + scenarioLabel + '的连线与主张。</li>' +
      '</ul>';
  }

  function overviewHtml() {
    var meta = DATA.meta || {};
    var counts = meta.counts || {};
    var model = getFilterModel();
    var html = detailHeadHtml('图例与说明', '从一个节点开始探索', false);
    if (model.active) html += filterBannerHtml('');
    html += '<p class="d-desc">内圈是方法枢纽，外圈是来源节点。连线表示来源在某方法下有主张，连线越粗表示主张越多；节点大小按来源的主张数缩放。</p>';
    html += statGridHtml([
      [counts.methods || 0, '方法'],
      [graphSources().length, '作者/机构'],
      [counts.claims || 0, '主张'],
      [graphEdges().length, '主体-方法连线']
    ], false);
    html += howToReadHtml();
    html += '<div class="caveat"><b>临时场景：</b>' + esc(meta.provisional_note || '') + '</div>';
    if (meta.scenario_rule_note) html += '<div class="note-box">' + esc(meta.scenario_rule_note) + '</div>';
    if (PRESENT.length) {
      html += '<details class="rule-index"><summary>查看 ' + PRESENT.length + ' 个临时场景的规则与关键词</summary><div class="rule-index-body">';
      PRESENT.forEach(function (scenario) {
        var color = MV.colorFor(DATA, 'scenario', scenario.id);
        html += '<div class="rule-item"><div class="rule-item-head"><i class="legend-dot" style="background:' + color + '"></i>' +
          esc(scenario.label) + '<span class="muted">优先级 #' + (Number(scenario.priority) + 1) + ' · ' +
          scenario.claim_count + ' 条主张 · ' + scenario.source_count + ' 个来源</span></div>';
        if (scenario.description) html += '<div class="rule-item-desc">' + esc(scenario.description) + '</div>';
        html += '<div>' + (scenario.patterns || []).map(function (pattern) {
          return '<span class="pattern-chip">' + esc(pattern) + '</span>';
        }).join('') + '</div></div>';
      });
      html += '</div></details>';
    }
    return html;
  }

  function methodDetailHtml(id) {
    var method = IDX.methods.get(id);
    if (!method) return overviewHtml();
    var model = getFilterModel();
    var allClaims = IDX.claimsByMethod.get(id) || [];
    var claims = model.active ? allClaims.filter(function (claim) { return model.claimSet.has(claim.id); }) : allClaims;
    var sourceIds = new Set();
    claims.forEach(function (claim) { sourceIds.add(claim.source_id); });

    var sourceCount, claimCount, groupCount, evidenceCounts, groupCounts, scenarioCounts, untaggedCount;
    if (model.active) {
      claimCount = claims.length;
      sourceCount = sourceIds.size;
      evidenceCounts = {};
      groupCounts = {};
      scenarioCounts = {};
      untaggedCount = 0;
      sourceIds.forEach(function (sid) {
        var source = IDX.sources.get(sid);
        if (source) groupCounts[source.group] = (groupCounts[source.group] || 0) + 1;
      });
      claims.forEach(function (claim) {
        var source = IDX.sources.get(claim.source_id);
        if (source) evidenceCounts[source.evidence] = (evidenceCounts[source.evidence] || 0) + 1;
        var tags = claim.scenarios || [];
        if (!tags.length) untaggedCount++;
        tags.forEach(function (tag) { scenarioCounts[tag.id] = (scenarioCounts[tag.id] || 0) + 1; });
      });
      groupCount = Object.keys(groupCounts).length;
    } else {
      claimCount = method.claim_count;
      sourceCount = method.source_count;
      groupCount = method.group_count;
      evidenceCounts = method.evidence_counts || {};
      groupCounts = method.group_counts || {};
      scenarioCounts = method.scenario_counts || {};
      untaggedCount = allClaims.filter(function (claim) { return !(claim.scenarios || []).length; }).length;
    }
    var scenarioCount = (DATA.scenarios || []).filter(function (scenario) {
      return (scenarioCounts[scenario.id] || 0) > 0;
    }).length;

    var html = detailHeadHtml('方法 · METHOD', method.label, false);
    html += '<div class="d-id">' + esc(method.id) + '</div>';
    if (method.problem) html += '<div class="d-block"><span class="d-label">共同问题</span>' + esc(method.problem) + '</div>';
    if (method.method) html += '<div class="d-block"><span class="d-label">归并方法</span>' + esc(method.method) + '</div>';
    html += statGridHtml([
      [sourceCount, '来源'],
      [claimCount, '主张'],
      [groupCount, '来源分组'],
      [scenarioCount, '命中临时场景']
    ], false);
    if (model.active) html += filterBannerHtml('共 ' + method.claim_count + ' 条主张');

    html += '<h3 class="section-title">来源构成 <small>按来源数</small></h3>';
    html += groupBars(groupCounts) || '<div class="empty-state empty-state--small">暂无数据</div>';
    html += '<h3 class="section-title">证据构成 <small>按主张数</small></h3>';
    html += evidenceBars(evidenceCounts) || '<div class="empty-state empty-state--small">暂无数据</div>';
    html += '<h3 class="section-title">临时场景分布 <small>按主张标签数，一条主张最多 ' +
      esc(String((DATA.meta && DATA.meta.max_tags_per_claim) || 0)) + ' 个标签</small></h3>';
    html += scenarioBars(scenarioCounts, untaggedCount) || '<div class="empty-state empty-state--small">暂无数据</div>';

    html += '<h3 class="section-title">来源与主张 <small>' + claimCount + ' 条' + (model.active ? '（已筛选）' : '') + '</small></h3>';
    if (!claims.length) {
      html += '<div class="empty-state">' + (model.active ? '当前筛选下暂无命中的主张。' : '暂无主张。') + '</div>';
      return html;
    }
    var bySource = new Map();
    claims.forEach(function (claim) {
      var nodeId = nodeOfSource(claim.source_id);
      if (!bySource.has(nodeId)) bySource.set(nodeId, []);
      bySource.get(nodeId).push(claim);
    });
    var sourceIdsSorted = Array.from(bySource.keys()).sort(function (a, b) {
      var sa = NODES.get(a);
      var sb = NODES.get(b);
      var ga = sa ? rankOf(GROUP_RANK, sa.group) : 9999;
      var gb = sb ? rankOf(GROUP_RANK, sb.group) : 9999;
      return (ga - gb) || (rankOf(SOURCE_RANK, a) - rankOf(SOURCE_RANK, b)) || (a < b ? -1 : a > b ? 1 : 0);
    });
    sourceIdsSorted.forEach(function (sid) {
      var source = NODES.get(sid);
      if (!source) return;
      html += '<div class="src-block"><div class="src-head" data-select-source="' + esc(sid) + '" role="button" tabindex="0">' +
        '<b>' + esc(source.base_label || source.label) + '</b><span class="muted">' + nodeInfoHtml(source) + '</span>' +
        '<span class="badge"><i class="dot" style="background:' + MV.colorFor(DATA, 'evidence', source.evidence) + '"></i>' +
        esc(evidenceLabel(source.evidence)) + '</span></div>';
      bySource.get(sid).forEach(function (claim) {
        html += MV.claimCardHtml(claim, DATA, IDX, {});
      });
      html += '</div>';
    });
    return html;
  }

  function sourceDetailHtml(id) {
    var source = NODES.get(id);
    if (!source) return overviewHtml();
    var model = getFilterModel();
    var allClaims = (source.claim_ids || []).map(function (claimId) { return IDX.claims.get(claimId); }).filter(Boolean);
    var claims = model.active ? allClaims.filter(function (claim) { return model.claimSet.has(claim.id); }) : allClaims;
    var methodCounts, scenarioCounts, untaggedCount;
    if (model.active) {
      methodCounts = {};
      scenarioCounts = {};
      untaggedCount = 0;
      claims.forEach(function (claim) {
        methodCounts[claim.method_id] = (methodCounts[claim.method_id] || 0) + 1;
        var tags = claim.scenarios || [];
        if (!tags.length) untaggedCount++;
        tags.forEach(function (tag) { scenarioCounts[tag.id] = (scenarioCounts[tag.id] || 0) + 1; });
      });
    } else {
      methodCounts = source.method_counts || {};
      scenarioCounts = source.scenario_counts || {};
      untaggedCount = allClaims.filter(function (claim) { return !(claim.scenarios || []).length; }).length;
    }
    var methodCount = Object.keys(methodCounts).filter(function (key) { return methodCounts[key] > 0; }).length;
    var scenarioCount = (DATA.scenarios || []).filter(function (scenario) {
      return (scenarioCounts[scenario.id] || 0) > 0;
    }).length;

    var baseLabel = source.base_label || source.label;
    var html = detailHeadHtml('来源 · SOURCE', baseLabel, false);
    var titles = source.titles || (source.title ? [source.title] : []);
    if (titles.length === 1) html += '<div class="d-desc">' + esc(titles[0]) + '</div>';
    else if (titles.length > 1) html += '<div class="d-desc">' + source.source_count + ' 篇来源</div>';
    html += '<div class="badge-row">';
    (source.groups || [source.group]).forEach(function (group) {
      html += '<span class="badge"><i class="dot" style="background:' + MV.colorFor(DATA, 'group', group) + '"></i>' + esc(groupLabel(group)) + '</span>';
    });
    (source.evidences || [source.evidence]).forEach(function (evidence) {
      html += '<span class="badge"><i class="dot" style="background:' + MV.colorFor(DATA, 'evidence', evidence) + '"></i>' + esc(evidenceLabel(evidence)) + '</span>';
    });
    (source.formats || [source.format]).forEach(function (format) {
      html += '<span class="badge">' + esc(formatLabel(format)) + '</span>';
    });
    nodeAffiliationParts(source).forEach(function (org) {
      html += '<span class="badge">' + esc(org) + '</span>';
    });
    var hasDate = !!(source.first_date || source.last_date || source.published);
    html += '<span class="date-pill' + (hasDate ? '' : ' date-pill--undated') + '">' + esc(nodeDateLabel(source)) + '</span>';
    html += '</div>';

    if ((source.source_ids || []).length > 1) {
      html += '<h3 class="section-title">来源文章 <small>' + source.source_count + ' 篇</small></h3>';
      (source.source_ids || []).forEach(function (sid) {
        var member = IDX.sources.get(sid);
        if (!member) return;
        html += '<div class="src-block"><div class="src-head">' +
          '<a class="src-link" href="' + esc(member.url) + '" target="_blank" rel="noopener"><b>' + esc(member.title) + ' ↗</b></a>' +
          '<span class="muted">' + esc([member.published || '未注明日期', formatLabel(member.format), evidenceLabel(member.evidence)].join(' · ')) + '</span></div>';
        if (member.note) html += '<div class="note-box"><b>备注：</b>' + esc(member.note) + '</div>';
        html += '</div>';
      });
    } else {
      var member = IDX.sources.get(source.id);
      if (member) {
        if (member.note) html += '<div class="note-box"><b>备注：</b>' + esc(member.note) + '</div>';
        html += '<a class="d-link" href="' + esc(member.url) + '" target="_blank" rel="noopener">' + esc(member.url) + ' ↗</a>';
      }
    }

    html += statGridHtml([
      [claims.length, '主张'],
      [methodCount, '方法'],
      [scenarioCount, '临时场景']
    ], true);
    if (model.active) html += filterBannerHtml('共 ' + source.claim_count + ' 条主张');

    html += '<h3 class="section-title">主张的方法 <small>按该作者/机构的主张数</small></h3>';
    var methodRows = (DATA.methods || []).map(function (method, index) {
      return { method: method, value: methodCounts[method.id] || 0, order: index };
    }).filter(function (row) { return row.value > 0; });
    if (!methodRows.length) {
      html += '<div class="empty-state empty-state--small">暂无数据</div>';
    } else {
      methodRows.sort(function (a, b) { return b.value - a.value || a.order - b.order; });
      var maxMethod = Math.max.apply(null, methodRows.map(function (row) { return row.value; }));
      methodRows.forEach(function (row) {
        html += barRow(row.method.label, row.value, maxMethod, 'var(--accent)', { clickable: 'method', id: row.method.id });
      });
    }

    html += '<h3 class="section-title">临时场景分布 <small>按主张标签数</small></h3>';
    html += scenarioBars(scenarioCounts, untaggedCount) || '<div class="empty-state empty-state--small">暂无数据</div>';

    html += '<h3 class="section-title">主张 <small>' + claims.length + ' 条' + (model.active ? '（已筛选）' : '') + '</small></h3>';
    if (!claims.length) {
      html += '<div class="empty-state">' + (source.claim_count === 0 ? '暂无主张' : '当前筛选下暂无命中的主张。') + '</div>';
      return html;
    }
    var byMethod = new Map();
    claims.forEach(function (claim) {
      if (!byMethod.has(claim.method_id)) byMethod.set(claim.method_id, []);
      byMethod.get(claim.method_id).push(claim);
    });
    var methodIds = Array.from(byMethod.keys()).sort(function (a, b) {
      return rankOf(METHOD_RANK, a) - rankOf(METHOD_RANK, b) || (a < b ? -1 : a > b ? 1 : 0);
    });
    methodIds.forEach(function (mid) {
      var method = IDX.methods.get(mid);
      if (!method) return;
      html += '<div class="meth-head" data-select-method="' + esc(mid) + '" role="button" tabindex="0">' +
        esc(method.label) + ' <span class="muted">' + esc(mid) + '</span></div>';
      byMethod.get(mid).forEach(function (claim) {
        html += MV.claimCardHtml(claim, DATA, IDX, {});
      });
    });
    return html;
  }

  function scenarioDetailHtml(id) {
    var scenario = IDX.scenarios.get(id);
    if (!scenario) return overviewHtml();
    var model = getFilterModel();
    var scenarioClaims = (DATA.claims || []).filter(function (claim) {
      return (claim.scenarios || []).some(function (tag) { return tag.id === id; });
    }).sort(claimSort);
    var claims = model.active ? scenarioClaims.filter(function (claim) { return model.claimSet.has(claim.id); }) : scenarioClaims;
    var methodCounts;
    if (model.active) {
      methodCounts = {};
      claims.forEach(function (claim) {
        methodCounts[claim.method_id] = (methodCounts[claim.method_id] || 0) + 1;
      });
    } else {
      methodCounts = scenario.method_counts || {};
    }
    var methodRows = (DATA.methods || []).map(function (method, index) {
      return { method: method, value: methodCounts[method.id] || 0, order: index };
    }).filter(function (row) { return row.value > 0; });
    methodRows.sort(function (a, b) { return b.value - a.value || a.order - b.order; });
    var sourceCounts = new Map();
    claims.forEach(function (claim) {
      var nodeId = nodeOfSource(claim.source_id);
      sourceCounts.set(nodeId, (sourceCounts.get(nodeId) || 0) + 1);
    });
    var sourceRows = Array.from(sourceCounts.entries()).map(function (pair) {
      return { source: NODES.get(pair[0]), value: pair[1], rank: rankOf(SOURCE_RANK, pair[0]) };
    }).filter(function (row) { return !!row.source; });
    sourceRows.sort(function (a, b) { return b.value - a.value || a.rank - b.rank; });

    var meta = DATA.meta || {};
    var html = detailHeadHtml(dimensionLabel('scenario') + ' · PROVISIONAL', scenario.label, true);
    if (scenario.description) html += '<div class="d-desc">' + esc(scenario.description) + '</div>';
    html += '<div class="caveat"><b>待负责人确认。</b>' + esc(meta.provisional_note || '') + '</div>';
    if (meta.scenario_rule_note) html += '<div class="note-box">' + esc(meta.scenario_rule_note) + '</div>';
    html += '<div class="rule-box"><div class="rule-meta">规则优先级 #' + (Number(scenario.priority) + 1) + ' · ' +
      (scenario.patterns || []).length + ' 个关键词模式（不区分大小写）</div>' +
      (scenario.patterns || []).map(function (pattern) {
        return '<span class="pattern-chip">' + esc(pattern) + '</span>';
      }).join('') + '</div>';
    html += statGridHtml([
      [claims.length, '命中主张'],
      [methodRows.length, '涉及方法'],
      [sourceRows.length, '涉及来源']
    ], true);
    if (model.active) html += filterBannerHtml('共 ' + scenario.claim_count + ' 条主张');

    html += '<h3 class="section-title">方法分布 <small>按命中主张数</small></h3>';
    if (!methodRows.length) {
      html += '<div class="empty-state empty-state--small">暂无数据</div>';
    } else {
      var maxMethod = Math.max.apply(null, methodRows.map(function (row) { return row.value; }));
      var color = MV.colorFor(DATA, 'scenario', id);
      methodRows.forEach(function (row) {
        html += barRow(row.method.label, row.value, maxMethod, color, { clickable: 'method', id: row.method.id });
      });
    }

    html += '<h3 class="section-title">涉及来源 <small>点击查看来源</small></h3>';
    if (!sourceRows.length) {
      html += '<div class="empty-state empty-state--small">暂无数据</div>';
    } else {
      html += '<div class="source-chip-list">';
      sourceRows.forEach(function (row) {
        html += '<button type="button" class="source-chip" data-select-source="' + esc(row.source.id) + '">' +
          '<i class="legend-dot" style="background:' + MV.sourceColor(DATA, row.source, state.dim) + '"></i>' +
          esc(row.source.label) + ' <span>' + row.value + '</span></button>';
      });
      html += '</div>';
    }

    html += '<h3 class="section-title">命中的主张 <small>' + claims.length + ' 条</small></h3>';
    if (!claims.length) {
      html += '<div class="empty-state">' + (model.active ? '当前筛选下暂无命中的主张。' : '这个临时场景没有命中的主张。') + '</div>';
    } else {
      claims.forEach(function (claim) {
        html += MV.claimCardHtml(claim, DATA, IDX, { showSource: true, showMethod: true });
      });
    }
    return html;
  }

  function renderDetail(resetScroll) {
    var el = $('detail');
    if (!el) return;
    var previousScroll = el.scrollTop;
    var sel = state.selected;
    var html;
    if (!sel) html = overviewHtml();
    else if (sel.type === 'method') html = methodDetailHtml(sel.id);
    else if (sel.type === 'source') html = sourceDetailHtml(sel.id);
    else if (sel.type === 'scenario') html = scenarioDetailHtml(sel.id);
    else html = overviewHtml();
    if (isCompact()) {
      html = '<div class="sheet-bar"><span class="sheet-handle" aria-hidden="true"></span>' +
        '<span class="sheet-title">详情</span>' +
        '<button type="button" class="sheet-close" id="detailClose" aria-label="关闭详情并清除选择">×</button></div>' +
        '<div class="detail-content">' + html + '</div>';
    }
    el.innerHTML = html;
    el.scrollTop = resetScroll === false ? previousScroll : 0;
    syncChrome();
  }

  /* ---------- Tooltip ---------- */

  function tooltipHtml(entity) {
    if (!entity) return '';
    var model = getFilterModel();
    if (entity.type === 'method') {
      var method = IDX.methods.get(entity.id);
      if (!method) return '';
      var html = '<b>' + esc(method.label) + '</b><span class="tip-sub">' + esc(method.id) + '</span>' +
        '<div class="tip-line">' + method.source_count + ' 个来源 · ' + method.claim_count + ' 条主张</div>';
      if (model.active) {
        var hits = model.methodHits.get(method.id) || 0;
        html += '<div class="tip-line">筛选中：' + (hits ? '命中 ' + hits + ' 条' : '无命中') + '</div>';
      }
      if (method.problem) html += '<div class="tip-line">' + esc(method.problem) + '</div>';
      html += '<div class="tip-hint">悬停高亮邻居，点击查看详情与全部主张</div>';
      return html;
    }
    if (entity.type === 'source') {
      var source = NODES.get(entity.id);
      if (!source) return '';
      var baseLabel = source.base_label || source.label;
      var out = '<b>' + esc(baseLabel) + '</b>';
      var sub = nodeAffiliationParts(source).map(esc);
      if (sub.length) out += '<div class="tip-sub">' + sub.join(' · ') + '</div>';
      var titles = source.titles || (source.title ? [source.title] : []);
      if (titles.length === 1) out += '<div class="tip-line">' + esc(titles[0]) + '</div>';
      else if (titles.length > 1) {
        out += '<div class="tip-line">' + esc(titles.slice(0, 2).join('；') + (titles.length > 2 ? ' 等 ' + titles.length + ' 篇' : '')) + '</div>';
      }
      out += '<div class="tip-line">' + esc(groupLabel(source.group)) + ' · ' + esc(evidenceLabel(source.evidence)) +
        ' · ' + esc(nodeDateLabel(source)) + '</div>';
      out += '<div class="tip-line">' + source.claim_count + ' 条主张 · ' +
        (source.method_ids ? source.method_ids.length : 0) + ' 个方法' +
        (source.source_count > 1 ? ' · ' + source.source_count + ' 篇来源' : '') + '</div>';
      if (model.active) {
        var sourceHits = model.sourceHits.get(source.id) || 0;
        out += '<div class="tip-line">筛选命中：' + (sourceHits ? sourceHits + ' 条' : '无') + '</div>';
      }
      if (source.claim_count === 0) out += '<div class="tip-line">暂无主张</div>';
      out += '<div class="tip-hint">点击查看来源详情</div>';
      return out;
    }
    return '';
  }

  function showTooltip(entity, event) {
    if (isCompact()) return;
    var tip = $('tooltip');
    if (!tip) return;
    tip.innerHTML = tooltipHtml(entity);
    tip.style.display = 'block';
    moveTooltip(event);
  }

  function moveTooltip(event) {
    var tip = $('tooltip');
    if (!tip || tip.style.display !== 'block') return;
    var pad = 14;
    var w = tip.offsetWidth || 280;
    var h = tip.offsetHeight || 90;
    var x = event.clientX + pad;
    var y = event.clientY + pad;
    if (x + w > window.innerWidth - 8) x = event.clientX - w - pad;
    if (y + h > window.innerHeight - 8) y = event.clientY - h - pad;
    tip.style.left = Math.max(6, x) + 'px';
    tip.style.top = Math.max(6, y) + 'px';
  }

  function hideTooltip() {
    var tip = $('tooltip');
    if (tip) tip.style.display = 'none';
  }

  /* ---------- State changes ---------- */

  function updateDebug() {
    state.matchCount = state.matches ? state.matches.size : null;
    state.mode = isCompact() ? 'compact' : 'desktop';
    window.__graphState = state;
  }

  function filterActiveCount() {
    var count = (state.groups || []).length;
    if (state.filter && PRESENT.some(function (scenario) { return scenario.id === state.filter; })) count++;
    return count;
  }

  function syncToolbar() {
    var buttons = document.querySelectorAll('.mobile-toolbar [data-toolbar]');
    for (var i = 0; i < buttons.length; i++) {
      var btn = buttons[i];
      var key = btn.dataset.toolbar;
      if (key === 'fit') continue;
      var open = state.overlay === key;
      btn.classList.toggle('active', open);
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }
  }

  function syncChrome() {
    var compact = isCompact();
    state.mode = compact ? 'compact' : 'desktop';
    document.body.dataset.overlay = compact && state.overlay ? state.overlay : '';
    var detail = $('detail');
    if (detail) {
      // On a phone the sheet yields to an open overlay; it returns collapsed when the overlay closes.
      if (compact) {
        var sheetOpen = !!(state.selected && !state.overlay);
        detail.dataset.open = sheetOpen ? 'true' : 'false';
        if (sheetOpen) detail.dataset.detent = state.sheetDetent;
      } else {
        delete detail.dataset.open;
        delete detail.dataset.detent;
      }
    }
    var count = filterActiveCount();
    var badge = $('filterBadge');
    if (badge) {
      badge.textContent = count ? String(count) : '';
      badge.hidden = count === 0;
    }
    var filterBtn = document.querySelector('.mobile-toolbar [data-toolbar="filter"]');
    if (filterBtn) {
      filterBtn.setAttribute('aria-label', count ? '筛选，' + count + ' 项已启用' : '筛选');
    }
    syncToolbar();
    if (compact && LAYOUT && LAYOUT.compact) updateSourceLabels();
    updateDebug();
  }

  function blurSearchInput() {
    var active = document.activeElement;
    if (active && active.id === 'search' && active.blur) active.blur();
  }

  function setOverlay(name) {
    if (!isCompact()) {
      state.overlay = null;
      syncChrome();
      return;
    }
    var next = state.overlay === name ? null : name;
    state.overlay = next || null;
    if (next) resetSheetDetent(true);
    syncChrome();
    if (state.overlay === 'search') {
      renderSearchResults();
      var input = $('search');
      if (input) input.focus();
    } else {
      blurSearchInput();
    }
  }

  function closeOverlay() {
    if (!state.overlay) return;
    state.overlay = null;
    blurSearchInput();
    syncChrome();
  }

  function placeSearchWrap() {
    var wrap = document.querySelector('.search-wrap');
    if (!wrap) return;
    var target = isCompact() ? $('searchPanelBody') : document.querySelector('.controls-line');
    if (target && wrap.parentNode !== target) target.appendChild(wrap);
  }

  function renderAll() {
    hideTooltip();
    state.matches = computeMatches(state.query);
    renderHeader();
    renderDimControls();
    renderSearchUi();
    renderLegend();
    renderGroupBar();
    renderScenarioBar();
    renderFilterBanner();
    renderCaveatNotes();
    renderGraph();
    applyFocusClasses();
    renderDetail(true);
    renderEmptyState();
    syncChrome();
    updateDebug();
  }

  function selectEntity(type, id, opts) {
    opts = opts || {};
    if (type === 'method' && !IDX.methods.has(id)) return;
    if (type === 'source' && !NODES.has(id)) return;
    if (type === 'scenario' && !IDX.scenarios.has(id)) return;
    var prev = state.selected;
    if (!prev || prev.type !== type || prev.id !== id) prepareSheetForNewSelection();
    state.selected = { type: type, id: id };
    state.hovered = null;
    hideTooltip();
    applyFocusClasses();
    renderDetail(true);
    syncChrome();
    if (isCompact() && (type === 'method' || type === 'source')) {
      ensureSelectionVisible(opts.reveal === 'center' ? 'center' : 'minimal');
    }
    updateDebug();
  }

  function clearSelection() {
    if (!state.selected) return;
    state.selected = null;
    state.hovered = null;
    stopCameraAnim();
    resetSheetDetent(true);
    hideTooltip();
    applyFocusClasses();
    renderDetail(true);
    syncChrome();
    updateDebug();
  }

  function setFilter(id) {
    var next = id && PRESENT.some(function (scenario) { return scenario.id === id; }) ? id : null;
    state.filter = next;
    state.hovered = null;
    hideTooltip();
    if (next) {
      if (!state.selected || state.selected.type === 'scenario') state.selected = { type: 'scenario', id: next };
    } else if (state.selected && state.selected.type === 'scenario') {
      state.selected = null;
    }
    renderAll();
  }

  function toggleGroup(value) {
    var items = dimensionItems('group');
    var valid = items.some(function (item) { return item.value === value; });
    if (!valid) return;
    var current = state.groups.slice();
    var index = current.indexOf(value);
    if (index === -1) current.push(value);
    else current.splice(index, 1);
    state.groups = items.map(function (item) { return item.value; }).filter(function (itemValue) {
      return current.indexOf(itemValue) !== -1;
    });
    state.hovered = null;
    hideTooltip();
    renderAll();
  }

  function clearGroups() {
    if (!state.groups.length) return;
    state.groups = [];
    state.hovered = null;
    hideTooltip();
    renderAll();
  }

  function clearFilter() {
    if (!state.filter && !state.groups.length && !(state.selected && state.selected.type === 'scenario')) return;
    state.filter = null;
    state.groups = [];
    if (state.selected && state.selected.type === 'scenario') state.selected = null;
    state.hovered = null;
    hideTooltip();
    renderAll();
  }

  function refreshSearch() {
    var input = $('search');
    state.query = input ? input.value : '';
    state.matches = computeMatches(state.query);
    renderSearchUi();
    renderEmptyState();
    applyFocusClasses();
    updateDebug();
  }

  function clearSearch(focusInput) {
    state.query = '';
    state.matches = null;
    var input = $('search');
    if (input) {
      input.value = '';
      if (focusInput) input.focus();
    }
    renderSearchUi();
    renderEmptyState();
    applyFocusClasses();
    updateDebug();
  }

  /* ---------- Compact touch gestures ---------- */

  function localPoint(clientX, clientY) {
    var svg = $('graph');
    if (!svg) return { x: 0, y: 0, rect: null };
    var rect = svg.getBoundingClientRect();
    return { x: clientX - rect.left, y: clientY - rect.top, rect: rect };
  }

  function hitTestLocal(lx, ly, rect) {
    if (!LAYOUT || !rect) return null;
    var cam = state.camera;
    var sx = cam.x + (lx - rect.width / 2) / cam.k;
    var sy = cam.y + (ly - rect.height / 2) / cam.k;
    var bestMethod = null;
    var bestMethodDist = Infinity;
    LAYOUT.methods.forEach(function (m) {
      var pad = 4 / cam.k;
      if (sx >= m.x - m.w / 2 - pad && sx <= m.x + m.w / 2 + pad && sy >= m.y - m.h / 2 - pad && sy <= m.y + m.h / 2 + pad) {
        var dist = Math.hypot((sx - m.x) * cam.k, (sy - m.y) * cam.k);
        if (dist < bestMethodDist) {
          bestMethodDist = dist;
          bestMethod = m;
        }
      }
    });
    if (bestMethod) return { type: 'method', id: bestMethod.id };
    var bestSource = null;
    var bestSourceDist = Infinity;
    LAYOUT.sources.forEach(function (s) {
      var dx = (sx - s.x) * cam.k;
      var dy = (sy - s.y) * cam.k;
      var dist = Math.hypot(dx, dy);
      var hitR = Math.max(18, Math.min(34, cam.k * (s.r + 12)));
      if (dist <= hitR && dist < bestSourceDist) {
        bestSourceDist = dist;
        bestSource = s;
      }
    });
    if (bestSource) return { type: 'source', id: bestSource.id };
    return null;
  }

  function handleCanvasTap(clientX, clientY) {
    if (!isCompact()) return;
    if (state.overlay) {
      closeOverlay();
      return;
    }
    var local = localPoint(clientX, clientY);
    var hit = hitTestLocal(local.x, local.y, local.rect);
    if (hit) {
      selectEntity(hit.type, hit.id, { reveal: 'minimal' });
    } else if (state.selected) {
      clearSelection();
    }
  }

  function pinchState() {
    var ids = Array.from(pointers.keys());
    var a = pointers.get(ids[0]);
    var b = pointers.get(ids[1]);
    if (!a || !b) return null;
    var local = localPoint((a.x + b.x) / 2, (a.y + b.y) / 2);
    var rect = local.rect;
    if (!rect) return null;
    var cam = state.camera;
    return {
      startDist: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)),
      startK: cam.k,
      anchorX: cam.x + (local.x - rect.width / 2) / cam.k,
      anchorY: cam.y + (local.y - rect.height / 2) / cam.k
    };
  }

  function pointerPair() {
    var ids = Array.from(pointers.keys());
    var a = pointers.get(ids[0]);
    var b = pointers.get(ids[1]);
    if (!a || !b) return null;
    var local = localPoint((a.x + b.x) / 2, (a.y + b.y) / 2);
    if (!local.rect) return null;
    return {
      dist: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)),
      midX: local.x,
      midY: local.y,
      rect: local.rect
    };
  }

  function onSvgPointerDown(event) {
    if (!isCompact()) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    if (event.preventDefault) event.preventDefault();
    stopCameraAnim();
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    try {
      if (event.currentTarget.setPointerCapture) event.currentTarget.setPointerCapture(event.pointerId);
    } catch (error) { /* ignore capture errors */ }
    if (pointers.size === 1) {
      gesture = {
        mode: 'pending',
        pointerId: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        startCam: { k: state.camera.k, x: state.camera.x, y: state.camera.y },
        consumed: !!state.overlay
      };
    } else if (pointers.size === 2) {
      gesture = { mode: 'pinch', consumed: true, pinch: pinchState() };
    } else {
      gesture = { mode: 'consume', consumed: true };
    }
  }

  function onSvgPointerMove(event) {
    if (!isCompact()) return;
    if (!pointers.has(event.pointerId)) return;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (!gesture) return;
    if (event.preventDefault) event.preventDefault();
    if (gesture.mode === 'pinch') {
      if (pointers.size >= 2) {
        var pair = pointerPair();
        if (!pair || !gesture.pinch) return;
        var rect = pair.rect;
        var nextK = clamp(gesture.pinch.startK * pair.dist / gesture.pinch.startDist, state.fitK, MAX_K);
        if (nextK <= state.fitK + 0.0005) {
          // Pinching out past fit snaps back to the centred overview.
          state.camera.k = state.fitK;
          state.camera.x = LAYOUT.width / 2;
          state.camera.y = LAYOUT.height / 2;
        } else {
          state.camera.k = nextK;
          state.camera.x = gesture.pinch.anchorX - (pair.midX - rect.width / 2) / nextK;
          state.camera.y = gesture.pinch.anchorY - (pair.midY - rect.height / 2) / nextK;
        }
        clampCameraTo(state.camera);
        applyCameraView();
      }
      return;
    }
    if (gesture.mode === 'pending' || gesture.mode === 'pan') {
      if (pointers.size !== 1) return;
      var dx = event.clientX - gesture.startX;
      var dy = event.clientY - gesture.startY;
      if (gesture.mode === 'pending') {
        if (Math.hypot(dx, dy) <= 8) return;
        gesture.mode = 'pan';
      }
      state.camera.k = gesture.startCam.k;
      state.camera.x = gesture.startCam.x - dx / gesture.startCam.k;
      state.camera.y = gesture.startCam.y - dy / gesture.startCam.k;
      clampCameraTo(state.camera);
      applyCameraView();
    }
  }

  function onSvgPointerEnd(event) {
    if (!isCompact()) return;
    if (!pointers.has(event.pointerId)) return;
    pointers.delete(event.pointerId);
    try {
      if (event.currentTarget.releasePointerCapture && event.currentTarget.hasPointerCapture &&
          event.currentTarget.hasPointerCapture(event.pointerId)) {
        event.currentTarget.releasePointerCapture(event.pointerId);
      }
    } catch (error) { /* ignore */ }
    if (!gesture) return;
    if (gesture.mode === 'pinch') {
      if (pointers.size === 1) {
        var remainingId = Array.from(pointers.keys())[0];
        var rem = pointers.get(remainingId);
        gesture = {
          mode: 'pan',
          pointerId: remainingId,
          startX: rem.x,
          startY: rem.y,
          startCam: { k: state.camera.k, x: state.camera.x, y: state.camera.y },
          consumed: true
        };
      } else if (pointers.size === 0) {
        gesture = null;
      }
      return;
    }
    if (gesture.mode === 'pan' || gesture.mode === 'consume') {
      if (pointers.size === 1) {
        var restId = Array.from(pointers.keys())[0];
        var rest = pointers.get(restId);
        gesture = {
          mode: 'pan',
          pointerId: restId,
          startX: rest.x,
          startY: rest.y,
          startCam: { k: state.camera.k, x: state.camera.x, y: state.camera.y },
          consumed: true
        };
      } else if (pointers.size === 0) {
        gesture = null;
      }
      return;
    }
    if (gesture.mode === 'pending') {
      if (pointers.size > 0) return;
      var consumed = gesture.consumed;
      var tapX = gesture.startX;
      var tapY = gesture.startY;
      gesture = null;
      if (consumed || event.type === 'pointercancel') return;
      handleCanvasTap(tapX, tapY);
    }
  }

  /* ---------- Events ---------- */

  function preventCanvasGesture(event) {
    if (!isCompact()) return;
    var t = event.target;
    if (t && t.closest && t.closest('#graph') && event.preventDefault) event.preventDefault();
  }

  function onViewportResize() {
    if (!DATA || !LAYOUT || !isCompact()) return;
    if (resizeRaf) cancelAnimationFrame(resizeRaf);
    resizeRaf = requestAnimationFrame(function () {
      resizeRaf = null;
      if (!DATA || !LAYOUT || !isCompact() || !LAYOUT.compact) return;
      var canvas = canvasSize();
      if (!canvas.w || !canvas.h) return;
      var newFit = Math.min(canvas.w / LAYOUT.width, canvas.h / LAYOUT.height);
      if (!isFinite(newFit) || newFit <= 0) return;
      var wasAtFit = Math.abs(state.camera.k - state.fitK) < 0.004;
      if (wasAtFit || state.camera.k <= newFit + 0.004) {
        fitCamera();
      } else {
        clampCameraTo(state.camera);
      }
      updateSheetMetrics();
      applyCameraView();
    });
  }

  function onModeChange() {
    if (!DATA) return;
    var compact = isCompact();
    var nextMode = compact ? 'compact' : 'desktop';
    if (state.mode === nextMode && LAYOUT && (!!LAYOUT.compact) === compact) return;
    stopCameraAnim();
    stopSheetAnim();
    sheetDrag = null;
    gesture = null;
    pointers.clear();
    state.mode = nextMode;
    state.overlay = null;
    state.hovered = null;
    state.matches = computeMatches(state.query);
    hideTooltip();
    blurSearchInput();
    resetSheetDetent();
    var modeDetail = $('detail');
    if (modeDetail && !compact) delete modeDetail.dataset.detent;
    updateSheetMetrics();
    LAYOUT = computeLayout(DATA, compact ? { compact: true } : undefined);
    placeSearchWrap();
    if (compact) fitCamera();
    renderAll();
    if (compact && state.selected) ensureSelectionVisible('minimal');
  }

  function wireEvents() {
    var dimSeg = $('dimSeg');
    if (dimSeg) {
      dimSeg.addEventListener('click', function (event) {
        var btn = event.target.closest ? event.target.closest('button[data-dim]') : null;
        if (!btn || btn.dataset.dim === state.dim) return;
        state.dim = btn.dataset.dim;
        state.hovered = null;
        hideTooltip();
        renderDimControls();
        renderLegend();
        renderGraph();
        applyFocusClasses();
        renderDetail(false);
        updateDebug();
      });
    }

    var search = $('search');
    if (search) {
      search.addEventListener('input', refreshSearch);
    }
    var searchClear = $('searchClear');
    if (searchClear) {
      searchClear.addEventListener('click', function () { clearSearch(true); });
    }
    var searchResults = $('searchResults');
    if (searchResults) {
      searchResults.addEventListener('click', function (event) {
        var btn = event.target.closest ? event.target.closest('[data-result-type]') : null;
        if (!btn) return;
        var type = btn.getAttribute('data-result-type');
        var id = btn.getAttribute('data-result-id');
        closeOverlay();
        selectEntity(type, id, { reveal: 'center' });
        syncChrome();
      });
    }
    var emptyClear = $('emptyClear');
    if (emptyClear) {
      emptyClear.addEventListener('click', function () {
        var box = $('graphEmpty');
        if (box && box.dataset.action === 'filter') clearFilter();
        else clearSearch(false);
      });
    }

    var scenarioBar = $('scenarioFilterBar');
    if (scenarioBar) {
      scenarioBar.addEventListener('click', function (event) {
        var btn = event.target.closest ? event.target.closest('button[data-scenario-filter]') : null;
        if (!btn) return;
        setFilter(btn.dataset.scenarioFilter || null);
      });
    }

    var groupBar = $('groupFilterBar');
    if (groupBar) {
      groupBar.addEventListener('click', function (event) {
        var btn = event.target.closest ? event.target.closest('button[data-group-filter]') : null;
        if (!btn) return;
        var value = btn.dataset.groupFilter || '';
        if (!value) clearGroups();
        else toggleGroup(value);
      });
    }

    var toolbar = $('mobileToolbar');
    if (toolbar) {
      toolbar.addEventListener('click', function (event) {
        var btn = event.target.closest ? event.target.closest('[data-toolbar]') : null;
        if (!btn) return;
        var action = btn.dataset.toolbar;
        if (action === 'fit') {
          stopCameraAnim();
          state.overlay = null;
          blurSearchInput();
          if (isCompact()) {
            fitCamera();
            clampCameraTo(state.camera);
            applyCameraView();
          }
          syncChrome();
          return;
        }
        setOverlay(action);
      });
    }

    var detail = $('detail');
    if (detail) {
      detail.addEventListener('pointerdown', onSheetPointerDown);
      detail.addEventListener('click', function (event) {
        var el = event.target.closest ? event.target.closest('[data-select-source],[data-select-method]') : null;
        if (!el) return;
        if (el.hasAttribute('data-select-source')) selectEntity('source', el.getAttribute('data-select-source'));
        else if (el.hasAttribute('data-select-method')) selectEntity('method', el.getAttribute('data-select-method'));
      });
      detail.addEventListener('keydown', function (event) {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        var el = event.target.closest ? event.target.closest('[data-select-source],[data-select-method]') : null;
        if (!el) return;
        event.preventDefault();
        if (el.hasAttribute('data-select-source')) selectEntity('source', el.getAttribute('data-select-source'));
        else if (el.hasAttribute('data-select-method')) selectEntity('method', el.getAttribute('data-select-method'));
      });
    }

    document.addEventListener('click', function (event) {
      var closeOverlayBtn = event.target.closest ? event.target.closest('[data-close-overlay]') : null;
      if (closeOverlayBtn) {
        closeOverlay();
        return;
      }
      var detailClose = event.target.closest ? event.target.closest('#detailClose') : null;
      if (detailClose) {
        clearSelection();
        return;
      }
      var clearFilterBtn = event.target.closest ? event.target.closest('[data-clear-filter]') : null;
      if (clearFilterBtn) {
        clearFilter();
        return;
      }
      var clearSelectionBtn = event.target.closest ? event.target.closest('[data-clear-selection]') : null;
      if (clearSelectionBtn) clearSelection();
    });

    document.addEventListener('pointerdown', function (event) {
      if (!isCompact() || !state.overlay) return;
      var t = event.target;
      if (t && t.closest && (t.closest('[data-overlay-panel]') || t.closest('.mobile-toolbar'))) return;
      state.overlay = null;
      blurSearchInput();
      syncChrome();
    });

    var svg = $('graph');
    if (svg) {
      svg.addEventListener('mouseover', function (event) {
        if (isCompact()) return;
        var g = event.target.closest ? event.target.closest('.node') : null;
        if (!g) return;
        var entity = { type: g.dataset.type, id: g.dataset.id };
        if (!state.hovered || state.hovered.type !== entity.type || state.hovered.id !== entity.id) {
          state.hovered = entity;
          applyFocusClasses();
          showTooltip(entity, event);
        }
      });
      svg.addEventListener('mousemove', function (event) {
        if (isCompact()) return;
        if (state.hovered) moveTooltip(event);
      });
      svg.addEventListener('mouseout', function (event) {
        if (isCompact()) return;
        var g = event.target.closest ? event.target.closest('.node') : null;
        if (!g) return;
        var to = event.relatedTarget;
        if (to && g.contains && g.contains(to)) return;
        if (state.hovered) {
          state.hovered = null;
          applyFocusClasses();
          hideTooltip();
        }
      });
      svg.addEventListener('click', function (event) {
        if (isCompact()) return;
        var g = event.target.closest ? event.target.closest('.node') : null;
        if (!g) {
          if (state.selected) clearSelection();
          return;
        }
        selectEntity(g.dataset.type, g.dataset.id);
      });
      svg.addEventListener('keydown', function (event) {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        var g = event.target.closest ? event.target.closest('.node') : null;
        if (!g) return;
        event.preventDefault();
        selectEntity(g.dataset.type, g.dataset.id, { reveal: 'minimal' });
      });
      svg.addEventListener('pointerdown', onSvgPointerDown);
      svg.addEventListener('pointermove', onSvgPointerMove);
      svg.addEventListener('pointerup', onSvgPointerEnd);
      svg.addEventListener('pointercancel', onSvgPointerEnd);
      svg.addEventListener('dragstart', function (event) {
        if (isCompact()) event.preventDefault();
      });
    }

    document.addEventListener('keydown', function (event) {
      if (event.key !== 'Escape') return;
      if (isCompact() && state.overlay) {
        closeOverlay();
        return;
      }
      if (state.query) clearSearch(false);
      else if (state.selected) clearSelection();
      else if (state.filter || state.groups.length) clearFilter();
    });

    window.addEventListener('resize', onViewportResize);
    window.addEventListener('orientationchange', function () {
      setTimeout(onViewportResize, 80);
    });
    document.addEventListener('gesturestart', preventCanvasGesture, { passive: false });
    document.addEventListener('gesturechange', preventCanvasGesture, { passive: false });
    if (compactQuery) {
      if (compactQuery.addEventListener) compactQuery.addEventListener('change', onModeChange);
      else if (compactQuery.addListener) compactQuery.addListener(onModeChange);
    }
    if (window.ResizeObserver) {
      var wrap = $('graphWrap');
      if (wrap) {
        if (resizeObserver) resizeObserver.disconnect();
        resizeObserver = new ResizeObserver(function () { onViewportResize(); });
        resizeObserver.observe(wrap);
      }
    }
  }

  /* ---------- Init ---------- */

  function render(data) {
    DATA = data;
    IDX = MV.buildIndex(data);
    PRESENT = (data.scenarios || []).filter(function (scenario) { return scenario.claim_count > 0; });
    BASE_MODEL = null;
    FILTER_CACHE = new Map();
    NODES = new Map(graphSources().map(function (source) { return [source.id, source]; }));
    SOURCE_RANK = new Map(graphSources().map(function (source, index) { return [source.id, index]; }));
    METHOD_RANK = new Map((data.methods || []).map(function (method, index) { return [method.id, index]; }));
    GROUP_RANK = new Map(((data.labels && data.labels.group_order) || []).map(function (value, index) { return [value, index]; }));
    state.mode = isCompact() ? 'compact' : 'desktop';
    state.sheetDetent = 'expanded';
    LAYOUT = computeLayout(data, state.mode === 'compact' ? { compact: true } : undefined);
    placeSearchWrap();
    wireEvents();
    updateSheetMetrics();
    if (state.mode === 'compact') fitCamera();
    renderAll();
    if (state.mode === 'compact' && state.selected) ensureSelectionVisible('minimal');
  }

  MV.setupPage(render);
})();
