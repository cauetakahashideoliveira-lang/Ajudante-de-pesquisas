// node render.mjs measure <medir.html> <alturas.json> [shot.png]
// node render.mjs pdf <guia.html> <saida.pdf>
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const require = createRequire(import.meta.url);
let pw; try { pw = require('playwright'); } catch { pw = require(require('node:child_process').execSync('npm root -g').toString().trim() + '/playwright'); }
const [modo, inp, out, shot] = process.argv.slice(2);
const b = await pw.chromium.launch();
const page = await b.newPage({ viewport: { width: 900, height: 1200 }, deviceScaleFactor: 1 });
await page.goto(pathToFileURL(inp).href, { waitUntil: 'networkidle' });
await page.evaluate(() => document.fonts.ready);
if (modo === 'measure') {
  const alt = await page.evaluate(() => {
    const mm = 96 / 25.4; const r = {};
    document.querySelectorAll('[data-id]').forEach(el => { r[el.dataset.id] = +(el.getBoundingClientRect().height / mm).toFixed(1); });
    return r;
  });
  writeFileSync(out, JSON.stringify(alt, null, 1));
  if (shot) await page.screenshot({ path: shot, fullPage: true });
  console.log(Object.keys(alt).length, 'medidas');
} else {
  await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
  console.log('pdf ok');
}
await b.close();
