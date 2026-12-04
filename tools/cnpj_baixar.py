#!/usr/bin/env python3
"""Baixa arquivos da base aberta de CNPJ (Receita) em pedaços paralelos com Range.
Uso: python3 tools/cnpj_baixar.py <pasta_destino> <mes AAAA-MM> arquivo1.zip arquivo2.zip ...
"""
import base64, os, sys, time, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://arquivos.receitafederal.gov.br/public.php/webdav/"
AUTH = "Basic " + base64.b64encode(b"YggdBLfdninEJX9:").decode()
CHUNK = 16 * 1024 * 1024
WORKERS = 12

dest, month, names = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(dest, exist_ok=True)
lock = threading.Lock()
done_bytes = 0


def size_of(url):
    req = urllib.request.Request(url, method="HEAD", headers={"Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def fetch(job):
    global done_bytes
    url, path, start, end, marker = job
    if os.path.exists(marker):
        return
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"Authorization": AUTH, "Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if len(data) != end - start + 1:
                raise IOError(f"curto {len(data)}")
            fd = os.open(path, os.O_WRONLY)
            os.pwrite(fd, data, start)
            os.close(fd)
            open(marker, "w").close()
            with lock:
                done_bytes += len(data)
            return
        except Exception as e:  # noqa: BLE001
            time.sleep(3 * (attempt + 1))
    print(f"FALHOU {path} {start}-{end}", flush=True)


jobs, total = [], 0
for n in names:
    url = BASE + month + "/" + n
    sz = size_of(url)
    total += sz
    path = os.path.join(dest, n)
    if not os.path.exists(path) or os.path.getsize(path) != sz:
        with open(path, "wb") as f:
            f.truncate(sz)
    mdir = path + ".parts"
    os.makedirs(mdir, exist_ok=True)
    for s in range(0, sz, CHUNK):
        e = min(s + CHUNK, sz) - 1
        jobs.append((url, path, s, e, os.path.join(mdir, f"{s}")))

print(f"total {total/1e6:.0f} MB em {len(jobs)} pedaços", flush=True)
t0 = time.time()


def report():
    while True:
        time.sleep(30)
        el = time.time() - t0
        print(f"{done_bytes/1e6:.0f} MB em {el:.0f}s ({done_bytes/1e6/el:.1f} MB/s)", flush=True)


threading.Thread(target=report, daemon=True).start()
with ThreadPoolExecutor(WORKERS) as ex:
    list(ex.map(fetch, jobs))
missing = [j for j in jobs if not os.path.exists(j[4])]
print("FIM", "faltando", len(missing), flush=True)
