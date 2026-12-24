import {
  MindmapRenderer,
  Transformer,
  buildMarkmapOptions,
  countTree,
  labelOf,
  waitForMapSize,
} from '/markbrief-core/markbrief-core.js'

const BRIEF_URL = '/MATRIX_BRIEF.md'
const PLACEHOLDER_CONTENT = ''

const svg = document.getElementById('map')
const canvas = document.getElementById('canvas')
const sourceEl = document.getElementById('source')
const statusEl = document.getElementById('status')
const titleEl = document.getElementById('title')
const subtitleEl = document.getElementById('subtitle')
const lightbox = document.getElementById('lightbox')
const lightboxImg = document.getElementById('lightbox-img')
const lightboxClose = document.getElementById('lightbox-close')
const modeButtons = [...document.querySelectorAll('#modes [data-mode]')]
const levelButtons = [...document.querySelectorAll('#levels [data-level]')]

let markdown = ''
let root = null
let renderer = null
let level = '2'
let mode = 'map'
let renderSeq = 0
let resizeTimer = 0
let expandPrefixes = []

const transformer = new Transformer()
const expandCache = new Map()
const loadingHrefs = new Set()

const LINK_CURVE_RE = /[CQSTcqst]/

function resolveLinkTarget(href) {
  if (!href || href.startsWith('#')) return null
  if (/^(https?:|mailto:)/i.test(href)) return href
  if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('//')) return null
  try {
    return new URL(href, document.baseURI).href
  } catch {
    return null
  }
}

function normalizeExpandPrefixes(frontmatter) {
  const expand = frontmatter?.markbrief?.expand
  if (typeof expand === 'string') return expand ? [expand] : []
  if (!Array.isArray(expand)) return []
  return expand.filter((prefix) => typeof prefix === 'string' && prefix.length > 0)
}

function resolveExpandHref(anchor) {
  const raw = (anchor.getAttribute('href') || '').trim()
  if (!raw || raw.startsWith('#')) return null
  if (/^[a-z][a-z0-9+.-]*:/i.test(raw) || raw.startsWith('//')) return null
  let url
  try {
    url = new URL(raw, document.baseURI)
  } catch {
    return null
  }
  if (url.origin !== window.location.origin) return null
  let pathname
  try {
    pathname = decodeURIComponent(url.pathname)
  } catch {
    return null
  }
  if (!pathname.endsWith('.md')) return null
  const relative = pathname.replace(/^\/+/, '')
  if (!expandPrefixes.some((prefix) => relative.startsWith(prefix))) return null
  return relative
}

function findExpandHref(content) {
  if (!content || !content.includes('<a') || expandPrefixes.length === 0) return null
  const template = document.createElement('template')
  template.innerHTML = content
  for (const anchor of template.content.querySelectorAll('a[href]')) {
    const href = resolveExpandHref(anchor)
    if (href) return href
  }
  return null
}

function isPlaceholder(node) {
  return Boolean(node && node.payload && node.payload.expandPlaceholder)
}

function createPlaceholder() {
  return {
    content: PLACEHOLDER_CONTENT,
    payload: { fold: 1, expandPlaceholder: true },
    children: [],
  }
}

function isUnloadedExpandable(node) {
  return (
    Boolean(node?.payload?.expandHref) && (node.children ?? []).some((child) => isPlaceholder(child))
  )
}

function realChildCount(node) {
  return (node.children ?? []).filter((child) => !isPlaceholder(child)).length
}

function decorateExpandable(node, ancestorHrefs) {
  if (realChildCount(node) === 0 && !(node.children ?? []).some(isPlaceholder)) {
    const href = findExpandHref(node.content)
    if (href && !ancestorHrefs.has(href)) {
      node.payload = { ...(node.payload || {}), expandHref: href }
      node.children = [createPlaceholder()]
      return node
    }
  }
  for (const child of node.children ?? []) {
    if (!isPlaceholder(child)) decorateExpandable(child, ancestorHrefs)
  }
  return node
}

function clonePureNode(node) {
  const copy = {
    content: node.content || '',
    children: (node.children ?? []).map(clonePureNode),
  }
  if (node.payload) copy.payload = { ...node.payload }
  return copy
}

function withoutPlaceholders(node) {
  const children = []
  for (const child of node.children ?? []) {
    if (isPlaceholder(child)) continue
    children.push(withoutPlaceholders(child))
  }
  const copy = { content: node.content || '', children }
  if (node.payload) copy.payload = node.payload
  return copy
}

function realTreeStats(tree) {
  if (!tree) return { nodes: 0, depth: 0 }
  return countTree(withoutPlaceholders(tree))
}

function applyLevelFolds(tree, selectedLevel) {
  if (!tree) return
  const numeric = selectedLevel === 'all' ? null : Number(selectedLevel)
  const visit = (node, depth) => {
    const children = node.children ?? []
    if (children.length) {
      if (isUnloadedExpandable(node)) {
        node.payload = { ...(node.payload || {}), fold: 1 }
      } else if (selectedLevel === 'all') {
        node.payload = { ...(node.payload || {}), fold: 0 }
      } else {
        node.payload = { ...(node.payload || {}), fold: depth >= numeric ? 1 : 0 }
      }
    }
    for (const child of children) visit(child, depth + 1)
  }
  visit(tree, 1)
}

function applyAttachedFolds(nodes, selectedLevel) {
  const visit = (node) => {
    const children = node.children ?? []
    if (children.length) {
      const folded = isUnloadedExpandable(node) || selectedLevel !== 'all'
      node.payload = { ...(node.payload || {}), fold: folded ? 1 : 0 }
    }
    for (const child of children) visit(child)
  }
  for (const node of nodes) visit(node)
}

function containsNode(tree, needle) {
  if (tree === needle) return true
  for (const child of tree.children ?? []) {
    if (containsNode(child, needle)) return true
  }
  return false
}

function nodeAtPath(tree, targetPath) {
  let counter = 0
  let found = null
  const visit = (node, parentPath) => {
    if (found) return
    counter += 1
    const path = parentPath ? `${parentPath}.${counter}` : String(counter)
    if (path === targetPath) {
      found = node
      return
    }
    for (const child of node.children ?? []) visit(child, path)
  }
  visit(tree, '')
  return found
}

function locateLiveNode(tree, original, href, capturedPath) {
  if (containsNode(tree, original)) return original
  if (capturedPath) {
    const byPath = nodeAtPath(tree, capturedPath)
    if (byPath && isUnloadedExpandable(byPath) && byPath.payload.expandHref === href) {
      return byPath
    }
  }
  let found = null
  const visit = (node) => {
    if (found) return
    if (isUnloadedExpandable(node) && node.payload.expandHref === href) {
      found = node
      return
    }
    for (const child of node.children ?? []) visit(child)
  }
  visit(tree)
  return found
}

function ancestorExpandHrefs(tree, target) {
  const chain = []
  const visit = (node, trail) => {
    if (node === target) {
      chain.push(...trail)
      return true
    }
    const nextTrail = node.payload?.expandHref ? [...trail, node.payload.expandHref] : trail
    for (const child of node.children ?? []) {
      if (visit(child, nextTrail)) return true
    }
    return false
  }
  visit(tree, [])
  return chain
}

function roundCoord(value) {
  return Number(value.toFixed(2))
}

function elbowFromLink(d) {
  const numbers = d.match(/-?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi)
  if (!numbers || numbers.length < 4) return null
  const values = numbers.map(Number)
  const x1 = values[0]
  const y1 = values[1]
  const x2 = values[values.length - 2]
  const y2 = values[values.length - 1]
  const [fx1, fy1, fx2, fy2] = [x1, y1, x2, y2].map(roundCoord)
  if (Math.abs(fy2 - fy1) < 0.01) return `M${fx1},${fy1} H${fx2}`
  const midX = roundCoord((x1 + x2) / 2)
  return `M${fx1},${fy1} H${midX} V${fy2} H${fx2}`
}

function elbowifyLinks() {
  let changed = 0
  for (const path of svg.querySelectorAll('path.markmap-link')) {
    const d = path.getAttribute('d')
    if (!d || !LINK_CURVE_RE.test(d)) continue
    const elbow = elbowFromLink(d)
    if (!elbow || elbow === d) continue
    path.setAttribute('d', elbow)
    changed += 1
  }
  return changed
}

new MutationObserver(() => elbowifyLinks()).observe(svg, {
  subtree: true,
  childList: true,
  attributes: true,
  attributeFilter: ['d'],
})

function setStatus(text, isError = false) {
  statusEl.textContent = text
  statusEl.classList.toggle('is-error', isError)
}

function paintControls() {
  for (const button of modeButtons) {
    const on = button.dataset.mode === mode
    button.classList.toggle('on', on)
    button.setAttribute('aria-selected', String(on))
  }
  for (const button of levelButtons) {
    const on = String(button.dataset.level) === String(level)
    button.classList.toggle('on', on)
    button.setAttribute('aria-pressed', String(on))
  }
  canvas.dataset.mode = mode
  canvas.dataset.level = String(level)
}

function paintStatus() {
  const tree = renderer?.markmap?.state?.data || root
  if (!tree) return
  const nodes = svg.querySelectorAll('g.markmap-node').length
  const { depth } = realTreeStats(tree)
  setStatus(`层级 ${level === 'all' ? '全部' : level} · ${nodes} 个节点 · 深度 ${depth}`)
}

function waitForImages() {
  const images = [...svg.querySelectorAll('img')]
  return Promise.all(
    images.map((img) =>
      img.complete
        ? Promise.resolve()
        : new Promise((resolve) => {
            img.addEventListener('load', resolve, { once: true })
            img.addEventListener('error', resolve, { once: true })
          }),
    ),
  )
}

async function paintLiveTree({ fit = false, seq = null } = {}) {
  if (!renderer) return
  await waitForMapSize(svg)
  if (renderer.markmap.state.data) {
    await renderer.markmap.setData(renderer.markmap.state.data, { initialExpandLevel: -1 })
  } else {
    await renderer.markmap.setData(root, { initialExpandLevel: -1 })
  }
  elbowifyLinks()
  await waitForMapSize(svg)
  await waitForImages()
  if (seq != null && seq !== renderSeq) return
  await renderer.markmap.renderData()
  elbowifyLinks()
  if (seq != null && seq !== renderSeq) return
  if (fit) {
    await renderer.fit()
    elbowifyLinks()
  }
  if (seq != null && seq !== renderSeq) return
  paintControls()
  paintStatus()
}

async function draw() {
  if (!renderer || mode !== 'map') return
  const seq = ++renderSeq
  setStatus('正在渲染…')
  try {
    await paintLiveTree({ fit: true, seq })
  } catch (err) {
    if (seq !== renderSeq) return
    console.error(err)
    setStatus('渲染失败：' + (err && err.message ? err.message : String(err)), true)
  }
}

async function renderExpanded() {
  if (!renderer) return
  const seq = ++renderSeq
  try {
    await paintLiveTree({ fit: false, seq })
  } catch (err) {
    if (seq !== renderSeq) return
    console.error(err)
    setStatus('渲染失败：' + (err && err.message ? err.message : String(err)), true)
  }
}

async function expandLinkedNode(node) {
  const href = node?.payload?.expandHref
  if (!href || !isUnloadedExpandable(node)) return
  if (loadingHrefs.has(href)) return
  const capturedPath = node.state?.path || ''
  loadingHrefs.add(href)
  setStatus(`正在读取 ${href}…`)
  try {
    let raw = expandCache.get(href)
    if (!raw) {
      const response = await fetch(`/${href}`, { cache: 'no-store' })
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      const text = await response.text()
      const result = transformer.transform(text)
      const rootChildren = result.root?.children ?? []
      raw = rootChildren.length ? rootChildren : [result.root]
      expandCache.set(href, raw)
    }
    const live = renderer?.markmap?.state?.data || root
    const target = live ? locateLiveNode(live, node, href, capturedPath) : null
    if (!target || !isUnloadedExpandable(target)) {
      paintStatus()
      return
    }
    const ancestorHrefs = new Set([...ancestorExpandHrefs(live, target), href])
    const attached = raw.map((child) =>
      decorateExpandable(clonePureNode(child), ancestorHrefs),
    )
    applyAttachedFolds(attached, level)
    const placeholderIndex = target.children.findIndex(isPlaceholder)
    if (placeholderIndex < 0) {
      paintStatus()
      return
    }
    target.children.splice(placeholderIndex, 1, ...attached)
    target.payload = { ...target.payload, fold: 0 }
    if (mode === 'map') {
      await renderExpanded()
    } else {
      paintStatus()
    }
  } catch (err) {
    console.error(err)
    setStatus('读取失败：' + (err && err.message ? err.message : String(err)), true)
  } finally {
    loadingHrefs.delete(href)
  }
}

function setMode(nextMode) {
  mode = nextMode
  const mapOn = mode === 'map'
  svg.toggleAttribute('hidden', !mapOn)
  sourceEl.toggleAttribute('hidden', mapOn)
  paintControls()
  if (mapOn) draw()
}

function openLightbox(src, alt) {
  lightboxImg.src = src
  lightboxImg.alt = alt || '方法图'
  lightbox.hidden = false
  lightboxClose.focus()
}

function closeLightbox() {
  if (lightbox.hidden) return
  lightbox.hidden = true
  lightboxImg.removeAttribute('src')
}

function refitAfterResize() {
  if (!renderer || mode !== 'map') return
  window.clearTimeout(resizeTimer)
  resizeTimer = window.setTimeout(() => {
    renderer
      .fit()
      .then(() => elbowifyLinks())
      .catch((err) => console.error(err))
  }, 80)
}

modeButtons.forEach((button) => {
  button.addEventListener('click', () => {
    if (button.dataset.mode === mode) return
    setMode(button.dataset.mode)
  })
})

levelButtons.forEach((button) => {
  button.addEventListener('click', () => {
    level = button.dataset.level
    paintControls()
    const live = renderer?.markmap?.state?.data || root
    if (live) applyLevelFolds(live, level)
    draw()
  })
})

document.getElementById('fit').addEventListener('click', () => {
  if (!renderer || mode !== 'map') return
  renderer
    .fit()
    .then(() => elbowifyLinks())
    .catch((err) => console.error(err))
})

lightboxClose.addEventListener('click', closeLightbox)
lightbox.addEventListener('click', (event) => {
  if (event.target === lightbox) closeLightbox()
})
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') closeLightbox()
})

svg.addEventListener(
  'click',
  (event) => {
    const target = event.target
    if (!(target instanceof Element)) return
    const image = target.closest('img')
    if (image && svg.contains(image)) {
      event.preventDefault()
      event.stopPropagation()
      openLightbox(image.getAttribute('src') || '', image.getAttribute('alt') || '')
      return
    }
    const circle = target.closest('g.markmap-node > circle')
    if (circle && svg.contains(circle)) {
      const bound = circle.__data__ || circle.parentElement?.__data__
      if (isUnloadedExpandable(bound)) {
        event.preventDefault()
        event.stopPropagation()
        void expandLinkedNode(bound)
        return
      }
    }
    const anchor = target.closest('a[href]')
    if (!anchor) return
    const href = anchor.getAttribute('href') || ''
    const targetUrl = resolveLinkTarget(href)
    if (!targetUrl) return
    event.preventDefault()
    event.stopPropagation()
    window.open(targetUrl, '_blank', 'noopener,noreferrer')
  },
  true,
)

svg.addEventListener('click', () => {
  if (mode === 'map') window.setTimeout(paintStatus, 160)
})

let resizeFrame = 0
new ResizeObserver(() => {
  cancelAnimationFrame(resizeFrame)
  resizeFrame = requestAnimationFrame(refitAfterResize)
}).observe(svg)

async function boot() {
  const response = await fetch(BRIEF_URL, { cache: 'no-store' })
  if (!response.ok) throw new Error('读不到 ' + BRIEF_URL)
  markdown = await response.text()
  sourceEl.textContent = markdown
  const result = transformer.transform(markdown)
  const frontmatter = result.frontmatter?.markmap || {}
  const title = result.frontmatter?.title?.trim() || labelOf(result.root) || 'AI 实践矩阵 · MarkBrief 简报'
  const wanted = frontmatter.initialExpandLevel
  level = wanted === -1 ? 'all' : Number.isFinite(wanted) && wanted > 0 ? String(wanted) : '2'
  const maxWidth = Number.isFinite(frontmatter.maxWidth) ? frontmatter.maxWidth : 680
  const spacingHorizontal = Number.isFinite(frontmatter.spacingHorizontal) ? frontmatter.spacingHorizontal : 64
  expandPrefixes = normalizeExpandPrefixes(result.frontmatter)
  root = result.root
  decorateExpandable(root, new Set())
  applyLevelFolds(root, level)
  const stats = realTreeStats(root)
  titleEl.textContent = title
  document.title = title
  subtitleEl.textContent = `MATRIX_BRIEF.md · ${stats.nodes} 个节点 · 深度 ${stats.depth} · 点图看大图`
  renderer = new MindmapRenderer(svg, { maxWidth, spacingHorizontal, autoFit: false, duration: 0 })
  const { options } = buildMarkmapOptions({
    frontmatter: result.frontmatter?.markmap,
    scheme: 'light',
    foreground: '#0f172a',
    reducedMotion: true,
    scrollForPan: false,
  })
  renderer.markmap.setOptions({
    ...options,
    maxWidth,
    spacingHorizontal,
    initialExpandLevel: -1,
  })
  paintControls()
  await draw()
}

boot().catch((err) => {
  console.error(err)
  subtitleEl.textContent = '加载失败'
  setStatus('加载失败：' + (err && err.message ? err.message : String(err)), true)
})
