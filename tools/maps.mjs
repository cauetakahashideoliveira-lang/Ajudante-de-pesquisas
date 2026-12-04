#!/usr/bin/env node
// Coleta resultados do Google Maps (visão pública, sem login) para pesquisa de comércio local.
// Uso:
//   node tools/maps.mjs --out arq.jsonl [--at lat,lng,zoom] [--max 120] "consulta 1" "consulta 2" ...
//   node tools/maps.mjs --details entrada.jsonl --out saida.jsonl [--par 3]
// Lista: nome, link, lat/lng, nota, nº de avaliações, categoria, endereço, situação/horário, botões do cartão.
// Detalhes (abre cada lugar): site, telefone, horários da semana, se o perfil não foi reivindicado.
import { createRequire } from 'node:module';
import { readFileSync, appendFileSync, existsSync } from 'node:fs';
const require = createRequire(import.meta.url);
let pw;
try { pw = require('playwright'); }
catch { pw = require(require('node:child_process').execSync('npm root -g').toString().trim() + '/playwright'); }

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); if (i < 0) return d; const v = args[i + 1]; args.splice(i, 2); return v; };
const out = opt('--out'); const at = opt('--at'); const max = +opt('--max', 120);
const details = opt('--details'); const par = +opt('--par', 3);
if (!out) { console.error('uso: ver cabeçalho do arquivo'); process.exit(2); }

const browser = await pw.chromium.launch();
const newCtx = () => browser.newContext({
  locale: 'pt-BR', timezoneId: 'America/Sao_Paulo', viewport: { width: 1366, height: 900 },
  userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
});
const write = (o) => appendFileSync(out, JSON.stringify(o) + '\n');

async function listQuery(page, q) {
  const url = `https://www.google.com/maps/search/${encodeURIComponent(q)}${at ? '/@' + at + 'z' : ''}?hl=pt-BR`;
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(5000);
  const feed = page.locator('div[role=feed]');
  if (!(await feed.count())) { console.error(`[${q}] sem lista (lugar único ou bloqueio): ${page.url()}`); return 0; }
  let last = -1, stable = 0;
  for (let i = 0; i < 60; i++) {
    await feed.evaluate(el => el.scrollBy(0, 4000)).catch(() => {});
    await page.waitForTimeout(1300);
    const n = await page.locator('div[role=feed] div[role=article]').count();
    const end = await page.getByText(/chegou ao final da lista/i).count();
    if (end || n >= max) break;
    // ~10 s sem crescer = fim da lista (com 4 tentativas, várias buscas paravam em ~34 resultados)
    if (n === last) { if (++stable >= 8) break; } else stable = 0;
    last = n;
  }
  const rows = await page.evaluate(() => [...document.querySelectorAll('div[role=feed] div[role=article]')].map(card => {
    const a = card.querySelector('a.hfpxzc');
    const href = a?.href || '';
    const m = href.match(/!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)/);
    const rate = card.querySelector('span[role=img][aria-label*="estrela"]')?.getAttribute('aria-label') || '';
    const rm = rate.match(/([\d,]+) estrelas? ([\d.]+) coment/);
    const lines = [...card.querySelectorAll('.W4Efsd > .W4Efsd')].map(d => d.innerText.replace(/\s+/g, ' ').trim());
    const info = (lines[0] || '').split(' · ').map(s => s.trim()).filter(Boolean);
    const buttons = [...card.querySelectorAll('a, button')].map(b => (b.getAttribute('aria-label') || b.innerText || '').trim())
      .filter(t => t && t !== a?.getAttribute('aria-label'));
    return {
      nome: a?.getAttribute('aria-label') || '', url: href.split('?')[0],
      lat: m ? +m[1] : null, lng: m ? +m[2] : null,
      nota: rm ? +rm[1].replace(',', '.') : null, avaliacoes: rm ? +rm[2].replace(/\./g, '') : 0,
      categoria: info[0] || '', endereco: info[info.length - 1] || '', situacao: lines[1] || '',
      botoes: [...new Set(buttons)].slice(0, 6),
    };
  }));
  for (const r of rows) write({ consulta: q, ...r });
  console.error(`[${q}] ${rows.length} resultados`);
  return rows.length;
}

async function placeDetails(page, r) {
  try {
    await page.goto(r.url + '?hl=pt-BR', { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForSelector('h1', { timeout: 15000 }).catch(() => {});
    await page.waitForTimeout(2500);
    const d = await page.evaluate(() => {
      const q = (s) => document.querySelector(s);
      const site = q('a[data-item-id="authority"]')?.href || '';
      const tel = (q('button[data-item-id^="phone:tel:"]')?.getAttribute('data-item-id') || '').replace('phone:tel:', '');
      const hoursEl = [...document.querySelectorAll('table.eK4R0e tr')].map(tr => tr.innerText.replace(/\s+/g, ' ').trim()).join('; ');
      const body = document.body.innerText;
      return {
        site, telefone: tel, horarios: hoursEl.replace(/\. Ocultar.*$/, ''),
        nao_reivindicado: /Reivindicar esta empresa/i.test(body),
        social: [...document.querySelectorAll('a[href*="instagram.com"], a[href*="facebook.com"]')].map(a => a.href).slice(0, 3),
      };
    });
    return { ...r, ...d };
  } catch (e) { return { ...r, erro: e.message.split('\n')[0] }; }
}

if (details) {
  const rows = readFileSync(details, 'utf8').trim().split('\n').map(l => JSON.parse(l));
  // retomada: pula só os lugares já lidos sem erro (os que deram erro são tentados de novo)
  const done = existsSync(out) ? new Set(readFileSync(out, 'utf8').trim().split('\n').filter(Boolean).map(l => JSON.parse(l))
    .filter(r => !r.erro).map(r => r.url)) : new Set();
  const todo = rows.filter(r => !done.has(r.url));
  console.error(`detalhes: ${todo.length} lugares`);
  let i = 0;
  await Promise.all(Array.from({ length: par }, async () => {
    // o Maps acumula memória na mesma aba (passa de 2 GB e o sistema mata o navegador):
    // abre um contexto novo a cada 25 lugares e depois de qualquer falha, e tenta de novo uma vez
    let ctx = await newCtx(), page = await ctx.newPage(), usados = 0;
    const renova = async () => { await ctx.close().catch(() => {}); ctx = await newCtx(); page = await ctx.newPage(); usados = 0; };
    while (i < todo.length) {
      const r = todo[i++];
      if (usados >= 25) await renova();
      let d = await placeDetails(page, r); usados++;
      if (d.erro) { await renova(); d = await placeDetails(page, r); usados++; }
      write(d);
      if (i % 20 === 0) console.error(`  ${i}/${todo.length}`);
    }
    await ctx.close();
  }));
} else {
  const ctx = await newCtx(); const page = await ctx.newPage();
  for (const q of args) { try { await listQuery(page, q); } catch (e) { console.error(`[${q}] ERRO ${e.message.split('\n')[0]}`); } }
}
await browser.close();
