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
