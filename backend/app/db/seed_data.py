"""Curated initial knowledge base categories and Markdown study materials."""

SEED_CATEGORIES: list[dict[str, str]] = [
    {
        "slug": "python",
        "name": "Python",
        "description": (
            "Основи мови, асинхронність, структури даних, управління пам'яттю "
            "та оптимізація бекенд-застосунків."
        ),
    },
    {
        "slug": "sql",
        "name": "SQL",
        "description": (
            "Реляційне моделювання, індекси, плани виконання запитів, "
            "віконні функції та транзакції в PostgreSQL."
        ),
    },
    {
        "slug": "docker",
        "name": "Docker",
        "description": (
            "Контейнеризація, Dockerfile, multi-stage збірки, Docker Compose, "
            "безпека та експлуатація в продакшені."
        ),
    },
]

PYTHON_JUNIOR_MD = """# Основи Python: типи даних, змінюваність та колекції

У Python усе є об'єктом. Розуміння різниці між змінюваними (`mutable`) та
незмінюваними (`immutable`) типами допомагає уникати неочевидних багів із
посиланнями, аргументами функцій та ключами словників.

## Ключові типи даних

- **Незмінювані (`immutable`)**: `int`, `float`, `bool`, `str`, `tuple`, `frozenset`, `bytes`.
- **Змінювані (`mutable`)**: `list`, `dict`, `set`, `bytearray`.

> Правило для співбесіди: ключем `dict` або елементом `set` може бути лише
> хешований (`hashable`) об'єкт, тобто такий, чиє значення хешу не змінюється
> протягом життєвого циклу.

## Пастка змінюваного значення за замовчуванням

Значення аргументів за замовчуванням обчислюється **один раз** під час визначення
функції, а не на кожному її виклику.

```python
# Погано: список спільний для всіх викликів
def add_item_bad(item: str, bucket: list[str] = []) -> list[str]:
    bucket.append(item)
    return bucket


# Добре: створюємо новий список для кожного виклику
def add_item_good(item: str, bucket: list[str] | None = None) -> list[str]:
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket
```

## Колекції та складність операцій

| Операція | `list` | `dict` / `set` | `tuple` |
| --- | --- | --- | --- |
| Доступ за індексом | `O(1)` | — | `O(1)` |
| Перевірка `x in c` | `O(n)` | `O(1)` у середньому | `O(n)` |
| Додавання в кінець | `O(1)` аморт. | `O(1)` у середньому | Неможливо |

## Питання для самоперевірки

1. Чим відрізняється оператор `==` від `is`?
2. Чому `tuple`, який містить `list`, не можна використати як ключ словника?
3. У чому різниця між поверхневим (`copy`) та глибоким (`deepcopy`) копіюванням?
"""

PYTHON_MIDDLE_MD = """# Асинхронність у Python: asyncio, Event Loop та конкурентність

Модуль `asyncio` реалізує кооперативну багатозадачність в одному потоці. Це
ідеально підходить для **I/O-bound** задач: HTTP-запитів, запитів до бази даних,
роботи з Redis та чергами повідомлень.

## Як працює Event Loop

Цикл подій (`Event Loop`) керує виконанням корутин (`async def`). Коли корутина
доходить до `await`, вона добровільно віддає керування циклу подій, дозволяючи
виконувати інші готові задачі, поки триває очікування вводу-виводу.

## Паралельний запуск задач через `TaskGroup`

Починаючи з Python 3.11, для структурованої конкурентності рекомендується
використовувати `asyncio.TaskGroup` замість ручного керування завданнями.

```python
import asyncio


async def fetch_profile(user_id: int) -> dict[str, int]:
    await asyncio.sleep(0.1)
    return {"user_id": user_id}


async def load_dashboard(user_id: int) -> tuple[dict[str, int], dict[str, int]]:
    async with asyncio.TaskGroup() as tg:
        profile_task = tg.create_task(fetch_profile(user_id))
        stats_task = tg.create_task(fetch_profile(user_id))
    return profile_task.result(), stats_task.result()
```

## Типові помилки в продакшені

- **Блокування Event Loop**: виклик `time.sleep()`, важкого `requests.get()` або
  синхронного SQL усередині `async def` зупиняє всі запити воркера.
- **Витік неконтрольованих задач**: `asyncio.create_task()` без збереження
  посилання може бути знищено збирачем сміття до завершення.
- **Відсутність таймаутів**: завжди огортайте зовнішні I/O-виклики у
  `asyncio.wait_for()` або `asyncio.timeout()`.

> Для CPU-bound обчислень `asyncio` не дає прискорення — використовуйте
> `ProcessPoolExecutor` або виносьте задачу в окремого воркера.

## Питання для самоперевірки

1. Чим відрізняється `asyncio.gather()` від `asyncio.TaskGroup` при винятку?
2. Як безпечно викликати синхронну функцію з асинхронного коду?
3. Чому `Semaphore` важливий при масових зовнішніх HTTP-викликах?
"""

PYTHON_SENIOR_MD = """# Управління пам'яттю, GIL та оптимізація продуктивності CPython

Розуміння внутрішньої будови CPython дозволяє діагностувати витоки пам'яті,
прибирати вузькі місця під навантаженням і коректно масштабувати вебсервіси.

## Підрахунок посилань і збирач сміття

CPython використовує комбінований підхід:

1. **Reference Counting**: кожен об'єкт зберігає лічильник `ob_refcnt`. Щойно
   він падає до `0`, пам'ять звільняється миттєво.
2. **Cyclic Garbage Collector**: трипоколінчастий (`gen 0`, `gen 1`, `gen 2`)
   збирач виявляє та очищує циклічні посилання, які не може прибрати refcount.

## GIL та стратегії масштабування

Global Interpreter Lock (`GIL`) гарантує, що лише один потік виконує байткод
Python одночасно. Під час системних I/O-операцій GIL звільняється, але для
CPU-навантаження необхідні кілька процесів.

```python
class Point:
    __slots__ = ("x", "y")

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
```

Використання `__slots__` прибирає словник `__dict__` у кожного екземпляра, що
суттєво зменшує споживання RAM при мільйонах об'єктів.

## Інструменти профілювання

- **`cProfile` / `py-spy`**: пошук функцій, де витрачається найбільше CPU-часу.
- **`tracemalloc`**: відстеження алокацій пам'яті та виявлення витоків.
- **Генератори**: заміна списків на ліниву ітерацію при обробці великих файлів.

> Оптимізуйте лише після вимірювань. Найчастіше вузьким місцем вебзастосунку
> є запити до БД або серіалізація, а не синтаксичні мікрооптимізації Python.

## Питання для самоперевірки

1. Чому циклічні посилання не звільняються самим підрахунком посилань?
2. Коли варто запускати кілька воркерів Uvicorn/Gunicorn замість потоків?
3. Яку роль відіграє пул пам'яті `pymalloc` для малих об'єктів?
"""

SQL_JUNIOR_MD = """# Основи SQL: фільтрація, агрегація та типи JOIN-з'єднань

Декларативний SQL описує **що** потрібно отримати, а оптимізатор бази даних
вирішує **як** саме це виконати. Розуміння логічного порядку виконання запиту
одразу прояснює поведінку `WHERE`, `GROUP BY` та `HAVING`.

## Логічний порядок виконання запиту

1. `FROM` та `JOIN` — формування вихідного набору рядків.
2. `WHERE` — фільтрація окремих рядків **до** групування.
3. `GROUP BY` — об'єднання рядків у групи.
4. `HAVING` — фільтрація вже сформованих груп.
5. `SELECT` — обчислення вихідних колонок та аліасів.
6. `ORDER BY` та `LIMIT` — сортування й обмеження результату.

## Типи JOIN-з'єднань

| Тип JOIN | Що повертає |
| --- | --- |
| `INNER JOIN` | Лише рядки, які мають пару в обох таблицях |
| `LEFT JOIN` | Усі рядки лівої таблиці та збіги правої (або `NULL`) |
| `RIGHT JOIN` | Усі рядки правої таблиці та збіги лівої |
| `FULL JOIN` | Усі рядки обох таблиць |

## Приклад агрегації з фільтрацією

```sql
SELECT
    c.name AS category_name,
    COUNT(m.id) AS total_materials
FROM categories AS c
LEFT JOIN materials AS m ON m.category_id = c.id
GROUP BY c.id, c.name
HAVING COUNT(m.id) >= 1
ORDER BY total_materials DESC;
```

> Порада: при використанні `LEFT JOIN` переносити умову для правої таблиці в
> `WHERE` небезпечно — це може непомітно перетворити запит на `INNER JOIN`.

## Питання для самоперевірки

1. Чому не можна фільтрувати агрегатну функцію `COUNT(*)` у секції `WHERE`?
2. Чим відрізняється `COUNT(*)` від `COUNT(column_name)`?
3. Яка різниця між `UNION` та `UNION ALL`?
"""

SQL_MIDDLE_MD = """# Індекси в PostgreSQL, EXPLAIN ANALYZE та віконні функції

Коли таблиці виростають до мільйонів рядків, продуктивність запитів залежить від
правильних індексів і вміння читати план виконання PostgreSQL.

## Основні типи індексів

- **B-Tree** (за замовчуванням): рівність, діапазони (`<`, `>`, `BETWEEN`),
  сортування `ORDER BY`.
- **GIN**: інвертований індекс для `JSONB`, масивів і повнотекстового пошуку.
- **HNSW (`pgvector`)**: наближений пошук найближчих сусідів для векторів.
- **Частковий індекс (`WHERE`)**: індексує лише потрібну підмножину рядків.

## Аналіз плану через `EXPLAIN ANALYZE`

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title
FROM materials
WHERE category_id = 1 AND level = 'middle'
ORDER BY created_at DESC
LIMIT 20;
```

Звертайте увагу на:

- `Seq Scan` на великих таблицях, де очікується `Index Scan`.
- Велику різницю між оціночним (`rows`) і фактичним (`actual rows`) числом.
- `Buffers: shared read` — кількість сторінок, зчитаних із диска замість кешу.

## Віконні функції

Віконні функції обчислюють значення по групі рядків **без згортання** результату
в один рядок, на відміну від `GROUP BY`.

```sql
SELECT
    category_id,
    title,
    created_at,
    ROW_NUMBER() OVER (
        PARTITION BY category_id
        ORDER BY created_at DESC
    ) AS rn
FROM materials;
```

> Складений індекс `(a, b)` ефективно працює для умов по `a` та `(a, b)`, але
> зазвичай не використовується для фільтрації лише по `b`.

## Питання для самоперевірки

1. Чому зайві індекси уповільнюють `INSERT`, `UPDATE` і `DELETE`?
2. Чим відрізняються `ROW_NUMBER()`, `RANK()` та `DENSE_RANK()`?
3. Коли `Seq Scan` швидший за `Index Scan`?
"""

SQL_SENIOR_MD = """# Транзакції, рівні ізоляції, MVCC та блокування в PostgreSQL

Надійна робота високонавантаженого бекенду неможлива без розуміння того, як
PostgreSQL забезпечує ізоляцію конкурентних транзакцій та уникає втрачених
оновлень.

## MVCC (Multi-Version Concurrency Control)

У PostgreSQL читачі не блокують записувачів, а записувачі не блокують читачів.
Кожне оновлення створює нову версію рядка (`tuple`) зі службовими полями
`xmin` та `xmax`. Застарілі версії (`dead tuples`) згодом прибирає `VACUUM`.

## Рівні ізоляції SQL у PostgreSQL

| Рівень | Dirty Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- | --- |
| `READ COMMITTED` (дефолт) | Ні | Можливо | Можливо |
| `REPEATABLE READ` | Ні | Ні | Ні (в PostgreSQL) |
| `SERIALIZABLE` | Ні | Ні | Ні |

## Песимістичне блокування для критичних операцій

```sql
BEGIN;

SELECT id, score
FROM test_attempts
WHERE id = 101
FOR UPDATE;

UPDATE test_attempts
SET score = score + 1
WHERE id = 101;

COMMIT;
```

Для фонових черг на базі БД використовуйте `FOR UPDATE SKIP LOCKED`, щоб кілька
воркерів не чекали один на одного на одному рядку.

> При `REPEATABLE READ` або `SERIALIZABLE` застосунок обов'язково має вміти
> повторювати транзакцію при помилці `serialization_failure` (`SQLSTATE 40001`).

## Питання для самоперевірки

1. Чому в PostgreSQL немає явища Dirty Read навіть на `READ COMMITTED`?
2. Як виникає `deadlock` і як PostgreSQL його розв'язує?
3. Чим небезпечні довгі відкриті транзакції (`idle in transaction`)?
"""

DOCKER_JUNIOR_MD = """# Основи Docker: образи, контейнери, шари та базовий Dockerfile

Docker дозволяє запакувати застосунок разом із усіма системними бібліотеками,
залежностями та налаштуваннями, щоб він однаково працював на машині розробника,
у CI та в продакшені.

## Образ проти контейнера

- **Image (образ)**: незмінний шаблон лише для читання, що складається з шарів.
- **Container (контейнер)**: запущений екземпляр образу з тонким шаром для запису.
- **Volume (том)**: персистентне сховище даних, яке переживає перезапуск чи
  видалення контейнера.

## Базовий Dockerfile із правильним кешуванням шарів

Найбільш стабільні інструкції розташовують вище, а код застосунку — нижче, щоб
Docker перевикористовував кеш залежностей при кожній правці коду.

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Корисні команди щоденної роботи

- `docker compose up -d db redis` — запуск залежних сервісів у фоні.
- `docker compose ps` — перевірка статусу та `healthy`-станів контейнерів.
- `docker compose logs -f backend` — перегляд логів у реальному часі.

> Завжди додавайте `.dockerignore` (`.git`, `node_modules`, `.venv`, `.env`),
> щоб не збільшувати контекст збірки й не копіювати секрети в образ.

## Питання для самоперевірки

1. Чим відрізняється `CMD` від `ENTRYPOINT`?
2. Чому змінні секретів не можна передавати через `ARG` або `ENV` у Dockerfile?
3. Як зберегти дані PostgreSQL при перестворенні контейнера?
"""

DOCKER_MIDDLE_MD = """# Multi-stage збірки та оркестрація сервісів у Docker Compose

У продакшені важливо тримати образи компактними, швидкими для деплою та без
зайвих інструментів збірки. Multi-stage збірки вирішують цю задачу без
ускладнення інфраструктури.

## Multi-stage Dockerfile для Next.js

Перший етап компілює TypeScript і збирає production-бандл, а другий копіює лише
необхідні артефакти для запуску.

```dockerfile
FROM node:22-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production

COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

EXPOSE 3000
CMD ["node", "server.js"]
```

## Надійний порядок запуску у Docker Compose

Опція `depends_on` без `healthcheck` чекає лише старту контейнера, а не
готовності бази даних приймати з'єднання.

```yaml
services:
  backend:
    build: ./backend
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
```

> Використання `npm ci` замість `npm install` у Docker-збірці гарантує
> детерміноване встановлення точно тих версій пакетів, які зафіксовані у lockfile.

## Питання для самоперевірки

1. На скільки і за рахунок чого зменшується розмір образу з multi-stage збіркою?
2. Як контейнери знаходять один одного в мережі Docker Compose?
3. Чим відрізняється `bind mount` від `named volume`?
"""

DOCKER_SENIOR_MD = """# Безпека контейнерів, ліміти ресурсів та експлуатація в продакшені

Контейнер за замовчуванням не є віртуальною машиною: він використовує ядро
хоста. Неправильна конфігурація прав або відсутність лімітів може призвести до
компрометації сервісу чи падіння сусідніх контейнерів.

## Ключові принципи безпеки

1. **Запуск від non-root користувача**: зменшує ризики при вразливостях коду.
2. **Мінімальні базові образи**: `slim`, `alpine` або `distroless` замість
   повного `ubuntu`.
3. **Read-only файлова система**: монтуйте лише конкретні каталоги для запису.
4. **Фіксація версій образів**: уникайте тегу `latest` у продакшені.

```dockerfile
FROM python:3.12-slim

RUN addgroup --system app && adduser --system --ingroup app app
WORKDIR /app

COPY --chown=app:app . .
USER app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Ліміти ресурсів і Graceful Shutdown

- **Пам'ять і CPU**: задавайте ліміти, щоб витік пам'яті в одному сервісі не
  спричинив OOM-kill інших процесів на хості.
- **Сигнал `SIGTERM`**: процес має запускатися як PID 1 (exec-форма `CMD [...]`),
  щоб коректно отримувати `SIGTERM` і закривати активні з'єднання до БД.
- **Сканування образів**: регулярно перевіряйте шари на відомі CVE (наприклад,
  через Trivy) у CI-пайплайні.

> Shell-форма `CMD "uvicorn ..."` запускає `/bin/sh -c`, який часто не передає
> сигнали завершення дочірньому процесу. Завжди використовуйте JSON exec-форму.

## Питання для самоперевірки

1. Які два механізми ядра Linux лежать в основі ізоляції контейнерів?
2. Чому `exec`-форма `CMD` важлива для zero-downtime деплою?
3. Яку проблему вирішує `stop_grace_period` у Docker Compose?
"""

SEED_MATERIALS: list[dict[str, str]] = [
    {
        "category_slug": "python",
        "level": "junior",
        "title": "Основи Python: типи даних, змінюваність та колекції",
        "content_md": PYTHON_JUNIOR_MD,
    },
    {
        "category_slug": "python",
        "level": "middle",
        "title": "Асинхронність у Python: asyncio, Event Loop та конкурентність",
        "content_md": PYTHON_MIDDLE_MD,
    },
    {
        "category_slug": "python",
        "level": "senior",
        "title": "Управління пам'яттю, GIL та оптимізація продуктивності CPython",
        "content_md": PYTHON_SENIOR_MD,
    },
    {
        "category_slug": "sql",
        "level": "junior",
        "title": "Основи SQL: фільтрація, агрегація та типи JOIN-з'єднань",
        "content_md": SQL_JUNIOR_MD,
    },
    {
        "category_slug": "sql",
        "level": "middle",
        "title": "Індекси в PostgreSQL, EXPLAIN ANALYZE та віконні функції",
        "content_md": SQL_MIDDLE_MD,
    },
    {
        "category_slug": "sql",
        "level": "senior",
        "title": "Транзакції, рівні ізоляції, MVCC та блокування в PostgreSQL",
        "content_md": SQL_SENIOR_MD,
    },
    {
        "category_slug": "docker",
        "level": "junior",
        "title": "Основи Docker: образи, контейнери, шари та базовий Dockerfile",
        "content_md": DOCKER_JUNIOR_MD,
    },
    {
        "category_slug": "docker",
        "level": "middle",
        "title": "Multi-stage збірки та оркестрація сервісів у Docker Compose",
        "content_md": DOCKER_MIDDLE_MD,
    },
    {
        "category_slug": "docker",
        "level": "senior",
        "title": "Безпека контейнерів, ліміти ресурсів та експлуатація в продакшені",
        "content_md": DOCKER_SENIOR_MD,
    },
]
