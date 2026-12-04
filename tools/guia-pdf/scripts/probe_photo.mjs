import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let pw; try { pw = require('playwright'); } catch { pw = require(require('node:child_process').execSync('npm root -g').toString().trim() + '/playwright'); }
const url = process.argv[2];
const b = await pw.chromium.launch();
const ctx = await b.newContext({ locale: 'pt-BR', timezoneId: 'America/Sao_Paulo', viewport: { width: 1366, height: 900 },
  userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36' });
const p = await ctx.newPage();
await p.goto(url + '?hl=pt-BR', { waitUntil: 'domcontentloaded', timeout: 60000 });
await p.waitForSelector('h1', { timeout: 15000 }).catch(() => {});
await p.waitForTimeout(3000);
const r = await p.evaluate(() => {
  const imgs = [...document.querySelectorAll('img')].map(i => ({ src: i.src.slice(0, 160), w: i.naturalWidth, h: i.naturalHeight, alt: i.alt, inHero: !!i.closest('button[jsaction*="hero"]') }));
  const hero = document.querySelector('button[jsaction*="heroHeaderImage"] img, button[jsaction*="hero"] img');
  const txt = document.body.innerText;
  return { hero: hero?.src, imgs: imgs.filter(i => i.w > 60), about: txt.slice(0, 1500) };
});
console.log(JSON.stringify(r, null, 1));
await p.screenshot({ path: process.argv[3] || 'probe.png' });
await b.close();
