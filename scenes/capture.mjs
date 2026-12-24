/**
 * Render catalog cameras from local scenes. No listener, service or public upload.
 * The browser resolves scene requests through Playwright's request interception.
 */
import { createRequire } from 'node:module';
import { readFile, realpath, mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { applyView, readView, describe, instrumentNewYork, checkCamera } from './bridge.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const catalog = JSON.parse(await readFile(path.join(here, 'catalog.json'), 'utf8'));
const [mode, source, output, id] = process.argv.slice(2);
const city = catalog.cities.find(c => c.id === (mode === 'nyc-native' ? 'nyc' : mode));
if (!city || !source || !output) {
  console.error('Usage: node capture.mjs tokyo|nyc|nyc-native SCENE_DIRECTORY OUTPUT_DIRECTORY [VIEW_ID]');
  process.exit(2);
}
const views = city.views.filter(v => !id || v.id === id);
if (!views.length) throw new Error('Unknown camera. Choose ' + city.views.map(v => v.id).join(', ') + '.');
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const sourcePath = await realpath(source);
const base = 'http://127.0.0.1';
const roots = new Map([[city.id, sourcePath]]);
let display;
if (city.id === 'nyc') {
  roots.set('three', await realpath(path.resolve(path.dirname(require.resolve('three')), '..')));
} else {
  const manifest = JSON.parse(await readFile(path.join(sourcePath,'tiles','tokyo','manifest.json'),'utf8'));
  if (manifest.area !== city.id || manifest.tileSize !== city.tileSizeM ||
      manifest.format !== city.tileFormat || manifest.origin?.lon !== city.lon ||
      manifest.origin?.lat !== city.lat) {
    throw new Error('Tokyo tile format, size or geographic origin differs from catalog.json.');
  }
  const {tokyoDisplay}=await import('./tokyo.mjs');
  display=await tokyoDisplay(path.join(sourcePath,'tiles','tokyo'),manifest);
  console.log('Tokyo display omitted '+display.omitted.length+' footprints in '+display.replacements.size+' tiles.');
}
await mkdir(output, {recursive:true});
const mime = {
  '.html':'text/html', '.css':'text/css', '.js':'text/javascript', '.mjs':'text/javascript',
  '.json':'application/json', '.webp':'image/webp', '.jpg':'image/jpeg', '.png':'image/png',
  '.svg':'image/svg+xml', '.wasm':'application/wasm', '.woff2':'font/woff2'
};
const errors = [];
async function handle(route) {
  const url = new URL(route.request().url());
  if (url.origin !== base) return route.abort();
  try {
    if (mode === 'nyc' && url.pathname === '/nyc/') {
      return route.fulfill({contentType:'text/html', body:
        '<!doctype html><html lang="en"><title>Midtown preview</title>' +
        '<style>body{margin:0;overflow:hidden}</style>' +
        '<script src="/polygon-clipping.js"></script>' +
        '<script type="module" src="/manhattan.mjs"></script></html>'});
    }
    if (mode === 'nyc' && url.pathname === '/polygon-clipping.js') {
      const file = require.resolve('polygon-clipping/dist/polygon-clipping.umd.min.js');
      return route.fulfill({contentType:'text/javascript',path:file});
    }
    if (mode === 'nyc' && url.pathname === '/manhattan.mjs') {
      return route.fulfill({contentType:'text/javascript',path:path.join(here, 'manhattan.mjs')});
    }
    const [, prefix, ...tail] = decodeURIComponent(url.pathname).split('/');
    const root = roots.get(prefix);
    if (!root) return route.abort();
    const file = await realpath(path.resolve(root,tail.join('/') || 'index.html'));
    const rel = path.relative(root,file);
    if (path.isAbsolute(rel) || rel.startsWith('..')) return route.abort();
    let body = (mode==='tokyo' && tail.length===3 && tail[0]==='tiles' && tail[1]==='tokyo'
      ? display.replacements.get(tail[2]) : null) ?? await readFile(file);
    if (mode === 'nyc-native') {
      if (url.pathname === '/nyc/') {
        body = body.toString().replaceAll(
          'https://cdn.jsdelivr.net/gh/mrdoob/three.js@b3396270682287470d161658ac01084d25e8dba6/',
          '/three/');
      } else if (url.pathname === '/nyc/js/main.js') {
        body = instrumentNewYork(body.toString());
      }
    }
    return route.fulfill({contentType:mime[path.extname(file)] || 'application/octet-stream',body});
  } catch (error) {
    errors.push(url.pathname + ' (' + (error.code ?? error.message) + ')');
    return route.fulfill({status:404,body:'Missing local scene resource.'});
  }
}

const browser = await chromium.launch({
  headless:true,
  executablePath:process.env.FLEET_BROWSER || undefined,
  args:['--enable-gpu','--disable-background-networking','--disable-extensions',
    ...(process.platform === 'win32' ? ['--use-angle=d3d11'] : [])]
});
try {
  const page = await browser.newPage({viewport:catalog.viewport,serviceWorkers:'block'});
  await page.route('**/*',handle);
  page.on('pageerror',err=>errors.push(err.message));
  console.log('Loading ' + city.title + ' from the local scene directory.');
  const query = mode === 'tokyo' ? '?time=13.7&cam=0,0,650,215,37&displayHz=18&radius=' + city.radiusM : '';
  await page.goto(base + '/' + city.id + '/' + query,{waitUntil:'domcontentloaded', timeout:90000});
  if (mode === 'nyc') {
    await page.waitForFunction(()=>typeof window.drawCity === 'function',null,{timeout:90000});
  } else if (mode === 'tokyo') {
    await page.waitForFunction(()=>window.__app?.camera,null,{timeout:120000});
    await page.addStyleTag({content:'body > :not(canvas) {display:none!important}'});
  } else {
    await page.waitForFunction(()=>window.fleetNYC?.frame>5,null,{timeout:240000});
    await page.addStyleTag({content:'body > :not(#canvas-container) {display:none!important}'});
  }

  for (const [index, view] of views.entries()) {
    const angles = describe(view, city.gridNorthDeg);
    let actual;
    if (mode === 'nyc') {
      actual = await page.evaluate(({view, north})=>window.drawCity(view,north),
        {view,north:city.gridNorthDeg});
    } else {
      await page.evaluate(applyView,{city:city.id,view});
      // Tokyo streams imagery after geometry. Allow extra time on the first view.
      const settle = Number(process.env.FLEET_SETTLE_MS ?? (index === 0 ? 20000 : 5000));
      if (!Number.isFinite(settle) || settle < 0) throw new Error('Invalid settling interval.');
      await page.waitForTimeout(settle);
      actual = await page.evaluate(readView,city.id);
    }
    checkCamera({view, actual, viewport:catalog.viewport, mode});
    if (errors.length) throw new Error('Scene loading failed. See the resource report.');
    const bytes = await page.screenshot({type:'jpeg',quality:93,timeout:90000});
    if (errors.length) throw new Error('Scene resources failed during capture.');
    const digest = createHash('sha256').update(bytes).digest('hex');
    const target = path.join(output,view.file);
    const record = {mode,view,actual,angles,viewport:catalog.viewport,sha256:digest};
    if (mode === 'tokyo') record.display = {carriagewayFraction:0.18, omittedBuildings:display.omitted.length};
    await writeFile(target,bytes);
    await writeFile(target + '.json',JSON.stringify(record,null,2) + '\n');
    console.log('Rendered ' + view.file + ' and camera record.');
  }
} finally {
  if (errors.length) console.error('Resource report',errors.slice(0,12));
  await browser.close();
}
