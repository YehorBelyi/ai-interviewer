# AGENTS.md — AI-Interviewer Project Context & Tracker

> **Обов'язкове правило для ШІ (Session Continuity):**
> 1. На старті **кожної нової сесії** ознайомся з цим файлом (`AGENTS.md` завантажується автоматично) та останнім записом у `DOCS/SESSION_LOG.md`.
> 2. Після завершення етапу або сесії **обов'язково онови** чекліст `Development Roadmap`, секцію `Current State & Next Exact Step` нижче та додай новий датований запис у `DOCS/SESSION_LOG.md`.
> 3. Дотримуйся дисципліни **`ponytail` (YAGNI)**: мінімум коду, жодних зайвих шарів, брокерів чи абстракцій без реальної потреби; перевіряй зміни (`pylint`, `pytest`, `npm run build`).
> 4. Інтерфейс завжди має бути **production-like** та відповідати **`DESIGN.md`** (`IBM Plex Sans`/`IBM Plex Mono`, WCAG AA токени, `levelBadgeVariant`, єдиний `SiteHeader`): жодних згадок про фази розробки, dev-заглушок, мертвих пунктів навігації чи технічних health-бейджів інфраструктури в користувацькому UI.

---

## 1. Огляд проєкту

**AI-Interviewer** — вебплатформа для навчання й перевірки знань програмістів в ІТ-сфері.

### Ключові функції
- **Навчальні матеріали**: структуровані по категоріях (`Python`, `SQL`, `Docker`, розширювано) та рівнях (`junior`, `middle`, `senior`).
- **Тестування (MVP: Single-choice — 1 правильна відповідь із 4)**: налаштовується за категорією та рівнем.
- **LLM + RAG (`LangChain` + `Gemini API` + `pgvector`)**:
  - **(A) ІТ-чат з ШІ**: окремий чат, відповіді якого спираються на RAG по навчальних матеріалах із цитуванням джерел.
  - **(B) Миттєве пояснення помилки в тесті**: якщо студент обрав хибну відповідь, ШІ одразу пояснює помилку та правильний варіант і зберігає пояснення у БД.
  - **(C) Динамічна генерація контенту**: ШІ генерує нові навчальні матеріали (з автоіндексацією у `pgvector`) та персоналізовані тести під рівень і слабкі теми студента.
- **Профіль студента та історія**: особистий кабінет із розширюваними налаштуваннями (`preferences` JSONB) і переглядом усіх пройдених тестів, питань, правильних/неправильних відповідей та збережених пояснень ШІ.

---

## 2. Архітектура та затверджені рішення

- **Frontend (`:3000`)**: `Next.js 15` (App Router, TypeScript, Tailwind CSS v3.4) + `shadcn/ui`.
- **Backend (`:8000`)**: `FastAPI`, `SQLAlchemy 2.0` (async + `asyncpg`), `Alembic` (async), `LangChain` + `langchain-google-genai`, `pylint`, `pytest`. Керування Python **3.12** через **`uv`**.
- **PostgreSQL 16 + `pgvector` (`:5433 -> 5432`, щоб не конфліктувати з локальним Postgres на Windows)**: єдина БД (`pgvector/pgvector:pg16`) для реляційних таблиць і векторних ембеддингів `vector(768)` з `HNSW vector_cosine_ops`.
- **Redis 7 (`:6379`)**:
  - Кеш пояснень помилок `explain:{question_id}:{selected_index}` (TTL 7 днів) — зменшує витрати Gemini API.
  - Rate-limiting на LLM-ендпоінтах (`rate:{user_id}:{endpoint}`).
  - Кеш каталогу категорій/матеріалів.
- **Автентифікація**: Email + пароль, `JWT` у `httpOnly` cookie, зберігання в таблиці `users`.
- **Моделі Gemini (через `.env`)**: `GEMINI_CHAT_MODEL=gemini-3.5-flash`, `GEMINI_EMBEDDING_MODEL=gemini-embedding-001` (`GEMINI_EMBEDDING_DIMENSIONS=768`, L2-нормалізація).
- **Репозиторій**: приватний GitHub-репозиторій `https://github.com/YehorBelyi/ai-interviewer`.

---

## 3. Схема БД (план таблиць для Фази 2+)

- `users`: `id`, `email` (UK), `password_hash`, `full_name`, `target_level`, `preferences` (JSONB), `created_at`
- `categories`: `id`, `slug` (UK), `name`, `description`
- `materials`: `id`, `category_id` (FK), `level`, `title`, `content_md`, `is_ai_generated`, `created_by_user_id` (FK), `created_at`
- `material_chunks`: `id`, `material_id` (FK), `chunk_index`, `content`, `embedding vector(768)` (HNSW)
- `tests`: `id`, `category_id` (FK), `level`, `title`, `is_ai_generated`, `created_by_user_id` (FK), `created_at`
- `questions`: `id`, `test_id` (FK), `order_num`, `question_text`, `options` (JSONB `[4]`), `correct_index` (`0..3`), `base_explanation`
- `test_attempts`: `id`, `user_id` (FK), `test_id` (FK), `score`, `total_questions`, `started_at`, `completed_at`
- `attempt_answers`: `id`, `attempt_id` (FK), `question_id` (FK), `selected_index`, `is_correct`, `ai_explanation`, `answered_at`
- `chat_sessions`: `id`, `user_id` (FK), `title`, `created_at`
- `chat_messages`: `id`, `session_id` (FK), `role`, `content`, `sources` (JSONB), `created_at`

---

## 4. Структура репозиторію

```text
ai-interviewer/
├── AGENTS.md                 # Цей файл (автопідвантаження контексту ШІ)
├── PRODUCT.md                # Продуктовий контекст і режими поверхонь (impeccable)
├── DESIGN.md                 # Дизайн-система: шрифти, кольори, правила UI (impeccable)
├── README.md
├── DOCS/SESSION_LOG.md       # Хронологічний лог сесій розробки
├── docker-compose.yml        # db (pgvector:pg16), redis, backend, frontend
├── docker/postgres/init.sql  # CREATE EXTENSION IF NOT EXISTS vector;
├── .env.example / .env
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml        # uv / Python 3.12
│   ├── .pylintrc
│   ├── alembic.ini & alembic/
│   ├── app/
│   │   ├── main.py           # FastAPI app, CORS, lifespan, routers
│   │   ├── api/              # health.py, auth.py, materials.py, tests.py, chat.py
│   │   ├── core/             # config.py, security.py (scrypt + HS256 JWT)
│   │   ├── db/               # base.py, session.py, redis.py, seed.py, seed_data.py, seed_tests_data.py
│   │   ├── models/           # user, category, material, test, attempt, chat
│   │   ├── schemas/          # auth.py, material.py, test.py, chat.py
│   │   └── services/         # rag.py (pgvector chunking, indexing, Gemini mentor & mistake explanations)
│   └── tests/                # test_health.py, test_auth.py, test_materials.py, test_tests.py, test_chat.py
└── frontend/
    ├── Dockerfile
    ├── components.json       # shadcn/ui config
    ├── package.json
    └── src/
        ├── app/              # layout.tsx, page.tsx, login/, register/, profile/, materials/, tests/, chat/
        ├── components/       # ui/{button,card,badge,input,label}.tsx, auth-provider, auth-guard, main-container, site-header, markdown-content
        └── lib/              # api.ts, utils.ts
```

---

## 5. Команди запуску, розробки та дебагінгу (Windows PowerShell)

### Docker
```powershell
docker compose up -d db redis          # Підняти лише БД + Redis для локальної розробки
docker compose ps                      # Статус контейнерів (db, redis мають бути healthy)
docker compose logs -f db redis        # Логи БД та Redis
docker compose up -d --build           # Повний контейнерний запуск усіх 4 сервісів
docker compose down                    # Зупинити контейнери (дані у volumes зберігаються)
```

### Backend (`backend/`, Python 3.12 через `uv`)
```powershell
uv sync --directory backend                                       # Встановити / синхронізувати залежності
uv run --directory backend uvicorn app.main:app --reload --port 8000  # Локальний dev-сервер API
uv run --directory backend python -m app.db.seed                   # Ідемпотентний seed бази знань
uv run --directory backend python -m app.services.rag --reindex    # Переіндексація матеріалів у pgvector (потрібен GOOGLE_API_KEY)
uv run --directory backend alembic current                        # Перевірити поточну міграцію БД
uv run --directory backend alembic upgrade head                   # Застосувати міграції
uv run --directory backend alembic revision --autogenerate -m "msg"   # Створити нову міграцію
uv run --directory backend pylint app                             # Лінтер (ціль: 10.00/10)
uv run --directory backend pytest                                 # Тести
```

### Frontend (`frontend/`, Node.js + npm)
```powershell
npm --prefix frontend install          # Встановити залежності
npm --prefix frontend run dev          # Локальний dev-сервер (http://localhost:3000)
npm --prefix frontend run build        # Перевірка типів + production build
npm --prefix frontend run lint         # ESLint
```

### Git
```powershell
git status
git add -A ; git commit -m "feat: ..."
git push origin main
```
*(Якщо в поточній консолі `git` не в `%PATH%`, шлях: `"C:\Program Files\Git\cmd\git.exe"`.)*

---

## 6. Development Roadmap & Progress Tracker

- [x] **Фаза 1** — Інфраструктура, GitHub-репозиторій, система контексту ШІ (`AGENTS.md` + `DOCS/SESSION_LOG.md`) та робочі каркаси FastAPI (`pgvector` + Redis + Alembic + Pylint) і Next.js (`shadcn/ui`).
- [x] **Фаза 2** — ORM-моделі БД, перша міграція Alembic (`vector` + таблиці + HNSW-індекс) та JWT-автентифікація (`register`, `login`, `logout`, `me` через `httpOnly` cookie + сторінки `/login` і `/register`).
- [x] **Фаза 3** — Категорії (`Python`, `SQL`, `Docker`), навчальні матеріали з фільтрацією за рівнями (`junior`/`middle`/`senior`), seed-скрипт бази знань та Markdown-рідер на фронтенді.
- [x] **Фаза 4** — RAG-пайплайн (`pgvector` 768d, LangChain + Gemini) та ІТ-чат з ШІ (**Функція А**).
- [x] **Фаза 5** — Рушій тестування (single-choice) + миттєве пояснення помилок від ШІ з Redis-кешем і записом у БД (**Функція Б**).
- [ ] **Фаза 6** — Динамічна ШІ-генерація матеріалів (з автоіндексацією у RAG) та персоналізованих тестів під рівень і помилки студента (**Функція В**).
- [ ] **Фаза 7** — Профіль студента, налаштування кабінету (`preferences`), архів пройдених тестів з питаннями та збереженими поясненнями ШІ, фінальне тестування.

---

## 7. Current State & Next Exact Step

- **Завершено:** Фаза 5 (2026-12-26) — ідемпотентний seed із 9 single-choice тестів (45 питань по `Python`, `SQL`, `Docker` × `junior`/`middle`/`senior`), API тестування (`GET /api/tests`, `GET /api/tests/{id}` без витоку правильних відповідей, `POST /api/tests/{id}/attempts`, `GET /api/attempts`, `GET /api/attempts/{id}`, `POST /api/attempts/{id}/answers`), миттєве пояснення помилок через Gemini (`RagService.explain_mistake`) із 7-денним Redis-кешем `explain:{question_id}:{selected_index}`, rate-limiting `rate:{user_id}:explain` на cache miss та тихою деградацією до `base_explanation`; тести `test_tests.py` та сторінки `/tests` і `/tests/[id]` на фронтенді.
- **Наступний крок (Фаза 6):**
  1. Реалізувати динамічну ШІ-генерацію нових навчальних матеріалів (`POST /api/materials/generate`) із збереженням у `materials` (`is_ai_generated=True`) та автоіндексацією у `pgvector`.
  2. Реалізувати генерацію персоналізованих single-choice тестів (`POST /api/tests/generate`) під рівень студента та його слабкі теми/помилки з `attempt_answers`.
  3. Додати інтеграційні тести генерації та UI-форми запуску генерації на `/materials` і `/tests`.
