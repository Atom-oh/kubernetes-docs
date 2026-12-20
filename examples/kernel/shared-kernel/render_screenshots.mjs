#!/usr/bin/env node
// Renders excerpts of the recorded terminal output as PNG images for video use.
//
// The images are typeset from the text files written by measure.sh. They are
// not captures of a live terminal window. Every line shown is copied from the
// recorded output; a shot only selects which commands of a scene to show.
//
// Usage:
//   PLAYWRIGHT_CORE=/path/to/node_modules/playwright-core \
//   CHROMIUM=/path/to/chrome \
//   node render_screenshots.mjs results/2026-12-20 [width] [height]

import { mkdir, readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import path from 'node:path'

const [resultsDir, width = '1920', height = '1080'] = process.argv.slice(2)
if (!resultsDir || !process.env.PLAYWRIGHT_CORE || !process.env.CHROMIUM) {
  console.error('Set PLAYWRIGHT_CORE and CHROMIUM, then pass the results directory.')
  process.exit(1)
}

// Each shot shows whole command-and-output units, picked by position in a scene.
const SHOTS = [
  { name: 'scene-01-same-kernel', scene: '01-same-kernel', units: [0, 1, 2] },
  { name: 'scene-02-namespaces', scene: '02-namespaces', units: [0, 1, 2, 3] },
  { name: 'scene-03-modules-and-host-view', scene: '02-namespaces', units: [4, 5, 6, 8] },
  { name: 'scene-04-shared-file-counter', scene: '03-shared-state', units: [0, 1, 2, 3] },
  { name: 'scene-05-seccomp', scene: '04-seccomp', units: [2, 3] },
  { name: 'scene-06-cgroup', scene: '05-cgroup', units: [0, 1, 2, 4] }
]

function splitUnits(text) {
  return text
    .split(/\n(?=\$ )/)
    .map((unit) => unit.replace(/\s+$/, ''))
    .filter(Boolean)
}

function escapeHtml(value) {
  return value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

function unitToHtml(unit) {
  const [command, ...output] = unit.split('\n')
  const commandHtml = `<div class="cmd"><span class="prompt">$</span>${escapeHtml(command.slice(1))}</div>`
  const outputHtml = output.length ? `<div class="out">${escapeHtml(output.join('\n'))}</div>` : ''
  return `<section>${commandHtml}${outputHtml}</section>`
}

function page(body) {
  return `<!doctype html><meta charset="utf-8"><style>
    html, body { margin: 0; height: 100%; background: #0d1117; }
    main { box-sizing: border-box; height: 100%; padding: 56px 64px; overflow: hidden;
      font-family: "Source Code Pro", "Noto Sans Mono CJK KR", monospace;
      color: #c9d1d9; line-height: 1.45; tab-size: 8; }
    section { margin-bottom: 1.1em; }
    .cmd, .out { white-space: pre-wrap; overflow-wrap: anywhere; }
    .cmd { color: #f0f6fc; font-weight: 600; }
    .prompt { color: #3fb950; }
  </style><main>${body}</main>`
}

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.PLAYWRIGHT_CORE)
const outDir = path.join(resultsDir, 'screenshots')
await mkdir(outDir, { recursive: true })

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM })
const context = await browser.newContext({
  viewport: { width: Number(width), height: Number(height) }
})

for (const shot of SHOTS) {
  const units = splitUnits(await readFile(path.join(resultsDir, `${shot.scene}.txt`), 'utf8'))
  const body = shot.units.map((index) => unitToHtml(units[index])).join('')
  const tab = await context.newPage()
  await tab.setContent(page(body))
  // Use the largest font size at which the excerpt fits the frame.
  const fontSize = await tab.evaluate(() => {
    const main = document.querySelector('main')
    for (let size = 40; size >= 12; size -= 1) {
      main.style.fontSize = `${size}px`
      if (main.scrollHeight <= main.clientHeight && main.scrollWidth <= main.clientWidth) return size
    }
    return 12
  })
  const file = path.join(outDir, `${shot.name}.png`)
  await tab.screenshot({ path: file })
  await tab.close()
  console.log(`${file} (${fontSize}px)`)
}

await browser.close()
