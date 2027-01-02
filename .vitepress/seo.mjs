import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { localeCodes, publishedLocales, supportedLocales, translatedLocales } from './site-scope.mjs'

export const siteHostname = 'https://docs.atomai.click/kubernetes-docs/'

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const MAX_DESCRIPTION_LENGTH = 160

// Only same-site links (relative or root-absolute) are candidates; README.md is
// the GitBook section-index convention that VitePress rewrites to index.md.
const README_HREF_RE = /(^|\/)README\.md(#.*)?$/

export function normalizeReadmeHref(href) {
  if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('//')) return href
  return href.replace(README_HREF_RE, (_, prefix, hash) => `${prefix}index.md${hash ?? ''}`)
}

// Technical inline code often contains Go/Helm templates. Keep those literal
// without disabling Vue bindings or components in the surrounding prose.
export function preserveInlineCode(md) {
  const render = md.renderer.rules.code_inline
  md.renderer.rules.code_inline = (tokens, index, options, env, renderer) => {
    tokens[index].attrSet('v-pre', '')
    return render(tokens, index, options, env, renderer)
  }
}

// VitePress decomposes Hangul in generated IDs, while hand-written TOCs
// commonly use composed Hangul. Keep source Markdown portable for GitBook,
// but make rendered same-page links target the actual IDs in this document.
export function normalizeLocalAnchorLinks(tokens) {
  const exact = new Set()
  const normalized = new Map()
  const add = id => {
    if (!id) return
    exact.add(id)
    const key = id.normalize('NFC')
    if (normalized.has(key) && normalized.get(key) !== id) normalized.set(key, null)
    else normalized.set(key, id)
  }
  const walk = (items, visit) => {
    for (const token of items) {
      visit(token)
      if (token.children) walk(token.children, visit)
    }
  }
  walk(tokens, token => {
    add(token.attrGet?.('id'))
    if (token.type === 'html_block' || token.type === 'html_inline') {
      const html = token.content.replace(/<!--[\s\S]*?-->/g, '')
      for (const match of html.matchAll(/<[a-z][^>]*\bid\s*=\s*(?:"([^"]+)"|'([^']+)')/gi)) {
        add(match[1] ?? match[2])
      }
    }
  })
  walk(tokens, token => {
    if (token.type !== 'link_open') return
    const href = token.attrGet('href')
    if (!href?.startsWith('#')) return
    let fragment
    try { fragment = decodeURIComponent(href.slice(1)) } catch { return }
    if (exact.has(fragment)) return
    const id = normalized.get(fragment.normalize('NFC'))
    if (id) token.attrSet('href', `#${encodeURIComponent(id)}`)
  })
}

function stripInlineMarkdown(text) {
  return text
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '') // images
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1') // links → label
    .replace(/`([^`]*)`/g, '$1') // inline code
    .replace(/(\*\*|__)(.*?)\1/g, '$2') // bold
    .replace(/(\*|_)(.*?)\1/g, '$2') // italic
    .replace(/<[^>]+>/g, '') // inline HTML tags
    .replace(/\s+/g, ' ')
    .trim()
}

function truncateAtBoundary(text) {
  if (text.length <= MAX_DESCRIPTION_LENGTH) return text

  const window = text.slice(0, MAX_DESCRIPTION_LENGTH)
  // Prefer a sentence boundary (Latin or CJK full stop) inside the window.
  const sentenceEnd = Math.max(
    window.lastIndexOf('. '),
    window.lastIndexOf('! '),
    window.lastIndexOf('? '),
    window.endsWith('.') || window.endsWith('!') || window.endsWith('?')
      ? window.length - 1
      : -1,
    window.lastIndexOf('。')
  )
  if (sentenceEnd > 0) return window.slice(0, sentenceEnd + 1).trim()

  const wordEnd = window.lastIndexOf(' ', MAX_DESCRIPTION_LENGTH - 1)
  return `${window.slice(0, wordEnd > 0 ? wordEnd : MAX_DESCRIPTION_LENGTH - 1).trim()}…`
}

// First real body paragraph of a markdown document, as plain text capped at
// 160 chars — used as the page's meta description when frontmatter has none.
export function extractDescription(markdown) {
  let src = markdown.replace(/^---\n[\s\S]*?\n---\n?/, '') // frontmatter
  src = src.replace(/<!--[\s\S]*?-->/g, '') // comments

  const lines = src.split('\n')
  const paragraph = []
  let inFence = false

  for (const line of lines) {
    const trimmed = line.trim()

    if (/^(```|~~~)/.test(trimmed)) {
      inFence = !inFence
      continue
    }
    if (inFence) continue

    // A <details> block on a quiz page holds the answer. Skipping just the tag
    // line leaves the answer itself as the first "paragraph", which then ships
    // as the page's meta description and gives the answer away in search
    // results. Stop instead: pages whose only prose is inside the toggle get no
    // description and fall back to the locale default.
    if (/^<details\b/i.test(trimmed)) break

    const isContent =
      trimmed !== '' &&
      !trimmed.startsWith('#') && // headings
      !trimmed.startsWith('>') && // blockquotes (doc header metadata)
      !trimmed.startsWith('|') && // tables
      !/^([-*+]|\d+\.)\s/.test(trimmed) && // list items
      !/^[A-H][.)]\s/.test(trimmed) && // quiz answer options (A. / B)) - never a page summary
      !/^!\[[^\]]*\]\([^)]*\)$/.test(trimmed) && // standalone images
      !trimmed.startsWith('<') && // HTML blocks (details/summary toggles etc.)
      !/^(-{3,}|_{3,}|\*{3,})$/.test(trimmed) // horizontal rules

    if (isContent) {
      paragraph.push(trimmed)
    } else if (paragraph.length) {
      // A paragraph that ends with a colon is a lead-in to the list or block
      // that follows ("You will need the following tools:"), not a summary of
      // the page. Skip it and keep looking for the first real paragraph.
      if (/[:：]\s*$/.test(paragraph[paragraph.length - 1])) {
        paragraph.length = 0
        continue
      }
      break // paragraph ended
    }
  }

  const text = stripInlineMarkdown(paragraph.join(' '))
  if (!text || /[:：]$/.test(text)) return undefined
  return truncateAtBoundary(text)
}

function cleanUrlPath(relativePath) {
  return relativePath.replace(/\.md$/, '').replace(/(^|\/)index$/, '$1')
}

// hreflang alternates for a rendered page (rewritten relativePath, e.g.
// "ko/networking/index.md"): every published locale that has the page, plus
// x-default (ko, or en when ko lacks it). Emitted only when at least one other
// locale has the page. Per-locale builds exclude the other locales from the
// page list, so existence is checked against the source tree, where a rendered
// ".../index.md" is a ".../README.md" on disk.
export function localeAlternates(relativePath, { fileExists = defaultFileExists } = {}) {
  const [locale, ...rest] = relativePath.split('/')
  if (!publishedLocales.includes(locale) || rest.length === 0) return []

  const pagePath = rest.join('/')
  const sourcePath = pagePath.replace(/(^|\/)index\.md$/, '$1README.md')

  const available = publishedLocales.filter((l) => l === locale || fileExists(`${l}/${sourcePath}`))
  if (available.length < 2) return []

  const urlFor = (l) => `${siteHostname}${cleanUrlPath(`${l}/${pagePath}`)}`
  const fallback = available.includes('ko') ? 'ko' : available.includes('en') ? 'en' : locale

  return [
    ...available.map((l) => ({ hreflang: localeCodes[l].hreflang, href: urlFor(l) })),
    { hreflang: 'x-default', href: urlFor(fallback) }
  ]
}

function defaultFileExists(relativeSourcePath) {
  return fs.existsSync(path.join(projectRoot, relativeSourcePath))
}

// Raw-Markdown twin of a rendered page, served from /llms/<locale>/<source>.md
// by scripts/generate-llms-txt.mjs. Advertised as <link rel="alternate"
// type="text/markdown"> so agents and AI crawlers can fetch the document
// without the navigation shell. Quiz and lab pages are deliberately not
// mirrored there (answers stay out of LLM context), and the locale root is a
// navigation page, so neither gets a twin.
export function markdownAlternateUrl(relativePath) {
  const [locale, ...rest] = relativePath.split('/')
  if (!supportedLocales.includes(locale) || rest.length === 0) return undefined
  const source = rest.join('/').replace(/(^|\/)index\.md$/, '$1README.md')
  if (source === 'README.md' || /^(quizzes|labs)\//.test(source)) return undefined
  return `${siteHostname}llms/${locale}/${source}`
}

export const siteName = 'Cloud Native Operations'
export const ogImageUrl = `${siteHostname}og-cover.png`

// Self-referencing canonical. The same pages are also published on GitBook, so
// without this the two copies compete as duplicates for the same queries.
export function canonicalUrl(relativePath) {
  return `${siteHostname}${cleanUrlPath(relativePath)}`
}

// Older pages put version metadata and the update date on one quote line.
// cn/jp/es translate the label but keep the English date (cn uses a
// full-width colon).
const KO_DATE_RE = /^>[^\r\n]*?\*\*마지막 업데이트\*\*\s*:\s*(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일/m
const EN_DATE_RE = /^>[^\r\n]*?\*\*(?:Supported Versions|Last Updated|最后更新|最終更新|Última actualización)\*\*\s*[:：]\s*([A-Z][a-z]+)\s+(\d{1,2}),\s*(\d{4})/m
const EN_MONTHS = [
  'january', 'february', 'march', 'april', 'may', 'june',
  'july', 'august', 'september', 'october', 'november', 'december'
]

function isoDate(year, month, day) {
  if (month < 1 || month > 12 || day < 1 || day > 31) return undefined
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`
}

// The document header carries the human-readable update date in one of two
// locale formats; sitemap lastmod needs it as ISO 8601.
export function extractLastUpdated(source) {
  const ko = source.match(KO_DATE_RE)
  if (ko) return isoDate(Number(ko[1]), Number(ko[2]), Number(ko[3]))

  const en = source.match(EN_DATE_RE)
  if (!en) return undefined
  const month = EN_MONTHS.indexOf(en[1].toLowerCase()) + 1
  if (month === 0) return undefined
  return isoDate(Number(en[3]), month, Number(en[2]))
}

// Open Graph + Twitter card tags. Link previews in Slack, X, and LinkedIn are a
// real share-to-click path for these pages, and neither was emitted before.
export function socialHeadTags({ title, description, url, locale }) {
  const tags = [
    ['meta', { property: 'og:type', content: 'article' }],
    ['meta', { property: 'og:site_name', content: siteName }],
    ['meta', { property: 'og:title', content: title }],
    ['meta', { property: 'og:url', content: url }],
    ['meta', { property: 'og:image', content: ogImageUrl }],
    ['meta', { property: 'og:locale', content: (localeCodes[locale] ?? localeCodes.ko).ogLocale }],
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ['meta', { name: 'twitter:title', content: title }],
    ['meta', { name: 'twitter:image', content: ogImageUrl }]
  ]
  if (description) {
    tags.push(['meta', { property: 'og:description', content: description }])
    tags.push(['meta', { name: 'twitter:description', content: description }])
  }
  return tags
}

// Directory names are the only breadcrumb label source, and most of this tree
// is named after acronyms and products that read wrong when naively capitalized.
const SEGMENT_LABELS = {
  'ai-ml': 'AI/ML',
  'container-registry': 'Container Registry',
  'data-on-eks': 'Data on EKS',
  eks: 'EKS',
  'eks-auto-mode': 'EKS Auto Mode',
  'eks-hybrid-nodes': 'EKS Hybrid Nodes',
  gitops: 'GitOps',
  argocd: 'Argo CD',
  'service-mesh': 'Service Mesh',
  istio: 'Istio',
  linkerd: 'Linkerd',
  'cilium-service-mesh': 'Cilium Service Mesh',
  cilium: 'Cilium',
  calico: 'Calico',
  grafana: 'Grafana',
  'platform-engineering': 'Platform Engineering',
  ops: 'Ops',
  labs: 'Labs',
  quizzes: 'Quizzes'
}

function titleCase(segment) {
  const known = SEGMENT_LABELS[segment]
  if (known) return known
  return segment
    .replace(/^\d+-/, '')
    .split('-')
    .map((word) => (word ? word[0].toUpperCase() + word.slice(1) : word))
    .join(' ')
}

// Breadcrumb trail from the rendered path, e.g. "ko/eks/03-eks-networking-part1.md"
// → site root, "eks", page. Directory names are the only label source available.
export function breadcrumbTrail(relativePath, pageTitle, { fileExists = defaultFileExists } = {}) {
  const [locale, ...rest] = relativePath.split('/')
  if (!publishedLocales.includes(locale) || rest.length === 0) return []

  // A section index page *is* its last directory, so that directory must not
  // appear both as a crumb and as the page itself.
  const isIndex = rest[rest.length - 1] === 'index.md'
  if (isIndex && rest.length === 1) return []

  const crumbs = [{ name: siteName, url: `${siteHostname}${locale}/` }]
  const directories = isIndex ? rest.slice(0, -2) : rest.slice(0, -1)
  let walked = `${locale}`
  for (const directory of directories) {
    walked += `/${directory}`
    // A directory has a URL only when it has a README (rendered as its index), or, for a
    // translation, when English has one (the build writes a redirect stub for it).
    const hasIndex =
      fileExists(`${walked}/README.md`) ||
      (translatedLocales.includes(locale) &&
        fileExists(`en${walked.slice(locale.length)}/README.md`))
    if (!hasIndex) continue
    crumbs.push({ name: titleCase(directory), url: `${siteHostname}${walked}/` })
  }
  if (pageTitle) {
    crumbs.push({ name: pageTitle, url: `${siteHostname}${cleanUrlPath(relativePath)}` })
  }
  return crumbs
}

// TechArticle + BreadcrumbList, so search engines can read what the page is and
// where it sits instead of inferring both from the URL.
export function structuredData({ title, description, url, locale, lastUpdated, crumbs }) {
  const graph = [
    {
      '@type': 'TechArticle',
      headline: title,
      ...(description ? { description } : {}),
      inLanguage: (localeCodes[locale] ?? localeCodes.ko).lang,
      mainEntityOfPage: { '@type': 'WebPage', '@id': url },
      ...(lastUpdated ? { dateModified: lastUpdated } : {}),
      isPartOf: { '@type': 'WebSite', name: siteName, url: siteHostname }
    }
  ]
  if (crumbs && crumbs.length > 1) {
    graph.push({
      '@type': 'BreadcrumbList',
      itemListElement: crumbs.map((crumb, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        name: crumb.name,
        item: crumb.url
      }))
    })
  }
  return JSON.stringify({ '@context': 'https://schema.org', '@graph': graph })
}
