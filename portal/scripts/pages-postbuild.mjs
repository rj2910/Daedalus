// GitHub Pages has no rewrites. So that deep links like /design?robot=humanoid load the app with a 200 (not the
// 404 status that 404.html is served with, which search engines skip), each route gets its own copy of
// index.html: Pages serves `design.html` for `/design`. 404.html stays as the fallback for anything else.
// Also disable Jekyll.
import { copyFileSync, writeFileSync, existsSync } from 'node:fs'

// Keep in step with the <Route>s in src/App.tsx.
const ROUTES = ['describe', 'design', 'build', 'train', 'deploy']

if (existsSync('dist/index.html')) {
  copyFileSync('dist/index.html', 'dist/404.html')
  for (const r of ROUTES) copyFileSync('dist/index.html', `dist/${r}.html`)
  writeFileSync('dist/.nojekyll', '')
}
