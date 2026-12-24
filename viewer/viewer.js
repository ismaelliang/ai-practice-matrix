import { MindmapRenderer, inspectMindmap, waitForMapSize } from '/markbrief-core/markbrief-core.js'

const BRIEF_URL = '/MATRIX_BRIEF.md'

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
let info = null
let renderer = null
let level = '2'
let mode = 'map'
let renderSeq = 0
let resizeTimer = 0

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
  if (!info) return
  const nodes = svg.querySelectorAll('g.markmap-node').length
  setStatus(`层级 ${level === 'all' ? '全部' : level} · ${nodes} 个节点 · 深度 ${info.depth}`)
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

async function draw() {
  if (!renderer || mode !== 'map') return
  const seq = ++renderSeq
  setStatus('正在渲染…')
  try {
    const core = renderer
    await waitForMapSize(svg)
    const expand = level === 'all' ? -1 : Number(level)
    await core.render(markdown, { initialExpandLevel: expand })
    elbowifyLinks()
    await waitForMapSize(svg)
    await waitForImages()
    if (seq !== renderSeq) return
    await core.markmap.renderData()
    elbowifyLinks()
    if (seq !== renderSeq) return
    await core.fit()
    elbowifyLinks()
    if (seq !== renderSeq) return
    paintControls()
    paintStatus()
  } catch (err) {
    if (seq !== renderSeq) return
    console.error(err)
    setStatus('渲染失败：' + (err && err.message ? err.message : String(err)), true)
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
    if (button.dataset.level === level) return
    level = button.dataset.level
    paintControls()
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
  info = inspectMindmap(markdown)
  const frontmatter = info.frontmatter || {}
  const title = info.title || 'AI 实践矩阵 · MarkBrief 简报'
  const wanted = frontmatter.initialExpandLevel
  level = wanted === -1 ? 'all' : Number.isFinite(wanted) && wanted > 0 ? String(wanted) : '2'
  const maxWidth = Number.isFinite(frontmatter.maxWidth) ? frontmatter.maxWidth : 680
  const spacingHorizontal = Number.isFinite(frontmatter.spacingHorizontal) ? frontmatter.spacingHorizontal : 64
  titleEl.textContent = title
  document.title = title
  subtitleEl.textContent = `MATRIX_BRIEF.md · ${info.nodes} 个节点 · 深度 ${info.depth} · 点图看大图`
  renderer = new MindmapRenderer(svg, { maxWidth, spacingHorizontal, autoFit: false, duration: 0 })
  paintControls()
  await draw()
}

boot().catch((err) => {
  console.error(err)
  subtitleEl.textContent = '加载失败'
  setStatus('加载失败：' + (err && err.message ? err.message : String(err)), true)
})
