#!/usr/bin/env node
// Live verification for MATRIX_BRIEF.md + viewer: starts `matrix preview`, drives headless
// Chromium through Playwright, checks the map, elbow links, vivid branch colors, images, depth
// controls, source toggle, lightbox, expands the linked method-card Markdown in place, captures
// docs/verification/matrix-brief.png + matrix-brief-expanded.png, and measures navigation + build
// timings.
//
// Run with Node 18+ and Playwright available (default /tmp/task-window-pw/node_modules/playwright).
// Set MARKBRIEF_CORE_DIST to the MarkBriefCore/dist checkout, BRIEF_PREVIEW_PORT to change the
// temporary preview port (default 8783), and BRIEF_BUILD_BASELINE_MS to the trunk build median to
// enforce the 2x / 1 s build threshold.
import { spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const OUT_DIR = path.join(ROOT, 'docs', 'verification')
const SHOT_PATH = path.join(OUT_DIR, 'matrix-brief.png')
const EXPANDED_SHOT_PATH = path.join(OUT_DIR, 'matrix-brief-expanded.png')
const RESULT_PATH = path.join(OUT_DIR, 'matrix-brief-result.json')
const BRIEF_PATH = path.join(ROOT, 'MATRIX_BRIEF.md')
const PORT = Number(process.env.BRIEF_PREVIEW_PORT || 8783)
const BASE = `http://127.0.0.1:${PORT}`
const PLAYWRIGHT_MODULE =
  process.env.PLAYWRIGHT_MODULE || '/tmp/task-window-pw/node_modules/playwright/index.mjs'
const PYTHON = process.env.PYTHON || 'python3'
const METHOD_IDS = [
  'verify-inside-loop',
  'align-goal-before-building',
  'human-owns-direction',
  'provide-project-context',
  'measure-outcomes-not-usage',
  'parallelize-after-boundaries',
  'encode-lessons-in-guardrails',
  'cross-model-review',
  'context-economy',
  'small-verifiable-increments',
  'sample-multiple-and-select',
]
const DIAGRAM_METHOD_IDS = METHOD_IDS.slice(0, 6)
const DIAGRAMS = [
  'diagrams/matrix-overview.png',
  ...DIAGRAM_METHOD_IDS.map((id) => `diagrams/${id}.png`),
]
const CARD_HREFS = {
  'verify-inside-loop': 'docs/method-cards/verify-inside-loop.md',
  'align-goal-before-building': 'docs/method-cards/align-goal-before-building.md',
}
const CARD_SECTIONS = ['概要', '来源与原文', '可执行条目', '共同点', '对比', 'nstack 候选']
const VERIFY_SOURCE_IDS = [
  'addy-osmani-outer-loop',
  'anthropic-sdlc-playbook',
  'cursor-agent-best-practices',
  'meta-forum-ai-native',
]
const CLAIM_SECTIONS = ['原文', '译文', '引用方式', '定位']
const SOURCE_META_LABELS = ['标题', '组织', '作者', '类别', '证据分级', '链接', '主张']
const H2_COUNT = (fs.readFileSync(BRIEF_PATH, 'utf8').match(/^## /gm) || []).length
const EXPECTED_LEVEL2_NODES = 1 + H2_COUNT
const ELBOW_PATTERN = /^M[-0-9.,\s]+H[-0-9.,\s]+(?:V[-0-9.,\s]+H[-0-9.,\s]+)?$/

fs.mkdirSync(OUT_DIR, { recursive: true })

function median(values) {
  const sorted = [...values].sort((a, b) => a - b)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

const serverLog = []
function startServer() {
  const child = spawn(PYTHON, ['-m', 'matrix', 'preview', '--port', String(PORT)], {
    cwd: ROOT,
    env: process.env,
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  child.stdout.on('data', (chunk) => serverLog.push(String(chunk)))
  child.stderr.on('data', (chunk) => serverLog.push(String(chunk)))
  return child
}

async function waitForServer() {
  for (let i = 0; i < 80; i += 1) {
    try {
      const res = await fetch(`${BASE}/viewer/`)
      if (res.ok) return
    } catch {
      // keep waiting
    }
    await new Promise((resolve) => setTimeout(resolve, 150))
  }
  throw new Error('preview server did not start: ' + serverLog.join(''))
}

function measureBuild(runs = 5) {
  const times = []
  for (let i = 0; i < runs; i += 1) {
    const start = process.hrtime.bigint()
    const result = spawnSync(PYTHON, ['-m', 'matrix', 'build', '--out', '/tmp/matrix-check.md'], {
      cwd: ROOT,
      encoding: 'utf8',
    })
    const elapsed = Number(process.hrtime.bigint() - start) / 1e6
    if (result.status !== 0) {
      throw new Error('matrix build failed: ' + result.stderr)
    }
    times.push(Number(elapsed.toFixed(1)))
  }
  return {
    runs_ms: times,
    median_ms: Number(median(times).toFixed(1)),
    min_ms: Math.min(...times),
    max_ms: Math.max(...times),
  }
}

async function measureNavigation(browser, runs = 5) {
  const times = []
  for (let i = 0; i < runs; i += 1) {
    const context = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
    const page = await context.newPage()
    await page.addInitScript(
      ({ ids, minNodes }) => {
        window.__briefReadyMs = null
        const check = () => {
          if (window.__briefReadyMs != null) return
          const svg = document.querySelector('svg.markmap')
          if (!svg) return
          const text = svg.textContent || ''
          if (!text.includes('AI 实践矩阵')) return
          if (!ids.every((id) => text.includes(id))) return
          if (svg.querySelectorAll('g.markmap-node').length < minNodes) return
          window.__briefReadyMs = performance.now()
        }
        const start = () => {
          const observer = new MutationObserver(check)
          observer.observe(document.documentElement, {
            childList: true,
            subtree: true,
            characterData: true,
          })
          check()
        }
        if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start)
        else start()
      },
      { ids: METHOD_IDS, minNodes: EXPECTED_LEVEL2_NODES },
    )
    await page.goto(`${BASE}/viewer/`, { waitUntil: 'domcontentloaded' })
    await page.waitForFunction(() => window.__briefReadyMs != null, null, { timeout: 10000 })
    times.push(Number((await page.evaluate(() => window.__briefReadyMs)).toFixed(1)))
    await context.close()
  }
  return {
    runs_ms: times,
    median_ms: Number(median(times).toFixed(1)),
    min_ms: Math.min(...times),
    max_ms: Math.max(...times),
  }
}

async function waitForLevel(page, label, expectedMinNodes) {
  await page.waitForFunction(
    ({ label, expectedMinNodes }) => {
      const status = document.getElementById('status')?.textContent || ''
      const canvas = document.getElementById('canvas')
      return (
        canvas?.dataset.level === (label === '全部' ? 'all' : label) &&
        status.startsWith(`层级 ${label} `) &&
        document.querySelectorAll('svg.markmap g.markmap-node').length >= expectedMinNodes
      )
    },
    { label, expectedMinNodes },
    { timeout: 30000 },
  )
}

async function waitForImages(page, expectedCount) {
  await page.waitForFunction(
    (expectedCount) => {
      const images = [...document.querySelectorAll('svg.markmap img')]
      return (
        images.length === expectedCount &&
        images.every((img) => img.complete && img.naturalWidth > 0)
      )
    },
    expectedCount,
    { timeout: 60000 },
  )
}

async function waitForSettledLinks(page, timeoutMs = 6000) {
  const deadline = Date.now() + timeoutMs
  let goodSamples = 0
  let state = null
  while (Date.now() < deadline) {
    state = await inspectLinks(page)
    const settled =
      state.cubic === 0 &&
      state.invalid === 0 &&
      (state.paths > 0 ||
        (await page.evaluate(
          () => document.querySelectorAll('svg.markmap g.markmap-node').length <= 1,
        )))
    if (!settled) {
      goodSamples = 0
    } else {
      goodSamples += 1
      if (goodSamples >= 3) {
        await page.waitForTimeout(80)
        const confirm = await inspectLinks(page)
        if (confirm.cubic === 0 && confirm.invalid === 0) return confirm
        goodSamples = 0
      }
    }
    await page.waitForTimeout(120)
  }
  return state
}

function inspectLinks(page) {
  return page.evaluate((pattern) => {
    const paths = [...document.querySelectorAll('svg.markmap path.markmap-link')]
    const elbow = new RegExp(pattern)
    const colors = new Set()
    let cubic = 0
    let invalid = 0
    for (const path of paths) {
      const d = path.getAttribute('d') || ''
      if (/[CQSTcqst]/.test(d)) cubic += 1
      if (!elbow.test(d)) invalid += 1
      const stroke = getComputedStyle(path).stroke
      if (stroke && stroke !== 'none') colors.add(stroke)
    }
    return { paths: paths.length, cubic, invalid, colors: [...colors].sort() }
  }, ELBOW_PATTERN.source)
}

function clickNodeCircle(page, needle) {
  return page.evaluate((needle) => {
    const nodes = [...document.querySelectorAll('svg.markmap g.markmap-node')]
    const node = nodes.find((candidate) => (candidate.textContent || '').includes(needle))
    if (!node) return false
    const circle = node.querySelector('circle') || node
    circle.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }))
    return true
  }, needle)
}

function clickNodeCircleInBranch(page, needle, branchNeedle) {
  return page.evaluate(
    ({ needle, branchNeedle }) => {
      const nodes = [...document.querySelectorAll('svg.markmap g.markmap-node')]
      const byId = new Map()
      for (const node of nodes) {
        const data = node.__data__
        if (data?.state?.id != null) byId.set(String(data.state.id), node)
      }
      const node = nodes.find((candidate) => {
        const data = candidate.__data__
        if (!data || !(candidate.textContent || '').includes(needle)) return false
        const pathIds = String(data.state?.path || '').split('.').filter(Boolean)
        return pathIds.some((id) => {
          const ancestor = byId.get(id)
          return ancestor && (ancestor.textContent || '').includes(branchNeedle)
        })
      })
      if (!node) return false
      const circle = node.querySelector('circle') || node
      circle.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }))
      return true
    },
    { needle, branchNeedle },
  )
}

function inspectNodeChildren(page, spec) {
  return page.evaluate(
    ({ match, ancestorIncludes, labels }) => {
      const nodes = [...document.querySelectorAll('svg.markmap g.markmap-node')]
      const byId = new Map()
      for (const node of nodes) {
        const data = node.__data__
        if (data?.state?.id != null) byId.set(String(data.state.id), node)
      }
      const textOf = (node) => (node ? (node.textContent || '').trim() : '')
      const chainTexts = (node) =>
        String(node.__data__?.state?.path || '')
          .split('.')
          .filter(Boolean)
          .map((id) => textOf(byId.get(id)))
      const target = nodes.find((node) => {
        if (!textOf(node).includes(match)) return false
        const chain = chainTexts(node)
        return ancestorIncludes.every((needle) => chain.some((entry) => entry.includes(needle)))
      })
      if (!target) {
        return {
          found: false,
          children: Object.fromEntries(labels.map((label) => [label, false])),
          childTexts: [],
          chain: [],
          hasCircle: false,
          expandHref: '',
          fold: null,
          realChildCount: 0,
          placeholderCount: 0,
        }
      }
      const targetData = target.__data__
      const parentId = String(targetData?.state?.id)
      const depth = String(targetData?.state?.path || '').split('.').filter(Boolean).length
      const childNodes = nodes.filter((node) => {
        const ids = String(node.__data__?.state?.path || '').split('.').filter(Boolean)
        return ids.length === depth + 1 && ids[ids.length - 2] === parentId
      })
      const childTexts = childNodes.map(textOf)
      const children = {}
      for (const label of labels) {
        children[label] = childTexts.some((text) => text.includes(label))
      }
      const rawChildren = targetData?.children || []
      const placeholderCount = rawChildren.filter((child) => child.payload?.expandPlaceholder).length
      return {
        found: true,
        text: textOf(target),
        chain: chainTexts(target),
        hasCircle: Boolean(target.querySelector('circle')),
        expandHref: targetData?.payload?.expandHref || '',
        fold: targetData?.payload?.fold ?? null,
        realChildCount: rawChildren.length - placeholderCount,
        placeholderCount,
        childCount: childNodes.length,
        childTexts,
        children,
      }
    },
    spec,
  )
}

async function waitForNodeChildren(page, spec, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs
  let state = null
  while (Date.now() < deadline) {
    state = await inspectNodeChildren(page, spec)
    if (state.found && spec.labels.every((label) => state.children[label])) return state
    await page.waitForTimeout(100)
  }
  throw new Error(
    'timed out waiting for children ' +
      JSON.stringify(spec) +
      '; last=' +
      JSON.stringify(state),
  )
}

async function waitForNodeChildrenAbsent(page, spec, timeoutMs = 10000) {
  const deadline = Date.now() + timeoutMs
  let state = null
  while (Date.now() < deadline) {
    state = await inspectNodeChildren(page, spec)
    if (state.found && spec.labels.every((label) => !state.children[label])) return state
    await page.waitForTimeout(100)
  }
  throw new Error(
    'timed out waiting for children to hide ' +
      JSON.stringify(spec) +
      '; last=' +
      JSON.stringify(state),
  )
}

async function waitForDocResponses(getResponses, href, expectedCount, timeoutMs = 10000) {
  const deadline = Date.now() + timeoutMs
  let responses = getResponses(href)
  while (Date.now() < deadline && responses.length < expectedCount) {
    await new Promise((resolve) => setTimeout(resolve, 100))
    responses = getResponses(href)
  }
  return responses
}

const server = startServer()
let browser
let context
const errors = []
const cardResponses = []
try {
  await waitForServer()
  const { chromium } = await import(PLAYWRIGHT_MODULE)
  browser = await chromium.launch({ headless: true })

  const navigation = await measureNavigation(browser, 5)
  const build = measureBuild(5)
  const baselineMs = process.env.BRIEF_BUILD_BASELINE_MS
    ? Number(process.env.BRIEF_BUILD_BASELINE_MS)
    : null

  context = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
  const page = await context.newPage()
  page.setDefaultTimeout(40000)
  page.on('pageerror', (err) => errors.push('pageerror: ' + String(err)))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push('console: ' + msg.text())
  })
  page.on('requestfailed', (req) => {
    errors.push('requestfailed: ' + req.url() + ' ' + (req.failure()?.errorText || ''))
  })
  page.on('response', (res) => {
    if (res.status() >= 400) errors.push(`http ${res.status()} ${res.url()}`)
    if (/\/docs\/method-cards\/[^/]+\.md$/.test(res.url())) {
      cardResponses.push({
        url: res.url(),
        status: res.status(),
        method: res.request().method(),
        contentType: res.headers()['content-type'] || '',
      })
    }
  })

  await page.goto(`${BASE}/viewer/`, { waitUntil: 'domcontentloaded' })
  await page.waitForFunction(
    (ids) => {
      const svg = document.querySelector('svg.markmap')
      if (!svg) return false
      const text = svg.textContent || ''
      return text.includes('AI 实践矩阵') && ids.every((id) => text.includes(id))
    },
    METHOD_IDS,
    { timeout: 30000 },
  )
  await waitForSettledLinks(page)
  const initial = await page.evaluate((ids) => {
    const svg = document.querySelector('svg.markmap')
    const texts = [...svg.querySelectorAll('foreignObject')].map((node) =>
      (node.textContent || '').trim(),
    )
    return {
      title: document.getElementById('title')?.textContent || '',
      status: document.getElementById('status')?.textContent || '',
      nodes: svg.querySelectorAll('g.markmap-node').length,
      root: texts.includes('AI 实践矩阵'),
      methodBranches: ids.filter((id) => texts.some((text) => text.includes(id))),
      levelOn: document.querySelector('#levels button.on')?.dataset.level || '',
      hasBase: document.querySelector('base')?.getAttribute('href') === '/',
    }
  }, METHOD_IDS)
  const initialLinks = await inspectLinks(page)

  const levelCounts = {}
  const levelLinks = {}
  const levelRenders = {}
  await page.locator('#levels [data-level="1"]').click()
  await waitForLevel(page, '1', 1)
  await waitForSettledLinks(page)
  levelCounts['1'] = await page.evaluate(
    () => document.querySelectorAll('svg.markmap g.markmap-node').length,
  )
  levelLinks['1'] = await inspectLinks(page)
  await page.locator('#levels [data-level="2"]').click()
  await waitForLevel(page, '2', EXPECTED_LEVEL2_NODES)
  await waitForSettledLinks(page)
  levelCounts['2'] = await page.evaluate(
    () => document.querySelectorAll('svg.markmap g.markmap-node').length,
  )
  levelLinks['2'] = await inspectLinks(page)
  await page.locator('#levels [data-level="3"]').click()
  await waitForLevel(page, '3', EXPECTED_LEVEL2_NODES + 1)
  await waitForSettledLinks(page)
  levelCounts['3'] = await page.evaluate(
    () => document.querySelectorAll('svg.markmap g.markmap-node').length,
  )
  levelLinks['3'] = await inspectLinks(page)
  await page.locator('#levels [data-level="all"]').click()
  await waitForLevel(page, '全部', levelCounts['3'] + 1)
  await waitForImages(page, 7)
  await waitForSettledLinks(page)
  await page.waitForTimeout(500)
  levelCounts.all = await page.evaluate(
    () => document.querySelectorAll('svg.markmap g.markmap-node').length,
  )
  levelLinks.all = await inspectLinks(page)
  const allState = await page.evaluate(() => {
    const images = [...document.querySelectorAll('svg.markmap img')]
    return {
      status: document.getElementById('status')?.textContent || '',
      nodes: document.querySelectorAll('svg.markmap g.markmap-node').length,
      images: images.map((img) => ({
        src: img.getAttribute('src') || '',
        naturalWidth: img.naturalWidth,
        naturalHeight: img.naturalHeight,
      })),
      tables: document.querySelectorAll('svg.markmap table').length,
    }
  })
  levelRenders.all = allState

  await page.locator('#modes [data-mode="source"]').click()
  await page.waitForFunction(() => {
    const source = document.getElementById('source')
    const map = document.getElementById('map')
    return (
      source &&
      !source.hidden &&
      map &&
      map.hasAttribute('hidden') &&
      source.textContent.startsWith('---\ntitle: AI 实践矩阵')
    )
  })
  const sourceState = await page.evaluate(() => ({
    sourceVisible: !document.getElementById('source').hidden,
    mapHidden: document.getElementById('map').hasAttribute('hidden'),
    sourceLength: document.getElementById('source').textContent.length,
    hasTitle: document.getElementById('source').textContent.includes('# AI 实践矩阵'),
    hasOverview: document.getElementById('source').textContent.includes('## 总览对比'),
  }))
  await page.locator('#modes [data-mode="map"]').click()
  await page.waitForFunction(
    (minimum) => {
      const map = document.getElementById('map')
      const source = document.getElementById('source')
      return (
        map &&
        !map.hasAttribute('hidden') &&
        source &&
        source.hidden &&
        document.querySelectorAll('svg.markmap g.markmap-node').length >= minimum
      )
    },
    Math.min(levelCounts.all, 100),
  )
  await waitForImages(page, 7)
  await waitForSettledLinks(page)
  const backToMapState = await page.evaluate(() => ({
    mapVisible: !document.getElementById('map').hasAttribute('hidden'),
    sourceHidden: document.getElementById('source').hidden,
    nodes: document.querySelectorAll('svg.markmap g.markmap-node').length,
  }))
  const backToMapLinks = await inspectLinks(page)

  await page.locator('#levels [data-level="2"]').click()
  await waitForLevel(page, '2', EXPECTED_LEVEL2_NODES)
  await waitForSettledLinks(page)
  const expandedBranch = await clickNodeCircle(page, 'verify-inside-loop')
  await page.waitForFunction(
    (baseNodes) => document.querySelectorAll('svg.markmap g.markmap-node').length > baseNodes,
    levelCounts['2'],
    { timeout: 10000 },
  )
  await waitForSettledLinks(page)
  const expandedDiagramNode = await clickNodeCircle(page, '方法图')
  await waitForImages(page, 1)
  await waitForSettledLinks(page)
  await page.waitForTimeout(400)
  const diagramLinks = await inspectLinks(page)
  await page.locator('#fit').click()
  await page.waitForTimeout(900)
  await waitForSettledLinks(page)
  const fitLinks = await inspectLinks(page)
  const diagramNodeState = await page.evaluate(() => {
    const img = document.querySelector('svg.markmap img')
    const rect = img.getBoundingClientRect()
    return {
      src: img.getAttribute('src') || '',
      naturalWidth: img.naturalWidth,
      naturalHeight: img.naturalHeight,
      renderedWidth: Math.round(rect.width),
      renderedHeight: Math.round(rect.height),
      status: document.getElementById('status')?.textContent || '',
    }
  })
  await page.locator('svg.markmap img').click()
  await page.waitForFunction(() => !document.getElementById('lightbox').hidden, null, {
    timeout: 5000,
  })
  await page.waitForFunction(
    () => {
      const img = document.getElementById('lightbox-img')
      return img && img.complete && img.naturalWidth > 0
    },
    null,
    { timeout: 10000 },
  )
  const lightboxState = await page.evaluate(() => {
    const box = document.getElementById('lightbox')
    const img = document.getElementById('lightbox-img')
    const rect = img.getBoundingClientRect()
    return {
      open: !box.hidden,
      src: img.getAttribute('src') || '',
      naturalWidth: img.naturalWidth,
      renderedWidth: Math.round(rect.width),
      renderedHeight: Math.round(rect.height),
      dialog: box.getAttribute('role'),
    }
  })
  await page.locator('#lightbox-close').click()
  await page.waitForFunction(() => document.getElementById('lightbox').hidden, null, {
    timeout: 5000,
  })
  await page.waitForTimeout(300)

  const expandedVerifyCard = await clickNodeCircleInBranch(
    page,
    '可执行方法卡',
    'verify-inside-loop',
  )
  await page.waitForFunction(
    (href) => !!document.querySelector(`svg.markmap a[href="${href}"]`),
    CARD_HREFS['verify-inside-loop'],
    { timeout: 10000 },
  )
  const expandedAlignBranch = await clickNodeCircle(page, 'align-goal-before-building')
  await page.waitForFunction(
    (baseNodes) => document.querySelectorAll('svg.markmap g.markmap-node').length > baseNodes,
    levelCounts['2'],
    { timeout: 10000 },
  )
  const expandedAlignCard = await clickNodeCircleInBranch(
    page,
    '可执行方法卡',
    'align-goal-before-building',
  )
  await page.waitForFunction(
    (hrefs) =>
      hrefs.every((href) => !!document.querySelector(`svg.markmap a[href="${href}"]`)),
    Object.values(CARD_HREFS),
    { timeout: 10000 },
  )
  const finalLinks = await waitForSettledLinks(page)
  const methodCardState = await page.evaluate((expected) => {
    const svg = document.querySelector('svg.markmap')
    const nodes = [...svg.querySelectorAll('g.markmap-node')]
    const byId = new Map()
    for (const node of nodes) {
      const data = node.__data__
      if (data?.state?.id != null) byId.set(String(data.state.id), node)
    }
    const ancestorContents = (node) => {
      const data = node?.__data__
      const pathIds = String(data?.state?.path || '').split('.').filter(Boolean)
      return pathIds
        .map((id) => byId.get(id))
        .filter(Boolean)
        .map((entry) => entry.textContent || '')
    }
    const branchOf = (node) => {
      const match = ancestorContents(node)
        .join(' ')
        .match(/(verify-inside-loop|align-goal-before-building)/)
      return match ? match[1] : ''
    }
    const cardNodes = nodes.filter((node) => (node.textContent || '').trim() === '可执行方法卡')
    const links = [...svg.querySelectorAll('a[href]')]
      .filter((anchor) => expected.includes(anchor.getAttribute('href') || ''))
      .map((anchor) => ({
        href: anchor.getAttribute('href') || '',
        resolvedHref: anchor.href,
        text: (anchor.textContent || '').trim(),
        branch: branchOf(anchor.closest('g.markmap-node')),
      }))
    return {
      cardNodeCount: cardNodes.length,
      cardNodeBranches: cardNodes.map(branchOf).sort(),
      links,
    }
  }, Object.values(CARD_HREFS))
  await page.evaluate(() => {
    window.__briefOpened = []
    if (!window.__briefOriginalOpen) {
      window.__briefOriginalOpen = window.open
      window.open = (url, target, features) => {
        window.__briefOpened.push({
          url: String(url),
          target: target || '',
          features: features || '',
        })
        return null
      }
    }
  })
  const cardClickState = await page.evaluate((hrefs) => {
    const results = []
    for (const href of hrefs) {
      const anchor = document.querySelector(`svg.markmap a[href="${href}"]`)
      if (!anchor) {
        results.push({ href, found: false, dispatched: null, defaultPrevented: false })
        continue
      }
      const event = new MouseEvent('click', { bubbles: true, cancelable: true, view: window })
      const dispatched = anchor.dispatchEvent(event)
      results.push({ href, found: true, dispatched, defaultPrevented: event.defaultPrevented })
    }
    return { results, opened: window.__briefOpened, pageUrl: window.location.href }
  }, Object.values(CARD_HREFS))
  const expectedDocUrls = Object.fromEntries(
    Object.entries(CARD_HREFS).map(([methodId, href]) => [`${BASE}/${href}`, methodId]),
  )
  const openedDocs = []
  for (const opened of cardClickState.opened) {
    const response = await fetch(opened.url)
    const body = await response.text()
    const methodId = expectedDocUrls[opened.url]
    openedDocs.push({
      url: opened.url,
      methodId: methodId || '',
      status: response.status,
      contentType: response.headers.get('content-type') || '',
      bytes: Buffer.byteLength(body, 'utf8'),
      hasHeading: methodId ? body.startsWith(`# 方法卡：${methodId}`) : false,
    })
  }
  await page.locator('#fit').click()
  await page.waitForTimeout(900)
  await waitForImages(page, 1)
  await waitForSettledLinks(page)
  await page.screenshot({ path: SHOT_PATH })

  // ── Expandable linked method cards ─────────────────────────────────────
  const docsUrl = (href) => `${BASE}/${href}`
  const responsesFor = (href) => cardResponses.filter((entry) => entry.url === docsUrl(href))
  const nodesNow = () =>
    page.evaluate(() => document.querySelectorAll('svg.markmap g.markmap-node').length)

  const verifyLeafBefore = await inspectNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['verify-inside-loop'],
    labels: CARD_SECTIONS,
  })
  const alignLeafBefore = await inspectNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['align-goal-before-building'],
    labels: CARD_SECTIONS,
  })
  const expandVerifyCard = await clickNodeCircleInBranch(page, '完整方法卡', 'verify-inside-loop')
  const verifyCardState = await waitForNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['verify-inside-loop'],
    labels: CARD_SECTIONS,
  })
  await waitForSettledLinks(page)
  const verifyCardLinks = await inspectLinks(page)
  const verifyDocResponses = await waitForDocResponses(
    responsesFor,
    CARD_HREFS['verify-inside-loop'],
    1,
  )

  const expandAlignCard = await clickNodeCircleInBranch(
    page,
    '完整方法卡',
    'align-goal-before-building',
  )
  const alignCardState = await waitForNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['align-goal-before-building'],
    labels: CARD_SECTIONS,
  })
  await waitForSettledLinks(page)
  const alignCardLinks = await inspectLinks(page)
  const alignDocResponses = await waitForDocResponses(
    responsesFor,
    CARD_HREFS['align-goal-before-building'],
    1,
  )

  const clickedSourceParent = await clickNodeCircleInBranch(page, '来源与原文', 'verify-inside-loop')
  const sourceParentState = await waitForNodeChildren(page, {
    match: '来源与原文',
    ancestorIncludes: ['verify-inside-loop', '完整方法卡'],
    labels: VERIFY_SOURCE_IDS,
  })
  await waitForSettledLinks(page)
  const sourceParentLinks = await inspectLinks(page)

  const clickedSource = await clickNodeCircleInBranch(page, 'addy-osmani-outer-loop', 'verify-inside-loop')
  const sourceNodeState = await waitForNodeChildren(page, {
    match: 'addy-osmani-outer-loop',
    ancestorIncludes: ['verify-inside-loop', '来源与原文'],
    labels: SOURCE_META_LABELS,
  })
  await waitForSettledLinks(page)
  const sourceNodeLinks = await inspectLinks(page)

  const clickedClaim = await clickNodeCircleInBranch(page, '主张', 'addy-osmani-outer-loop')
  const claimState = await waitForNodeChildren(page, {
    match: '主张：',
    ancestorIncludes: ['addy-osmani-outer-loop', 'verify-inside-loop'],
    labels: CLAIM_SECTIONS,
  })
  await waitForSettledLinks(page)
  const claimLinks = await inspectLinks(page)

  await page.locator('#fit').click()
  await page.waitForTimeout(900)
  await waitForImages(page, 1)
  await waitForSettledLinks(page)
  await page.screenshot({ path: EXPANDED_SHOT_PATH })
  const expandedScreenshotBytes = fs.existsSync(EXPANDED_SHOT_PATH)
    ? fs.statSync(EXPANDED_SHOT_PATH).size
    : 0

  const nodesBeforeCollapse = await nodesNow()
  const collapseVerifyCard = await clickNodeCircleInBranch(page, '完整方法卡', 'verify-inside-loop')
  const collapsedCardState = await waitForNodeChildrenAbsent(page, {
    match: '完整方法卡',
    ancestorIncludes: ['verify-inside-loop'],
    labels: CARD_SECTIONS,
  })
  const collapsedNodeCount = await nodesNow()
  const reexpandVerifyCard = await clickNodeCircleInBranch(page, '完整方法卡', 'verify-inside-loop')
  const reexpandedCardState = await waitForNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['verify-inside-loop'],
    labels: CARD_SECTIONS,
  })
  await waitForSettledLinks(page)
  const reexpandedNodeCount = await nodesNow()
  const verifyResponsesAfterReexpand = await waitForDocResponses(
    responsesFor,
    CARD_HREFS['verify-inside-loop'],
    1,
  )

  await page.locator('#levels [data-level="2"]').click()
  await waitForLevel(page, '2', EXPECTED_LEVEL2_NODES)
  await waitForSettledLinks(page)
  const levelTwoAfterExpandCount = await nodesNow()
  const levelTwoAfterExpandLinks = await inspectLinks(page)

  await page.locator('#levels [data-level="all"]').click()
  await waitForLevel(page, '全部', levelCounts.all + 1)
  await waitForImages(page, 7)
  await waitForSettledLinks(page)
  const levelAllAfterExpandCount = await nodesNow()
  const levelAllAfterExpandLinks = await inspectLinks(page)
  const levelAllCardState = await inspectNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['verify-inside-loop'],
    labels: CARD_SECTIONS,
  })

  await page.locator('#modes [data-mode="source"]').click()
  await page.waitForFunction(() => {
    const source = document.getElementById('source')
    const map = document.getElementById('map')
    return source && !source.hidden && map && map.hasAttribute('hidden')
  })
  await page.locator('#modes [data-mode="map"]').click()
  await page.waitForFunction(
    (minimum) => {
      const map = document.getElementById('map')
      return (
        map &&
        !map.hasAttribute('hidden') &&
        document.querySelectorAll('svg.markmap g.markmap-node').length >= minimum
      )
    },
    levelAllAfterExpandCount,
    { timeout: 30000 },
  )
  await waitForImages(page, 7)
  await waitForSettledLinks(page)
  const backToMapAfterExpand = await page.evaluate(() => ({
    mapVisible: !document.getElementById('map').hasAttribute('hidden'),
    sourceHidden: document.getElementById('source').hidden,
    nodes: document.querySelectorAll('svg.markmap g.markmap-node').length,
    status: document.getElementById('status')?.textContent || '',
  }))
  const backToMapAfterExpandLinks = await inspectLinks(page)
  const backToMapCardState = await inspectNodeChildren(page, {
    match: '完整方法卡',
    ancestorIncludes: ['verify-inside-loop'],
    labels: CARD_SECTIONS,
  })
  const backToMapSourceState = await inspectNodeChildren(page, {
    match: '来源与原文',
    ancestorIncludes: ['verify-inside-loop', '完整方法卡'],
    labels: VERIFY_SOURCE_IDS,
  })
  const backToMapClaimState = await inspectNodeChildren(page, {
    match: '主张：',
    ancestorIncludes: ['addy-osmani-outer-loop', 'verify-inside-loop'],
    labels: CLAIM_SECTIONS,
  })

  const briefBytes = fs.statSync(BRIEF_PATH).size
  const distinctColors = new Set(levelLinks.all.colors).size
  const hasAll = (state, labels) => state.found && labels.every((label) => state.children[label])
  const linksValid = (state) => state.cubic === 0 && state.invalid === 0 && state.paths > 0
  const checks = {
    noErrors: errors.length === 0,
    baseHrefRoot: initial.hasBase,
    rootAndElevenBranches:
      initial.root && METHOD_IDS.every((id) => initial.methodBranches.includes(id)),
    initialNodes: initial.nodes === EXPECTED_LEVEL2_NODES,
    levelTwoMatchesSections: levelCounts['2'] === EXPECTED_LEVEL2_NODES,
    depthButtonsChangeNodes:
      levelCounts['1'] === 1 &&
      levelCounts['1'] < levelCounts['2'] &&
      levelCounts['2'] < levelCounts['3'] &&
      levelCounts['3'] < levelCounts.all,
    elbowsOnInitialRender:
      initialLinks.paths > 0 && initialLinks.cubic === 0 && initialLinks.invalid === 0,
    elbowsAfterDepthSwitches:
      Object.values(levelLinks).every((state) => state.cubic === 0 && state.invalid === 0) &&
      levelLinks.all.paths > 0,
    elbowsAfterFit: fitLinks.cubic === 0 && fitLinks.invalid === 0 && diagramLinks.cubic === 0,
    elbowsAfterRerender:
      backToMapLinks.cubic === 0 &&
      backToMapLinks.invalid === 0 &&
      backToMapLinks.paths > 0 &&
      diagramLinks.invalid === 0 &&
      diagramLinks.paths > 0,
    vividLinkColors: distinctColors >= 5 && new Set(initialLinks.colors).size >= 5,
    allSevenImagesLoad:
      allState.images.length === 7 &&
      allState.images.every((image) => image.naturalWidth > 0) &&
      DIAGRAMS.every((diagram) => allState.images.some((image) => image.src === diagram)),
    richTablesPresent: allState.tables >= 14,
    sourceToggleShowsMarkdown:
      sourceState.sourceVisible &&
      sourceState.mapHidden &&
      sourceState.sourceLength > 5000 &&
      sourceState.hasTitle &&
      sourceState.hasOverview,
    mapToggleReturnsToMap:
      backToMapState.mapVisible &&
      backToMapState.sourceHidden &&
      backToMapState.nodes === levelCounts.all,
    oneDiagramNodeExpanded:
      expandedBranch &&
      expandedDiagramNode &&
      diagramNodeState.src === 'diagrams/verify-inside-loop.png' &&
      diagramNodeState.naturalWidth > 0,
    lightboxOpensFullSize:
      lightboxState.open &&
      lightboxState.src === 'diagrams/verify-inside-loop.png' &&
      lightboxState.naturalWidth > 0 &&
      lightboxState.renderedWidth > diagramNodeState.renderedWidth,
    lightboxCloses: await page.evaluate(() => document.getElementById('lightbox').hidden),
    elbowsAfterMethodCardExpansion:
      finalLinks.cubic === 0 && finalLinks.invalid === 0 && finalLinks.paths > 0,
    methodCardNodesPresent:
      expandedVerifyCard &&
      expandedAlignBranch &&
      expandedAlignCard &&
      methodCardState.cardNodeCount === 2 &&
      methodCardState.cardNodeBranches.join(',') ===
        'align-goal-before-building,verify-inside-loop',
    methodCardLinksCorrect:
      methodCardState.links.length === Object.values(CARD_HREFS).length &&
      Object.entries(CARD_HREFS).every(([methodId, href]) =>
        methodCardState.links.some(
          (link) =>
            link.href === href &&
            link.resolvedHref === `${BASE}/${href}` &&
            link.branch === methodId &&
            link.text,
        ),
      ),
    methodCardClicksOpenDocs:
      cardClickState.pageUrl === `${BASE}/viewer/` &&
      cardClickState.results.length === Object.values(CARD_HREFS).length &&
      cardClickState.results.every(
        (result) => result.found && result.dispatched === false && result.defaultPrevented,
      ) &&
      cardClickState.opened.length === Object.values(CARD_HREFS).length &&
      new Set(cardClickState.opened.map((opened) => opened.url)).size ===
        Object.values(CARD_HREFS).length &&
      cardClickState.opened.every(
        (opened) =>
          opened.url in expectedDocUrls &&
          opened.target === '_blank' &&
          opened.features.includes('noopener'),
      ) &&
      openedDocs.length === Object.values(CARD_HREFS).length &&
      openedDocs.every(
        (doc) =>
          doc.methodId &&
          doc.status === 200 &&
          doc.contentType.startsWith('text/markdown') &&
          doc.bytes > 1000 &&
          doc.hasHeading,
      ),
    expandableMethodCardLeaves:
      verifyLeafBefore.found &&
      verifyLeafBefore.hasCircle &&
      verifyLeafBefore.expandHref === CARD_HREFS['verify-inside-loop'] &&
      verifyLeafBefore.fold === 1 &&
      verifyLeafBefore.realChildCount === 0 &&
      verifyLeafBefore.placeholderCount === 1 &&
      alignLeafBefore.found &&
      alignLeafBefore.hasCircle &&
      alignLeafBefore.expandHref === CARD_HREFS['align-goal-before-building'] &&
      alignLeafBefore.fold === 1 &&
      alignLeafBefore.realChildCount === 0 &&
      alignLeafBefore.placeholderCount === 1,
    verifyCardExpandsFromLinkedMarkdown:
      expandVerifyCard &&
      hasAll(verifyCardState, CARD_SECTIONS) &&
      verifyCardState.chain.some((text) => text.includes('完整方法卡')) &&
      verifyCardState.fold === 0 &&
      verifyDocResponses.length === 1 &&
      verifyDocResponses[0].url === docsUrl(CARD_HREFS['verify-inside-loop']) &&
      verifyDocResponses[0].status === 200 &&
      verifyDocResponses[0].method === 'GET' &&
      verifyDocResponses[0].contentType.startsWith('text/markdown'),
    alignCardExpandsFromLinkedMarkdown:
      expandAlignCard &&
      hasAll(alignCardState, CARD_SECTIONS) &&
      alignDocResponses.length === 1 &&
      alignDocResponses[0].url === docsUrl(CARD_HREFS['align-goal-before-building']) &&
      alignDocResponses[0].status === 200 &&
      alignDocResponses[0].method === 'GET',
    methodCardMultiLevelDrill:
      clickedSourceParent &&
      hasAll(sourceParentState, VERIFY_SOURCE_IDS) &&
      sourceParentState.chain.some((text) => text.includes('完整方法卡')) &&
      clickedSource &&
      hasAll(sourceNodeState, SOURCE_META_LABELS) &&
      sourceNodeState.chain.some((text) => text.includes('来源与原文')) &&
      clickedClaim &&
      hasAll(claimState, CLAIM_SECTIONS) &&
      claimState.chain.some((text) => text.includes('addy-osmani-outer-loop')),
    elbowsAfterCardExpansion:
      linksValid(verifyCardLinks) &&
      linksValid(alignCardLinks) &&
      linksValid(sourceParentLinks) &&
      linksValid(sourceNodeLinks) &&
      linksValid(claimLinks),
    cardCollapseAndReexpandUsesCache:
      collapseVerifyCard &&
      collapsedCardState.found &&
      CARD_SECTIONS.every((label) => !collapsedCardState.children[label]) &&
      collapsedNodeCount < nodesBeforeCollapse &&
      reexpandVerifyCard &&
      hasAll(reexpandedCardState, CARD_SECTIONS) &&
      reexpandedNodeCount === nodesBeforeCollapse &&
      verifyResponsesAfterReexpand.length === 1,
    levelButtonsAfterCardExpansion:
      levelTwoAfterExpandCount === levelCounts['2'] &&
      linksValid(levelTwoAfterExpandLinks) &&
      levelAllAfterExpandCount > levelCounts.all &&
      linksValid(levelAllAfterExpandLinks) &&
      hasAll(levelAllCardState, CARD_SECTIONS),
    sourceToggleKeepsExpansions:
      backToMapAfterExpand.mapVisible &&
      backToMapAfterExpand.sourceHidden &&
      backToMapAfterExpand.nodes === levelAllAfterExpandCount &&
      linksValid(backToMapAfterExpandLinks) &&
      hasAll(backToMapCardState, CARD_SECTIONS) &&
      hasAll(backToMapSourceState, VERIFY_SOURCE_IDS) &&
      hasAll(backToMapClaimState, CLAIM_SECTIONS),
    expandedScreenshotSaved: expandedScreenshotBytes > 20000,
    screenshotSaved: fs.existsSync(SHOT_PATH) && fs.statSync(SHOT_PATH).size > 20000,
    navigationUnder3s: navigation.median_ms <= 3000,
    buildUnder1s: build.median_ms <= 1000,
    buildUnder2xBaseline:
      baselineMs == null ? true : build.median_ms <= baselineMs * 2,
  }
  const ok = Object.values(checks).every(Boolean)
  const result = {
    ok,
    url: `${BASE}/viewer/`,
    checks,
    initial,
    expected_level2_nodes: EXPECTED_LEVEL2_NODES,
    levelCounts,
    links: {
      initial: initialLinks,
      levels: levelLinks,
      fit: fitLinks,
      backToMap: backToMapLinks,
      diagram: diagramLinks,
      final: finalLinks,
      distinct_colors: distinctColors,
    },
    methodCards: {
      expected_hrefs: CARD_HREFS,
      state: methodCardState,
      clicks: cardClickState,
      docs: openedDocs,
    },
    expandedCards: {
      sections: CARD_SECTIONS,
      leaves: { verify: verifyLeafBefore, align: alignLeafBefore },
      responses: cardResponses,
      expand: {
        verify: { clicked: expandVerifyCard, state: verifyCardState, links: verifyCardLinks },
        align: { clicked: expandAlignCard, state: alignCardState, links: alignCardLinks },
      },
      drill: {
        clickedSourceParent,
        sourceParent: sourceParentState,
        sourceParentLinks,
        clickedSource,
        source: sourceNodeState,
        sourceLinks: sourceNodeLinks,
        clickedClaim,
        claim: claimState,
        claimLinks,
      },
      collapse: {
        beforeNodes: nodesBeforeCollapse,
        clicked: collapseVerifyCard,
        afterNodes: collapsedNodeCount,
        state: collapsedCardState,
      },
      reexpand: {
        clicked: reexpandVerifyCard,
        nodes: reexpandedNodeCount,
        state: reexpandedCardState,
        responses: verifyResponsesAfterReexpand,
      },
      levels: {
        two: { nodes: levelTwoAfterExpandCount, links: levelTwoAfterExpandLinks },
        all: {
          nodes: levelAllAfterExpandCount,
          links: levelAllAfterExpandLinks,
          card: levelAllCardState,
        },
      },
      backToMap: {
        state: backToMapAfterExpand,
        links: backToMapAfterExpandLinks,
        card: backToMapCardState,
        source: backToMapSourceState,
        claim: backToMapClaimState,
      },
      screenshot: path.relative(ROOT, EXPANDED_SHOT_PATH),
      screenshot_bytes: expandedScreenshotBytes,
    },
    all: {
      status: allState.status,
      nodes: allState.nodes,
      tables: allState.tables,
      images: allState.images,
    },
    source: sourceState,
    backToMap: backToMapState,
    diagramNode: diagramNodeState,
    lightbox: lightboxState,
    navigation_ms: navigation,
    build_ms: { ...build, baseline_ms: baselineMs },
    brief_bytes: briefBytes,
    screenshot: path.relative(ROOT, SHOT_PATH),
    screenshot_bytes: fs.statSync(SHOT_PATH).size,
    errors,
  }
  fs.writeFileSync(RESULT_PATH, JSON.stringify(result, null, 2))
  console.log(JSON.stringify(result, null, 2))
  if (!ok) process.exitCode = 2
} catch (err) {
  const payload = {
    ok: false,
    message: String(err?.message || err),
    serverLog: serverLog.join('').slice(-2000),
    errors,
  }
  fs.writeFileSync(RESULT_PATH, JSON.stringify(payload, null, 2))
  console.error(JSON.stringify(payload, null, 2))
  process.exitCode = 1
} finally {
  if (context) await context.close().catch(() => undefined)
  if (browser) await browser.close().catch(() => undefined)
  server.kill()
}
