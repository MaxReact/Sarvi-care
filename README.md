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
- **Phase 2 (tayyor):** admin buyurtma komandalar + passport limit logikasi.
- Phase 3: postlar + rassilka (segmentlar + rate limit).
- Phase 4: Mini App (post yaratish, rassilka, hisobot dashboard, mijozlar bazasi).

## Phase 2 — admin komandalar (faqat ADMIN_IDS)
Passportlar:
- `/addpassport` — yangi passport (egasi → raqam → limit)
- `/passports` — barcha passportlar: limit / ishlatilgan / qolgan
- `/limit <id|raqam>` — bitta passport boʻyicha ishlatilgan + qolgan summa
- `/setlimit <id> <summa>` — limitni oʻzgartirish

Buyurtmalar:
- `/neworder` — bosqichli: mijoz (telefon boʻyicha qidir/yarat) → platforma
  (yandex/ozon/wb) → passport → mahsulotlar (nom, dona, tan narx) →
  status=ordered. Saqlashdan oldin `passport_remaining` tekshiriladi, limit
  oshsa **ogohlantiradi** (lekin saqlaydi).
- `/sold <order_id>` — sotuv narxini kiritish (umumiy yoki har mahsulot) →
  status=sold, foyda koʻrsatiladi.
- `/cancelorder <order_id>` — status=cancelled (limit avtomat tiklanadi).
- `/pending` (yoki `/myorders`) — sotuv narxi kiritilmagan buyurtmalar.
- `/cancel` — joriy bosqichli amalni bekor qilish.

### Limit logikasi (`LIMIT_MODE`)
- `passport_used` = joriy oynadagi, `status != cancelled` buyurtmalar
  `total_cost_uzs` yigʻindisi.
  - `calendar_month` (default): joriy kalendar oy.
  - `rolling_30`: oxirgi 30 kun.
- `passport_remaining` = `limit_uzs − passport_used`.

## Demolar (Telegramsiz koʻrsatish)
```bash
python -m scripts.demo_registration   # Phase 1: roʻyxatdan oʻtish
python -m scripts.demo_orders         # Phase 2: buyurtma + limit oqimi
```

## Testlar
```bash
pytest        # 38 ta test (telefon, upsert, registratsiya FSM, limit, buyurtma oqimi)
```

## Phase 1 — mijoz roʻyxatdan oʻtish oqimi
1. `/start` → til tanlash (🇺🇿 / 🇷🇺)
2. Telefon raqamni ulashish (Telegram contact tugmasi)
3. Telefon `998XXXXXXXXX` formatiga normalizatsiya qilinadi
4. Telefon boʻyicha **upsert**: mavjud boʻlsa yangilanadi, yoʻq boʻlsa ism →
   viloyat → manzil → instagram (ixtiyoriy) soʻraladi
5. Roʻyxatdan oʻtgach mijoz rassilka postlarini qabul qilishga tayyor
