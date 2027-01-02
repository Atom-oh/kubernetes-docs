import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

// The docs.atomai.click viewer-request function lives inline in the CDK stack. Evaluate the
// template literal the way TypeScript would, then call the handler.
const stack = readFileSync(new URL('../../infra/ask-docs/lib/edge-stack.ts', import.meta.url), 'utf8')
const literal = stack.match(/FunctionCode\.fromInline\(`([\s\S]*?)`\)/)[1]
const source = new Function('SITE_PREFIX', `return \`${literal}\``)('kubernetes-docs')
const handler = new Function(`${source}; return handler`)()

const run = (uri, querystring = {}) => handler({ request: { uri, querystring } })

test('paths without the site prefix redirect permanently to the prefixed path', () => {
  for (const uri of ['/ko/eks/01-intro', '/en/', '/cn', '/jp/labs/core/', '/es/quizzes/a/b-quiz']) {
    const response = run(uri)
    assert.equal(response.statusCode, 301, uri)
    assert.equal(response.headers.location.value, `/kubernetes-docs${uri}`)
  }
})

test('the redirect keeps the query string, including repeated and empty values', () => {
  const response = run('/ko/a', {
    utm_source: { value: 'x%20y' },
    tag: { value: '1', multiValue: [{ value: '1' }, { value: '2' }] },
    flag: { value: '' }
  })
  assert.equal(response.headers.location.value, '/kubernetes-docs/ko/a?utm_source=x%20y&tag=1&tag=2&flag')
})

test('other paths are not redirected to the prefix', () => {
  for (const uri of ['/kor/a', '/api/v1', '/assets/x.png', '/sitemap.xml', '//ko/a']) {
    assert.equal(run(uri).statusCode, undefined, uri)
  }
})

test('existing clean URL, root and robots.txt behavior is unchanged', () => {
  assert.equal(run('/').headers.location.value, '/kubernetes-docs/')
  assert.equal(run('/kubernetes-docs').headers.location.value, '/kubernetes-docs/')
  assert.equal(run('/robots.txt').uri, '/kubernetes-docs/robots.txt')
  assert.equal(run('/kubernetes-docs/ko/').uri, '/kubernetes-docs/ko/index.html')
  assert.equal(run('/kubernetes-docs/ko/a').uri, '/kubernetes-docs/ko/a.html')
  assert.equal(run('/kubernetes-docs/favicon.ico').uri, '/kubernetes-docs/favicon.ico')
})
