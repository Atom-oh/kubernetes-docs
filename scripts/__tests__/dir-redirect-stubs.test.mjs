import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'

import { writeDirRedirectStubs } from '../dir-redirect-stubs.mjs'

const refreshTarget = (html) => html.match(/http-equiv="refresh" content="0; url=([^"]+)"/)?.[1]

test('each directory index gets a sibling X.html that redirects /X to /X/', async () => {
  const site = await mkdtemp(path.join(tmpdir(), 'dir-stubs-'))
  try {
    const files = {
      'index.html': '<html>home</html>',
      'ko/index.html': '<html>ko home</html>',
      'cn/database/index.html': '<html>section</html>',
      'cn/database/01-clickhouse-on-eks.html': '<html>page</html>',
      'cn/networking/calico/index.html': '<html>nested section</html>',
      // A page and a directory share the name: the page wins, no stub.
      'en/storage.html': '<html>storage page</html>',
      'en/storage/index.html': '<html>storage section</html>',
      // A directory without an index is not a page.
      'assets/app.js': 'js'
    }
    for (const [file, content] of Object.entries(files)) {
      await mkdir(path.dirname(path.join(site, file)), { recursive: true })
      await writeFile(path.join(site, file), content)
    }

    assert.equal(await writeDirRedirectStubs(site), 3)

    const read = (file) => readFile(path.join(site, file), 'utf8')
    assert.equal(refreshTarget(await read('ko.html')), 'https://docs.atomai.click/kubernetes-docs/ko/')
    assert.equal(refreshTarget(await read('cn/database.html')), 'https://docs.atomai.click/kubernetes-docs/cn/database/')
    assert.equal(refreshTarget(await read('cn/networking/calico.html')), 'https://docs.atomai.click/kubernetes-docs/cn/networking/calico/')
    assert.equal(await read('en/storage.html'), '<html>storage page</html>')
    await assert.rejects(read('assets.html'), { code: 'ENOENT' })
    // Pages themselves are untouched.
    assert.equal(await read('cn/database/index.html'), '<html>section</html>')

    // Running twice writes nothing new.
    assert.equal(await writeDirRedirectStubs(site), 0)
  } finally {
    await rm(site, { recursive: true, force: true })
  }
})
