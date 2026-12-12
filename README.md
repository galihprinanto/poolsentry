# PoolSentry

Agen due-diligence untuk **pool Solana baru** — memberi verdict **GO / CAUTION / BLOCK**
berbasis data **CoinGecko Onchain API** (data GeckoTerminal). Dibuat untuk
**Long Tail Hackathon** (CoinGecko x Superteam), track **AI Agents**.

> PoolSentry is a read-only onchain due-diligence agent for new and trending
> Solana liquidity pools. It scouts pools, builds a per-factor risk memo, and
> logs every decision. **No trading, no funds, no wallet signing.**

## Demo

Video demo (≤3 menit): `docs/poolsentry-demo.mp4` di repo ini
(tautan publik menyusul saat submission).

![Pool list with verdicts, filter counts and liquidity sort — live CoinGecko Pro data](docs/screenshots/pools.png)

![Due-diligence memo: holder & security fields with honest labels](docs/screenshots/memo.png)

![Append-only decision log](docs/screenshots/decision-log.png)

Screenshots taken from the live UI on 2026-12-12 with CoinGecko Pro data
(source badge visible in each frame).

---

## ⚠️ DEMO DATA WARNING

Bila **tidak ada** `COINGECKO_API_KEY` di environment, PoolSentry otomatis
berjalan dalam **mode demo** dan menyajikan **data contoh lokal**.
Data contoh **SELALU** diberi label **DEMO DATA** — di banner web UI
(pita merah mencolok di atas halaman), di output CLI, di badge sumber
tiap endpoint JSON, dan di tabel decision log.

> Data contoh **tidak pernah** disajikan sebagai data live. Ini aturan
> utama agar tidak ada fabrikasi. Saat mode live, label demo tidak muncul
> dan data berasal langsung dari API live.

Untuk menyetel mode:

```bash
# Live mode via CoinGecko Pro (key asli dari .env / env)
export COINGECKO_API_KEY=***

# Paksa demo mode meskipun ada key (untuk testing/demonstrasi)
export POOLSENTRY_DEMO=1
```

---

## How to Run

### 1. Unit tests

```bash
cd ~/workspace/long-tail/poolsentry
python3 -m unittest discover -s tests -p "test_*.py" -v
```

Semua test bersifat **offline & pure** (tanpa API call) — scoring engine
diuji dengan metrik sintetis.

### 2. Web UI (lokal)

```bash
cd ~/workspace/long-tail/poolsentry
python3 -m poolsentry.web
# lalu buka http://127.0.0.1:8417
```

Fitur UI:
- **Daftar pool terpantau** (nama, likuiditas USD, volume 24h, umur pool,
  Δ harga 24h, skor, verdict berwarna GO=green / CAUTION=yellow / BLOCK=red).
- **Detail memo per pool** (klik baris): breakdown alasan per faktor dengan
  angka + label sumber; keamanan token (mint/freeze authority, GT score,
  konsentrasi top-10 holder); flag red.
- **Decision log** (append-only, JSONL lokal).
- Atribusi **"Data by CoinGecko"** di footer.
- Banner **DEMO DATA** mencolok bila mode demo aktif.
- Badge **source pill** di toolbar: "CoinGecko Pro API (live)" / "GeckoTerminal public API (live)" / "DEMO DATA".
- **Filter verdict** All / GO / CAUTION / BLOCK dengan jumlah pool per verdict
  (client-side), dan **sort** dengan klik header Liquidity / Volume 24h /
  Age / Score (klik lagi untuk membalik arah; panah menunjukkan arah aktif).
- **Deep-link** untuk demo: `?source=trending|new`, `?filter=GO|CAUTION|BLOCK`,
  `?sort=liquidity|volume|age|score`, `?memo=<pool address>` (memo langsung
  terbuka). Contoh: `http://127.0.0.1:8417/?source=new&filter=BLOCK&sort=score`
- Memo menampilkan holder/security apa adanya dari sumber (mint/freeze
  authority, GT score, top-10 holders %, jumlah holder, developer holding,
  honeypot check); field yang tidak disediakan sumber dilabeli
  **"not provided by source"** — tidak pernah dikarang.

### 3. CLI

```bash
cd ~/workspace/long-tail/poolsentry

# Scout trending pool + verdict
python3 -m poolsentry.cli scout --source trending

# Scout new pool
python3 -m poolsentry.cli scout --source new

# Detail memo untuk pool tertentu
python3 -m poolsentry.cli memo <POOL_ADDRESS>
#   (mode demo: coba  DEMO_pool_So1111...DEMO3 )

# Tampilkan decision log
python3 -m poolsentry.cli log --limit 10
```

CLI menampilkan banner mode (termasuk `[!] MODE: DEMO (Using Mock Data)`)
dan label sumber `CoinGecko Pro API (live)` / `GeckoTerminal public API (live)` / `DEMO DATA` di tiap output.

### 4. Menyiapkan key (opsional)

```bash
cp .env.example .env
# isi COINGECKO_API_KEY di .env, lalu:
export $(grep -v '^#' .env | xargs)   # atau sumber manual
```

`COINGECKO_API_KEY` dibaca langsung dari environment; **tidak pernah**
disimpan di kode, commit, atau dikirim keluar. `.env` masuk `.gitignore`.

Key Analyst disimpan **hanya** di `~/.coingecko/analyst-key` (mode 600).
Untuk uji:
```bash
export COINGECKO_API_KEY="$(cat ~/.coingecko/analyst-key)"
```

---

## Arsitektur Adapter Sumber Data (Urutan Prioritas)

```
1. CoinGecko Pro/Analyst API (live)  ← utama jika COINGECKO_API_KEY ada
         ↓ fallback (401, 429, network error, atau key tidak diset)
2. GeckoTerminal public API (live)   ← cadangan tanpa key (produk CoinGecko)
         ↓ fallback (error atau tidak tersedia)
3. DEMO DATA (lokal, berlabel)       ← hanya untuk test offline / gagal total
```

**Label kejujuran (wajib, fabrikasi = gugur):**
- UI, CLI, decision log, API JSON, README melabeli sumber apa adanya:
  - `"CoinGecko Pro API (live)"`
  - `"GeckoTerminal public API (live)"`
  - `"DEMO DATA"`
- Jangan mengaku data GeckoTerminal sebagai CoinGecko Pro; jangan mengaku demo sebagai live.

Struktur:

```
poolsentry/
├── poolsentry/
│   ├── __init__.py
│   ├── config.py              # Konfigurasi: base URL, header, threshold & bobot skor
│   ├── client.py              # Adapter: CoinGeckoClient + GeckoTerminalClient + PoolSentryClient
│   ├── scoring.py             # Rules engine murni (tanpa I/O): skor 0-100 + verdict
│   ├── cli.py                 # CLI: scout / memo / log
│   ├── web.py                 # Server web stdlib (http.server) + endpoint JSON /api/*
│   └── web/static/
│       └── index.html         # Dashboard single-file (vanilla JS, fetch /api)
├── tests/
│   └── test_scoring.py
├── logs/                      # decision log JSONL (git-ignored)
├── out/                       # output scratch (git-ignored)
├── docs/                      # plan.md + endpoints.md (stage 1)
├── .env.example
├── .gitignore
└── README.md
```

**Stack: Python 3 + `requests`** — HTTP via `requests` (robust streaming,
gzip handling, connection reuse), `json`, `argparse`, `dataclasses`,
`datetime`, `http.server`. Minimal dependency (`requests>=2.31.0` in
`requirements.txt`), no `node_modules`: mudah di-deploy, deterministik,
dan audit-friendly.

Alur data:
`PoolSentryClient` → `ApiResponse(data, source="live_pro"|"live_geckoterminal"|"demo", error)` →
`scoring.evaluate(pool, token_info)` → `ScoreResult(score, verdict, flags,
breakdown, reasons)` → log JSONL + (UI/CLI) render.

---

## How CoinGecko API is used

Semua akses via **CoinGecko Pro Onchain API** — basis
`https://pro-api.coingecko.com/api/v3` (atau
`https://api.coingecko.com/api/v3` untuk plan Demo), header
`x-cg-pro-api-key` (lihat `docs/endpoints.md` untuk daftar terverifikasi
+ sumber).

| Keperluan | Endpoint |
|-----------|----------|
| Trending pools Solana | `GET /onchain/networks/solana/trending_pools` |
| New pools Solana | `GET /onchain/networks/solana/new_pools` |
| Detail pool | `GET /onchain/networks/solana/pools/{address}` |
| Metadata & security pool/token | `GET /onchain/networks/solana/pools/{pool_address}/info` |
| Info token tunggal | `GET /onchain/networks/solana/tokens/{address}/info` |
| Top holders (Analyst+) | `GET /onchain/networks/solana/tokens/{address}/top_holders` |

Semua request adalah **GET read-only** — tidak ada endpoint tulis, tidak
ada webhook, tidak ada order. Client memakai retry + backoff sederhana
(demam 429) dan tidak pernah memblokir lebih dari beberapa detik.
Tren "Data by CoinGecko" dicantumkan di UI footer, CLI, dan JSON API
(`"data_by": "CoinGecko Pro API (live)"` / `"GeckoTerminal public API (live)"` / `"DEMO DATA"`).

---

## How GeckoTerminal API is used (fallback)

GeckoTerminal (produk CoinGecko) menyediakan **public API tanpa key** di
`https://api.geckoterminal.com/api/v2` — digunakan sebagai cadangan
bila CoinGecko Pro key tidak tersedia atau error.

| Keperluan | Endpoint |
|-----------|----------|
| Trending pools Solana | `GET /networks/solana/trending_pools` |
| New pools Solana | `GET /networks/solana/new_pools` |
| Detail pool | `GET /networks/solana/pools/{address}` |
| Info token | `GET /networks/solana/tokens/{address}` |

Dokumentasi publik: https://docs.geckoterminal.com/ (endpoint terverifikasi
dan dicatat di `docs/endpoints.md`).

---

## How Solana is used

PoolSentry memakai data onchain Solana **via agregasi CoinGecko/GeckoTerminal**,
bukan node Solana langsung (tanpa RPC, tanpa program, tanpa koneksi
ke validator):

- **Network ID**: endpoint memakai `solana` (GeckoTerminal Network ID).
- **Pool address**: string base-58 Solana dari response `address`.
- **Token address** (base token): dipakai untuk query token info & top holders.
- Faktor risiko spesifik Solana yang dinilai:
  - **Mint authority** — bila masih aktif, supply bisa di-inflate (rug vector).
  - **Freeze authority** — bila aktif, transfer holder bisa dibekukan (honeypot vector).
  - **Konsentrasi top holder** — 1 wallet dominan = dump risk.
  - **Umur pool & likuiditas** — pool baru tipis gampang dimanipulasi.

Tidak ada interaksi langsung dengan chain: tidak ada `solana` CLI,
tidak ada wallet, tidak ada signing, tidak ada transaksi.

---

## Aturan Scoring (GO / CAUTION / BLOCK)

`scoring.py` adalah **pure function** (tanpa I/O), mudah di-test offline.
Skor risiko 0–100 (makin besar makin berisiko).

### Hard red-flags → langsung BLOCK

| Flag | Kriteria |
|------|----------|
| Mint authority aktif | `mint_authority != "no"` |
| Freeze authority aktif | `freeze_authority != "no"` |
| Likuiditas mati | reserves < $500 USD |
| Konsentrasi holder ekstrem | top-10 non-LP > 60% |

### Skor tertimbang (bobot total 100)

| Faktor | Bobot | Penalti tinggi bila |
|--------|-------|---------------------|
| Likuiditas (reserves USD) | 25 | < $1k |
| Umur pool | 15 | < 1 jam |
| Rasio volume/likuiditas 24h | 15 | > 200% |
| Volatilitas (Δ harga 24h) | 10 | > 50% |
| Rasio FDV / market cap | 10 | > 20x |
| Ketimpangan buy vs sell | 10 | buy < 20% atau > 80% |
| GT score (GeckoTerminal) | 10 | < 40 |
| Kelengkapan metadata | 5 | tanpa Twitter & tanpa website |

### Ambang verdict

| Verdict | Skor |
|---------|------|
| **GO** | 0 – 33 |
| **CAUTION** | 34 – 69 |
| **BLOCK** | 70 – 100 **atau** ada red-flag |

Setiap faktor memberi `breakdown` bernilai (untuk UI) + `reasons` teks
ringkas (untuk CLI & decision log).

---

## Decision Log

Append-only JSONL di `logs/decisions.jsonl` (masuk `.gitignore`). Setiap
baris: `timestamp` (ISO UTC), `pool_id`, `pool_name`, `score`, `verdict`,
`reasons` (ringkas), `source` (`live_pro`|`live_geckoterminal`|`demo`). Tidak pernah ditulis ulang
atau dihapus — hanya ditambahkan.

---

## Pagar (Guardrails)

- **Tanpa trading / dana / wallet signing** — hanya GET data publik.
- **Tidak ada API key palsu** yang disajikan sebagai asli; bila key tidak
  ada, sistem beralih ke demo data berlabel, bukan mengarang key.
- **Data contoh selalu berlabel DEMO DATA** di UI, CLI, JSON, dan log.
- Git lokal saja — tidak push, tidak repo remote.
- `.env`, `__pycache__/`, `node_modules/`, dan file log tidak masuk commit.

---

## Status

- [x] Stage 1 — rencana + riset endpoint (`docs/`)
- [x] Stage 2 — scaffold: client, scoring, CLI, web UI, decision log, tests, README
- [x] Stage 3 — adapter CoinGecko Pro → GeckoTerminal → DEMO DATA + label kejujuran
- [x] Fase 2 — polish UI (filter verdict + sort + label holder/security jujur),
  screenshot live, video demo, 22/22 unit test hijau
- [ ] Stage 4 — lapis agen LLM (narasi due-diligence di atas evidence bundle)
- [ ] Stage 5 — polish demo (ringkasan, grafik, export, video)