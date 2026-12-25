# AI-Interviewer

Вебплатформа для вивчення ІТ-матеріалів, проходження тестів і розвитку розробників із RAG-ментором на базі **LangChain + Google Gemini API + PostgreSQL (`pgvector`)**.

## Стек

- **Frontend:** Next.js (App Router, TypeScript, Tailwind CSS) + `shadcn/ui`
- **Backend:** FastAPI, SQLAlchemy 2.0 (async), Alembic, LangChain (`langchain-google-genai`), Pylint, Pytest (`uv` / Python 3.12)
- **БД та кеш:** PostgreSQL 16 + `pgvector`, Redis 7
- **Інфраструктура:** Docker & Docker Compose

## Швидкий старт

1. Скопіюй змінні середовища:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(Для RAG/ШІ-функцій у Фазах 4–6 додай свій `GOOGLE_API_KEY` у `.env`.)*

2. Підніми PostgreSQL (`pgvector`) та Redis:
   ```powershell
   docker compose up -d db redis
   ```

3. Запусти Backend локально:
   ```powershell
   uv sync --directory backend
   uv run --directory backend uvicorn app.main:app --reload --port 8000
   ```

4. Запусти Frontend локально:
   ```powershell
   npm --prefix frontend install
   npm --prefix frontend run dev
   ```

5. Повний запуск усіх сервісів у Docker:
   ```powershell
   docker compose up -d --build
   ```

## Контекст розробки та прогрес

- Повна архітектура, команди й актуальний статус етапів: [`AGENTS.md`](AGENTS.md)
- Хронологічний журнал сесій розробки: [`DOCS/SESSION_LOG.md`](DOCS/SESSION_LOG.md)
