// Abre cada lugar no Google Maps (visão pública) e baixa a imagem do Street View da fachada (miniatura "streetviewpixels"),
// para reconhecer o lugar na rua. Lê os mesmos sinais extras do perfil que fotos.mjs.
// Uso: node fachada.mjs <urls.jsonl> <saida.jsonl> <pasta_img> [par]
import { createRequire } from 'node:module';
import { readFileSync, appendFileSync, existsSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
const require = createRequire(import.meta.url);
let pw; try { pw = require('playwright'); } catch { pw = require(require('node:child_process').execSync('npm root -g').toString().trim() + '/playwright'); }
const [inp, out, imgDir, parS] = process.argv.slice(2);
const par = +(parS || 3);
const rows = readFileSync(inp, 'utf8').trim().split('\n').map(l => JSON.parse(l));
const done = existsSync(out) ? new Set(readFileSync(out, 'utf8').trim().split('\n').filter(Boolean).map(l => JSON.parse(l)).filter(r => !r.erro).map(r => r.url)) : new Set();
const todo = rows.filter(r => !done.has(r.url));
console.error(`fotos: ${todo.length} lugares`);
const b = await pw.chromium.launch();
const id = (u) => createHash('sha1').update(u).digest('hex').slice(0, 12);
let i = 0;
async function one(ctx, page, r) {
  try {
    await page.goto(r.url + '?hl=pt-BR', { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForSelector('h1', { timeout: 15000 }).catch(() => {});
    await page.waitForTimeout(2800);
    const d = await page.evaluate(() => {
      const t = document.body.innerText;
      const hero = [...document.querySelectorAll("img")].map(i => i.src).find(s => s.includes("streetviewpixels")) || "";
      const addrEl = document.querySelector('button[data-item-id="address"]');
      const addr = (addrEl?.getAttribute('aria-label') || addrEl?.innerText || '').replace(/^Endereço:\s*/, '').trim();
      const fotos = (t.match(/(\d[\d.]*)\s+fotos?\b/) || [])[1] || '';
      let resumo = '';
      const k = t.indexOf('Resumo de avaliações');
      if (k >= 0) resumo = t.slice(k, k + 900);
      const citacoes = [...resumo.matchAll(/"([^"\n]{8,220})"?/g)].map(m => m[1].trim()).slice(0, 3);
      // tópicos citados nas avaliações: pares palavra / número depois de "Tudo"
      const topicos = [];
      const kt = t.indexOf('\nTudo\n');
      if (kt >= 0) {
        const ls = t.slice(kt + 6, kt + 400).split('\n').map(s => s.trim()).filter(Boolean);
        for (let j = 0; j + 1 < ls.length; j += 2) {
          if (/^\d+$/.test(ls[j + 1]) && ls[j].length < 40 && !/^\+/.test(ls[j])) topicos.push([ls[j], +ls[j + 1]]); else break;
        }
      }
      const tempos = [...t.matchAll(/\b(\d+|um|uma)\s+(dia|dias|semana|semanas|mês|meses|ano|anos)\s+atrás/g)].map(m => m[0]);
      return {
        h1: document.querySelector('h1')?.innerText || '', hero, endereco_completo: addr, fotos,
        citacoes, topicos, tempos,
        respostas_dono: (t.match(/Resposta do proprietário/g) || []).length,
        falta_telefone: /Adicionar número de telefone/i.test(t), falta_site: /Adicionar website/i.test(t), falta_horario: /Adicionar horário/i.test(t),
        status: (t.match(/\n((?:Aberto|Fechado|Fecha|Abre)[^\n]{0,60})\n/) || [])[1] || '',
      };
    });
    let img = '';
    if (d.hero) {
      let u = d.hero;
      if (/googleusercontent/.test(u)) u = u.replace(/=w\d+-h\d+[^/]*$/, '=w960-h720-k-no');
      else if (/streetviewpixels/.test(u)) u = u.replace(/([?&])w=\d+/, '$1w=800').replace(/([?&])h=\d+/, '$1h=450');
      const resp = await ctx.request.get(u, { timeout: 30000 }).catch(() => null);
      if (resp && resp.ok()) {
        const ct = resp.headers()['content-type'] || '';
        const ext = ct.includes('png') ? 'png' : ct.includes('webp') ? 'webp' : 'jpg';
        img = `${imgDir}/${id(r.url)}.${ext}`;
        writeFileSync(img, await resp.body());
      } else {
        // em 4/12/2026 as fotos novas (lh3.../grass-cs/...) recusavam o download pelo contexto do navegador; o curl baixa
        const dst = `${imgDir}/${id(r.url)}.jpg`;
        try { execFileSync('curl', ['-sfL', '-m', '40', '-A', 'Mozilla/5.0 (X11; Linux x86_64) Chrome/130.0.0.0 Safari/537.36', '-o', dst, u]); img = dst; } catch {}
      }
    }
    return { ...r, ...d, img };
  } catch (e) { return { ...r, erro: e.message.split('\n')[0] }; }
}
const novo = () => b.newContext({ locale: 'pt-BR', timezoneId: 'America/Sao_Paulo', viewport: { width: 1366, height: 900 },
  userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36' });
await Promise.all(Array.from({ length: par }, async () => {
  // o Maps acumula memória na mesma aba: contexto novo a cada 20 lugares e depois de falha (com uma nova tentativa)
  let ctx = await novo(), page = await ctx.newPage(), usados = 0;
  const renova = async () => { await ctx.close().catch(() => {}); ctx = await novo(); page = await ctx.newPage(); usados = 0; };
  while (i < todo.length) {
    const r = todo[i++];
    if (usados >= 20) await renova();
    let d = await one(ctx, page, r); usados++;
    if (d.erro) { await renova(); d = await one(ctx, page, r); usados++; }
    appendFileSync(out, JSON.stringify(d) + '\n');
    if (i % 10 === 0) console.error(`  ${i}/${todo.length}`);
  }
  await ctx.close();
}));
await b.close();
console.error('fim');
