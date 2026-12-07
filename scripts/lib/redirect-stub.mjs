// A 0-second refresh page with a canonical link: the redirect GitHub Pages and S3 can both serve.
// Kept free of package imports so jobs without `npm ci` (the docs.atomai.click upload) can use it.
export function redirectStub(target) {
  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    `<meta http-equiv="refresh" content="0; url=${target}">`,
    `<link rel="canonical" href="${target}">`,
    '<title>Redirecting…</title></head>',
    `<body><a href="${target}">${target}</a></body></html>`,
    ''
  ].join('\n')
}
