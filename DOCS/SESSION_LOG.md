# Session Log — AI-Interviewer

Хронологічний журнал сесій розробки. Оновлюється наприкінці кожної сесії разом із `AGENTS.md`.

---

## Сесія 1 — 2026-12-25

### Контекст і підготовка середовища
- Підключено офіційний віддалений **GitHub MCP Server** до Antigravity CLI (користувач `YehorBelyi`).
- Глобально встановлено плагін **`ponytail` v5.4.0** (7 скілів для мінімалістичної розробки та рев'ю).
- Перевірено локальне оточення: `uv 0.13.6` (Python `3.12.16`), `Node.js v26.12.0` / `npm 11.20.0`, `Docker 29.9.2` + `Docker Compose v5.6.1`, `Git 2.56.1`.

### Узгоджені архітектурні рішення
- 7-фазний план розробки **AI-Interviewer** (Next.js + shadcn/ui, FastAPI + LangChain + Alembic + Pylint, PostgreSQL 16 + `pgvector` 768d HNSW, Redis 7, Gemini API, Docker).
- Автентифікація: Email + пароль, JWT у `httpOnly` cookie.
- Формат тестів у MVP: Single-choice (4 варіанти, 1 правильний).
- Система збереження контексту: `AGENTS.md` (автозавантаження у кожній сесії) + `DOCS/SESSION_LOG.md`.

### Виконано (Фаза 1)
- Створено приватний GitHub-репозиторій `https://github.com/YehorBelyi/ai-interviewer`.
- Створено `AGENTS.md`, `DOCS/SESSION_LOG.md`, `README.md`, `.env.example`, `.gitignore`, `docker-compose.yml`, `docker/postgres/init.sql`.
- Розгорнуто каркас Backend (`backend/`): FastAPI, async SQLAlchemy + `asyncpg` + `pgvector`, async Alembic, Redis, LangChain + `langchain-google-genai`, `pylint`, `pytest`, ендпоінт `GET /api/health`.
- Розгорнуто каркас Frontend (`frontend/`): Next.js 15 (App Router, TypeScript, Tailwind CSS) + `shadcn/ui` (`button`, `card`, `badge`), клієнт до `/api/health` та стартова оболонка інтерфейсу.

### Верифікація
- **Docker Compose**: `ai_interviewer_db` (`pgvector/pgvector:pg16`, зовнішній порт `5433 -> 5432`, щоб не конфліктувати з локальним Windows-сервісом PostgreSQL на `5432`, `CREATE EXTENSION vector` виконано) та `ai_interviewer_redis` (`redis:7-alpine`, `:6379`) — обидва `Up (healthy)`.
- **Backend `pylint`**: `uv run --directory backend pylint app` → **`10.00/10`** (exit 0).
- **Backend `Alembic`**: `uv run --directory backend alembic current` → успішне підключення до `PostgreSQL` (`PostgresqlImpl`, exit 0).
- **Backend `pytest`**: `uv run --directory backend pytest` → **`1 passed in 0.54s`** (`GET /api/health` повернув `{"status": "ok", "postgres": "ok", "pgvector": "ok", "redis": "ok"}`).
- **Frontend `next build`**: `npm --prefix frontend run build` → Next.js `15.5.31`, компіляція та перевірка типів без помилок (exit 0).

### На чому зупинились / Наступна сесія
- Готово до старту **Фази 2**: ORM-моделі БД, перша міграція Alembic та JWT-автентифікація (Backend + Frontend).


---

## Сесія 2 — 2026-12-26

### Виконано (Фаза 2)
- **ORM-моделі SQLAlchemy 2.0 (`backend/app/models/`)**: створено всі 10 таблиць (`users`, `categories`, `materials`, `material_chunks` із `Vector(768)` та HNSW `vector_cosine_ops`, `tests`, `questions`, `test_attempts`, `attempt_answers`, `chat_sessions`, `chat_messages`) і підключено до `alembic/env.py`.
- **Міграція Alembic**: згенеровано й застосовано `4805ac02fc61_initial_schema.py` із `CREATE EXTENSION IF NOT EXISTS vector`, усіма таблицями та індексами.
- **Автентифікація Backend (`backend/app/core/security.py`, `backend/app/schemas/auth.py`, `backend/app/api/auth.py`)**: реалізовано хешування паролів через stdlib `hashlib.scrypt` і підпис/перевірку `HS256` JWT через stdlib `hmac` без додаткових залежностей; додано `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` із `httpOnly` cookie та залежність `get_current_user`.
- **Автентифікація Frontend (`frontend/src/`)**: додано `shadcn/ui` `Input`/`Label`, методи авторизації в `lib/api.ts`, контекст `AuthProvider`, `AuthGuard`, динамічний `SiteHeader` і сторінки `/login`, `/register`, `/profile`.
- **Production-like UI**: прибрано згадки про фази розробки, внутрішній `HealthBadge` та неклікабельні пункти навігації; зафіксовано постійне правило в `AGENTS.md`.

### Верифікація
- **Alembic**: `uv run --directory backend alembic upgrade head` (`-> 4805ac02fc61`) та `alembic check` → `No new upgrade operations detected.` (exit 0).
- **Backend `pylint`**: `uv run --directory backend pylint app` → **`10.00/10`** (exit 0).
- **Backend `pytest`**: `uv run --directory backend pytest` → **`3 passed in 1.89s`** (`test_health.py` + `test_auth.py`).
- **Frontend `next build`**: `npm --prefix frontend run build` → успішна збірка та перевірка типів маршрутів `/`, `/login`, `/register`, `/profile` (exit 0).

### На чому зупинились / Наступна сесія
- Готово до старту **Фази 3**: API категорій і матеріалів із фільтрацією за рівнями, seed-скрипт бази знань (`Python`, `SQL`, `Docker`) та Markdown-рідер на фронтенді.


---

## Сесія 3 — 2026-12-26

### Виконано (Фаза 3)
- **Робоча гілка для безпечного fallback**: створено `feat/phase-3-materials` від `main` (`49718ab`), після повної верифікації злито fast-forward у `main`.
- **Схеми каталогу (`backend/app/schemas/material.py`)**: додано `CategoryResponse`, `MaterialSummaryResponse`, `MaterialDetailResponse`, а також допоміжні функції `extract_markdown_summary` і `estimate_reading_minutes`.
- **Seed бази знань (`backend/app/db/seed_data.py`, `backend/app/db/seed.py`)**: створено 3 категорії (`python`, `sql`, `docker`) та 9 структурованих Markdown-конспектів (усі комбінації `category × level`), реалізовано ідемпотентний `seed_knowledge_base`, інвалідацію Redis-кешу `catalog:v1:*`, CLI `python -m app.db.seed` і безпечний автозапуск у `lifespan`.
- **API каталогу (`backend/app/api/materials.py`)**: додано `GET /api/categories`, `GET /api/materials` (фільтри `category`, `level`) і `GET /api/materials/{material_id}` із Redis-кешем (TTL 300 с) та тихою деградацією при недоступності Redis.
- **Тести (`backend/tests/test_materials.py`)**: додано 3 інтеграційні тести (ідемпотентність seed, фільтрація + валідація + Redis-кеш, деталі матеріалу + `404`).
- **Frontend (`frontend/src/`)**: встановлено `react-markdown` і `remark-gfm`, розширено `lib/api.ts`, створено `MarkdownContent`, сторінку каталогу `/materials` (фільтри категорій/рівнів із URL-синхронізацією, пошук, швидка кнопка «Мій рівень», `<Suspense>`) і сторінку рідера `/materials/[id]`; оновлено `SiteHeader` і головну сторінку `/`.

### Верифікація
- **Seed CLI**: `uv run --directory backend python -m app.db.seed` → `Seed complete: +3 categories, +9 materials.` (exit 0).
- **Alembic**: `uv run --directory backend alembic check` → `No new upgrade operations detected.` (exit 0).
- **Backend `pylint`**: `uv run --directory backend pylint app` → **`10.00/10`** (exit 0).
- **Backend `pytest`**: `uv run --directory backend pytest` → **`6 passed in 1.77s`** (`test_auth.py`, `test_health.py`, `test_materials.py`).
- **Frontend `next build`**: `npm --prefix frontend run build` → Next.js `15.5.31`, успішна збірка маршрутів `/`, `/login`, `/register`, `/profile`, `/materials`, `/materials/[id]` (exit 0).

### На чому зупинились / Наступна сесія
- Готово до старту **Фази 4**: індексація `material_chunks` (`vector(768)` через `langchain-google-genai`), RAG-пошук по `pgvector` та ІТ-чат із цитуванням джерел.


---

## Сесія 4 — 2026-12-26

### Виконано (Фаза 4)
- **Робоча гілка для безпечного fallback**: створено `feat/phase-4-rag-chat` від `main` (`54d0408`), після повної верифікації злито fast-forward у `main`.
- **Redis rate-limiting (`backend/app/db/redis.py`, `backend/app/core/config.py`)**: додано `chat_rate_limit_per_minute` (`20`) та універсальну функцію `enforce_rate_limit` за ключем `rate:{user_id}:{endpoint}` із тихою деградацією при збоях Redis і відповіддю `429` при перевищенні ліміту.
- **Схеми чату (`backend/app/schemas/chat.py`)**: додано `ChatSourceResponse`, `CreateChatSessionRequest`, `SendChatMessageRequest`, `ChatMessageResponse`, `ChatSessionResponse`, `ChatSessionDetailResponse`, `ChatTurnResponse`.
- **RAG-сервіс та індексація (`backend/app/services/rag.py`)**: реалізовано перевірку `GOOGLE_API_KEY`, L2-нормалізацію векторів `768d`, розбиття Markdown на чанки зі збереженням fenced code blocks, обгортку над `langchain-google-genai` (`GoogleGenerativeAIEmbeddings` + `ChatGoogleGenerativeAI`), ідемпотентну індексацію `index_missing_materials`, HNSW-пошук `cosine_distance` із дедуплікацією джерел та CLI `python -m app.services.rag [--reindex]`.
- **API ІТ-чату (`backend/app/api/chat.py`, `backend/app/main.py`)**: реалізовано `GET/POST /api/chat/sessions`, `GET/DELETE /api/chat/sessions/{session_id}` (із перевіркою власника) та `POST /api/chat/sessions/{session_id}/messages` (RAG + rate limit + автоіменування сесії + `503` за відсутності валідного `GOOGLE_API_KEY`).
- **Тести (`backend/tests/test_chat.py`)**: перевірено L2-нормалізацію, chunking із кодовими блоками, реальну індексацію й HNSW-пошук у `pgvector` (детермінований `FakeRagService` через `dependency_overrides`), ізоляцію сесій між користувачами (`404`), видалення (`204`) та Redis rate-limiting (`429`).
- **Frontend (`frontend/src/`)**: розширено `lib/api.ts`, створено `/chat` (адаптивний інтерфейс зі списком діалогів, швидкими стартовими питаннями, Markdown-рендерингом відповідей, клікабельними цитуваннями джерел `/materials/[id]` і збереженням чернетки при помилці), оновлено `SiteHeader` і головну сторінку `/`.

### Верифікація
- **Alembic**: `uv run --directory backend alembic check` → `No new upgrade operations detected.` (exit 0).
- **Backend `pylint`**: `uv run --directory backend pylint app` → **`10.00/10`** (exit 0).
- **Backend `pytest`**: `uv run --directory backend pytest` → **`8 passed in 4.18s`** (`test_auth.py`, `test_chat.py`, `test_health.py`, `test_materials.py`).
- **Frontend `next build`**: `npm --prefix frontend run build` → Next.js `15.5.31`, успішна збірка маршрутів `/`, `/login`, `/register`, `/profile`, `/materials`, `/materials/[id]`, `/chat` (exit 0).

### На чому зупинились / Наступна сесія
- Готово до старту **Фази 5**: рушій тестування (single-choice), seed тестів і питань, миттєве пояснення помилок від ШІ з Redis-кешем `explain:{question_id}:{selected_index}` (TTL 7 днів) і збереженням у `attempt_answers`.
- *(Примітка: для живого спілкування з Gemini у браузері на `/chat` достатньо вписати реальний `GOOGLE_API_KEY` у `.env` і перезапустити backend.)*

### Доповнення (UI/UX оптимізація `/chat` + живий Gemini API)
- Перевірено реальний `GOOGLE_API_KEY` у `.env`: ембеддинги `gemini-embedding-001` (`768d`, `‖v‖² = 1.0`) і чат-модель `gemini-3.5-flash` працюють; проіндексовано `9` матеріалів у **`43` чанки** у `pgvector`.
- Оптимізовано `/chat` у повноекранний адаптивний інтерфейс у стилі ChatGPT / Gemini (гілка `feat/chat-fullscreen-layout`, злито у `main`):
  - створено `frontend/src/components/main-container.tsx` для повноекранного режиму `/chat` (`h-[calc(100dvh-3.5rem)] w-full`) зі збереженням `max-w-5xl` на інших сторінках;
  - оновлено `SiteHeader` (повноширинна шапка на `/chat`) та `frontend/src/app/chat/page.tsx` (згортаний desktop-сайдбар, мобільний off-canvas drawer, центрований потік читання, закріплений нижній композер із авто-висотою, `min-w-0` захист від горизонтального переповнення кодових блоків і таблиць).
- Повернено єдиний консистентний контейнер `SiteHeader` (`mx-auto max-w-5xl px-4`) на всіх сторінках (`1c795c7`).

### Доповнення (Глобальний `impeccable` + Варіант А: дизайн-система та полірування UI)
- Встановлено **`pbakaus/impeccable`** глобально для Antigravity (`C:\Users\Yehorr\.gemini\config\skills\impeccable`) та вимкнено телеметрію (`telemetry: off`).
- Додано `.gitignore` винятки для ефемерних кешів `.impeccable/`, створено `PRODUCT.md` і `DESIGN.md`.
- Оновлено шрифти (`IBM Plex Sans` + `IBM Plex Mono` через `next/font/google` з `latin` + `cyrillic`), кобальтово-сланцеві CSS-токени WCAG AA у `globals.css` (`text-wrap: balance/pretty`, `::selection`, `caret-color`), семантичні варіанти бейджів рівнів (`junior`/`middle`/`senior` + `levelBadgeVariant`) і `Input` (`h-10`, `bg-background`).
- Усунуто всі знахідки `impeccable detect`: `side-tab` (`border-l-4`) у `MarkdownContent`, `skipped-heading` (`h1` → `h3`) на `/` і `/materials`, `numbered-section-labels` (`01/02/03`) і зайві рамки карток на `/`; уніфіковано звертання на «Ви» у `/login` і `/register`.


---

## Сесія 5 — 2026-12-26

### Виконано (Фаза 5)
- **Робоча гілка для безпечного fallback**: створено `feat/phase-5-testing` від `main` (`2f8207b`), після повної верифікації злито fast-forward у `main`.
- **Конфіг, Redis-кеш і опційна автентифікація (`backend/app/core/config.py`, `backend/app/db/redis.py`, `backend/app/api/auth.py`, `backend/app/api/materials.py`, `backend/app/schemas/material.py`)**: додано `explain_rate_limit_per_minute` (`30`) та `explain_cache_ttl_seconds` (`604800` / 7 днів); винесено спільні `cache_get`/`cache_set` у `app/db/redis.py`; додано `get_optional_user` та `tests_count` у `CategoryResponse` (`GET /api/categories` без Cartesian-product join).
- **Seed тестів (`backend/app/db/seed_tests_data.py`, `backend/app/db/seed.py`)**: додано 9 ідемпотентних single-choice тестів (45 питань, 4 варіанти, 1 правильний, прив'язані до 9 конспектів `Python`/`SQL`/`Docker` × `junior`/`middle`/`senior`); інтегровано `seed_tests` у `seed_knowledge_base` зі збереженням 2-кортежного повернення.
- **ШІ-пояснення помилок (`backend/app/services/rag.py`)**: додано `MistakeContext`, `EXPLAIN_SYSTEM_PROMPT` та `RagService.explain_mistake(ctx)` для генерації стислого україномовного Markdown-розбору помилки.
- **API тестування (`backend/app/schemas/test.py`, `backend/app/api/tests.py`, `backend/app/main.py`)**: реалізовано `GET /api/tests` (фільтри `category`, `level`, Redis-кеш), `GET /api/tests/{id}` (без `correct_index` і `base_explanation`), `POST /api/tests/{id}/attempts` (створення/відновлення/`force_new`), `GET /api/attempts`, `GET /api/attempts/{id}` (із перевіркою власника) та `POST /api/attempts/{id}/answers` (`FOR UPDATE`, 7-денний Redis-кеш `explain:{question_id}:{selected_index}`, rate-limiting `rate:{user_id}:explain` лише на cache miss, збереження `ai_explanation` у БД і тиха деградація до `base_explanation` при недоступності Gemini).
- **Тести (`backend/tests/test_tests.py`)**: перевірено ідемпотентність і валідність seed (усі 9 комбінацій), фільтрацію/кеш каталогу, відсутність витоку відповідей, життєвий цикл спроби й відновлення, 7-денний Redis-кеш та обхід rate limit на cache hit, ізоляцію спроб (`404`), `429` на cache miss та тиху деградацію при `RagUnavailableError`.
- **Frontend (`frontend/src/`)**: розширено `lib/api.ts`, оновлено `SiteHeader` (посилання «Тести»), головну сторінку `/` та `/materials/[id]` («Перевірити знання з теми»); створено `/tests` (каталог із URL-фільтрами, пошуком, кнопкою «Мій рівень» і статусом спроб) та `/tests/[id]` (інтерактивний тест-раннер, навігація питаннями, inline-підсвітка коду, семантичний розбір помилки з AI-поясненням у `MarkdownContent` і підсумковий екран).

### Верифікація
- **Alembic**: `uv run --directory backend alembic check` → `No new upgrade operations detected.` (exit 0).
- **Seed CLI**: `uv run --directory backend python -m app.db.seed` → ідемпотентне виконання без дублікатів (exit 0).
- **Backend `pylint`**: `uv run --directory backend pylint app` → **`10.00/10`** (exit 0).
- **Backend `pytest`**: `uv run --directory backend pytest` → **`12 passed in 4.64s`** (`test_auth.py`, `test_chat.py`, `test_health.py`, `test_materials.py`, `test_tests.py`).
- **Frontend `next build`**: `npm --prefix frontend run build` → Next.js `15.5.31`, успішна збірка маршрутів `/`, `/login`, `/register`, `/profile`, `/materials`, `/materials/[id]`, `/tests`, `/tests/[id]`, `/chat` (exit 0).

### На чому зупинились / Наступна сесія
- Готово до старту **Фази 6**: динамічна ШІ-генерація навчальних матеріалів (з автоіндексацією у `pgvector`) та персоналізованих тестів під рівень і помилки студента.
