import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import { rmSync } from 'node:fs'
import { resolve } from 'node:path'

// The built admin page goes into the site's admin/ folder (next to config.yml).
// AIV_SITE points at the repository when this folder lives elsewhere (see README).
const site = process.env.AIV_SITE || resolve(import.meta.dirname, '..')
const outDir = resolve(site, 'admin')

export default defineConfig({
  base: './',
  plugins: [
    svelte(),
    { name: 'clean-app-folder', buildStart() { rmSync(resolve(outDir, 'app'), { recursive: true, force: true }) } },
  ],
  build: {
    outDir,
    emptyOutDir: false,
    assetsDir: 'app',
    chunkSizeWarningLimit: 2000,
    sourcemap: false,
  },
})
