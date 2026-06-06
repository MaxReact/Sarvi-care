# Sarvi Care

Rossiyadan Oʻzbekistonga kosmetika resell biznesini tizimlashtiruvchi Telegram bot + Mini App.
Hamma summa **UZS** (soʻm) da.

## Texnologiyalar
- Python 3.11+, aiogram 3.x (bot), FastAPI (Mini App backend — keyingi bosqich)
- SQLite + SQLAlchemy (async, aiosqlite)
- Bot: polling (MVP)

## Struktura
```
config/     — sozlamalar (.env)
db/         — SQLAlchemy modellar + migratsiya
services/   — biznes logika (telefon normalizatsiya, mijoz upsert)
bot/        — aiogram bot (handlerlar, klaviaturalar, til matnlari)
main.py     — kirish nuqtasi
```

## Oʻrnatish
```bash
pip install -r requirements.txt
cp .env.example .env   # qiymatlarni toʻldiring (BOT_TOKEN, ADMIN_IDS, OWNER_USERNAME)
```

## Bazani yaratish (migratsiya)
```bash
python -m db.migrate
```
> Bot ishga tushganda baza avtomatik yaratiladi (`init_db`), shuning uchun bu
> qadam ixtiyoriy.

## Ishga tushirish
```bash
python main.py
```

## Bosqichlar
- **Phase 1 (tayyor):** config + DB modellar + migratsiya + mijoz roʻyxatdan
  oʻtish boti (uz/ru).
- Phase 2: `/neworder`, `/sold`, `/cancelorder`, `/limit` + passport limit logikasi.
- Phase 3: postlar + rassilka (segmentlar + rate limit).
- Phase 4: Mini App (post yaratish, rassilka, hisobot dashboard, mijozlar bazasi).

## Phase 1 — mijoz roʻyxatdan oʻtish oqimi
1. `/start` → til tanlash (🇺🇿 / 🇷🇺)
2. Telefon raqamni ulashish (Telegram contact tugmasi)
3. Telefon `998XXXXXXXXX` formatiga normalizatsiya qilinadi
4. Telefon boʻyicha **upsert**: mavjud boʻlsa yangilanadi, yoʻq boʻlsa ism →
   viloyat → manzil → instagram (ixtiyoriy) soʻraladi
5. Roʻyxatdan oʻtgach mijoz rassilka postlarini qabul qilishga tayyor
