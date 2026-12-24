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

  var state = {
    dim: 'group',
    query: '',
    selected: null,
    filter: null,
    groups: [],
    hovered: null,
    matches: null
  };
  window.__graphState = state;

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

  function computeLayout(data) {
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
      out += '<g class="' + cls + '" data-type="method" data-id="' + esc(method.id) + '" data-claim-count="' + method.claim_count +
        '" role="button" tabindex="0" aria-label="' + esc(method.label + '，' + method.claim_count + ' 条主张') + '">' +
        '<rect class="pill" x="' + num(x) + '" y="' + num(y) + '" width="' + num(ml.w) + '" height="' + num(ml.h) + '" rx="' + Math.min(22, ml.h / 2).toFixed(1) + '"/>';
      if (ml.lines.length > 1) {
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
      out += '<g class="' + cls + '" data-type="source" data-id="' + esc(source.id) + '" data-claim-count="' + source.claim_count +
        '" role="button" tabindex="0" aria-label="' + esc(source.label + '，' + source.claim_count + ' 条主张') + '">' +
        '<circle class="hit" cx="' + num(sl.x) + '" cy="' + num(sl.y) + '" r="' + num(sl.r + 10) + '" fill="transparent"/>' +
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
    svg.setAttribute('viewBox', '0 0 ' + LAYOUT.width + ' ' + LAYOUT.height);
    svg.innerHTML = buildSvg();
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
    if (!countEl) return;
    if (state.query.trim()) {
      countEl.textContent = state.matches && state.matches.size
        ? '匹配 ' + state.matches.size + ' 个节点'
        : '无匹配节点';
    } else {
      countEl.textContent = '';
    }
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
    bar.innerHTML = '<div class="legend-group"><span class="legend-title">着色：' + esc(dimensionLabel(dim)) + '</span>' +
      items + scenarioNote + '</div>' + edgeLegend + caveat;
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
    html += '<h3 class="section-title">怎么读</h3><ul class="hint-list">' +
      '<li><b>悬停节点</b>：高亮相邻的节点与连线，其余变淡。</li>' +
      '<li><b>点击方法、作者或机构</b>：在右侧查看统计、分布与全部主张。</li>' +
      '<li><b>搜索</b>：按名称、作者、机构、方法文本或当前临时场景筛选节点。</li>' +
      '<li><b>来源分组筛选</b>：上方' + esc(dimensionLabel('group')) + '可多选，' + groupFilterExample() +
      '；可与' + esc(dimensionLabel('scenario')) + '筛选组合，每一行的「全部」只清除本行筛选。</li>' +
      '<li><b>场景筛选</b>：点击上方临时场景，只保留命中该场景的连线与主张。</li>' +
      '</ul>';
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
    el.innerHTML = html;
    el.scrollTop = resetScroll === false ? previousScroll : 0;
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
    window.__graphState = state;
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
    renderGraph();
    applyFocusClasses();
    renderDetail(true);
    renderEmptyState();
    updateDebug();
  }

  function selectEntity(type, id) {
    if (type === 'method' && !IDX.methods.has(id)) return;
    if (type === 'source' && !NODES.has(id)) return;
    if (type === 'scenario' && !IDX.scenarios.has(id)) return;
    state.selected = { type: type, id: id };
    state.hovered = null;
    hideTooltip();
    applyFocusClasses();
    renderDetail(true);
    updateDebug();
  }

  function clearSelection() {
    if (!state.selected) return;
    state.selected = null;
    state.hovered = null;
    hideTooltip();
    applyFocusClasses();
    renderDetail(true);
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

  /* ---------- Events ---------- */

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

    var detail = $('detail');
    if (detail) {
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
      var clearFilterBtn = event.target.closest ? event.target.closest('[data-clear-filter]') : null;
      if (clearFilterBtn) {
        clearFilter();
        return;
      }
      var clearSelectionBtn = event.target.closest ? event.target.closest('[data-clear-selection]') : null;
      if (clearSelectionBtn) clearSelection();
    });

    var svg = $('graph');
    if (svg) {
      svg.addEventListener('mouseover', function (event) {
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
        if (state.hovered) moveTooltip(event);
      });
      svg.addEventListener('mouseout', function (event) {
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
        selectEntity(g.dataset.type, g.dataset.id);
      });
    }

    document.addEventListener('keydown', function (event) {
      if (event.key !== 'Escape') return;
      if (state.query) clearSearch(false);
      else if (state.selected) clearSelection();
      else if (state.filter || state.groups.length) clearFilter();
    });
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
    LAYOUT = computeLayout(data);
    wireEvents();
    renderAll();
  }

  MV.setupPage(render);
})();
