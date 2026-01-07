# Marvel RAG Bot - Telegram бот с RAG системой для MCU

Интеллектуальный Telegram бот для ответов на вопросы о Кинематографической Вселенной Marvel (Earth-199999) с использованием RAG (Retrieval-Augmented Generation).

## Возможности

- � **SБаза знаний MCU**: 57 фильмов и сериалов, 697 документов
- 🔍 **Гибридный поиск**: Semantic search + Keyword boosting (50%)
- 🤖 **Аналитический AI**: Точные ответы на основе контекста
- 🎙️ **Голосовые сообщения**: Поддержка STT через OpenAI Whisper
- 📚 **Цитирование источников**: Автоматическое указание фильмов и годов

## Технические характеристики

### Архитектура

- **Vector DB**: ChromaDB (cosine similarity)
- **Embeddings**: OpenAI text-embedding-3-small (1536 dim)
- **LLM**: OpenAI gpt-4o-mini (temperature=0.1)
- **Metadata DB**: PostgreSQL
- **Chunking**: 1100 символов, overlap 300 (~27%)

### Метрики качества (v0.96)

- **Успешность**: 85% (17/20 вопросов)
- **Faithfulness**: 0.80 (верность контексту)
- **Context Precision**: 0.69 (точность поиска)
- **Answer Relevancy**: 0.70 (релевантность ответов)

## Быстрый старт

### Требования

- Docker и Docker Compose
- OpenAI API ключ
- PostgreSQL (в сети traefik-net)
- Прокси (опционально)

### Установка

1. **Клонируйте репозиторий:**
```bash
git clone <repository-url>
cd marvel_rag_bot
```

2. **Настройте переменные окружения:**
```bash
cp .env.example .env
nano .env
```

Обязательные переменные:
```env
OPENAI_API_KEY=your_openai_api_key
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
POSTGRES_HOST=postgres_db
POSTGRES_DB=marvel_db
POSTGRES_USER=your_user
POSTGRES_PASSWORD=your_password
CHROMA_HOST=chromadb
CHROMA_PORT=8000
```

3. **Запустите ChromaDB:**
```bash
docker-compose up -d chromadb
```

4. **Инициализируйте базу данных:**
```bash
docker-compose run --rm ingestion
```

Это займёт ~10-15 минут. Будет загружено 57 MCU сущностей.

5. **Запустите Telegram бота:**
```bash
docker-compose up -d telegram_bot
```

## Использование

### Telegram бот

Отправьте боту текстовое или голосовое сообщение с вопросом о MCU:

**Примеры вопросов:**
- "Кто такой Танос и какой у него был план?"
- "Как Тони Старк создал свой первый костюм?"
- "Когда познакомились Капитан Америка и Человек-Муравей?"
- "Что случилось с Вижном в конце Войны Бесконечности?"

**Ответ бота включает:**
- Аналитический ответ на основе контекста
- Список источников (фильмы и годы)

### Docker сервисы

```bash
# Запуск ChromaDB
docker-compose up -d chromadb

# Полная загрузка данных
docker-compose run --rm ingestion

# Очистка и перезагрузка базы
docker-compose run --rm purge_and_rebuild
docker-compose run --rm ingestion

# Telegram бот (production)
docker-compose up -d telegram_bot

# Проверка переменных окружения
docker-compose run --rm verify_env
```

## Структура проекта

```
marvel_rag_bot/
├── src/
│   ├── database_init.py          # Инициализация PostgreSQL
│   ├── ingestor.py                # Загрузка данных из Marvel Wiki
│   ├── rag_orchestrator.py        # RAG движок с гибридным поиском
│   ├── telegram_bot.py            # Telegram бот
│   ├── run_ingestion.py           # Скрипт полной загрузки
│   ├── purge_and_rebuild.py       # Очистка базы данных
│   └── verify_env.py              # Проверка конфигурации
├── data/
│   └── chroma/                    # Данные ChromaDB
├── temp_audio/                    # Временные аудиофайлы
├── docker-compose.yml             # Production конфигурация
├── docker-compose.test.yml        # Тестовая конфигурация
├── Dockerfile                     # Docker образ
├── requirements.txt               # Python зависимости
├── .env                           # Переменные окружения
└── README.md                      # Этот файл
```

## Технические детали

### Контекстные заголовки

Каждый чанк содержит метаданные:

```
[ФИЛЬМ: Первый Мститель: Противостояние (2016) | Состав команд: 
Команда Кэпа (Стив Роджерс, Баки Барнс, Скотт Лэнг/Человек-Муравей, ...); 
Команда Старка (Тони Старк, Джеймс Роудс/Воитель, ...)]

[Текст чанка...]
```

### Гибридный поиск

1. **Semantic Search**: Векторный поиск по эмбеддингам (top-50)
2. **Keyword Extraction**: Извлечение ключевых слов из запроса
3. **Keyword Boosting**: Уменьшение distance до 50% при совпадении keywords
4. **Ре-ранкинг**: Сортировка по boosted distance (top-10)

### Системный промпт

Аналитическая система с правилами:
- Использование контекста (прямого и косвенного)
- Логические выводы на основе фактов
- Отказ только при полном отсутствии информации
- Нейтральный информативный стиль
- Обязательное цитирование источников

## Мониторинг и отладка

### Langfuse Observability (v0.97)

Интеграция с Langfuse для трейсинга и анализа производительности RAG pipeline.

**Настройка:**
1. Зарегистрируйтесь на [cloud.langfuse.com](https://cloud.langfuse.com)
2. Создайте проект и получите API ключи
3. Добавьте в `.env`:
```env
LANGFUSE_PUBLIC_KEY=pk-lf-your-public-key
LANGFUSE_SECRET_KEY=sk-lf-your-secret-key
LANGFUSE_HOST=https://cloud.langfuse.com
```

**Запуск мониторинга:**
```bash
docker-compose -f docker-compose.test.yml run --rm monitor_rag_hw
```

**Метрики:**
- Latency: retrieval time + generation time (ms)
- Token usage: input + output + embedding tokens
- Cost estimation: $0.15/1M input, $0.60/1M output, $0.02/1M embeddings

**Трейсы:**
- `Marvel_RAG_Chain`: полный pipeline обработки запроса
- `ChromaDB_Search`: векторный поиск и ре-ранкинг
- `LLM_Generation`: генерация ответа через OpenAI

### Логи

```bash
# Логи Telegram бота
docker logs -f marvel_telegram_bot

# Логи ChromaDB
docker logs -f marvel_chroma

# Логи ingestion
docker-compose run --rm ingestion
```

### Проверка базы данных

```bash
# Количество документов в ChromaDB
docker exec -it marvel_chroma curl http://localhost:8000/api/v1/collections

# Проверка PostgreSQL
docker exec -it postgres_db psql -U your_user -d marvel_db -c "SELECT COUNT(*) FROM marvel_entities;"
```

## Отчёты и документация

- **ANALYTICAL_PROMPT_EVALUATION.md** - Evaluation с аналитическим промптом
- **CHUNK_ANALYSIS_REPORT.md** - Анализ чанков и проблем поиска
- **OPERATION_095_RESULTS.md** - Результаты Operation 0.95 (chunking + hybrid search)
- **STRESS_TEST_20Q_REPORT.md** - Расширенный стресс-тест (20 вопросов)
- **RAG_ORCHESTRATOR_README.md** - Документация RAG Orchestrator

## Производительность

### Время ответа

- Текстовый запрос: ~2-3 секунды
- Голосовой запрос: ~5-7 секунд (включая STT)

### Ресурсы

- ChromaDB: ~500 MB RAM
- Telegram Bot: ~200 MB RAM
- PostgreSQL: ~100 MB RAM

## Известные ограничения

1. **Детальные сюжетные вопросы**: Специфичные детали (номера протоколов, названия заклинаний) могут отсутствовать
2. **Многоходовые вопросы**: Сложные связи между событиями могут быть неточными
3. **Новые фильмы**: База данных требует обновления при выходе новых MCU фильмов

## Roadmap

- [ ] Добавить BM25 для keyword-based поиска
- [ ] Реализовать knowledge graph для сложных связей
- [ ] Добавить поддержку мультимодального поиска (изображения)
- [ ] Создать web-интерфейс
- [ ] Добавить поддержку других языков

## Лицензия

MIT License

## Контакты

Для вопросов и предложений создайте issue в репозитории.

---

**Версия:** v0.96  
**Дата обновления:** 3 января 2026  
**Статус:** Production Ready ✅
