# PoolSentry — Rencana (Stage 1)

> Agen due-diligence pool Solana baru untuk Long Tail Hackathon
> (CoinGecko x Superteam), track **AI Agents**.
> Stage 1 = rencana + riset endpoint. **Belum ada kode aplikasi.**

---

## 1. Ringkasan produk

PoolSentry menerima sebuah **pool Solana baru** (atau daftar trending/new pool)
dan menghasilkan verdict **GO / CAUTION / BLOCK** + laporan due-diligence
bahasa manusia. Semua datanya berasal dari **CoinGecko Onchain API**
(data GeckoTerminal) — bukan dari sumber pihak ketiga yang tidak bisa
diatribusikan.

Desain inti = **dua lapis**:

1. **Rules engine deterministik** (`scoring.py`) — menghitung risk score +
   flag yang *reproducible* dan *testable* (bisa diuji offline, tanpa API).
2. **Agen LLM** (`agent.py`, stage 2+) — membaca *evidence bundle* (fakta mentah
   + flag hasil rules engine) lalu mengonfirmasi/menyesuaikan verdict +
   menulis narasi due-diligence + confidence. LLM boleh memberi nuansa
   (mis. "top holder itu LP yang di-lock"), tapi **tidak boleh mengarang angka**;
   semua angka harus sudah ada di evidence bundle.

Lapis rules engine menjamin output tetap masuk akal bahkan saat LLM gagal /
offline — penting untuk demo hackathon yang harus selalu jalan.

## 2. Stack pilihan & alasan

**Pilihan: Python 3 — stdlib only (tanpa dependensi).**

Alasan:
- **Nol dependensi.** `urllib.request` (HTTP), `json`, `argparse`,
  `dataclasses`, `datetime`, `concurrent.futures` semua bawaan. Tidak perlu
  `pip install`, tidak ada `node_modules`, tidak ada drift versi — penting
  untuk demo yang harus jalan di mesin mana pun.
- **Data-JSON-first.** Seluruh pipeline = ambil JSON → normalize → skor →
  format laporan. Ini bentuk alami Python; rules engine jadi kode lurus yang
  mudah di-`unittest`.
- **Struktur modul yang bersih** mudah dibuat (lihat §3).
- **Kompatibel dengan track AI Agents.** Lapis LLM (stage 2+) bisa memanggil
  model via HTTP (stdlib `urllib`) atau via SDK bila nanti diizinkan — tidak
  mengubah lapisan bawah.

> Node (stdlib `fetch`) juga layak, tapi untuk aturan skor + format laporan
> yang banyak, Python lebih cepat ditulis dan lebih mudah diuji. Karena
> pagarnya "tanpa dependensi berat", kedua opsi setara; Python dipilih untuk
> ergonomi data-processing.

## 3. Struktur file (target akhir, mulai terisi di stage 2)

```
poolsentry/
├── docs/
│   ├── plan.md            # file ini
│   └── endpoints.md       # tabel endpoint terverifikasi + TODO-verify
├── poolsentry/
│   ├── __init__.py
│   ├── config.py          # base URL, header API key, konstanta, threshold skor
│   ├── client.py          # client HTTP tipis (urllib) + retry + rate-limit guard
│   ├── fetchers.py        # fetch + normalize per endpoint:
│   │                      #   list_pools, pool_detail, pool_token_info,
│   │                      #   token_info, top_holders
│   ├── scoring.py         # rules engine deterministik → risk score, flags, verdict
│   ├── agent.py           # lapisan LLM (stage 2+): review evidence → narasi+verdict
│   ├── report.py          # format evidence bundle + verdict → laporan markdown
│   └── cli.py             # entrypoint argparse:
│                          #   poolsentry scan --network solana [--source trending|new]
│                          #   poolsentry check <pool_address>
├── tests/
│   └── test_scoring.py    # unittest stdlib untuk aturan skor (offline, tanpa API)
├── .env.example           # template (placeholder saja, bukan key asli)
├── .gitignore
└── README.md
```

Stage 1 hanya memuat: `docs/`, `.gitignore`, `.env.example`, `README.md`.
Modul `poolsentry/` dibuat di stage 2.

## 4. Cara scoring GO / CAUTION / BLOCK bekerja

Input = *evidence bundle* per pool, dikumpulkan dari endpoint (lihat
`endpoints.md`). Setiap faktor dipetakan ke sumber datanya.

### 4.1 Hard red-flags → **BLOCK otomatis** (tidak bisa di-offset oleh likuiditas)

| # | Flag | Sumber data | Logika |
|---|------|-------------|--------|
| R1 | Honeypot / tidak bisa jual | `include_gt_community_data` (suspicious reports) + `transactions` (sells=0 sementara buys>0) | community reports / sinyal sell-membeku |
| R2 | Mint authority aktif | `mint_authority` ≠ `no`/null (pool/token info) | supply bisa di-inflasi |
| R3 | Freeze authority aktif | `freeze_authority` ≠ `no`/null | holder bisa dibekukan (vektor rug) |
| R4 | Konsentrasi holder ekstrem | `top_holders` (Analyst+) / distribusi `holders` | 1 holder non-LP > 20–30% **atau** top-10 > 60–70% |
| R5 | Likuiditas hampir mati | `reserves`/likuiditas pool detail | reserves < ~$500 USD (tidak bisa ditrading slippage wajar) |
| R6 | Quote token tak dikenal + likuiditas rendah | `quote_token` metadata + reserves | bukan SOL/USDC/USDT/wSOL dan likuiditas kecil |

> Catatan: R4 memakai `top_holders` yang butuh **Analyst+**. Kalau tidak
> tersedia, fallback ke distribusi `holders` yang ada di token/pool info
> (tandai kualitas data lebih rendah). Lihat TODO-verify.

### 4.2 Risk score tertimbang (0–100, makin besar makin berisiko)

| Faktor | Sumber field | Bobot | Penalti tinggi bila |
|--------|--------------|-------|--------------------|
| Likuiditas (reserves USD) | pool detail `reserves` | 25 | < $1k; sedang $1k–$10k; sehat > $10k |
| Umur pool | `pool_created_at` | 15 | < 1 jam; sedang 1–24 jam; aman > 24 jam |
| Rasio volume vs likuiditas | `volume_usd` / reserves | 15 | volume sangat besar dibanding pool tipis (gampang dump) |
| Volatilitas | `price_change_percentage.h24` | 10 | |Δ| > 50% |
| Rasio FDV vs market cap | `fdv_usd` / `market_cap_usd` | 10 | FDV >> MC (potensi unlock besar) |
| Ketimpangan trade | `transactions` buys vs sells | 10 | sells >> buys (dump) atau buys >> sells (pump) |
| GT score | `gt_score` (info) | 10 | skor rendah |
| Metadata hilang | socials/websites/ticker absen | 5 | tidak ada identitas token |

**Verdict baseline:**
- Risk score **< 34** → **GO**
- **34–69** → **CAUTION**
- **≥ 70** → **BLOCK**
- **Adanya 1 red-flag R1–R6 → BLOCK** apapun skornya.

### 4.3 Lapis agen (stage 2+)
`agent.py` menerima evidence bundle (semua angka + skor + flag) dan
menghasilkan:
- konfirmasi/override verdict + alasan singkat,
- narasi due-diligence (bahasa Inggris untuk demo, bisa bilingual),
- tingkat confidence (tinggi/sedang/rendah) + catatan data yang hilang.

Aturan aman agen: **tidak pernah** membuat angka baru; hanya menafsirkan
yang sudah ada di bundle. Ini menjaga output tetap dapat ditelusuri.

## 5. Keamanan & pagar (mengikuti brief)

- **Tanpa trading, tanpa dana, tanpa wallet signing.** PoolSentry hanya
  *membaca* data publik CoinGecko — tidak ada transaksi, transfer, atau
  tanda tangan wallet. Tidak ada library wallet di stack ini.
- **API key asli** disimpan di `.env` (git-ignored). Stage 1 **belum punya
  key**; `.env.example` hanya berisi placeholder kosong. Tidak ada key palsu
  yang disajikan sebagai asli.
- **Tanpa remote.** `git init` lokal saja; tidak push, tidak buat repo remote.
- Rate-limit guard + retry di `client.py` agar tidak membanjiri API.
- Output = laporan teks/markdown, disimpan lokal (`out/`, git-ignored),
  bukan dikirim ke mana-mana.

## 6. Rangkuman stage & definisi selesai (Stage 1)

Stage 1 selesai bila:
- [x] rencana stack + struktur + model skor tertulis (file ini)
- [x] endpoint CoinGecko Onchain API diverifikasi dari docs.coingecko.com
      (tabel + sumber URL di `endpoints.md`, yang belum terverifikasi = TODO)
- [x] `git init` lokal + `.gitignore` dibuat
- [x] commit lokal dengan pesan jelas (tanpa key, tanpa push)
