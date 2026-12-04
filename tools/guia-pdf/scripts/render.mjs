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
  // avisa quando o conteúdo passa da área útil da página (vertical ou horizontal)
  const sobra = await page.evaluate(() => {
    const mm = 96 / 25.4; const r = [];
    document.querySelectorAll('section.page').forEach((pg, i) => {
      const inn = pg.querySelector('.inner'); if (!inn) return;
      const lim = inn.getBoundingClientRect();
      let fundo = lim.top, dir = lim.left;
      inn.querySelectorAll('*').forEach(el => { if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') return; const b = el.getBoundingClientRect(); if (b.height) { fundo = Math.max(fundo, b.bottom); dir = Math.max(dir, b.right); } });
      const v = (fundo - lim.bottom) / mm, h = (dir - lim.right) / mm;
      if (v > 0.5 || h > 0.5) r.push(`p.${i + 1}: ${v > 0.5 ? 'passa ' + v.toFixed(1) + ' mm embaixo ' : ''}${h > 0.5 ? 'passa ' + h.toFixed(1) + ' mm à direita' : ''}`);
    });
    return r;
  });
  if (sobra.length) console.log('ATENÇÃO, conteúdo fora da página:\n  ' + sobra.join('\n  '));
  await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
  console.log('pdf ok');
}
await b.close();
