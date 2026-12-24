/* Shared helpers for the timeline and graph views.
   No matrix data or per-method/source/scenario labels live in this file:
   colours are assigned by position in the JSON contract's ordered dimensions. */
(function () {
  'use strict';

  var PALETTE = [
    '#0072B2', // blue
    '#C26A00', // amber
    '#00876C', // teal
    '#B34D7E', // rose
    '#D55E00', // vermillion
    '#5B6BB5', // indigo
    '#6E7F2F', // olive
    '#0F7C99', // cyan
    '#7A5A9E', // violet
    '#475569'  // slate
  ];
  var NEUTRAL = '#8FA9BE';

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function paletteAt(index) {
    return PALETTE[((index % PALETTE.length) + PALETTE.length) % PALETTE.length];
  }

  function colorFor(data, dim, value) {
    if (value == null) return NEUTRAL;
    if (dim === 'scenario') {
      for (var i = 0; i < data.scenarios.length; i++) {
        if (data.scenarios[i].id === value) return paletteAt(i);
      }
      return NEUTRAL;
    }
    var dimension = data.dimensions && data.dimensions[dim];
    if (!dimension) return NEUTRAL;
    for (var j = 0; j < dimension.items.length; j++) {
      if (dimension.items[j].value === value) return paletteAt(j);
    }
    return NEUTRAL;
  }

  function sourceColor(data, source, dim) {
    if (dim === 'scenario') return colorFor(data, 'scenario', source.dominant_scenario);
    return colorFor(data, dim, source[dim]);
  }

  function loadData() {
    return fetch('/api/matrix.json', { cache: 'no-store' }).then(function (response) {
      if (!response.ok) {
        return response.text().then(function (text) {
          var detail = text;
          try {
            var parsed = JSON.parse(text);
            detail = parsed.error + (parsed.details && parsed.details.length ? ': ' + parsed.details.join('；') : '');
          } catch (error) { /* keep raw text */ }
          throw new Error('HTTP ' + response.status + ' ' + detail);
        });
      }
      return response.json();
    });
  }

  function buildIndex(data) {
    var methods = new Map(data.methods.map(function (m) { return [m.id, m]; }));
    var sources = new Map(data.sources.map(function (s) { return [s.id, s]; }));
    var claims = new Map(data.claims.map(function (c) { return [c.id, c]; }));
    var scenarios = new Map(data.scenarios.map(function (s) { return [s.id, s]; }));
    var claimsByMethod = new Map(data.methods.map(function (m) { return [m.id, []]; }));
    var claimsBySource = new Map(data.sources.map(function (s) { return [s.id, []]; }));
    data.claims.forEach(function (claim) {
      if (claimsByMethod.has(claim.method_id)) claimsByMethod.get(claim.method_id).push(claim);
      if (claimsBySource.has(claim.source_id)) claimsBySource.get(claim.source_id).push(claim);
    });
    return {
      methods: methods,
      sources: sources,
      claims: claims,
      scenarios: scenarios,
      claimsByMethod: claimsByMethod,
      claimsBySource: claimsBySource,
      methodOrder: data.methods.map(function (m) { return m.id; }),
      sourceOrder: data.sources.map(function (s) { return s.id; })
    };
  }

  function scenarioChipsHtml(claim, data, index) {
    var tags = claim.scenarios || [];
    if (!tags.length) {
      return '<span class="scn-chip scn-chip--none" title="applies_when 未命中任何临时场景规则">未标记场景</span>';
    }
    return tags.map(function (tag) {
      var scenario = index.scenarios.get(tag.id);
      var color = colorFor(data, 'scenario', tag.id);
      var label = scenario ? scenario.label : tag.id;
      return '<span class="scn-chip" style="border-color:' + color + '66" title="临时场景，待负责人确认 · 命中规则：' + esc(tag.matched) + '">' +
        '<i style="background:' + color + '"></i>' + esc(label) + '</span>';
    }).join('');
  }

  function claimCardHtml(claim, data, index, options) {
    var opts = options || {};
    var source = index.sources.get(claim.source_id);
    var method = index.methods.get(claim.method_id);
    var labels = data.labels;
    var qkind = labels.quote_kind[claim.quote_kind] || claim.quote_kind;
    var sourceLink = source
      ? '<a class="src-link" href="' + esc(source.url) + '" target="_blank" rel="noopener">' + esc(source.title) + ' ↗</a>'
      : '<span class="muted">来源缺失</span>';
    var sourceBadge = source
      ? '<span class="badge"><i class="dot" style="background:' + colorFor(data, 'group', source.group) + '"></i>' +
        esc(labels.evidence[source.evidence] || source.evidence) + '</span>'
      : '';
    var methodBadge = method
      ? '<span class="badge">' + esc(method.label) + '</span>'
      : '';
    var headBits = '';
    if (opts.showMethod) headBits += methodBadge;
    if (opts.showSource && source) {
      headBits += '<span class="badge">' + esc(source.base_label || source.label) + '</span>' + sourceBadge;
    }
    headBits += '<span class="qkind">' + esc(qkind) + '</span>' + scenarioChipsHtml(claim, data, index);
    var translation = claim.translation
      ? esc(claim.translation)
      : '<span class="muted">未提供</span>';
    var locator = claim.locator
      ? esc(claim.locator)
      : '<span class="muted">未提供</span>';
    var extraFoot = opts.extraFoot ? '<span>' + opts.extraFoot + '</span>' : '';
    return '<article class="claim-card" data-claim-id="' + esc(claim.id) + '">' +
      '<div class="claim-meta">' + headBits + '</div>' +
      '<div class="claim-quote">' + esc(claim.quote) + '</div>' +
      '<div class="claim-trans"><span class="lbl">译文</span>' + translation + '</div>' +
      '<dl class="claim-fields">' +
        '<div class="row"><dt>含义</dt><dd>' + esc(claim.meaning) + '</dd></div>' +
        '<div class="row"><dt>适用条件</dt><dd>' + esc(claim.applies_when) + '</dd></div>' +
        '<div class="row"><dt>代价 / 限制</dt><dd>' + esc(claim.limits) + '</dd></div>' +
        '<div class="row"><dt>定位</dt><dd>' + locator + '</dd></div>' +
        '<div class="row"><dt>出处</dt><dd>' + sourceLink +
          (source ? ' <span class="muted">· ' + esc(source.base_label || source.label) + '</span>' : '') + '</dd></div>' +
      '</dl>' +
      '<div class="claim-foot"><span class="mono">' + esc(claim.id) + '</span>' + extraFoot + '</div>' +
    '</article>';
  }

  function showLoadError(error) {
    var box = document.getElementById('app-error');
    var message = error && error.message ? error.message : String(error);
    window.__viewsError = message;
    window.__viewsReady = false;
    if (box) {
      box.hidden = false;
      box.innerHTML = '<div class="caveat"><b>数据加载失败。</b>' + esc(message) + '</div>';
    }
  }

  function setupPage(render) {
    return loadData().then(function (data) {
      render(data);
      window.__viewsReady = true;
    }).catch(function (error) {
      showLoadError(error);
    });
  }

  window.MatrixViews = {
    PALETTE: PALETTE,
    NEUTRAL: NEUTRAL,
    esc: esc,
    paletteAt: paletteAt,
    colorFor: colorFor,
    sourceColor: sourceColor,
    loadData: loadData,
    buildIndex: buildIndex,
    scenarioChipsHtml: scenarioChipsHtml,
    claimCardHtml: claimCardHtml,
    showLoadError: showLoadError,
    setupPage: setupPage
  };
})();
