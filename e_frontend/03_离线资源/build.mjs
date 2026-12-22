import { copyFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';

const file = relative => fileURLToPath(new URL(relative, import.meta.url));
const assets = ['practice.js', 'practice.css'];

await build({
  root: file('../'),
  configFile: false,
  publicDir: false,
  cacheDir: file('../node_modules/.vite'),
  build: {
    outDir: file('./'),
    emptyOutDir: false,
    minify: 'esbuild',
    lib: {
      entry: file('../02_网页源码/main.js'),
      name: 'JingjinPractice',
      formats: ['iife'],
      fileName: () => 'practice.js',
      cssFileName: 'practice'
    }
  }
});

if (process.argv.includes('--dist')) {
  const distAssets = new URL('../dist/03_离线资源/', import.meta.url);
  await mkdir(distAssets, { recursive: true });
  await Promise.all(assets.map(asset => copyFile(new URL(asset, import.meta.url), new URL(asset, distAssets))));
}
