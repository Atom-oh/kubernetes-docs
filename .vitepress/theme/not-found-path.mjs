// VitePress 1.6 builds the 404 route's relativePath from the full pathname, base included
// ("kubernetes-docs/en/x.md"); every real page has it without ("en/x.md").
export function stripBaseFromRelativePath(relativePath, base) {
  const prefix = base.replace(/^\//, '')
  return prefix && relativePath.startsWith(prefix) ? relativePath.slice(prefix.length) : relativePath
}
