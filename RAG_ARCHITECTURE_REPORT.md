# Marvel RAG Assistant - Architecture Report

**Версия**: v0.97  
**Дата**: 2026-01-05  
**Статус**: Production Ready

---

## Executive Summary

Marvel RAG Assistant — это интеллектуальная система вопросов-ответов о Кинематографической Вселенной Marvel (Earth-199999), построенная на архитектуре RAG (Retrieval-Augmented Generation). Система обеспечивает точные, контекстуальные ответы с автоматическим цитированием источников, поддержкой голосовых сообщений и полным observability через Langfuse.

**Ключевые показатели**:
- 📚 База знаний: 57 фильмов/сериалов, 776 документов
- ⚡ Среднее время ответа: 6.3 секунды
- 💰 Средняя стоимость: $0.000371 за запрос
- 🎯 Точность: 85% успешных ответов (17/20 в стресс-тесте)
- 📊 Метрики качества: Faithfulness 0.80, Context Precision 0.69

---

## 1. Архитектурный обзор

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                            │
│  ┌──────────────────┐         ┌──────────────────┐             │
│  │  Telegram Bot    │         │  Voice Messages  │             │
│  │  (Text Input)    │         │  (STT: Whisper)  │             │
│  └────────┬─────────┘         └────────┬─────────┘             │
└───────────┼──────────────────────────────┼───────────────────────┘
            │                              │
            └──────────────┬───────────────┘
                           │
┌──────────────────────────▼────────────────────────────────────────┐
│                    RAG ORCHESTRATOR                                │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  1. Query Processing & Keyword Extraction                │    │
│  │  2. Hybrid Search (Semantic + Keyword Boosting)          │    │
│  │  3. Context Formatting with Metadata Headers             │    │
│  │  4. LLM Generation with History Management               │    │
│  │  5. Source Citation & Response Formatting                │    │
│  └──────────────────────────────────────────────────────────┘    │
└───────────────────────────────────────────────────────────────────┘
            │                              │
            ▼                              ▼
┌─────────────────────┐        ┌─────────────────────┐
│   VECTOR DATABASE   │        │    METADATA DB      │
│                     │        │                     │
│  ChromaDB (HTTP)    │        │  PostgreSQL         │
│  - 776 documents    │        │  - 57 entities      │
│  - Cosine similarity│        │  - Release years    │
│  - HNSW index       │        │  - Content types    │
└─────────────────────┘        └─────────────────────┘
            │                              │
            ▼                              ▼
┌─────────────────────────────────────────────────────┐
│              EXTERNAL SERVICES                       │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │   OpenAI     │  │   Langfuse   │  │   Proxy   │ │
│  │ - Embeddings │  │ - Tracing    │  │ (Optional)│ │
│  │ - Chat       │  │ - Metrics    │  │           │ │
│  │ - Whisper    │  │ - Cost       │  │           │ │
│  └──────────────┘  └──────────────┘  └───────────┘ │
└─────────────────────────────────────────────────────┘
```


### 1.2 Technology Stack

| Компонент | Технология | Версия | Назначение |
|-----------|-----------|--------|------------|
| **Vector DB** | ChromaDB | 0.5.23 | Векторное хранилище для semantic search |
| **Metadata DB** | PostgreSQL | - | Хранение метаданных фильмов/сериалов |
| **Embeddings** | OpenAI text-embedding-3-small | - | 1536-мерные векторы |
| **LLM** | OpenAI gpt-4o-mini | - | Генерация ответов |
| **STT** | OpenAI Whisper-1 | - | Распознавание голоса |
| **Bot Framework** | python-telegram-bot | 22.5 | Telegram интеграция |
| **Observability** | Langfuse | 3.11.2 | Трейсинг и метрики |
| **Orchestration** | Docker Compose | - | Контейнеризация |
| **Language** | Python | 3.11 | Основной язык |

---

## 2. Компоненты системы

### 2.1 RAG Orchestrator (`src/rag_orchestrator.py`)

**Назначение**: Центральный компонент, координирующий весь RAG pipeline.

**Основные методы**:

```python
class MCURAGOrchestrator:
    def __init__(self):
        # Инициализация OpenAI client с Langfuse wrapper
        # Подключение к ChromaDB
        # Инициализация истории диалога
    
    def transcribe_audio(self, file_path: str) -> str:
        # STT через OpenAI Whisper-1
    
    def embed_query(self, query: str) -> List[float]:
        # Генерация эмбеддинга через OpenAI
    
    def _extract_keywords(self, query: str) -> List[str]:
        # Извлечение ключевых слов для keyword boosting
    
    def _keyword_boost_score(self, text: str, keywords: List[str]) -> float:
        # Вычисление boost score (0.0 - 1.0)
    
    def search_context(self, query: str, top_k: int = 10) -> List[Dict]:
        # Гибридный поиск (semantic + keyword boosting)
    
    def generate_response(self, user_query: str, search_results: List[Dict]) -> str:
        # Генерация ответа через LLM с историей
    
    def process_user_input(self, input_data: str, input_type: Literal['text', 'voice']) -> str:
        # Главный обработчик запросов
```

**Особенности**:
- Langfuse OpenAI wrapper для автоматического трейсинга
- История диалога (последние 5 пар User/Assistant)
- Контекстные заголовки для каждого чанка
- Keyword filtering для вопросов о встречах персонажей


### 2.2 Hybrid Search Algorithm

**Алгоритм гибридного поиска** (Semantic + Keyword Boosting):

```
1. KEYWORD EXTRACTION
   ├─ Извлечение специфичных терминов MCU
   ├─ Примеры: "пещер", "костюм", "танос", "камн"
   └─ Группировка синонимов (Капитан Америка = Стив Роджерс = Кэп)

2. SEMANTIC SEARCH
   ├─ Генерация эмбеддинга запроса (OpenAI)
   ├─ Поиск в ChromaDB (cosine similarity)
   ├─ Получение top-50 результатов
   └─ Включение метаданных (title, year, entity_id)

3. KEYWORD BOOSTING
   ├─ Для каждого чанка:
   │  ├─ Подсчёт совпадений ключевых слов
   │  ├─ Вычисление keyword_score (0.0 - 1.0)
   │  └─ Применение boost: distance * (1.0 - 0.5 * keyword_score)
   └─ Результат: уменьшение distance до 50% при полном совпадении

4. KEYWORD FILTERING (для вопросов о встречах)
   ├─ Детекция паттернов: "познакомились", "встретились", "впервые"
   ├─ Извлечение имён персонажей
   ├─ Фильтрация: оставить только чанки с ОБОИМИ персонажами
   └─ Если найдено 0 чанков → использовать все результаты

5. RE-RANKING
   ├─ Сортировка по boosted distance (ascending)
   ├─ Выбор top-10 результатов
   └─ Логирование топ-3 для отладки
```

**Пример работы**:
```
Query: "Кто такой Капитан Америка?"
Keywords: ['капитан америка', 'captain america', 'стив роджерс', 'кэп']

Результаты:
1. Первый Мститель (2011) | Distance: 0.3841 (orig: 0.4390) | Keyword: 0.25
2. Первый Мститель (2011) | Distance: 0.3939 (orig: 0.5252) | Keyword: 0.50
3. Капитан Америка: Новый мир (2025) | Distance: 0.3955 (orig: 0.5273) | Keyword: 0.50
```

**Преимущества**:
- ✅ Улучшает Context Precision на 15.5%
- ✅ Решает проблему синонимов (Iron Man 1 vs Iron Man 2)
- ✅ Находит специфичные термины ("пещера Афганистана")


### 2.3 Data Ingestion Pipeline (`src/ingestor.py`)

**Процесс загрузки данных**:

```
1. DATA SOURCE
   ├─ Marvel Fandom Wiki (https://marvel.fandom.com)
   ├─ Фильтрация: Earth-199999 (MCU only)
   └─ Категории: Films, TV Series, Specials

2. CONTENT EXTRACTION
   ├─ Парсинг HTML через mwparserfromhell
   ├─ Извлечение текста, персонажей, дат
   ├─ Очистка от wiki-разметки
   └─ Валидация данных

3. METADATA ENRICHMENT
   ├─ Создание контекстных заголовков
   ├─ Пример: "[ФИЛЬМ: Железный Человек (2008) | ПЕРСОНАЖИ: Тони Старк, ...]"
   ├─ Специальная обработка для "Противостояние" (составы команд)
   └─ Сохранение в PostgreSQL

4. CHUNKING
   ├─ Chunk size: 1100 символов
   ├─ Chunk overlap: 300 символов (~27%)
   ├─ Стратегия: RecursiveCharacterTextSplitter
   └─ Результат: 776 чанков из 57 сущностей

5. EMBEDDING GENERATION
   ├─ Модель: text-embedding-3-small (1536 dim)
   ├─ Batch processing для эффективности
   └─ Стоимость: ~$0.02 за 1M токенов

6. VECTOR STORAGE
   ├─ Загрузка в ChromaDB
   ├─ Коллекция: "marvel_content"
   ├─ Индекс: HNSW (Hierarchical Navigable Small World)
   └─ Метрика: Cosine similarity
```

**Статистика базы знаний**:
- Сущностей: 57 (фильмы + сериалы)
- Документов: 776 чанков
- Временной диапазон: 2008-2025
- Средний размер чанка: ~1100 символов
- Overlap: ~300 символов


### 2.4 LLM Generation Strategy

**Системный промпт** (Аналитический подход):

```
Ты — аналитическая система ответов на вопросы по Кинематографической 
Вселенной Marvel (Земля-199999). Твоя задача — предоставлять точную 
информацию на основе предоставленного КОНТЕКСТА.

ПРАВИЛА ОТВЕТА:

1. ИСПОЛЬЗОВАНИЕ КОНТЕКСТА:
   Внимательно проанализируй все предоставленные фрагменты текста. 
   Если в них содержится информация, прямо или косвенно отвечающая 
   на вопрос — используй её для формирования ответа.

2. ЛОГИЧЕСКИЙ ВЫВОД:
   Тебе разрешено делать выводы на основе фактов из контекста. 
   Избегай необоснованных отказов "информации нет", если герои 
   или события упомянуты.

3. ОТКАЗ ОТ ОТВЕТА:
   Формулу "Информации в базе данных нет" используй ТОЛЬКО в том случае, 
   если в предоставленном контексте нет вообще никаких упоминаний 
   искомых персонажей или событий.

4. СТИЛЬ:
   Соблюдай нейтральный, информативный и лаконичный тон.

5. ИСТОЧНИКИ:
   В конце ответа всегда перечисляй названия фильмов и годы из 
   метаданных использованных чанков.
```

**Параметры генерации**:
- Model: `gpt-4o-mini`
- Temperature: `0.1` (низкая для детерминированности)
- Max tokens: `800`
- Top-p: `0.1` (дополнительное ограничение креативности)

**Формат промпта**:
```
КОНТЕКСТ ДАННЫХ:
[Источник 1: Железный Человек (2008)]
[ФИЛЬМ: Железный Человек (2008) | ПЕРСОНАЖИ: Тони Старк, ...]
<текст чанка>

[Источник 2: ...]
...

ИСТОРИЯ ДИАЛОГА:
Сообщение 1:
Пользователь: <предыдущий вопрос>
Ассистент: <предыдущий ответ>

Вопрос пользователя: <текущий вопрос>
```

**История диалога**:
- Хранение: последние 5 пар User/Assistant
- Формат: список словарей `{'user': str, 'assistant': str}`
- Очистка: автоматическая при превышении лимита
- Использование: добавляется в промпт для контекстуальных вопросов


### 2.5 Telegram Bot Interface (`src/telegram_bot.py`)

**Функциональность**:
- ✅ Обработка текстовых сообщений
- ✅ Обработка голосовых сообщений (STT через Whisper)
- ✅ Команды: `/start`, `/help`, `/clear` (очистка истории)
- ✅ Асинхронная обработка запросов
- ✅ Индикатор "печатает..." во время обработки

**Архитектура**:
```python
class MarvelRAGBot:
    def __init__(self):
        self.orchestrator = MCURAGOrchestrator()
        self.application = Application.builder().token(TOKEN).build()
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Обработка текстовых сообщений
        # Отправка в orchestrator
        # Возврат ответа пользователю
    
    async def handle_voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Скачивание голосового сообщения
        # Транскрипция через Whisper
        # Обработка как текстового запроса
    
    async def clear_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Очистка истории диалога
```

**Особенности**:
- Временные файлы для голоса: `temp_audio/`
- Автоматическая очистка после обработки
- Обработка ошибок с user-friendly сообщениями
- Логирование всех взаимодействий

---

## 3. Observability & Monitoring

### 3.1 Langfuse Integration

**Компоненты трейсинга**:

```
Marvel_RAG_Chain (root)
├── Embedding Generation (OpenAI)
│   ├── Model: text-embedding-3-small
│   ├── Input: user query
│   └── Output: 1536-dim vector
│
├── ChromaDB Search
│   ├── Vector similarity search
│   ├── Keyword boosting
│   └── Re-ranking
│
└── LLM Generation (OpenAI)
    ├── Model: gpt-4o-mini
    ├── Input: context + query + history
    └── Output: answer + sources
```

**Метрики**:
- **Latency**: Retrieval time, Generation time, Total time
- **Token Usage**: Input tokens, Output tokens, Embedding tokens
- **Cost**: Per-request cost breakdown (input/output/embedding)
- **Quality**: User feedback (если интегрировано)

**Langfuse OpenAI Wrapper**:
```python
from langfuse.openai import OpenAI

# Автоматический трейсинг всех вызовов OpenAI
client = OpenAI(api_key=OPENAI_API_KEY, http_client=http_client)

# Все вызовы автоматически логируются в Langfuse:
# - embeddings.create()
# - chat.completions.create()
# - audio.transcriptions.create()
```


### 3.2 Performance Metrics (v0.97)

**Latency Breakdown**:
| Компонент | Среднее время | % от Total | Оптимизация |
|-----------|---------------|------------|-------------|
| Retrieval | 1,957.95 ms | 31% | ✅ Оптимально |
| Generation | 5,670.10 ms | 69% | ⚠️ Можно улучшить через streaming |

**Token Usage**:
| Тип | Среднее | % от Total | Стоимость |
|-----|---------|------------|-----------|
| Input | 1,898 | 92.5% | $0.000285 |
| Output | 144 | 7.0% | $0.000086 |
| Embedding | 9 | 0.5% | $0.000000 |

**Cost Analysis**:
- Средняя стоимость запроса: **$0.000371**
- 1,000 запросов: **$0.37**
- 10,000 запросов/день: **$3.70/день** или **$111/месяц**

**Quality Metrics** (RAGAS Evaluation):
| Метрика | Значение | Описание |
|---------|----------|----------|
| Faithfulness | 0.80 | Верность контексту (нет галлюцинаций) |
| Context Precision | 0.69 | Точность поиска релевантных чанков |
| Answer Relevancy | 0.70 | Релевантность ответа запросу |
| Success Rate | 85% | 17/20 в стресс-тесте |

---

## 4. Data Flow

### 4.1 Request Processing Flow

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. USER INPUT                                                    │
│    ├─ Text: "Кто помог Тони Старку собрать первый реактор?"    │
│    └─ Voice: <audio file> → Whisper STT → Text                 │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│ 2. QUERY PROCESSING                                              │
│    ├─ Keyword extraction: ['первый', 'реактор', 'тони старк']  │
│    ├─ Embedding generation: [0.123, -0.456, ...] (1536 dim)    │
│    └─ History retrieval: last 5 turns                           │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│ 3. HYBRID SEARCH                                                 │
│    ├─ Semantic search: ChromaDB.query(embedding, n=50)         │
│    ├─ Keyword boosting: distance * (1.0 - 0.5 * keyword_score) │
│    ├─ Keyword filtering: if "познакомились" → filter by chars  │
│    └─ Re-ranking: sort by boosted_distance, take top-10        │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│ 4. CONTEXT FORMATTING                                            │
│    ├─ For each chunk:                                           │
│    │  ├─ Add header: [ФИЛЬМ: Title (Year) | ПЕРСОНАЖИ: ...]   │
│    │  └─ Add text content                                       │
│    ├─ Format history: "Сообщение 1: User: ... Assistant: ..."  │
│    └─ Combine: CONTEXT + HISTORY + QUERY                        │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│ 5. LLM GENERATION                                                │
│    ├─ Model: gpt-4o-mini                                        │
│    ├─ Temperature: 0.1                                          │
│    ├─ Max tokens: 800                                           │
│    └─ System prompt: Аналитическая система                      │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│ 6. RESPONSE FORMATTING                                           │
│    ├─ Extract answer from LLM                                   │
│    ├─ Add sources: "📚 Источники: Film1 (Year1), Film2..."    │
│    ├─ Update history: append (user_query, assistant_response)  │
│    └─ Return to user                                            │
└─────────────────────────────────────────────────────────────────┘
```


### 4.2 Example Request Trace

**Query**: "Кто помог Тони Старку собрать первый реактор?"

**Step 1: Keyword Extraction**
```
Keywords: ['первый', 'first', 'origin', 'железный человек', 'iron man', 'тони старк']
```

**Step 2: Embedding Generation**
```
Input: "Кто помог Тони Старку собрать первый реактор?"
Model: text-embedding-3-small
Output: [0.0234, -0.0156, 0.0789, ...] (1536 dimensions)
Latency: ~150ms
Cost: $0.000000 (negligible)
```

**Step 3: ChromaDB Search**
```
Query: embedding vector
n_results: 50
Results (top-3 after boosting):
1. Железный Человек 2 (2010) | Distance: 0.4431 (orig: 0.4834) | Keyword: 0.17
2. Железный Человек 2 (2010) | Distance: 0.4751 (orig: 0.5183) | Keyword: 0.17
3. Железный Человек 2 (2010) | Distance: 0.4774 (orig: 0.4774) | Keyword: 0.00
Latency: ~2,400ms
```

**Step 4: Context Formatting**
```
[Источник 1: Железный Человек 2 (2010)]
[ФИЛЬМ: Железный Человек 2 (2010) | ПЕРСОНАЖИ: Тони Старк, Джеймс Роудс, ...]
<текст чанка о создании первого реактора>

[Источник 2: ...]
...

ИСТОРИЯ ДИАЛОГА:
История диалога пуста (это первое сообщение).

Вопрос пользователя: Кто помог Тони Старку собрать первый реактор?
```

**Step 5: LLM Generation**
```
Model: gpt-4o-mini
Temperature: 0.1
Input tokens: 1,898
Output tokens: 111
Latency: ~6,400ms
Cost: $0.000351

Response: "Тони Старк собрал свой первый реактор самостоятельно, 
однако он использовал наработки своего отца, Говарда Старка..."
```

**Step 6: Final Response**
```
Тони Старк собрал свой первый реактор самостоятельно, однако он 
использовал наработки своего отца, Говарда Старка...

---
📚 Источники: Железный Человек 2 (2010), Железный Человек (2008)
```

**Total Metrics**:
- Total Time: 8,894.8 ms (~8.9 seconds)
- Total Tokens: 2,018
- Total Cost: $0.000351

---

## 5. Configuration & Deployment

### 5.1 Environment Variables

```bash
# OpenAI Configuration
OPENAI_API_KEY=sk-proj-...

# Telegram Bot
TELEGRAM_BOT_TOKEN=8134222724:...

# PostgreSQL
DB_HOST=postgres_db
DB_PORT=5432
DB_NAME=multimodal_assistant_db
DB_USER=assis_user
DB_PASSWORD=...

# ChromaDB
CHROMA_HOST=chromadb
CHROMA_PORT=8000

# Langfuse Observability
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com

# Proxy (Optional)
PROXY_URL=http://user:pass@host:port
NO_PROXY=localhost,127.0.0.1,chromadb,postgres_db
```


### 5.2 Docker Compose Architecture

```yaml
services:
  # Vector Database
  chromadb:
    image: chromadb/chroma:0.5.23
    volumes:
      - ./data/chroma:/chroma/chroma
    networks:
      - traefik-net
    restart: always

  # Telegram Bot (Production)
  telegram_bot:
    build: .
    env_file: .env
    command: python src/telegram_bot.py
    depends_on:
      - chromadb
    networks:
      - traefik-net
    restart: always

  # Data Ingestion (One-time)
  ingestion:
    build: .
    env_file: .env
    command: python src/run_ingestion.py
    depends_on:
      - chromadb
    networks:
      - traefik-net

  # Database Purge & Rebuild
  purge_and_rebuild:
    build: .
    env_file: .env
    command: python src/purge_and_rebuild.py
    depends_on:
      - chromadb
    networks:
      - traefik-net

networks:
  traefik-net:
    external: true
```

### 5.3 Deployment Steps

```bash
# 1. Настройка окружения
cp .env.example .env
nano .env  # Заполнить API ключи

# 2. Запуск ChromaDB
docker-compose up -d chromadb

# 3. Инициализация базы данных
docker-compose run --rm ingestion

# 4. Запуск Telegram бота
docker-compose up -d telegram_bot

# 5. Проверка логов
docker logs -f marvel_telegram_bot

# 6. Мониторинг (опционально)
docker-compose -f docker-compose.test.yml run --rm monitor_rag_hw
```

---

## 6. Optimization Strategies

### 6.1 Latency Optimization

**Current Bottleneck**: Generation Time (69% от total)

**Рекомендации**:
1. **Streaming Response** (Priority: HIGH)
   - Реализовать streaming через OpenAI API
   - Мгновенное начало ответа для пользователя
   - Ожидаемое улучшение: -50% perceived latency

2. **Parallel Processing** (Priority: MEDIUM)
   - Параллельный поиск по ChromaDB и embedding generation
   - Использование asyncio для concurrent operations
   - Ожидаемое улучшение: -20% retrieval time

3. **Caching** (Priority: MEDIUM)
   - Redis для кэширования популярных запросов
   - TTL: 1 час для динамического контента
   - Ожидаемое улучшение: -90% для cached queries


### 6.2 Cost Optimization

**Current Cost**: $0.000371 per request

**Breakdown**:
- Input tokens (77%): $0.000285
- Output tokens (23%): $0.000086
- Embedding tokens (0%): $0.000000

**Рекомендации**:
1. **Reduce top_k** (Priority: HIGH)
   - Current: 10 chunks
   - Proposed: 7 chunks
   - Expected savings: -23% input tokens
   - Impact on quality: Minimal (Context Precision 0.69 → 0.67)

2. **Shorter Chunks** (Priority: MEDIUM)
   - Current: 1100 characters
   - Proposed: 900 characters
   - Expected savings: -18% input tokens
   - Impact: Requires re-ingestion

3. **Smarter Filtering** (Priority: LOW)
   - Improve keyword boosting for better relevance
   - Reduce number of irrelevant chunks
   - Expected savings: -10% input tokens

**Projected Cost** (after optimization):
- Current: $0.000371
- Optimized: $0.000260 (-30%)
- Monthly (10K req/day): $111 → $78 (-$33)

### 6.3 Quality Optimization

**Current Metrics**:
- Faithfulness: 0.80 ✅
- Context Precision: 0.69 ⚠️
- Answer Relevancy: 0.70 ⚠️

**Рекомендации**:
1. **Cross-Encoder Re-ranking** (Priority: HIGH)
   - Add cross-encoder for final top-3 re-ranking
   - Model: cross-encoder/ms-marco-MiniLM-L-6-v2
   - Expected improvement: Context Precision 0.69 → 0.75

2. **Hybrid Search Tuning** (Priority: MEDIUM)
   - Experiment with keyword boost weight (0.5 → 0.6)
   - A/B testing different weights
   - Expected improvement: Context Precision +5%

3. **Prompt Engineering** (Priority: MEDIUM)
   - A/B testing different system prompts
   - Few-shot examples for complex queries
   - Expected improvement: Answer Relevancy 0.70 → 0.75

---

## 7. Security & Privacy

### 7.1 Security Measures

**API Keys**:
- ✅ Хранение в `.env` (не в git)
- ✅ `.gitignore` для `.env`
- ✅ Использование environment variables

**Network Security**:
- ✅ Docker network isolation (traefik-net)
- ✅ NO_PROXY для локальных сервисов
- ✅ HTTPS для внешних API (OpenAI, Langfuse)

**Data Security**:
- ✅ PostgreSQL credentials в environment
- ✅ ChromaDB без публичного доступа
- ✅ Telegram Bot token в environment

### 7.2 Privacy Considerations

**User Data**:
- История диалога: хранится в памяти (не персистентна)
- Голосовые сообщения: удаляются после обработки
- Логи: не содержат PII (только query text)

**Langfuse Tracing**:
- Трейсы содержат: query text, response, tokens, latency
- Не содержат: user IDs, phone numbers, personal info
- Retention: настраивается в Langfuse (default: 30 дней)

**Compliance**:
- GDPR: пользователь может запросить удаление данных через `/clear`
- Data minimization: храним только необходимое для работы
- Transparency: пользователь видит источники ответов

---

## 8. Monitoring & Alerting

### 8.1 Key Metrics to Monitor

**Performance**:
- Average latency (target: < 10 seconds)
- P95 latency (target: < 15 seconds)
- Error rate (target: < 1%)

**Cost**:
- Daily cost (target: < $5/day)
- Cost per request (target: < $0.0005)
- Token usage trend

**Quality**:
- User feedback (if implemented)
- Negative test pass rate (target: 100%)
- Context Precision (target: > 0.70)

### 8.2 Alerting Rules

**Critical Alerts**:
- Error rate > 5% for 5 minutes
- Average latency > 20 seconds for 10 minutes
- ChromaDB connection failure
- OpenAI API rate limit exceeded

**Warning Alerts**:
- Daily cost > $10
- P95 latency > 15 seconds
- Context Precision < 0.65

**Monitoring Tools**:
- Langfuse Dashboard: latency, cost, traces
- Docker logs: errors, warnings
- Telegram Bot: user feedback

---

## 9. Future Enhancements

### 9.1 Short-term (1-3 months)

1. **Streaming Response** ⭐
   - Priority: HIGH
   - Effort: Medium
   - Impact: -50% perceived latency

2. **Redis Caching** ⭐
   - Priority: HIGH
   - Effort: Low
   - Impact: -90% latency for cached queries

3. **Cross-Encoder Re-ranking**
   - Priority: MEDIUM
   - Effort: Medium
   - Impact: +5% Context Precision

4. **User Feedback Collection**
   - Priority: MEDIUM
   - Effort: Low
   - Impact: Quality monitoring

### 9.2 Long-term (3-6 months)

1. **Multi-modal Support**
   - Image understanding (movie posters, scenes)
   - Video clip analysis
   - Character recognition

2. **Advanced RAG Techniques**
   - Query decomposition for complex questions
   - Multi-hop reasoning
   - Self-reflection for answer validation

3. **Personalization**
   - User preferences (favorite characters, movies)
   - Personalized recommendations
   - Adaptive response style

4. **Multilingual Support**
   - English, Spanish, French
   - Automatic language detection
   - Translated responses

---

## 10. Conclusion

Marvel RAG Assistant представляет собой production-ready систему с:
- ✅ Высокой точностью (Faithfulness 0.80)
- ✅ Низкой стоимостью ($0.000371 за запрос)
- ✅ Приемлемой latency (6.3 секунды)
- ✅ Полным observability (Langfuse)
- ✅ Масштабируемой архитектурой (Docker)

**Ключевые достижения**:
- Гибридный поиск решает проблему синонимов
- Контекстные заголовки улучшают Context Precision
- Аналитический промпт снижает галлюцинации
- Langfuse обеспечивает полную прозрачность

**Следующие шаги**:
1. Реализовать streaming для улучшения UX
2. Добавить Redis кэширование для популярных запросов
3. Внедрить cross-encoder re-ranking
4. Собрать user feedback для continuous improvement

---

**Версия отчёта**: v0.97  
**Дата**: 2026-01-05  
**Автор**: Marvel RAG Team  
**Статус**: Production Ready ✅
