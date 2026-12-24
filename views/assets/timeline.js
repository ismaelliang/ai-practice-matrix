/* Timeline view: cumulative evolution stages.
   Reads one JSON contract from /api/matrix.json through MatrixViews helpers.
   No matrix ids, labels, dates or counts live in this file. */
(function () {
  'use strict';

  var MV = window.MatrixViews;
  if (!MV) return;

  var CHEV = '<svg class="chev" width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3.5L5 6.5L8 3.5"/></svg>';
  var FACET_STATE = { group: 'groups', method: 'methods', evidence: 'evidence' };
  var CHART = { W: 380, H: 144, left: 30, right: 14, top: 18, bottom: 24 };

  var data = null;
  var index = null;
  var els = null;

  var groupItems = [];
  var groupByValue = {};
  var groupOrder = [];
  var groupRank = {};
  var evidenceItems = [];
  var quarterByKey = {};
  var quarterIndex = {};
  var scale = { top: 4, step: 1, ticks: [0, 1, 2, 3, 4] };

  var state = {
    groups: new Set(),
    methods: new Set(),
    evidence: new Set(),
    openStage: null,
    openUndated: new Set(),
    openYearOnly: new Set()
  };

  function esc(v) { return MV.esc(v); }

  function groupColor(g) { return MV.colorFor(data, 'group', g); }
  function groupShort(g) {
    return (groupByValue[g] && groupByValue[g].label) ||
      (data.labels.group_short && data.labels.group_short[g]) || g;
  }
  function groupLong(g) {
    return (groupByValue[g] && groupByValue[g].long_label) ||
      (data.labels.groups && data.labels.groups[g]) || groupShort(g);
  }
  function evidenceLabel(e) { return (data.labels.evidence && data.labels.evidence[e]) || e; }
  function formatLabel(f) { return (data.labels.formats && data.labels.formats[f]) || f; }
  function who(s) { return s.author ? s.org + ' · ' + s.author : s.org; }
  function whoShort(s) { return s.author || s.org || ''; }
  function colorStyle(g) { return 'style="--gc:' + esc(groupColor(g)) + '"'; }

  function quarterLabel(key) {
    var q = quarterByKey[key];
    return q ? q.label : String(key || '');
  }
  function quarterShort(key) {
    if (!key) return '';
    var match = /^\d{2}(\d{2}Q\d+)$/.exec(String(key));
    return match ? match[1] : String(key);
  }
  function dateSortKey(raw) {
    var parts = String(raw || '').split('-');
    return [Number(parts[0]) || 0, Number(parts[1]) || 1, Number(parts[2]) || 1];
  }
  function compareDates(a, b) {
    var ka = dateSortKey(a);
    var kb = dateSortKey(b);
    for (var i = 0; i < 3; i++) {
      if (ka[i] !== kb[i]) return ka[i] - kb[i];
    }
    return 0;
  }

  function methodAllowed(mid) {
    return state.methods.size === 0 || state.methods.has(mid);
  }
  function sourceGroupEvidenceOk(s) {
    return (state.groups.size === 0 || state.groups.has(s.group)) &&
      (state.evidence.size === 0 || state.evidence.has(s.evidence));
  }
  function sourceMatchesFilters(s) {
    if (!sourceGroupEvidenceOk(s)) return false;
    if (state.methods.size === 0) return true;
    return (s.method_ids || []).some(function (mid) { return state.methods.has(mid); });
  }
  function claimMatchesFilters(c) {
    var s = index.sources.get(c.source_id);
    if (!s || !sourceGroupEvidenceOk(s)) return false;
    return state.methods.size === 0 || state.methods.has(c.method_id);
  }
  function claimsForPair(sourceId, methodId) {
    var list = index.claimsBySource.get(sourceId) || [];
    return list.filter(function (c) { return c.method_id === methodId; });
  }

  function groupBadge(g) {
    return '<span class="badge" title="来源分组：' + esc(groupLong(g)) + '"><i class="dot" style="background:' + esc(groupColor(g)) + '"></i>' + esc(groupShort(g)) + '</span>';
  }
  function evidenceBadge(e) {
    return '<span class="badge" title="证据等级：' + esc(evidenceLabel(e)) + '">' + esc(evidenceLabel(e)) + '</span>';
  }
  function formatBadge(f) {
    return '<span class="badge badge--soft" title="来源形态：' + esc(formatLabel(f)) + '">' + esc(formatLabel(f)) + '</span>';
  }
  function datePill(s) {
    if (!s.published) return '<span class="date-pill date-pill--undated">未注明日期</span>';
    var html = '<span class="date-pill">' + esc(s.published) + '</span>';
    if (s.date_precision === 'year') html += '<span class="tag-year-only">仅年份</span>';
    return html;
  }
  function firstDatedHtml(m, cls) {
    if (m.first_dated) {
      var f = m.first_dated;
      return '<div class="' + cls + '"' + (f.title ? ' title="' + esc(f.title) + '"' : '') + '>首现 <span class="mono">' + esc(f.date) + '</span>' +
        (f.date_precision === 'year' ? '<span class="tag-year-only">仅年份</span>' : '') +
        ' · ' + esc(f.author || f.org) + '</div>';
    }
    var text = m.source_count ? '暂无有日期来源（仅有未注明日期来源）' : '暂无来源';
    return '<div class="' + cls + ' is-empty">' + esc(text) + '</div>';
  }

  /* ---------- header ---------- */

  function renderTotals() {
    var c = data.meta.counts;
    var r = data.meta.date_range;
    var tags = [];
    tags.push('<span class="meta-pill"><b>' + c.methods + '</b> 个方法</span>');
    tags.push('<span class="meta-pill"><b>' + c.sources + '</b> 个来源</span>');
    tags.push('<span class="meta-pill"><b>' + c.dated_sources + '</b> 个有日期 · <b>' + c.undated_sources + '</b> 个未注明日期</span>');
    tags.push('<span class="meta-pill">可定位到季度 <b>' + c.quarter_dated_sources + '</b></span>');
    if (c.year_only_sources) {
      tags.push('<span class="meta-pill">仅注明年份 <b>' + c.year_only_sources + '</b></span>');
    }
    tags.push('<span class="meta-pill"><b>' + c.claims + '</b> 条主张</span>');
    if (r && r.min && r.max) {
      tags.push('<span class="meta-pill">发布日期 <span class="mono">' + esc(r.min) + ' → ' + esc(r.max) + '</span></span>');
    } else {
      tags.push('<span class="meta-pill">发布日期 <span class="muted">暂无</span></span>');
    }
    var soft = '有日期来源 ' + c.dated_claims + ' 条主张 · 未注明日期 ' + c.undated_claims + ' 条主张';
    if (c.sources_without_claims) soft += ' · ' + c.sources_without_claims + ' 个来源暂无主张';
    tags.push('<span class="meta-pill soft">' + esc(soft) + '</span>');
    els.meta.innerHTML = tags.join('');
  }

  function renderSummary() {
    els.strip.innerHTML = data.methods.map(function (m) {
      var tipParts = [
        m.label + ' (' + m.id + ')',
        '问题：' + m.problem,
        '方法：' + m.method,
        '证据分级（按主张）：' + (data.labels.evidence_order || []).map(function (e) {
          return evidenceLabel(e) + ' ' + (m.evidence_counts[e] || 0);
        }).join(' · ')
      ];
      var arrivals = m.group_arrivals.map(function (a) {
        var when;
        var tipWhen;
        if (a.quarter) {
          when = '<span class="mono">' + esc(a.quarter) + '</span>';
          tipWhen = quarterLabel(a.quarter);
        } else {
          when = '<span class="mono">' + esc(a.date) + '</span><span class="tag-year-only">仅年份</span>';
          tipWhen = '仅年份';
        }
        var tip = groupLong(a.group) + ' 首个有日期来源：' + a.date + '（' + tipWhen + '）· ' +
          (a.author || a.org) + ' · ' + a.title;
        return '<span class="arrival-chip"' + colorStyle(a.group) + ' title="' + esc(tip) + '"><i></i>' +
          esc(groupShort(a.group)) + ' ' + when + '</span>';
      }).join('');
      arrivals += m.undated_groups.map(function (g) {
        return '<span class="arrival-chip arrival-chip--undated"' + colorStyle(g) + ' title="该来源分组只有未注明日期的来源"><i></i>' +
          esc(groupShort(g)) + ' <span class="arrival-chip-note">未注明日期</span></span>';
      }).join('');
      if (!arrivals) arrivals = '<span class="ms-none">暂无来源分组</span>';
      return '<div class="card method-summary" data-method-id="' + esc(m.id) + '" title="' + esc(tipParts.join('\n')) + '">' +
        '<div class="ms-top"><span class="rank">' + esc(m.rank) + '</span><span class="ms-name">' + esc(m.label) + '</span></div>' +
        '<div class="ms-stats"><b>' + m.source_count + '</b> 来源 · <b>' + m.claim_count + '</b> 主张 · <b>' + m.group_count + '</b> 类别</div>' +
        firstDatedHtml(m, 'ms-first') +
        '<div class="arrivals">' + arrivals + '</div>' +
      '</div>';
    }).join('');
  }

  function renderFooter() {
    var bits = [];
    if (data.meta.provisional_note) {
      bits.push('<div class="caveat"><b>关于临时场景：</b>' + esc(data.meta.provisional_note) + '</div>');
    }
    bits.push('<div class="page-footer-meta">页面只读取 <span class="mono">/api/matrix.json</span>；服务端每次请求从 <span class="mono">data/</span> 重新生成。仅注明年份的来源算作有日期，但不虚构季度，不进入季度曲线；未注明日期的来源单独列在底部。</div>');
    els.footer.innerHTML = bits.join('');
  }

  /* ---------- filter state and view model ---------- */

  function buildView() {
    var visibleMethods = data.methods.filter(function (m) { return methodAllowed(m.id); });
    var datedIds = data.dated_source_ids.filter(function (id) {
      var s = index.sources.get(id);
      return s && sourceMatchesFilters(s);
    });
    var undatedIds = data.undated_source_ids.filter(function (id) {
      var s = index.sources.get(id);
      return s && sourceMatchesFilters(s);
    });
    var yearIds = data.year_only_source_ids.filter(function (id) {
      var s = index.sources.get(id);
      return s && sourceMatchesFilters(s);
    });
    var claimCount = data.claims.filter(claimMatchesFilters).length;
    var anyMethodSource = visibleMethods.some(function (m) {
      return (m.source_ids || []).some(function (sid) {
        var s = index.sources.get(sid);
        return s && sourceGroupEvidenceOk(s) && s.method_counts && s.method_counts[m.id];
      });
    });
    return {
      visibleMethods: visibleMethods,
      visibleMethodIds: visibleMethods.map(function (m) { return m.id; }),
      datedIds: datedIds,
      undatedIds: undatedIds,
      yearIds: yearIds,
      claimCount: claimCount,
      anyMethodSource: anyMethodSource
    };
  }

  function filterRowHtml(facet, label, items, options) {
    options = options || {};
    var set = state[FACET_STATE[facet]];
    var allActive = set.size === 0;
    var chips = '<button type="button" class="chip chip-all' + (allActive ? ' active' : '') +
      '" data-clear-filter="' + facet + '" aria-pressed="' + (allActive ? 'true' : 'false') + '">全部</button>';
    chips += items.map(function (it) {
      var active = set.has(it.value);
      var swatch = options.swatch ? '<span class="swatch" style="background:' + esc(it.color) + '"></span>' : '';
      return '<button type="button" class="chip' + (active ? ' active' : '') +
        '" data-filter-type="' + facet + '" data-filter-value="' + esc(it.value) +
        '" aria-pressed="' + (active ? 'true' : 'false') + '" title="' + esc(it.title) + '">' +
        swatch + esc(it.label) + '<span class="count">' + it.count + '</span></button>';
    }).join('');
    return '<div class="filter-row"><span class="filter-label">' + esc(label) + '</span>' +
      '<div class="chips">' + chips + '</div>' + (options.extra || '') + '</div>';
  }

  function renderFilters(view) {
    var totals = data.meta.counts;
    var groupLabel = (data.dimensions.group && data.dimensions.group.label) || '来源分组';
    var evidenceLabelText = (data.dimensions.evidence && data.dimensions.evidence.label) || '证据等级';
    var groupChips = groupItems.map(function (it) {
      return {
        value: it.value,
        label: it.label,
        count: it.source_count,
        title: (it.long_label || it.label) + ' · ' + it.source_count + ' 个来源',
        color: groupColor(it.value)
      };
    });
    var methodChips = data.methods.map(function (m) {
      return {
        value: m.id,
        label: m.label,
        count: m.source_count,
        title: m.problem + ' → ' + m.method
      };
    });
    var evidenceChips = evidenceItems.map(function (it) {
      return {
        value: it.value,
        label: it.label,
        count: it.source_count,
        title: it.label + ' · ' + it.source_count + ' 个来源 · ' + (it.claim_count || 0) + ' 条主张'
      };
    });
    var result = '显示 <b>' + view.visibleMethods.length + '</b> / ' + totals.methods + ' 个方法' +
      ' · 有日期来源 <b>' + view.datedIds.length + '</b> / ' + totals.dated_sources +
      ' · 未注明日期 <b>' + view.undatedIds.length + '</b> / ' + totals.undated_sources;
    if (totals.year_only_sources) {
      result += ' · 仅注明年份 <b>' + view.yearIds.length + '</b> / ' + totals.year_only_sources;
    }
    result += ' · 主张 <b>' + view.claimCount + '</b> / ' + totals.claims;

    var legend = groupItems.map(function (it) {
      return '<span class="legend-item"><i style="background:' + esc(groupColor(it.value)) + '"></i>' +
        esc(it.label) + '</span>';
    }).join('');
    var resetBtn = '<button type="button" class="btn reset-btn" data-reset title="清除全部筛选并收起展开详情">重置筛选</button>';
    els.filters.innerHTML = '<div class="toolbar card">' +
      filterRowHtml('group', groupLabel, groupChips, { swatch: true, extra: resetBtn }) +
      filterRowHtml('method', '方法', methodChips) +
      filterRowHtml('evidence', evidenceLabelText, evidenceChips) +
      '<div class="result-line">' + result + '</div>' +
      '<div class="legend-row"><span class="legend-title">' + esc(groupLabel) + '</span>' + legend +
        '<span class="legend-note">柱 = 当季新增来源 · 线 = 累计有日期来源 · 点 = 分组首现 · 仅年份与未注明日期不进入曲线</span></div>' +
    '</div>';
  }

  /* ---------- stages ---------- */

  function computeScale(methods) {
    var max = 0;
    methods.forEach(function (m) {
      if (m.quarter_source_count > max) max = m.quarter_source_count;
    });
    var step = Math.max(1, Math.ceil(max / 4));
    var ticks = [];
    for (var i = 0; i <= 4; i++) ticks.push(i * step);
    return { top: step * 4, step: step, ticks: ticks };
  }

  function makeStage(m, group, entry, isUndated) {
    var s = entry.source;
    var claims = claimsForPair(s.id, m.id);
    return {
      group: group,
      source: s,
      undated: !!isUndated,
      date: isUndated ? null : entry.date,
      datePrecision: isUndated ? null : entry.datePrecision,
      quarter: isUndated ? null : entry.quarter,
      claims: claims,
      firstClaim: claims.length ? claims[0] : null
    };
  }

  function deriveStages(m) {
    var byGroup = {};
    (m.source_ids || []).forEach(function (sid) {
      var s = index.sources.get(sid);
      if (!s || !s.method_counts || !s.method_counts[m.id]) return;
      if (!sourceGroupEvidenceOk(s)) return;
      var bucket = byGroup[s.group] || (byGroup[s.group] = { dated: null, undated: null });
      if (s.published) {
        if (!bucket.dated) {
          bucket.dated = { source: s, date: s.published, datePrecision: s.date_precision, quarter: s.quarter };
        }
      } else if (!bucket.undated) {
        bucket.undated = { source: s };
      }
    });
    var dated = [];
    var undated = [];
    groupOrder.forEach(function (g) {
      var bucket = byGroup[g];
      if (!bucket) return;
      if (bucket.dated) {
        dated.push(makeStage(m, g, bucket.dated, false));
      } else if (bucket.undated) {
        undated.push(makeStage(m, g, bucket.undated, true));
      }
    });
    dated.sort(function (a, b) {
      return compareDates(a.date, b.date) || ((groupRank[a.group] || 0) - (groupRank[b.group] || 0));
    });
    return dated.concat(undated);
  }

  function stageEmptyMessage(m) {
    if (state.groups.size || state.evidence.size) return '当前筛选下该方法没有匹配的来源分组阶段。';
    if (!m.source_count) return '该方法还没有来源与主张。';
    return '该方法暂无可展示的来源分组阶段。';
  }

  function stageItemHtml(m, st, isActive) {
    var s = st.source;
    var whenHtml;
    if (st.undated) {
      whenHtml = '<span class="date-pill date-pill--undated">未注明日期</span>';
    } else {
      whenHtml = '<span class="date-pill">' + esc(st.date) + '</span>' +
        (st.datePrecision === 'year' ? '<span class="tag-year-only">仅年份</span>' : '');
    }
    var meaning = st.firstClaim ? st.firstClaim.meaning : '该来源在此方法下暂无主张。';
    var whenTip = st.undated ? '未注明日期' :
      st.date + (st.datePrecision === 'year' ? '（仅年份）' : (st.quarter ? '（' + quarterLabel(st.quarter) + '）' : ''));
    var tip = whenTip + ' · ' + who(s) + ' · ' + s.title + ' · ' + st.claims.length + ' 条主张';
    return '<button type="button" class="stage-item' + (st.undated ? ' is-undated' : '') +
      (isActive ? ' active' : '') + '" data-source-id="' + esc(s.id) + '" data-method-id="' + esc(m.id) +
      '" data-group="' + esc(st.group) + '" aria-expanded="' + (isActive ? 'true' : 'false') + '"' +
      colorStyle(st.group) + ' title="' + esc(tip) + '">' +
      '<span class="stage-item-top"><i class="gdot"></i><b class="stage-item-group">' + esc(groupShort(st.group)) + '</b>' +
        '<span class="stage-item-kind">' + (st.undated ? '' : '首现') + '</span>' +
        '<span class="when">' + whenHtml + '</span></span>' +
      '<span class="stage-item-source">' + esc(whoShort(s)) + ' · ' + esc(s.title) + '</span>' +
      '<span class="stage-item-meaning" title="' + esc(meaning) + '">' + esc(meaning) + '</span>' +
    '</button>';
  }

  function stageDetailHtml(m, st) {
    var s = st.source;
    var claims = st.claims;
    var dateText = st.undated
      ? '<span class="date-pill date-pill--undated">未注明日期</span>'
      : '<span class="date-pill">' + esc(st.date) + '</span>' +
        (st.datePrecision === 'year' ? '<span class="tag-year-only">仅年份</span>' : '');
    var claimCards = claims.length
      ? claims.map(function (c) {
          return MV.claimCardHtml(c, data, index, { showMethod: false, showSource: false });
        }).join('')
      : '<div class="empty-state empty-state--small">该来源在此方法下暂无主张。</div>';
    return '<div class="stage-detail" data-method-id="' + esc(m.id) + '" data-source-id="' + esc(s.id) + '">' +
      '<div class="detail-head">' +
        '<div class="detail-title"><span class="detail-kicker">' + esc(groupShort(st.group)) + ' · ' +
          (st.undated ? '未注明日期' : '首现') + '</span>' +
          '<a class="row-title" href="' + esc(s.url) + '" target="_blank" rel="noopener">' + esc(s.title) + ' ↗</a></div>' +
        '<div class="detail-badges">' + groupBadge(s.group) + evidenceBadge(s.evidence) + formatBadge(s.format) +
          '<span class="badge">' + esc(m.label) + '</span>' +
          '<span class="badge badge--soft">' + claims.length + ' 条主张</span></div>' +
        '<div class="detail-meta">' + esc(who(s)) + ' · ' + dateText +
          ' · 访问日期 <span class="mono">' + esc(s.accessed) + '</span>' +
          ' · 来源 ID <span class="mono">' + esc(s.id) + '</span>' +
          (st.quarter ? ' · 到达季度 <span class="mono">' + esc(quarterLabel(st.quarter)) + '</span>' : '') +
        '</div>' +
        (s.note ? '<div class="source-note"><b>来源备注</b>：' + esc(s.note) + '</div>' : '') +
      '</div>' +
      '<div class="detail-claims">' + claimCards + '</div>' +
    '</div>';
  }

  function chartHtml(m, series, cumAfter, markers, quarterTotal) {
    var quarters = data.quarters;
    if (!quarters.length) {
      return '<div class="empty-state chart-empty">数据中没有可定位到季度的有日期来源，无法绘制季度曲线。</div>';
    }
    if (!quarterTotal) {
      var msg = m.quarter_source_count === 0
        ? '该方法暂无可定位到季度的有日期来源（仅年份来源不进入季度曲线）。'
        : '当前筛选下该方法没有可定位到季度的有日期来源。';
      return '<div class="empty-state chart-empty">' + esc(msg) + '</div>';
    }
    var W = CHART.W;
    var H = CHART.H;
    var left = CHART.left;
    var right = CHART.right;
    var top = CHART.top;
    var bottom = CHART.bottom;
    var cw = W - left - right;
    var ch = H - top - bottom;
    var n = quarters.length;

    function x(i) { return left + (i + 0.5) * cw / n; }
    function y(v) { return top + ch - (Math.max(0, v) / scale.top) * ch; }

    var bars = '';
    var barW = Math.min(14, Math.max(3, (cw / n) * 0.52));
    series.forEach(function (q, i) {
      var stack = 0;
      groupOrder.forEach(function (g) {
        var count = q.byGroup[g] || 0;
        if (!count) return;
        var yTop = y(stack + count);
        var yBot = y(stack);
        var tip = quarterLabel(q.key) + ' · ' + groupShort(g) + ' 新增 ' + count + ' 个来源';
        bars += '<rect class="chart-bar" x="' + (x(i) - barW / 2).toFixed(1) + '" y="' + yTop.toFixed(1) +
          '" width="' + barW.toFixed(1) + '" height="' + Math.max(0, yBot - yTop).toFixed(1) +
          '" rx="1.5" fill="' + esc(groupColor(g)) + '"><title>' + esc(tip) + '</title></rect>';
        stack += count;
      });
    });

    var d = 'M ' + left.toFixed(1) + ' ' + y(0).toFixed(1);
    var prev = 0;
    cumAfter.forEach(function (c, i) {
      d += ' L ' + x(i).toFixed(1) + ' ' + y(prev).toFixed(1) + ' L ' + x(i).toFixed(1) + ' ' + y(c).toFixed(1);
      prev = c;
    });
    d += ' L ' + (W - right).toFixed(1) + ' ' + y(prev).toFixed(1);
    var area = d + ' L ' + (W - right).toFixed(1) + ' ' + y(0).toFixed(1) + ' Z';
    var last = cumAfter.length ? cumAfter[cumAfter.length - 1] : 0;

    var byQuarter = {};
    markers.forEach(function (a) {
      if (!a.quarter) return;
      if (!byQuarter[a.quarter]) byQuarter[a.quarter] = [];
      byQuarter[a.quarter].push(a);
    });
    var markerSvg = '';
    Object.keys(byQuarter).forEach(function (qk) {
      var qi = quarterIndex[qk];
      if (qi === undefined) return;
      var list = byQuarter[qk];
      list.forEach(function (a, j) {
        var dx = list.length > 1 ? (j - (list.length - 1) / 2) * 9 : 0;
        var dy = list.length > 1 && j % 2 === 1 ? -8 : 0;
        var cx = Math.min(W - right - 4, Math.max(left + 4, x(qi) + dx));
        var cy = Math.min(H - bottom - 4, Math.max(top + 4, y(cumAfter[qi]) + dy));
        var tip = groupShort(a.group) + ' 首现 ' + a.date + '（' + quarterLabel(a.quarter) + '）· ' +
          whoShort(a.source) + ' · ' + a.source.title;
        markerSvg += '<circle class="chart-marker" cx="' + cx.toFixed(1) + '" cy="' + cy.toFixed(1) +
          '" r="4.2" fill="' + esc(groupColor(a.group)) + '"><title>' + esc(tip) + '</title></circle>';
      });
    });

    var grid = scale.ticks.map(function (t) {
      return '<line class="chart-grid" x1="' + left + '" y1="' + y(t).toFixed(1) + '" x2="' + (W - right) +
        '" y2="' + y(t).toFixed(1) + '"></line>' +
        '<text class="chart-tick" x="' + (left - 6) + '" y="' + (y(t) + 3).toFixed(1) +
        '" text-anchor="end">' + t + '</text>';
    }).join('');
    var labelStep = Math.max(1, Math.ceil(n / 12));
    var xLabels = quarters.map(function (q, i) {
      if (i % labelStep !== 0) return '';
      return '<text class="chart-tick" x="' + x(i).toFixed(1) + '" y="' + (H - 6) +
        '" text-anchor="middle">' + esc(quarterShort(q.key)) + '</text>';
    }).join('');

    var svg = '<svg data-chart-method="' + esc(m.id) + '" viewBox="0 0 ' + W + ' ' + H +
      '" role="img" aria-label="' + esc(m.label + ' 累积季度有日期来源曲线') + '">' +
      grid + bars +
      '<path class="chart-area" d="' + area + '"></path>' +
      '<path class="chart-line" d="' + d + '"></path>' +
      markerSvg +
      '<text class="chart-cum" x="' + (W - right) + '" y="' + (top - 5) + '" text-anchor="end">累计 ' + last + '</text>' +
      xLabels +
    '</svg>';
    var caption = '<div class="chart-caption"><span>累计季度定位来源（当前筛选 <b>' + quarterTotal +
      '</b>）· 纵轴 0–<b>' + scale.top + '</b></span><span>柱 = 当季新增 · 点 = 分组首现</span></div>';
    return svg + caption;
  }

  function stageCardHtml(card) {
    var m = card.method;
    var stages = card.stages;
    var openItem = null;
    if (state.openStage) {
      for (var i = 0; i < stages.length; i++) {
        if (stages[i].source.id + '|' + m.id === state.openStage) { openItem = stages[i]; break; }
      }
    }
    var items = stages.map(function (st) {
      return stageItemHtml(m, st, st === openItem);
    }).join('');
    if (!items) {
      items = '<div class="empty-state empty-state--small">' + esc(stageEmptyMessage(m)) + '</div>';
    }
    var markers = stages.filter(function (st) { return !st.undated && st.quarter; }).map(function (st) {
      return { group: st.group, quarter: st.quarter, date: st.date, source: st.source };
    });
    var filteredDated = 0;
    var filteredUndated = 0;
    (m.source_ids || []).forEach(function (sid) {
      var s = index.sources.get(sid);
      if (!s || !s.method_counts || !s.method_counts[m.id] || !sourceGroupEvidenceOk(s)) return;
      if (s.published) filteredDated++; else filteredUndated++;
    });
    var statsExtra = '';
    if (state.groups.size || state.evidence.size) {
      statsExtra = '<div class="stage-stats stage-stats--filtered">当前筛选：有日期 ' + filteredDated +
        ' · 未注明日期 ' + filteredUndated + '</div>';
    }
    var chart = chartHtml(m, card.series, card.cumAfter, markers, card.quarterTotal);
    var detail = openItem ? stageDetailHtml(m, openItem) : '';
    return '<section class="card stage-card' + (openItem ? ' open' : '') + '" data-method-id="' + esc(m.id) + '">' +
      '<div class="stage-main">' +
        '<div class="stage-id">' +
          '<div class="stage-name" title="' + esc(m.id + ' · ' + m.problem) + '"><span class="rank">' + esc(m.rank) +
            '</span><span class="stage-name-text">' + esc(m.label) + '</span></div>' +
          '<div class="stage-method-text">' + esc(m.method) + '</div>' +
          '<div class="stage-stats"><b>' + m.source_count + '</b> 来源 · <b>' + m.claim_count +
            '</b> 主张 · <b>' + m.group_count + '</b> 类别</div>' +
          statsExtra +
          firstDatedHtml(m, 'stage-first') +
        '</div>' +
        '<div class="chart-wrap">' + chart + '</div>' +
        '<div class="stage-milestones">' + items + '</div>' +
      '</div>' +
      detail +
    '</section>';
  }

  function renderStages(view) {
    if (!view.visibleMethods.length) {
      state.openStage = null;
      els.stages.innerHTML = '<div class="empty-state">当前筛选没有可显示的方法。</div>';
      return;
    }
    if (!view.anyMethodSource) {
      state.openStage = null;
      var msg = (state.groups.size || state.evidence.size || state.methods.size)
        ? '当前筛选下没有匹配的方法来源。调整筛选或重置筛选后查看。'
        : '当前数据中没有可展示的方法来源。';
      els.stages.innerHTML = '<div class="empty-state">' + esc(msg) + '</div>';
      return;
    }
    var cards = view.visibleMethods.map(function (m) {
      var series = data.quarters.map(function (q) { return { key: q.key, total: 0, byGroup: {} }; });
      data.quarter_source_ids.forEach(function (sid) {
        var s = index.sources.get(sid);
        if (!s || !sourceGroupEvidenceOk(s)) return;
        if (!s.method_counts || !s.method_counts[m.id]) return;
        var qi = quarterIndex[s.quarter];
        if (qi === undefined) return;
        series[qi].total += 1;
        series[qi].byGroup[s.group] = (series[qi].byGroup[s.group] || 0) + 1;
      });
      var cum = 0;
      var cumAfter = series.map(function (q) { cum += q.total; return cum; });
      return {
        method: m,
        stages: deriveStages(m),
        series: series,
        cumAfter: cumAfter,
        quarterTotal: cum
      };
    });
    if (state.openStage) {
      var found = false;
      cards.forEach(function (card) {
        card.stages.forEach(function (st) {
          if (st.source.id + '|' + card.method.id === state.openStage) found = true;
        });
      });
      if (!found) state.openStage = null;
    }
    els.stages.innerHTML = cards.map(stageCardHtml).join('');
  }

  /* ---------- undated and year-only lists ---------- */

  function sourceClaimsHtml(claims) {
    if (!claims.length) {
      return '<div class="empty-state empty-state--small">当前筛选下没有可显示的主张。</div>';
    }
    var byMethod = {};
    claims.forEach(function (c) {
      if (!byMethod[c.method_id]) byMethod[c.method_id] = [];
      byMethod[c.method_id].push(c);
    });
    var html = '';
    data.methods.forEach(function (m) {
      var list = byMethod[m.id];
      if (!list) return;
      html += '<div class="claim-group">' +
        '<div class="claim-group-head"><span class="mchip">' + esc(m.label) + '</span>' +
          '<span class="claim-group-note">' + list.length + ' 条主张</span>' +
          '<span class="claim-group-id mono">' + esc(m.id) + '</span></div>' +
        list.map(function (c) {
          return MV.claimCardHtml(c, data, index, { showMethod: false, showSource: false });
        }).join('') +
      '</div>';
    });
    return html;
  }

  function sourceRowHtml(s, variant, rowClass, bodyClass, isOpen) {
    var allClaims = index.claimsBySource.get(s.id) || [];
    var claims = allClaims.filter(function (c) {
      return state.methods.size === 0 || state.methods.has(c.method_id);
    });
    var counts = {};
    claims.forEach(function (c) { counts[c.method_id] = (counts[c.method_id] || 0) + 1; });
    var methodChips = data.methods.filter(function (m) { return counts[m.id]; }).map(function (m) {
      return '<span class="mchip" title="' + esc(m.method) + '">' + esc(m.label) + ' ×' + counts[m.id] + '</span>';
    }).join('');
    var toggleText = isOpen ? '收起主张' : '展开 ' + claims.length + ' 条主张';
    var body = '';
    if (isOpen) {
      var bodyBits = '';
      if (s.note) bodyBits += '<div class="source-note"><b>来源备注</b>：' + esc(s.note) + '</div>';
      bodyBits += '<div class="detail-meta-row"><span>来源 ID <span class="mono">' + esc(s.id) +
        '</span> · 访问日期 <span class="mono">' + esc(s.accessed) + '</span></span>' +
        '<a class="src-link" href="' + esc(s.url) + '" target="_blank" rel="noopener">查看来源原文 ↗</a></div>';
      bodyBits += sourceClaimsHtml(claims);
      body = '<div class="row-body ' + bodyClass + '">' + bodyBits + '</div>';
    }
    return '<div class="source-row ' + rowClass + (isOpen ? ' open' : '') + '" data-source-id="' + esc(s.id) + '">' +
      '<div class="row-head" role="button" tabindex="0" aria-expanded="' + (isOpen ? 'true' : 'false') + '">' +
        datePill(s) +
        groupBadge(s.group) + evidenceBadge(s.evidence) + formatBadge(s.format) +
        '<a class="row-title" href="' + esc(s.url) + '" target="_blank" rel="noopener">' + esc(s.title) + ' ↗</a>' +
        '<span class="row-meta">' + esc(who(s)) + ' · ' + claims.length + ' 条主张</span>' +
        '<span class="mchips">' + methodChips + '</span>' +
        '<button type="button" class="expand-toggle" aria-expanded="' + (isOpen ? 'true' : 'false') + '">' +
          esc(toggleText) + ' ' + CHEV + '</button>' +
      '</div>' +
      body +
    '</div>';
  }

  function sourceListHtml(opts) {
    var openSet = opts.variant === 'year' ? state.openYearOnly : state.openUndated;
    var rowClass = opts.variant === 'year' ? 'year-only-row' : 'undated-row';
    var bodyClass = opts.variant === 'year' ? 'year-only-body' : 'undated-body';
    var rows = opts.ids.map(function (id) {
      var s = index.sources.get(id);
      if (!s) return '';
      return sourceRowHtml(s, opts.variant, rowClass, bodyClass, openSet.has(id));
    }).join('');
    return '<section class="source-list ' + (opts.variant === 'year' ? 'year-only-list' : 'undated-list') +
      '" aria-label="' + esc(opts.title) + '">' +
      '<div class="source-list-head"><h2>' + esc(opts.title) + '（' + opts.ids.length + ' / ' + opts.total + '）</h2>' +
        '<p>' + esc(opts.description) + '</p></div>' +
      '<div class="source-rows">' + (rows || '<div class="empty-state empty-state--small">' + esc(opts.emptyText) + '</div>') + '</div>' +
    '</section>';
  }

  function renderLists(view) {
    var html = sourceListHtml({
      variant: 'undated',
      title: '未注明日期来源',
      description: '这些来源的 published 字段缺失，只列在这里，不放入时间轴，也不按推测日期排序。点击行可展开全部主张。',
      ids: view.undatedIds,
      total: data.meta.counts.undated_sources,
      emptyText: data.meta.counts.undated_sources
        ? '当前筛选下没有未注明日期的来源。'
        : '数据中没有未注明日期的来源。'
    });
    if (data.year_only_source_ids.length) {
      html += sourceListHtml({
        variant: 'year',
        title: '仅注明年份来源',
        description: '这些来源的 published 只写到年份：算作有日期，但不虚构季度或具体日期，也不画进季度曲线。点击行可展开全部主张。',
        ids: view.yearIds,
        total: data.meta.counts.year_only_sources,
        emptyText: '当前筛选下没有仅注明年份的来源。'
      });
    }
    els.lists.innerHTML = html;
  }

  /* ---------- state sync, events, boot ---------- */

  function syncState(view) {
    window.__timelineState = {
      groups: state.groups,
      methods: state.methods,
      evidence: state.evidence,
      filters: {
        group: state.groups,
        method: state.methods,
        evidence: state.evidence
      },
      filterValues: {
        group: Array.from(state.groups),
        method: Array.from(state.methods),
        evidence: Array.from(state.evidence)
      },
      openStage: state.openStage,
      openUndated: state.openUndated,
      openYearOnly: state.openYearOnly,
      visibleMethodIds: view ? view.visibleMethodIds.slice() : [],
      quarters: data.quarters.map(function (q) { return q.key; })
    };
  }

  function render() {
    var view = buildView();
    renderFilters(view);
    renderStages(view);
    renderLists(view);
    syncState(view);
  }

  function restoreFocus(predicate) {
    if (!document.querySelectorAll) return;
    var nodes = document.querySelectorAll('button, [role="button"]');
    for (var i = 0; i < nodes.length; i++) {
      if (predicate(nodes[i])) {
        try { nodes[i].focus({ preventScroll: true }); } catch (err) { /* ignore */ }
        return;
      }
    }
  }

  function toggleFacet(facet, value) {
    var key = FACET_STATE[facet];
    if (!key) return;
    var set = state[key];
    if (set.has(value)) set.delete(value); else set.add(value);
    render();
    restoreFocus(function (el) {
      return el.dataset && el.dataset.filterType === facet && el.dataset.filterValue === value;
    });
  }

  function clearFacet(facet) {
    var key = FACET_STATE[facet];
    if (!key) return;
    state[key].clear();
    render();
  }

  function resetAll() {
    state.groups.clear();
    state.methods.clear();
    state.evidence.clear();
    state.openStage = null;
    state.openUndated.clear();
    state.openYearOnly.clear();
    render();
  }

  function toggleStage(sourceId, methodId) {
    var key = sourceId + '|' + methodId;
    state.openStage = state.openStage === key ? null : key;
    render();
    restoreFocus(function (el) {
      return el.classList && el.classList.contains('stage-item') &&
        el.dataset.sourceId === sourceId && el.dataset.methodId === methodId;
    });
  }

  function toggleOpenRow(set, sourceId) {
    if (set.has(sourceId)) set.delete(sourceId); else set.add(sourceId);
    render();
    restoreFocus(function (el) {
      return el.classList && el.classList.contains('expand-toggle') &&
        el.closest && el.closest('[data-source-id]') &&
        el.closest('[data-source-id]').dataset.sourceId === sourceId;
    });
  }

  function onClick(e) {
    var target = e.target;
    if (!target || !target.closest) return;
    if (target.closest('a')) return;
    var filterChip = target.closest('[data-filter-type]');
    if (filterChip) {
      toggleFacet(filterChip.dataset.filterType, filterChip.dataset.filterValue || '');
      return;
    }
    var clearChip = target.closest('[data-clear-filter]');
    if (clearChip) {
      clearFacet(clearChip.dataset.clearFilter);
      return;
    }
    var reset = target.closest('[data-reset]');
    if (reset) {
      resetAll();
      return;
    }
    var stage = target.closest('.stage-item');
    if (stage) {
      toggleStage(stage.dataset.sourceId, stage.dataset.methodId);
      return;
    }
    var rowControl = target.closest('.expand-toggle') || target.closest('.row-head');
    if (rowControl) {
      var row = rowControl.closest('.undated-row, .year-only-row');
      if (!row) return;
      var set = row.classList.contains('year-only-row') ? state.openYearOnly : state.openUndated;
      toggleOpenRow(set, row.dataset.sourceId);
    }
  }

  function onKeydown(e) {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    var target = e.target;
    if (!target || !target.closest) return;
    var head = target.closest('.row-head');
    if (!head) return;
    if (target.closest('a') || target.closest('button')) return;
    e.preventDefault();
    var row = head.closest('.undated-row, .year-only-row');
    if (!row) return;
    var set = row.classList.contains('year-only-row') ? state.openYearOnly : state.openUndated;
    toggleOpenRow(set, row.dataset.sourceId);
  }

  function attachEvents() {
    var rootEl = document.getElementById('timelineApp');
    if (!rootEl) return;
    rootEl.addEventListener('click', onClick);
    rootEl.addEventListener('keydown', onKeydown);
  }

  function boot(viewData) {
    data = viewData;
    index = MV.buildIndex(data);
    els = {
      meta: document.getElementById('metaRow'),
      strip: document.getElementById('methodStrip'),
      filters: document.getElementById('filters'),
      stages: document.getElementById('stagesRoot'),
      lists: document.getElementById('listsRoot'),
      footer: document.getElementById('pageFooter')
    };
    groupItems = (data.dimensions && data.dimensions.group && data.dimensions.group.items) || [];
    evidenceItems = (data.dimensions && data.dimensions.evidence && data.dimensions.evidence.items) || [];
    groupOrder = groupItems.length
      ? groupItems.map(function (it) { return it.value; })
      : (data.labels.group_order || []).slice();
    groupItems.forEach(function (it, i) {
      groupByValue[it.value] = it;
      groupRank[it.value] = i;
    });
    groupOrder.forEach(function (g, i) {
      if (groupRank[g] === undefined) groupRank[g] = i;
    });
    data.quarters.forEach(function (q, i) {
      quarterByKey[q.key] = q;
      quarterIndex[q.key] = i;
    });
    scale = computeScale(data.methods);
    attachEvents();
    renderTotals();
    renderSummary();
    renderFooter();
    render();
  }

  MV.setupPage(boot);
})();
