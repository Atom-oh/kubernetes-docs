import assert from 'node:assert/strict'
import test from 'node:test'

import {
  breadcrumbTrail,
  canonicalUrl,
  extractDescription,
  extractLastUpdated,
  localeAlternates,
  markdownAlternateUrl,
  normalizeReadmeHref,
  socialHeadTags,
  structuredData
} from '../../.vitepress/seo.mjs'

test('extractDescription returns the first body paragraph, skipping title and header quote', () => {
  const src = [
    '# Istio Traffic Management',
    '> **Last Updated**: August 1, 2026',
    '',
    'Istio routes traffic between services using VirtualService resources.',
    '',
    'Second paragraph should be ignored.'
  ].join('\n')

  assert.equal(
    extractDescription(src),
    'Istio routes traffic between services using VirtualService resources.'
  )
})

test('extractDescription strips markdown inline syntax', () => {
  const src = [
    '# Title',
    '',
    'Use **mTLS** with [Istio](https://istio.io) and `PeerAuthentication` to secure traffic.'
  ].join('\n')

  assert.equal(
    extractDescription(src),
    'Use mTLS with Istio and PeerAuthentication to secure traffic.'
  )
})

test('extractDescription skips frontmatter, code fences, images, and tables', () => {
  const src = [
    '---',
    'title: ignored',
    '---',
    '# Title',
    '',
    '![diagram](../assets/foo.svg)',
    '',
    '```bash',
    'kubectl get pods',
    '```',
    '',
    '| a | b |',
    '|---|---|',
    '| 1 | 2 |',
    '',
    'Real first paragraph here.'
  ].join('\n')

  assert.equal(extractDescription(src), 'Real first paragraph here.')
})

test('extractDescription truncates long text at a sentence boundary within 160 chars', () => {
  const first = 'This sentence is the opening statement of the document and stays intact.'
  const second =
    'This trailing sentence keeps going well beyond the limit so that the combined length of the paragraph clearly exceeds one hundred and sixty characters in total.'
  const out = extractDescription(`# T\n\n${first} ${second}`)

  assert.equal(out, first)
  assert.ok(out.length <= 160)
})

test('extractDescription truncates at a word boundary with ellipsis when no sentence fits', () => {
  const long = 'word '.repeat(60).trim()
  const out = extractDescription(`# T\n\n${long}`)

  assert.ok(out.length <= 160)
  assert.ok(out.endsWith('…'))
})

test('extractDescription stops at a quiz answer toggle instead of leaking the answer', () => {
  const src = [
    '# Quiz',
    '',
    '<details>',
    '<summary>정답 보기</summary>',
    '',
    '**정답: B**',
    '',
    '</details>'
  ].join('\n')

  assert.equal(extractDescription(src), undefined)
})

test('extractDescription keeps the intro paragraph that precedes a quiz answer toggle', () => {
  const src = [
    '# Quiz',
    '',
    'This quiz checks your understanding of Linux basics.',
    '',
    '1. Question text',
    '',
    '<details>',
    '<summary>정답 보기</summary>',
    '',
    '**정답: B**',
    '',
    '</details>'
  ].join('\n')

  assert.equal(extractDescription(src), 'This quiz checks your understanding of Linux basics.')
})

test('extractDescription skips a lead-in paragraph that only introduces a list', () => {
  const src = [
    '# Cluster Architecture',
    '',
    'To practice the concepts in this document you need the following tools:',
    '',
    '- kubectl',
    '- eksctl',
    '',
    'The control plane runs the API server, scheduler, and controllers.'
  ].join('\n')
  assert.equal(
    extractDescription(src),
    'The control plane runs the API server, scheduler, and controllers.'
  )
})

test('extractDescription returns undefined when the only paragraph is a lead-in', () => {
  assert.equal(
    extractDescription('# T\n\n다음과 같은 도구와 환경이 필요합니다:\n\n- kubectl'),
    undefined
  )
})

test('markdownAlternateUrl points content pages at their raw Markdown twin', () => {
  assert.equal(
    markdownAlternateUrl('ko/core/01-cluster-architecture.md'),
    'https://docs.atomai.click/kubernetes-docs/llms/ko/core/01-cluster-architecture.md'
  )
  assert.equal(
    markdownAlternateUrl('en/networking/index.md'),
    'https://docs.atomai.click/kubernetes-docs/llms/en/networking/README.md'
  )
})

test('markdownAlternateUrl is absent for quizzes, labs, locale roots, and other paths', () => {
  assert.equal(markdownAlternateUrl('ko/quizzes/core/01-quiz.md'), undefined)
  assert.equal(markdownAlternateUrl('en/labs/basics/01-lab.md'), undefined)
  assert.equal(markdownAlternateUrl('ko/index.md'), undefined)
  assert.equal(markdownAlternateUrl('404.md'), undefined)
})

test('extractDescription returns undefined when there is no body paragraph', () => {
  assert.equal(extractDescription('# Only a title\n> **Last Updated**: today'), undefined)
})

test('normalizeReadmeHref maps README.md links to index.md, preserving anchors', () => {
  assert.equal(normalizeReadmeHref('./README.md'), './index.md')
  assert.equal(normalizeReadmeHref('README.md'), 'index.md')
  assert.equal(
    normalizeReadmeHref('../gitops/argocd/README.md'),
    '../gitops/argocd/index.md'
  )
  assert.equal(normalizeReadmeHref('README.md#section'), 'index.md#section')
  assert.equal(normalizeReadmeHref('/ko/networking/README.md'), '/ko/networking/index.md')
})

test('normalizeReadmeHref leaves non-README and external links untouched', () => {
  assert.equal(normalizeReadmeHref('./01-linux-basics.md'), './01-linux-basics.md')
  assert.equal(
    normalizeReadmeHref('https://github.com/foo/bar/blob/main/README.md'),
    'https://github.com/foo/bar/blob/main/README.md'
  )
  assert.equal(normalizeReadmeHref('NOT-README.md'), 'NOT-README.md')
})

const HOST = 'https://docs.atomai.click/kubernetes-docs/'

test('localeAlternates cross-references ko and en with x-default on ko', () => {
  const fileExists = (p) => p === 'en/networking/cilium/README.md'
  const links = localeAlternates('ko/networking/cilium/index.md', { fileExists })

  assert.deepEqual(links, [
    { hreflang: 'ko', href: `${HOST}ko/networking/cilium/` },
    { hreflang: 'en', href: `${HOST}en/networking/cilium/` },
    { hreflang: 'x-default', href: `${HOST}ko/networking/cilium/` }
  ])
})

test('localeAlternates builds clean URLs for regular pages from the en side', () => {
  const fileExists = (p) => p === 'ko/basics/01-linux-basics.md'
  const links = localeAlternates('en/basics/01-linux-basics.md', { fileExists })

  assert.deepEqual(links, [
    { hreflang: 'ko', href: `${HOST}ko/basics/01-linux-basics` },
    { hreflang: 'en', href: `${HOST}en/basics/01-linux-basics` },
    { hreflang: 'x-default', href: `${HOST}ko/basics/01-linux-basics` }
  ])
})

test('localeAlternates returns nothing when the counterpart does not exist', () => {
  assert.deepEqual(
    localeAlternates('ko/only-in-ko.md', { fileExists: () => false }),
    []
  )
})

test('localeAlternates ignores pages outside the published locales', () => {
  assert.deepEqual(localeAlternates('index.md', { fileExists: () => true }), [])
})

test('canonicalUrl strips .md and collapses index pages to a directory URL', () => {
  assert.equal(
    canonicalUrl('ko/eks/03-eks-networking-part1.md'),
    'https://docs.atomai.click/kubernetes-docs/ko/eks/03-eks-networking-part1'
  )
  assert.equal(
    canonicalUrl('ko/networking/index.md'),
    'https://docs.atomai.click/kubernetes-docs/ko/networking/'
  )
  assert.equal(canonicalUrl('index.md'), 'https://docs.atomai.click/kubernetes-docs/')
})

test('extractLastUpdated reads the Korean header date as ISO 8601', () => {
  const src = '# EKS 네트워킹\n> **마지막 업데이트**: 2026년 9월 2일\n\n본문.'
  assert.equal(extractLastUpdated(src), '2026-09-02')
})

test('extractLastUpdated reads the English header date as ISO 8601', () => {
  const src = '# EKS Networking\n> **Last Updated**: August 1, 2026\n\nBody.'
  assert.equal(extractLastUpdated(src), '2026-08-01')
})

test('extractLastUpdated reads a date after version metadata on the same header line', () => {
  assert.equal(extractLastUpdated(
    '# Linux\n> **지원 버전**: Ubuntu 20.04+, Debian 11+ **마지막 업데이트**: 2026년 2월 11일\n\n본문.'
  ), '2026-02-11')
  assert.equal(extractLastUpdated(
    '# Linux\n> **Supported Versions**: Ubuntu 20.04+, Debian 11+ **Last Updated**: February 11, 2026\n\nBody.'
  ), '2026-02-11')
})

test('extractLastUpdated returns undefined without a date header or on a bad month', () => {
  assert.equal(extractLastUpdated('# Title\n\nBody with no header.'), undefined)
  assert.equal(
    extractLastUpdated('# Title\n> **Last Updated**: Smarch 3, 2026\n'),
    undefined
  )
})

test('socialHeadTags emit og and twitter pairs with the locale mapped', () => {
  const tags = socialHeadTags({
    title: 'EKS 네트워킹',
    description: 'VPC 구성과 서브넷 설계를 다룹니다.',
    url: 'https://docs.atomai.click/kubernetes-docs/ko/eks/03-eks-networking-part1',
    locale: 'ko'
  })
  const find = (key, attr) =>
    tags.find(([, attrs]) => attrs[attr] === key)?.[1].content

  assert.equal(find('og:title', 'property'), 'EKS 네트워킹')
  assert.equal(find('og:locale', 'property'), 'ko_KR')
  assert.equal(find('twitter:card', 'name'), 'summary_large_image')
  assert.match(find('og:image', 'property'), /og-cover\.png$/)
  assert.equal(find('og:description', 'property'), 'VPC 구성과 서브넷 설계를 다룹니다.')
})

test('socialHeadTags omit description tags when there is no description', () => {
  const tags = socialHeadTags({ title: 'T', url: 'https://example.test/', locale: 'en' })
  const keys = tags.map(([, attrs]) => attrs.property ?? attrs.name)

  assert.ok(!keys.includes('og:description'))
  assert.ok(!keys.includes('twitter:description'))
  assert.equal(
    tags.find(([, attrs]) => attrs.property === 'og:locale')[1].content,
    'en_US'
  )
})

test('breadcrumbTrail does not repeat a section index directory as its own page', () => {
  const all = { fileExists: () => true }
  assert.deepEqual(
    breadcrumbTrail('ko/observability/logging/index.md', '로깅', all).map((c) => c.name),
    ['Cloud Native Operations', 'Observability', '로깅']
  )
  assert.deepEqual(
    breadcrumbTrail('ko/eks/03-eks-networking-part1.md', 'EKS 네트워킹', all).map((c) => c.name),
    ['Cloud Native Operations', 'EKS', 'EKS 네트워킹']
  )
  assert.deepEqual(breadcrumbTrail('ko/index.md', '홈'), [])
})

test('breadcrumbTrail links only directories that have an index page', () => {
  const urls = (path, files) =>
    breadcrumbTrail(path, 'Page', { fileExists: (p) => files.includes(p) }).map((c) =>
      c.url.replace('https://docs.atomai.click/kubernetes-docs/', '')
    )

  assert.deepEqual(
    urls('ko/service-mesh/istio/advanced/01-x.md', ['ko/service-mesh/istio/README.md']),
    ['ko/', 'ko/service-mesh/istio/', 'ko/service-mesh/istio/advanced/01-x']
  )
  // A translation without the README still has the URL when English has one (redirect stub).
  assert.deepEqual(urls('jp/ops/01-x.md', ['en/ops/README.md']), ['jp/', 'jp/ops/', 'jp/ops/01-x'])
  assert.deepEqual(urls('ko/ops/01-x.md', ['en/ops/README.md']), ['ko/', 'ko/ops/01-x'])
  // The real tree: ko/eks has no README, ko/observability does.
  const real = (path) => breadcrumbTrail(path, 'Page').map((c) => c.name)
  assert.deepEqual(real('ko/eks/03-eks-networking-part1.md'), ['Cloud Native Operations', 'Page'])
  assert.deepEqual(real('ko/observability/index.md'), ['Cloud Native Operations', 'Page'])
  assert.ok(real('ko/observability/logging/01-x.md').includes('Observability'))
})

test('structuredData emits TechArticle plus BreadcrumbList with ordered positions', () => {
  const crumbs = breadcrumbTrail('en/eks/03-eks-networking-part1.md', 'EKS Networking', {
    fileExists: () => true
  })
  const parsed = JSON.parse(
    structuredData({
      title: 'EKS Networking',
      description: 'Covers VPC configuration.',
      url: 'https://docs.atomai.click/kubernetes-docs/en/eks/03-eks-networking-part1',
      locale: 'en',
      lastUpdated: '2026-08-01',
      crumbs
    })
  )

  const article = parsed['@graph'].find((node) => node['@type'] === 'TechArticle')
  const breadcrumbs = parsed['@graph'].find((node) => node['@type'] === 'BreadcrumbList')

  assert.equal(article.headline, 'EKS Networking')
  assert.equal(article.inLanguage, 'en-US')
  assert.equal(article.dateModified, '2026-08-01')
  assert.deepEqual(
    breadcrumbs.itemListElement.map((item) => item.position),
    [1, 2, 3]
  )
})

test('structuredData omits the breadcrumb node for a page with no trail', () => {
  const parsed = JSON.parse(
    structuredData({ title: 'T', url: 'https://example.test/', locale: 'ko', crumbs: [] })
  )
  assert.equal(parsed['@graph'].length, 1)
  assert.equal(parsed['@graph'][0].dateModified, undefined)
})
