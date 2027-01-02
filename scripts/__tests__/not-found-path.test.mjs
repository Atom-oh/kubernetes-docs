import assert from 'node:assert/strict'
import test from 'node:test'

import { stripBaseFromRelativePath } from '../../.vitepress/theme/not-found-path.mjs'

// What VitePress's useLangs does to relativePath to build a language menu link.
const switchTo = (from, to, relativePath) =>
  `/${to}` + `/${relativePath.slice(`/${from}/`.length - 1).replace(/\.md$/, '')}`.replace(/\/+/, '/')

test('the 404 route path loses the site base', () => {
  const fixed = stripBaseFromRelativePath('kubernetes-docs/en/eks/missing.md', '/kubernetes-docs/')
  assert.equal(fixed, 'en/eks/missing.md')
  assert.equal(switchTo('en', 'ko', fixed), '/ko/eks/missing')
})

test('paths without the base are left alone', () => {
  for (const path of ['en/eks/x.md', '404.md']) {
    assert.equal(stripBaseFromRelativePath(path, '/kubernetes-docs/'), path)
  }
  assert.equal(stripBaseFromRelativePath('en/x.md', '/'), 'en/x.md')
})
