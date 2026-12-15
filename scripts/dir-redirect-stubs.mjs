#!/usr/bin/env node
// docs.atomai.click serves the built site from S3 through a CloudFront function that maps
// /a/ -> a/index.html and /a -> a.html (infra/ask-docs/lib/edge-stack.ts). A directory URL
// without its slash, /ko/database, therefore asked S3 for ko/database.html and got a 404,
// where GitHub Pages used to answer with a 301 to /ko/database/. Search Console still
// crawls those slash-less URLs from the GitHub Pages era.
//
// For every directory with an index.html this writes a sibling <dir>.html redirect stub
// (canonical + 0-second refresh to the slash URL), so /a lands on /a/ again. A real a.html
// page is never replaced. Run it on the docs.atomai.click upload only: GitHub Pages does
// its own 301 for these URLs.
//
// Usage: node scripts/dir-redirect-stubs.mjs <site>
import { readdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { redirectStub } from './lib/redirect-stub.mjs'

const DOCS_ROOT = 'https://docs.atomai.click/kubernetes-docs/'

async function listIndexedDirs(directory, prefix = '') {
  const dirs = []
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue
    const relative = prefix ? `${prefix}/${entry.name}` : entry.name
    const children = await readdir(path.join(directory, entry.name))
    if (children.includes('index.html')) dirs.push(relative)
    dirs.push(...(await listIndexedDirs(path.join(directory, entry.name), relative)))
  }
  return dirs
}

export async function writeDirRedirectStubs(site) {
  let written = 0
  for (const dir of await listIndexedDirs(site)) {
    try {
      // 'wx': never replace a page that already owns the name, or a stub from an earlier run.
      await writeFile(path.join(site, `${dir}.html`), redirectStub(`${DOCS_ROOT}${dir}/`), { flag: 'wx' })
      written += 1
    } catch (error) {
      if (error.code !== 'EEXIST') throw error
    }
  }
  return written
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [site] = process.argv.slice(2)
  if (!site) {
    console.error('Usage: node scripts/dir-redirect-stubs.mjs <site>')
    process.exit(2)
  }
  const written = await writeDirRedirectStubs(site)
  console.log(`Wrote ${written} directory redirect stubs (/a -> /a/)`)
}
