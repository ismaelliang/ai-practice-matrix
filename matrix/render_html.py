import html
from typing import Dict, List

from .derive import MethodStats, derive_method_stats
from .model import Claim, Dataset, Evidence, QuoteKind, Source, SourceGroup


_GROUP_LABELS = {
    SourceGroup.AI_VENDOR: "AI 厂商",
    SourceGroup.KOL: "个人实践者",
    SourceGroup.GLOBAL_COMPANY: "海外科技大厂",
    SourceGroup.CHINA_COMPANY: "国内科技大厂",
}

_EVIDENCE_LABELS = {
    Evidence.FIRST_PARTY: "一手材料",
    Evidence.COMPANY_OFFICIAL: "公司官方",
    Evidence.PRODUCT: "产品材料",
    Evidence.SECONDARY: "第三方转述",
}

_STYLE = """\
:root {
  --bg: #f5f6f8;
  --surface: #ffffff;
  --border: #dde1e7;
  --text: #1f2933;
  --muted: #5c6773;
  --accent: #1f5fbf;
  --accent-soft: #e8f0fe;
  --warn-bg: #fff4e5;
  --warn-text: #8a4b00;
  --radius: 10px;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  line-height: 1.6;
}
code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.page-header, main { max-width: 1080px; margin: 0 auto; padding: 0 20px; }
.page-header { padding-top: 28px; }
h1 { margin: 0 0 4px; font-size: 28px; letter-spacing: 0.01em; }
.totals { margin: 0 0 6px; font-weight: 600; color: var(--accent); }
.intro { margin: 0 0 16px; color: var(--muted); font-size: 14px; }
.controls {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 18px;
  margin-bottom: 18px;
}
.search-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.search-row label { font-weight: 600; }
#search {
  flex: 1 1 280px;
  padding: 9px 12px;
  font: inherit;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #fff;
  color: inherit;
}
#search:focus { outline: 2px solid var(--accent); outline-offset: 1px; border-color: var(--accent); }
#clear-filters {
  padding: 9px 14px;
  font: inherit;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #fff;
  color: var(--text);
  cursor: pointer;
}
#clear-filters:hover { border-color: var(--accent); color: var(--accent); }
.filter-groups { display: flex; gap: 24px; flex-wrap: wrap; margin-top: 12px; }
.filter-group { border: 0; margin: 0; padding: 0; min-width: 260px; }
.filter-group legend { padding: 0; margin-bottom: 6px; font-size: 13px; font-weight: 600; color: var(--muted); }
.filter-group label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin: 0 12px 4px 0;
  font-size: 14px;
  cursor: pointer;
}
.filter-group .gloss { color: var(--muted); font-size: 12px; }
.filter-hint { margin: 10px 0 4px; color: var(--muted); font-size: 12px; }
.result-status { margin: 0; color: var(--muted); font-size: 13px; }
.methods { display: flex; flex-direction: column; gap: 14px; padding-bottom: 36px; }
.method-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 18px;
}
.card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.method-title { display: flex; align-items: baseline; gap: 8px; margin: 0; font-size: 17px; }
.method-index { color: var(--muted); font-size: 14px; }
.method-id { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.expand-button {
  flex: none;
  padding: 6px 12px;
  font: inherit;
  font-size: 13px;
  border: 1px solid var(--accent);
  border-radius: 8px;
  background: var(--accent-soft);
  color: var(--accent);
  cursor: pointer;
}
.expand-button:hover { background: var(--accent); color: #fff; }
.expand-button:focus-visible, #clear-filters:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.method-fields, .claim-fields { display: grid; grid-template-columns: 76px 1fr; gap: 2px 8px; margin: 0; }
.method-fields { margin-top: 10px; }
.method-fields dt, .claim-fields dt { color: var(--muted); font-size: 12px; padding-top: 1px; }
.method-fields dd, .claim-fields dd { margin: 0; }
.method-fields dd { font-size: 14px; }
.card-stats { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.stat { background: #f1f4f8; border-radius: 999px; padding: 2px 10px; color: var(--muted); font-size: 12px; }
.method-detail { border-top: 1px solid var(--border); margin-top: 14px; padding-top: 14px; }
.source-block { margin-bottom: 18px; }
.source-block:last-child { margin-bottom: 0; }
.source-head h3 { margin: 0 0 4px; font-size: 15px; line-height: 1.5; }
.group-badge {
  display: inline-block;
  background: var(--accent-soft);
  color: var(--accent);
  border-radius: 6px;
  padding: 1px 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  font-weight: 500;
  vertical-align: 1px;
}
.source-head a { color: var(--accent); text-decoration: none; }
.source-head a:hover { text-decoration: underline; }
.source-meta { margin: 0 0 2px; color: var(--muted); font-size: 12px; }
.source-meta code { background: #eef1f5; border-radius: 4px; padding: 1px 5px; color: var(--text); }
.source-url { margin: 0 0 8px; color: var(--muted); font-size: 12px; word-break: break-all; }
.claims { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.claim { border: 1px solid #e6e9ee; border-radius: 8px; padding: 10px 12px; background: #fbfcfd; }
.claim-fields dd { font-size: 14px; }
.claim-fields dt { padding-top: 2px; }
.claim-fields dd:first-of-type { white-space: pre-wrap; }
.kind {
  display: inline-block;
  margin-right: 4px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11px;
  font-style: normal;
  font-weight: 600;
}
.kind.p { background: var(--warn-bg); color: var(--warn-text); }
.muted { color: var(--muted); }
.empty-state, .empty-detail {
  color: var(--muted);
  background: var(--surface);
  border: 1px dashed var(--border);
  border-radius: var(--radius);
  padding: 16px 18px;
  margin: 0 0 14px;
}
@media (max-width: 640px) {
  .method-fields, .claim-fields { grid-template-columns: 1fr; gap: 0; }
  .filter-group { min-width: 0; }
}
"""

_SCRIPT = """\
(function () {
  "use strict";

  var searchInput = document.getElementById("search");
  var clearButton = document.getElementById("clear-filters");
  var emptyState = document.getElementById("empty-state");
  var statusLine = document.getElementById("result-status");
  var groupBoxes = Array.prototype.slice.call(document.querySelectorAll("[data-filter-group]"));
  var evidenceBoxes = Array.prototype.slice.call(document.querySelectorAll("[data-filter-evidence]"));
  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-method-card]"));

  function joinText(elements) {
    var parts = [];
    for (var i = 0; i < elements.length; i++) {
      parts.push(elements[i].textContent);
    }
    return parts.join(" ");
  }

  function normalize(text) {
    return text.replace(/\\s+/g, " ").toLowerCase();
  }

  var totalClaims = 0;
  cards.forEach(function (card) {
    var methodText = joinText(card.querySelectorAll(".method-fields dd"));
    var blocks = card.querySelectorAll("[data-source-block]");
    for (var b = 0; b < blocks.length; b++) {
      var block = blocks[b];
      var link = block.querySelector(".source-head h3 a");
      var sourceText = link ? link.textContent : "";
      var metaValues = block.querySelectorAll(".source-meta .v");
      for (var m = 0; m < metaValues.length; m++) {
        sourceText += " " + metaValues[m].textContent;
      }
      var claimNodes = block.querySelectorAll("[data-claim]");
      for (var c = 0; c < claimNodes.length; c++) {
        var claim = claimNodes[c];
        var claimText = joinText(claim.querySelectorAll("dd:not(.none)"));
        claim._haystack = normalize(methodText + " " + sourceText + " " + claimText);
        totalClaims += 1;
      }
    }
  });

  function selectedValues(boxes) {
    return boxes.filter(function (box) { return box.checked; }).map(function (box) { return box.value; });
  }

  function blockMatches(block, groups, evidences) {
    if (groups.length && groups.indexOf(block.getAttribute("data-group")) === -1) {
      return false;
    }
    if (evidences.length && evidences.indexOf(block.getAttribute("data-evidence")) === -1) {
      return false;
    }
    return true;
  }

  function claimMatches(claim, terms) {
    for (var i = 0; i < terms.length; i++) {
      if (claim._haystack.indexOf(terms[i]) === -1) {
        return false;
      }
    }
    return true;
  }

  function applyFilters() {
    var query = searchInput.value.trim().toLowerCase();
    var terms = query ? query.split(/\\s+/) : [];
    var groups = selectedValues(groupBoxes);
    var evidences = selectedValues(evidenceBoxes);
    var filtersActive = terms.length > 0 || groups.length > 0 || evidences.length > 0;
    var visibleCards = 0;
    var visibleClaims = 0;

    cards.forEach(function (card) {
      var cardVisibleClaims = 0;
      var blocks = card.querySelectorAll("[data-source-block]");
      for (var b = 0; b < blocks.length; b++) {
        var block = blocks[b];
        var blockVisibleClaims = 0;
        var allowed = blockMatches(block, groups, evidences);
        var claimNodes = block.querySelectorAll("[data-claim]");
        for (var c = 0; c < claimNodes.length; c++) {
          var claim = claimNodes[c];
          var match = allowed && claimMatches(claim, terms);
          claim.hidden = !match;
          if (match) {
            blockVisibleClaims += 1;
          }
        }
        block.hidden = blockVisibleClaims === 0;
        cardVisibleClaims += blockVisibleClaims;
      }
      var showCard = !filtersActive || cardVisibleClaims > 0;
      card.hidden = !showCard;
      if (showCard) {
        visibleCards += 1;
        visibleClaims += cardVisibleClaims;
      }
    });

    emptyState.hidden = visibleCards > 0;
    if (statusLine) {
      statusLine.textContent = "显示 " + visibleCards + " / " + cards.length + " 个方法，" + visibleClaims + " / " + totalClaims + " 条主张";
    }
  }

  cards.forEach(function (card) {
    var button = card.querySelector("[data-expand]");
    var detail = document.getElementById(button.getAttribute("aria-controls"));
    button.addEventListener("click", function () {
      var nextExpanded = button.getAttribute("aria-expanded") !== "true";
      button.setAttribute("aria-expanded", String(nextExpanded));
      button.textContent = nextExpanded ? "收起原话" : "展开原话";
      detail.hidden = !nextExpanded;
    });
  });

  searchInput.addEventListener("input", applyFilters);
  groupBoxes.concat(evidenceBoxes).forEach(function (box) {
    box.addEventListener("change", applyFilters);
  });
  clearButton.addEventListener("click", function () {
    searchInput.value = "";
    groupBoxes.concat(evidenceBoxes).forEach(function (box) {
      box.checked = false;
    });
    applyFilters();
    searchInput.focus();
  });

  applyFilters();
})();
"""


def _escape(value: str) -> str:
    return html.escape(value, quote=True)


def _format_coverage(stats: MethodStats) -> str:
    return f"来源 {stats.source_count} · 类别 {stats.group_count} · 主张 {stats.claim_count}"


def _format_evidence(evidence_counts: Dict[str, int]) -> str:
    parts = [
        f"{tier.value} {evidence_counts.get(tier.value, 0)}"
        for tier in Evidence
        if evidence_counts.get(tier.value, 0) > 0
    ]
    return " · ".join(parts) if parts else "无"


def _render_checkbox(kind: str, attribute: str, value: str, gloss: str) -> str:
    input_id = f"{kind}-{value}"
    return (
        f'<label for="{_escape(input_id)}">'
        f'<input type="checkbox" id="{_escape(input_id)}" value="{_escape(value)}" {attribute}> '
        f"{_escape(value)} <span class=\"gloss\">{_escape(gloss)}</span>"
        "</label>"
    )


def _render_controls(stats_list, total_claims: int) -> str:
    group_boxes = "\n".join(
        _render_checkbox("group", "data-filter-group", group.value, _GROUP_LABELS[group])
        for group in SourceGroup
    )
    evidence_boxes = "\n".join(
        _render_checkbox("evidence", "data-filter-evidence", tier.value, _EVIDENCE_LABELS[tier])
        for tier in Evidence
    )
    count = len(stats_list)
    return "\n".join(
        [
            '<section class="controls" aria-label="搜索与筛选">',
            '<div class="search-row">',
            '<label for="search">搜索</label>',
            '<input type="search" id="search" autocomplete="off" placeholder="搜索问题、方法、原话、译文、含义、适用条件、代价、定位与来源">',
            '<button type="button" id="clear-filters">清空筛选</button>',
            "</div>",
            '<div class="filter-groups">',
            '<fieldset class="filter-group">',
            "<legend>来源类别</legend>",
            group_boxes,
            "</fieldset>",
            '<fieldset class="filter-group">',
            "<legend>证据分级</legend>",
            evidence_boxes,
            "</fieldset>",
            "</div>",
            '<p class="filter-hint">同一组内不勾选表示不限制，勾选后只保留所选值；搜索与两组筛选同时生效。搜索按空格分词，所有词都需出现在一条主张的文本中。</p>',
            f'<p class="result-status" id="result-status" aria-live="polite">显示 {count} / {count} 个方法，{total_claims} / {total_claims} 条主张</p>',
            "</section>",
        ]
    )


def _render_claim(claim: Claim) -> str:
    is_paraphrase = claim.quote_kind is QuoteKind.PARAPHRASE
    kind_label = "转述" if is_paraphrase else "直接引语"
    kind_class = "kind p" if is_paraphrase else "kind"
    fields = [
        f'<dt>原话</dt><dd><em class="{kind_class}">{kind_label}</em> {_escape(claim.quote)}</dd>'
    ]
    if claim.translation is not None:
        fields.append(f"<dt>译文</dt><dd>{_escape(claim.translation)}</dd>")
    fields.extend(
        [
            f"<dt>含义</dt><dd>{_escape(claim.meaning)}</dd>",
            f"<dt>适用条件</dt><dd>{_escape(claim.applies_when)}</dd>",
            f"<dt>代价</dt><dd>{_escape(claim.limits)}</dd>",
        ]
    )
    if claim.locator is not None:
        fields.append(f"<dt>定位</dt><dd>{_escape(claim.locator)}</dd>")
    else:
        fields.append('<dt>定位</dt><dd class="none">未提供</dd>')
    return "\n".join(
        [
            f'<li class="claim" data-claim data-claim-id="{_escape(claim.id)}">',
            f'<dl class="claim-fields">{"".join(fields)}</dl>',
            "</li>",
        ]
    )


def _render_source_block(source: Source, claims: List[Claim]) -> str:
    meta = f'<span class="v">{_escape(source.org)}</span>'
    if source.author is not None:
        meta += f' · <span class="v">{_escape(source.author)}</span>'
    meta += (
        f' · 证据分级 <code class="v">{_escape(source.evidence.value)}</code>'
        f' · 访问日期 <span class="muted">{_escape(source.accessed)}</span>'
    )
    claim_html = "\n".join(_render_claim(claim) for claim in claims)
    return "\n".join(
        [
            f'<div class="source-block" data-source-block data-group="{_escape(source.group.value)}" '
            f'data-evidence="{_escape(source.evidence.value)}">',
            '<div class="source-head">',
            f'<h3><span class="group-badge">{_escape(source.group.value)}</span> '
            f'<a href="{_escape(source.url)}" target="_blank" rel="noopener">{_escape(source.title)}</a></h3>',
            f'<p class="source-meta">{meta}</p>',
            f'<p class="source-url">{_escape(source.url)}</p>',
            "</div>",
            '<ul class="claims">',
            claim_html,
            "</ul>",
            "</div>",
        ]
    )


def _render_method_card(index: int, stats: MethodStats, claims: List[Claim], sources: Dict[str, Source]) -> str:
    detail_id = f"method-detail-{index}"
    if claims:
        grouped: Dict[str, List[Claim]] = {}
        for group in SourceGroup:
            for claim in claims:
                source = sources[claim.source_id]
                if source.group is group:
                    grouped.setdefault(source.id, []).append(claim)
        detail_inner = "\n".join(
            _render_source_block(sources[source_id], source_claims)
            for source_id, source_claims in grouped.items()
        )
    else:
        detail_inner = '<p class="empty-detail">暂无来源主张。</p>'
    return "\n".join(
        [
            f'<article class="method-card" data-method-card data-method-id="{_escape(stats.method.id)}">',
            '<div class="card-head">',
            f'<h2 class="method-title"><span class="method-index">{index}</span> '
            f'<span class="method-id">{_escape(stats.method.id)}</span></h2>',
            f'<button type="button" class="expand-button" aria-expanded="false" '
            f'aria-controls="{detail_id}" data-expand>展开原话</button>',
            "</div>",
            '<dl class="method-fields">',
            f"<dt>共同问题</dt><dd>{_escape(stats.method.problem)}</dd>",
            f"<dt>归并方法</dt><dd>{_escape(stats.method.method)}</dd>",
            "</dl>",
            '<div class="card-stats">',
            f'<span class="stat">来源覆盖：{_escape(_format_coverage(stats))}</span>',
            f'<span class="stat">证据构成：{_escape(_format_evidence(stats.evidence_counts))}</span>',
            "</div>",
            f'<section class="method-detail" id="{detail_id}" aria-label="{_escape(stats.method.id)} 的来源主张" hidden>',
            detail_inner,
            "</section>",
            "</article>",
        ]
    )


def render_html(dataset: Dataset) -> str:
    stats_list = derive_method_stats(dataset)
    sources = {source.id: source for source in dataset.sources}
    claims_by_method: Dict[str, List[Claim]] = {}
    for claim in dataset.claims:
        claims_by_method.setdefault(claim.method_id, []).append(claim)
    cards = "\n".join(
        _render_method_card(index, stats, claims_by_method.get(stats.method.id, []), sources)
        for index, stats in enumerate(stats_list, 1)
    )
    totals = f"{len(stats_list)} 个方法 · {len(dataset.sources)} 个来源 · {len(dataset.claims)} 条主张"
    parts = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>AI 实践矩阵</title>",
        "<style>",
        _STYLE.rstrip("\n"),
        "</style>",
        "</head>",
        "<body>",
        '<header class="page-header">',
        "<h1>AI 实践矩阵</h1>",
        f'<p class="totals">{_escape(totals)}</p>',
        '<p class="intro">本页由 <code>python3 -m matrix build</code> 从 <code>data/</code> 生成，请勿手工编辑。'
        "搜索与筛选在浏览器内完成，不加载外部资源。以下计数只反映当前已收集样本的覆盖情况，不是全行业统计。</p>",
        "</header>",
        "<main>",
        _render_controls(stats_list, len(dataset.claims)),
        '<section class="methods" aria-label="方法列表">',
        cards,
        "</section>",
        '<p id="empty-state" class="empty-state" hidden>没有匹配的主张。请调整搜索词或筛选条件，或点击“清空筛选”。</p>',
        "</main>",
        "<script>",
        _SCRIPT.rstrip("\n"),
        "</script>",
        "</body>",
        "</html>",
    ]
    return "\n".join(parts) + "\n"
