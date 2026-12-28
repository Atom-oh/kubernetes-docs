import fs from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'vitepress'
import { withMermaid } from 'vitepress-plugin-mermaid'
import { summarySidebar } from './summary'
import { localeCodes, publishedLocales, vitepressBuildScope } from './site-scope.mjs'
import { translationFallbackLinks } from './translation-fallback.mjs'
import { GA_ID } from './theme/analytics.mjs'
import {
  breadcrumbTrail,
  canonicalUrl,
  extractDescription,
  extractLastUpdated,
  localeAlternates,
  markdownAlternateUrl,
  normalizeLocalAnchorLinks,
  normalizeReadmeHref,
  preserveInlineCode,
  siteName,
  socialHeadTags,
  structuredData
} from './seo.mjs'

const ADSENSE_CLIENT = 'ca-pub-6267917556914416'
const FAVICON = '/kubernetes-docs/favicon.svg'

// Build-memory bisection toggles (all default OFF — normal builds are unaffected):
//   VP_DISABLE_SEARCH=1     drop local search (MiniSearch indexing of every page)
//   VP_DISABLE_MERMAID=1    skip the withMermaid wrapper (mermaid bundling)
const DISABLE_SEARCH = process.env.VP_DISABLE_SEARCH === '1'
const DISABLE_MERMAID = process.env.VP_DISABLE_MERMAID === '1'

// markdown-it gives us raw alt text; it lands in an HTML attribute and in
// element content, so both need escaping.
function escapeHtml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

// Sitemap lastmod source: the document header date, keyed by clean URL path.
function buildLastUpdatedIndex() {
  const index = new Map<string, string>()
  const walk = (directory: string) => {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      const entryPath = path.join(directory, entry.name)
      if (entry.isDirectory()) {
        walk(entryPath)
        continue
      }
      if (!entry.name.endsWith('.md')) continue
      const lastUpdated = extractLastUpdated(fs.readFileSync(entryPath, 'utf8'))
      if (!lastUpdated) continue
      const relative = path.relative(process.cwd(), entryPath).split(path.sep).join('/')
      const clean = relative
        .replace(/\.md$/, '')
        .replace(/(^|\/)README$/, '$1')
        .replace(/(^|\/)index$/, '$1')
      index.set(normalizeSitemapUrl(clean), lastUpdated)
    }
  }
  for (const locale of publishedLocales) {
    if (fs.existsSync(locale)) walk(locale)
  }
  return index
}

function normalizeSitemapUrl(url: string) {
  return url.replace(/^\/+/, '').replace(/\/+$/, '')
}

const lastUpdatedIndex = buildLastUpdatedIndex()

const ARCHMAP_CAPTIONS: Record<string, string> = {
  ko: '전체 화면으로 열기 ↗',
  en: 'Open full screen ↗',
  cn: '全屏打开 ↗',
  jp: '全画面で開く ↗',
  es: 'Abrir a pantalla completa ↗'
}

// A locale's nav replaces the shared one, so every locale lists the blog itself.
const blogNavItem = (text: string) => ({ text, link: 'https://blog.atomai.click/' })

// cn/jp/es use their own translated SUMMARY.md sidebars.
const translatedLocaleConfig = {
  cn: {
    label: '简体中文',
    blogLabel: '博客',
    description: '动手学习 Kubernetes 和 Amazon EKS：核心概念、网络、服务网格、可观测性、测验和实验。'
  },
  jp: {
    label: '日本語',
    blogLabel: 'ブログ',
    description: 'Kubernetes と Amazon EKS の実践的な学習資料: コア概念、ネットワーク、サービスメッシュ、オブザーバビリティ、クイズ、ラボ。'
  },
  es: {
    label: 'Español',
    blogLabel: 'Blog',
    description: 'Formación práctica de Kubernetes y Amazon EKS: conceptos básicos, redes, service mesh, observabilidad, cuestionarios y laboratorios.'
  }
}

const config = defineConfig({
  title: 'Cloud Native Operations',
  description:
    'Hands-on Kubernetes and Amazon EKS training — core concepts, networking, service mesh, observability, quizzes, and labs.',
  base: '/kubernetes-docs/',
  srcDir: '.',
  srcExclude: vitepressBuildScope.srcExclude,
  rewrites: vitepressBuildScope.rewrites,
  cleanUrls: true,
  ignoreDeadLinks: false,
  markdown: {
    languageAlias: {
      promql: 'sql',
      logql: 'sql',
      traceql: 'sql',
      rego: 'hcl',
      river: 'hcl',
      alloy: 'hcl'
    },
    config(md) {
      preserveInlineCode(md)
      // Keep the shared Markdown readable on GitBook. Only VitePress turns
      // this portable marker into the interactive news dashboard.
      md.core.ruler.push('news_dashboard', (state) => {
        for (const token of state.tokens) {
          if (token.type === 'html_block' && token.content.trim() === '<!-- news-dashboard -->') {
            token.content = '<NewsDashboard />\n'
          }
        }
      })
      // cn/jp/es links to pages they have not translated yet go to English.
      translationFallbackLinks(md)
      // Content links target README.md (GitBook convention). The README→index
      // rewrites change the emitted routes, but VitePress does not map link
      // hrefs through rewrites — normalize them here so rendered links match.
      md.core.ruler.push('readme_links', (state) => {
        for (const blockToken of state.tokens) {
          if (blockToken.type !== 'inline' || !blockToken.children) continue
          for (const token of blockToken.children) {
            if (token.type !== 'link_open') continue
            const href = token.attrGet('href')
            if (href) token.attrSet('href', normalizeReadmeHref(href))
          }
        }
      })
      md.core.ruler.push('local_anchor_links', state => {
        normalizeLocalAnchorLinks(state.tokens)
      })
      // Archify diagrams: the shared markdown embeds a static PNG followed by
      // an "interactive diagram" link to public/archmaps/ (GitBook shows both
      // as-is). On the VitePress site, replace that pair with an inline iframe
      // so the animated interactive viewer renders directly in the page.
      md.core.ruler.push('archify_embed', (state) => {
        const tokens = state.tokens
        const ARCHMAP = /https?:\/\/[^/]+\/kubernetes-docs\/archmaps\/([a-z0-9-]+)\.html/
        for (let i = 0; i < tokens.length; i++) {
          if (tokens[i].type !== 'paragraph_open') continue
          const inline = tokens[i + 1]
          if (!inline || inline.type !== 'inline' || !inline.children) continue
          const open = inline.children.find((t) => t.type === 'link_open')
          const href = open && open.attrGet('href')
          const match = href && href.match(ARCHMAP)
          if (!match) continue
          const base = match[1]
          // cn/jp/es pages embed the en-* viewers, so the caption follows the page, not the viewer.
          const pageLocale = (state.env?.relativePath ?? '').split('/')[0]
          const caption = ARCHMAP_CAPTIONS[pageLocale] ?? ARCHMAP_CAPTIONS[base.startsWith('ko-') ? 'ko' : 'en']
          // The static PNG paragraph directly above describes the same diagram.
          // The iframe replaces the image, but its alt text is the only prose
          // description of the diagram on the page — keep it as the accessible
          // name and as indexable text instead of dropping it with the image.
          let alt = ''
          // Tag the static PNG paragraph directly above (same diagram) instead
          // of dropping it. On wide screens CSS hides it and only the iframe
          // shows; under 768px the iframe is hidden and this PNG takes over,
          // because the viewer's toolbar and nodes get clipped at that width
          // with no way to scroll to them. Keeping the original tokens (rather
          // than emitting a raw <img>) lets VitePress rewrite the asset path as
          // usual, and medium-zoom still picks it up for tap-to-zoom.
          const prevInline = tokens[i - 2]
          if (
            i >= 3 &&
            tokens[i - 3].type === 'paragraph_open' &&
            prevInline && prevInline.type === 'inline' && prevInline.children
          ) {
            const image = prevInline.children.find(
              (t) => t.type === 'image' && (t.attrGet('src') || '').includes(`${base}.png`)
            )
            if (image) {
              alt = image.attrGet('alt') || image.content || ''
              const existing = tokens[i - 3].attrGet('class')
              tokens[i - 3].attrSet(
                'class',
                existing ? `${existing} archmap-embed__fallback` : 'archmap-embed__fallback'
              )
            }
          }
          const html = new state.Token('html_block', '', 0)
          html.content =
            `<figure class="archmap-embed">` +
            `<iframe src="/kubernetes-docs/archmaps/${base}.html" title="${escapeHtml(alt || base)}" loading="lazy" allowfullscreen></iframe>` +
            `<figcaption class="archmap-embed__caption">` +
            (alt ? `<span class="archmap-embed__alt">${escapeHtml(alt)}</span>` : '') +
            `<a href="${href}" target="_blank" rel="noopener">${caption}</a>` +
            `</figcaption>` +
            `</figure>\n`
          // Replace only the link paragraph; the PNG paragraph above stays.
          tokens.splice(i, 3, html)
        }
      })
      // Demo videos: the shared markdown shows a poster image linked to an mp4
      // on the presentation site (GitBook renders it as a clickable image). On
      // the VitePress site, play the video inline with that image as poster.
      // The relative poster path is left for Vue's asset-URL transform
      // (video[poster]), so it resolves exactly like the image would.
      md.core.ruler.push('demo_video_embed', (state) => {
        const tokens = state.tokens
        const VIDEO = /^https:\/\/presentation\.atomai\.click\/[^\s"<>]+\.mp4$/
        for (let i = 0; i < tokens.length; i++) {
          if (tokens[i].type !== 'paragraph_open') continue
          const inline = tokens[i + 1]
          if (!inline || inline.type !== 'inline' || !inline.children) continue
          const parts = inline.children.filter((t) => !(t.type === 'text' && !t.content.trim()))
          if (parts.length !== 3 || parts[0].type !== 'link_open' || parts[1].type !== 'image') continue
          const href = parts[0].attrGet('href') || ''
          if (!VIDEO.test(href)) continue
          const image = parts[1]
          const alt = image.content || image.attrGet('alt') || ''
          const poster = image.attrGet('src') || ''
          const html = new state.Token('html_block', '', 0)
          html.content =
            `<figure class="demo-video">` +
            `<video controls preload="metadata" playsinline poster="${escapeHtml(poster)}" src="${escapeHtml(href)}" aria-label="${escapeHtml(alt)}"></video>` +
            `</figure>\n`
          // The caption paragraph that follows stays as ordinary markdown.
          tokens.splice(i, 3, html)
        }
      })
    }
  },
  transformPageData(pageData, { siteConfig }) {
    const source = fs.readFileSync(
      path.join(siteConfig.srcDir, pageData.filePath),
      'utf8'
    )
    if (!pageData.frontmatter.description) {
      const description = extractDescription(source)
      if (description) pageData.description = description
    }
    // Reuse the source date for structured data without reading it again.
    const lastUpdated = extractLastUpdated(source)
    if (lastUpdated) pageData.frontmatter.lastUpdatedISO = lastUpdated
    // VitePress updates frontmatter.head during SPA navigation; transformHead
    // only affects SSR HTML. A Markdown twin must follow the current article.
    const markdownUrl = markdownAlternateUrl(pageData.relativePath)
    if (markdownUrl) {
      pageData.frontmatter.head ??= []
      pageData.frontmatter.head.push([
        'link',
        { rel: 'alternate', type: 'text/markdown', href: markdownUrl }
      ])
    }
    const url = canonicalUrl(pageData.relativePath)
    const locale = pageData.relativePath.split('/')[0]
    const title = pageData.title || siteName
    const description = pageData.description || pageData.frontmatter.description
    const crumbs = breadcrumbTrail(pageData.relativePath, pageData.title)

    // Keep canonical, translations and JSON-LD in the same client-managed
    // head as the Markdown link, so SPA navigation cannot leave stale URLs.
    pageData.frontmatter.head ??= []
    pageData.frontmatter.head.push(
      ['link', { rel: 'canonical', href: url }],
      ...localeAlternates(pageData.relativePath).map(({ hreflang, href }) => [
        'link',
        { rel: 'alternate', hreflang, href }
      ]),
      ...socialHeadTags({ title, description, url, locale }),
      [
        'script',
        { type: 'application/ld+json' },
        structuredData({
          title,
          description,
          url,
          locale,
          lastUpdated: pageData.frontmatter.lastUpdatedISO,
          crumbs
        })
      ]
    )
  },
  transformHead({ pageData }) {
    // VitePress synthesizes 404 without running the normal page-data hook.
    return pageData.relativePath === '404.md'
      ? [['meta', { name: 'robots', content: 'noindex' }]]
      : []
  },
  sitemap: {
    hostname: 'https://docs.atomai.click/kubernetes-docs/',
    // Stamp each entry with the document's own "last updated" header so
    // recrawls follow real edits instead of the whole tree looking equally old.
    // VitePress derives xhtml:link alternates from the locales config, but with
    // per-locale builds it only sees one locale at a time and emits wrong
    // pairs (e.g. hreflang="en-US" for both / and /en/). The <head> already
    // carries correct alternates (every locale with the page, plus x-default)
    // for every page, so drop the sitemap ones rather than ship contradictory
    // signals.
    transformItems: (items) =>
      items.map(({ links, ...item }) => {
        const lastmod = lastUpdatedIndex.get(normalizeSitemapUrl(item.url))
        return lastmod ? { ...item, lastmod } : item
      })
  },
  head: [
    ['script', { defer: '', src: 'https://www.atomai.click/assets/rum.js', referrerpolicy: 'no-referrer' }],
    // The same build is also published on GitHub Pages (www.atomai.click). Send those visitors to
    // docs.atomai.click on the same path; canonical and sitemap URLs already point there.
    ['script', {}, `if(location.hostname==='www.atomai.click'){location.replace('https://docs.atomai.click'+location.pathname+location.search+location.hash)}`],
    ['link', { rel: 'icon', type: 'image/x-icon', sizes: '16x16 32x32 48x48', href: '/kubernetes-docs/favicon.ico' }],
    ['link', { rel: 'icon', type: 'image/svg+xml', sizes: 'any', href: FAVICON }],
    ['link', { rel: 'alternate', type: 'text/plain', title: 'LLM documentation index', href: 'https://docs.atomai.click/kubernetes-docs/llms.txt' }],
    ['link', { rel: 'alternate', type: 'application/json', title: 'Document manifest', href: 'https://docs.atomai.click/kubernetes-docs/llms/manifest.json' }],
    ['link', { rel: 'sitemap', type: 'application/xml', title: 'Sitemap', href: 'https://docs.atomai.click/kubernetes-docs/sitemap.xml' }],
    ['script', { async: '', src: `https://www.googletagmanager.com/gtag/js?id=${GA_ID}` }],
    ['script', {}, `window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)};gtag('js',new Date());gtag('config','${GA_ID}');`],
    ['script', { async: '', src: `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${ADSENSE_CLIENT}`, crossorigin: 'anonymous' }]
  ],
  locales: {
    ko: {
      label: '한국어',
      lang: 'ko-KR',
      link: '/ko/',
      description:
        '쿠버네티스와 Amazon EKS 실무 학습 자료 — 핵심 개념, 네트워킹, 서비스 메시, 옵저버빌리티, 퀴즈와 실습 랩까지 한 곳에서.',
      themeConfig: {
        sidebar: summarySidebar('ko'),
        nav: [{ text: 'AI · MCP 활용', link: '/ko/llm-guide' }, blogNavItem('블로그')]
      }
    },
    en: {
      label: 'English',
      lang: 'en-US',
      link: '/en/',
      description:
        'Hands-on Kubernetes and Amazon EKS training — core concepts, networking, service mesh, observability, quizzes, and labs.',
      themeConfig: {
        sidebar: summarySidebar('en'),
        nav: [{ text: 'AI · MCP guide', link: '/en/llm-guide' }, blogNavItem('Blog')]
      }
    },
    ...Object.fromEntries(
      Object.entries(translatedLocaleConfig).map(([locale, { label, blogLabel, description }]) => [
        locale,
        {
          label,
          lang: localeCodes[locale].lang,
          link: `/${locale}/`,
          description,
          themeConfig: { sidebar: summarySidebar(locale), nav: [blogNavItem(blogLabel)] }
        }
      ])
    )
  },
  themeConfig: {
    ...(DISABLE_SEARCH ? {} : { search: { provider: 'local' as const } }),
    nav: [blogNavItem('Blog')],
    outline: 'deep'
  }
})

export default DISABLE_MERMAID ? config : withMermaid(config)
