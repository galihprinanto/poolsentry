# PoolSentry

Agen due-diligence untuk **pool Solana baru** — memberi verdict
**GO / CAUTION / BLOCK** berbasis data **CoinGecko Onchain API**
(data GeckoTerminal). Dibuat untuk **Long Tail Hackathon**
(CoinGecko x Superteam), track **AI Agents**.

> **Stage 1 (sekarang):** rencana + riset endpoint. Kode aplikasi
> menyusul di stage 2. Lihat `docs/plan.md` (arsitektur & scoring) dan
> `docs/endpoints.md` (endpoint terverifikasi + TODO-verify).

## Prinsip aman (pagar)
- Tanpa trading, tanpa dana, tanpa wallet signing — hanya **membaca** data publik.
- API key asli disimpan di `.env` (git-ignored); tidak ada key palsu.
- Git lokal saja — tidak push, tidak repo remote.

## Status
- [x] Stage 1 — rencana, riset endpoint, git init, commit lokal
- [ ] Stage 2 — modul `poolsentry/` (client, fetchers, scoring)
- [ ] Stage 3 — lapis agen LLM + laporan
- [ ] Stage 4 — CLI + uji + polish demo
