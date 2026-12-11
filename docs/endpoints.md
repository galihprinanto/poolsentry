# CoinGecko Onchain API — Referensi Endpoint (diverifikasi)

> Sumber tunggal: dokumentasi publik **docs.coingecko.com** (halaman `.md`
> yang bersih + OpenAPI spec yang tertanam). Setiap baris mencantumkan
> **URL sumber** tempat endpoint itu dibaca. Yang belum bisa diverifikasi
> di sini → bagian **TODO-verify** di bawah (tidak diarang, ditandai jujur).
>
> Data diverifikasi via `curl` terhadap `docs.coingecko.com/*` + probe langsung
> ke path API (mengembalikan `401 = needs API key`, membuktikan path + base
> URL benar tanpa memakai key apa pun).

## 0. Base URL & autentikasi

| Item | Nilai | Sumber |
|------|-------|--------|
| **Pro API root** | `https://pro-api.coingecko.com/api/v3/` | https://docs.coingecko.com/reference/authentication.md |
| **Demo (free) API root** | `https://api.coingecko.com/api/v3/` | https://docs.coingecko.com/demo/reference/authentication.md |
| **Header key (Pro)** | `x-cg-pro-api-key: *** | https://docs.coingecko.com/reference/authentication.md |
| **Header key (Demo)** | `x-cg-demo-api-key: *** | https://docs.coingecko.com/demo/reference/authentication.md |
| **Query key (Pro)** | `?x_cg_pro_api_key=*** (fallback) | https://docs.coingecko.com/reference/authentication.md |
| **Query key (Demo)** | `?x_cg_demo_api_key=*** (fallback) | https://docs.coingecko.com/demo/reference/authentication.md |

> Catatan penting: endpoint `/onchain/...` memakai **Network ID** GeckoTerminal
> (`solana`, `eth`, `base`, ...), **bukan** Asset Platform ID CoinGecko
> (`solana` kebetulan sama, tapi `ethereum` ≠ `eth`).
> Sumber: https://docs.coingecko.com/docs/querying-onchain-data.md
>
> **Network ID untuk Solana = `solana`** (terlihat pada default `network`
> di endpoint pool/token info & tabel supported networks).

## 1. Endpoint CoinGecko Pro/Onchain terverifikasi

Semua di bawah ber-basis `https://pro-api.coingecko.com/api/v3` (Pro) atau
`https://api.coingecko.com/api/v3` (Demo). Semua metode `GET`.

### 1.1 Trending pools by network  *(intake utama: trending)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/trending_pools` |
| Contoh Solana | `GET /onchain/networks/solana/trending_pools` |
| Param penting | `include` (`base_token`,`quote_token`,`dex`); `page` (default 1); `duration` (`5m`,`1h`,`6h`,`24h`, default `24h`); `include_gt_community_data` (bool, data komunitas: sentiment & suspicious reports) |
| Plan | tersedia di plan berbayar; >10 halaman pagination butuh Analyst+ |
| Sumber | https://docs.coingecko.com/reference/trending-pools-network |

### 1.2 New pools by network  *(intake utama: new pools)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/new_pools` |
| Contoh Solana | `GET /onchain/networks/solana/new_pools` |
| Param penting | `include` (`base_token`,`quote_token`,`dex`); `page` (default 1); `include_gt_community_data` (bool) |
| Plan | tersedia di plan berbayar; >10 halaman pagination butuh Analyst+ |
| Sumber | https://docs.coingecko.com/reference/latest-pools-network |

> Variant lintas semua jaringan (opsional):
> `/onchain/networks/new_pools` — https://docs.coingecko.com/reference/latest-pools-list
> `/onchain/networks/trending_pools` — https://docs.coingecko.com/reference/trending-pools-list

### 1.3 Pool detail by address  *(detail pool: reserves, volume, breakdown)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/pools/{address}` |
| Contoh Solana | `GET /onchain/networks/solana/pools/{address}` |
| Param penting | `include` (`base_token`,`quote_token`,`dex`); `include_volume_breakdown` (bool); `include_composition` (bool) |
| Sumber | https://docs.coingecko.com/reference/pool-address |

### 1.4 Pool tokens info by pool address  *(metadata token + security: GT score, mint/freeze, holders, socials)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/pools/{pool_address}/info` |
| Contoh Solana | `GET /onchain/networks/solana/pools/{pool_address}/info` |
| Param penting | `include` (bool/daftar) |
| Return utama | base & quote token: name, symbol, image, socials, websites, description, contract address, `gt_score`, `gt_score_details`, `mint_authority`, `freeze_authority`, distribusi `holders` |
| Sumber | https://docs.coingecko.com/reference/pool-token-info-contract-address |

### 1.5 Token info by token address  *(metadata + security token tunggal)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/tokens/{address}/info` |
| Contoh Solana | `GET /onchain/networks/solana/tokens/{address}/info` |
| Param penting | `address` (token contract address) |
| Return utama | name, symbol, coingecko id, image, socials, websites, description, `gt_score`, `mint_authority`, `freeze_authority`, `holders` |
| Sumber | https://docs.coingecko.com/reference/token-info-contract-address |

### 1.6 Top token holders by token address  *(konsentrasi holder — hanya Analyst+)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/tokens/{address}/top_holders` |
| Contoh Solana | `GET /onchain/networks/solana/tokens/{address}/top_holders` |
| Param penting | `holders` (integer, default 10; **max 40 utk Solana**); `include_pnl_details` (bool, default false) |
| Plan | **Analyst, Lite, Pro, Enterprise saja** — TIDAK di Demo API |
| Data | Beta (coverage/update freq. terus berubah) |
| Sumber | https://docs.coingecko.com/reference/top-token-holders-token-address |

### 1.7 (pendukung) Historical holders chart  *(Analyst+)*

| Field | Nilai |
|-------|-------|
| Path | `/onchain/networks/{network}/tokens/{token_address}/holders_chart` |
| Param penting | `timeframe` (mis. `one_month`) |
| Plan | Analyst+ |
| Sumber | https://docs.coingecko.com/reference/token-holders-chart-token-address (via onchain-holders-overview) |

## 2. GeckoTerminal Public API (Fallback — No Key Required)

Base URL: `https://api.geckoterminal.com/api/v2`

Dokumentasi: https://docs.geckoterminal.com/

### 2.1 Trending pools by network

| Field | Nilai |
|-------|-------|
| Path | `/networks/{network}/trending_pools` |
| Contoh Solana | `GET /networks/solana/trending_pools` |
| Param penting | `page` (default 1); `include` (`base_token`,`quote_token`,`dex`) |
| Sumber | https://docs.geckoterminal.com/reference/trendingpoolsnetwork |

### 2.2 New pools by network

| Field | Nilai |
|-------|-------|
| Path | `/networks/{network}/new_pools` |
| Contoh Solana | `GET /networks/solana/new_pools` |
| Param penting | `page` (default 1); `include` (`base_token`,`quote_token`,`dex`) |
| Sumber | https://docs.geckoterminal.com/reference/newpoolsnetwork |

### 2.3 Pool detail by address

| Field | Nilai |
|-------|-------|
| Path | `/networks/{network}/pools/{address}` |
| Contoh Solana | `GET /networks/solana/pools/{address}` |
| Param penting | `include` (`base_token`,`quote_token`,`dex`) |
| Sumber | https://docs.geckoterminal.com/reference/pooladdress |

### 2.4 Token info by token address

| Field | Nilai |
|-------|-------|
| Path | `/networks/{network}/tokens/{address}` |
| Contoh Solana | `GET /networks/solana/tokens/{address}` |
| Sumber | https://docs.geckoterminal.com/reference/tokenaddress |

## 3. Field yang akan dipakai scoring (dari response terverifikasi)

Dari `attributes` list trending/new pools (skema di docs):
`address`, `name`, `pool_created_at`, `fdv_usd`, `market_cap_usd`,
`base_token_price_usd`, `quote_token_price_usd`,
`price_change_percentage.{m5,m15,m30,h1,h6,h24}`,
`transactions.{...}.{buys,sells,buyers,sellers}`, `volume_usd`.

Dari pool info / token info: `gt_score`, `gt_score_details`,
`mint_authority`, `freeze_authority`, distribusi `holders`, socials/websites.
Dari top_holders: `holders[].{rank,address,label,amount,percentage}`.

## 4. TODO-verify (belum terverifikasi di sini — cek sebelum stage 2)

| # | Item | Mengapa | Tindakan saat stage 2 |
|---|------|---------|----------------------|
| T1 | Nama field **likuiditas/reserves** persis di response pool detail (`/pools/{address}`) | docs menyebut reserves/liquidity tapi nama field JSON belum diambil (butuh response berkey) | panggil pool detail dengan key asli, catat nama field |
| T2 | Apakah endpoint list/detail **onchain tersedia di Demo API (free)** atau hanya Pro | beberapa onchain endpoint dibatasi plan berbayar; tanpa key asli belum bisa cek | uji `/onchain/networks/solana/new_pools` dengan key Demo vs Pro |
| T3 | Perilaku **rate-limit** & `Cache/Update Frequency` per plan (Demo vs Pro) | halaman docs menampilkan bagian "Cache / Update Frequency" kosong per plan | baca docs rate-limit dengan key asli / uji empiris |
| T4 | Ketersediaan **top_holders** tanpa Analyst+ | endpoint ini Analyst+; tanpa key Analyst belum bisa verifikasi response nyata | konfirmasi plan saat demo; siapkan fallback ke distribusi `holders` (T5) |
| T5 | Bentuk **distribusi `holders`** di token/pool info (field: top-10 %, total holder count) | docs menyebut "holders data (Beta)" tapi skema field belum diambil utuh | catat dari response info berkey |
| T6 | Nilai pasti **enum `duration`** & default `include` per endpoint | sebagian enum terbaca (`5m,1h,6h,24h`), verifikasi kelengkapannya | konfirmasi saat uji berkey |
| T7 | Rate-limit **fallback** bila key habis: apa error shape / backoff | error 401 terverifikasi; shape error 429 belum diuji | uji empiris, atur `client.py` backoff |
| T8 | GeckoTerminal response field mapping (likuiditas, volume, pool age) | skema response GT perlu dikonfirmasi soal nama field | uji GET ke `/networks/solana/trending_pools`, catat field |

> Catatan: baris `TODO-verify` bukan "dilarang dipakai" — artinya **belum bisa
> dikonfirmasi hanya dari docs tanpa key**. Semua baris §1 **sudah** terverifikasi
> (method, path, param, source) dari dokumentasi publik.