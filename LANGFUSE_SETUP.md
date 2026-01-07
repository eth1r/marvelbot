# Langfuse Observability Setup - Homework DZ

## Что сделано (v0.97)

### 1. Интеграция Langfuse в RAG Orchestrator

**Файл**: `src/rag_orchestrator.py`

Добавлены декораторы `@observe` для трейсинга ключевых методов:

```python
from langfuse.decorators import observe, langfuse_context

@observe(name="Marvel_RAG_Chain")
def process_user_input(self, input_data: str, input_type: Literal['text', 'voice'] = 'text') -> str:
    # Главный pipeline обработки запроса
    ...

@observe(name="ChromaDB_Search")
def search_context(self, query: str, top_k: int = 10) -> List[Dict]:
    # Векторный поиск + keyword boosting
    ...

@observe(name="LLM_Generation")
def generate_response(self, user_query: str, search_results: List[Dict]) -> str:
    # Генерация ответа через OpenAI
    ...
```

### 2. Конфигурация Langfuse

**Файл**: `src/config.py`

```python
# Langfuse Configuration (Observability)
LANGFUSE_PUBLIC_KEY = os.getenv('LANGFUSE_PUBLIC_KEY')
LANGFUSE_SECRET_KEY = os.getenv('LANGFUSE_SECRET_KEY')
LANGFUSE_HOST = os.getenv('LANGFUSE_HOST', 'https://cloud.langfuse.com')

# Cost estimation (gpt-4o-mini rates)
COST_PER_1K_INPUT_TOKENS = 0.00015  # $0.15 per 1M tokens
COST_PER_1K_OUTPUT_TOKENS = 0.0006  # $0.60 per 1M tokens
COST_PER_1K_EMBEDDING_TOKENS = 0.00002  # $0.02 per 1M tokens
```

### 3. Скрипт мониторинга

**Файл**: `src/monitor_rag_hw.py`

Реализованы 5 тестовых сценариев:

#### Part A: RAG Chain Testing (3 запроса)

1. **Simple Fact**: "Кто помог Тони Старку собрать первый реактор?"
2. **Complex/Synonym**: "Опиши поединок в аэропорту Лейпцига: кто в нём участвовал?"
3. **Negative Test**: "Как называется заклинание забвения Стрэнджа на латыни?"

#### Part B: AI Assistant Testing (2 сценария)

4. **Contextual Dialogue** (2 turns):
   - Q1: "Кто такой Капитан Америка?"
   - Q2: "В какой команде он был в 2016 году?" (проверка истории)

5. **Performance Stress**: "Расскажи про фильм Шан-Чи и легенда десяти колец"

### 4. Метрики производительности

Класс `PerformanceMetrics` собирает:

- **Latency**:
  - Retrieval Time (ms)
  - Generation Time (ms)
  - Total Time (ms)

- **Token Usage**:
  - Input Tokens
  - Output Tokens
  - Embedding Tokens
  - Total Tokens

- **Cost Estimation**:
  - Input Cost ($)
  - Output Cost ($)
  - Embedding Cost ($)
  - Total Cost ($)

## Как запустить

### 1. Настройка Langfuse

1. Зарегистрируйтесь на [cloud.langfuse.com](https://cloud.langfuse.com)
2. Создайте новый проект
3. Скопируйте Public Key и Secret Key

### 2. Обновите .env

```bash
# Langfuse Configuration (Observability)
LANGFUSE_PUBLIC_KEY=pk-lf-your-public-key-here
LANGFUSE_SECRET_KEY=sk-lf-your-secret-key-here
LANGFUSE_HOST=https://cloud.langfuse.com
```

### 3. Запустите мониторинг

```bash
docker-compose -f docker-compose.test.yml run --rm monitor_rag_hw
```

### 4. Просмотрите результаты

**В консоли:**
- Детальная таблица по каждому сценарию
- Latency, Token Usage, Cost для каждого запроса
- Общая статистика (среднее время, токены, стоимость)

**В Langfuse Dashboard:**
- Перейдите на [cloud.langfuse.com](https://cloud.langfuse.com)
- Откройте свой проект
- Просмотрите трейсы:
  - `Marvel_RAG_Chain` - полный pipeline
  - `ChromaDB_Search` - поиск по базе
  - `LLM_Generation` - генерация ответа

## Пример вывода

```
====================================================================================================
LANGFUSE OBSERVABILITY & PERFORMANCE AUDIT - HOMEWORK DZ
====================================================================================================

====================================================================================================
СЦЕНАРИЙ #1: Simple Fact
====================================================================================================
Вопрос: Кто помог Тони Старку собрать первый реактор?
Ответ: Хо Инсен помог Тони Старку собрать первый реактор...

--- LATENCY ---
  Retrieval Time: 245.32 ms
  Generation Time: 1823.45 ms
  Total Time: 2068.77 ms

--- TOKEN USAGE ---
  Input Tokens: 3245
  Output Tokens: 156
  Embedding Tokens: 12
  Total Tokens: 3413

--- COST (gpt-4o-mini) ---
  Input Cost: $0.000487
  Output Cost: $0.000094
  Embedding Cost: $0.000000
  Total Cost: $0.000581

...

====================================================================================================
ОБЩАЯ СТАТИСТИКА
====================================================================================================
Всего сценариев: 5
Общее время: 10234.56 ms
Среднее время: 2046.91 ms
Общее количество токенов: 15678
Среднее количество токенов: 3135.6
Общая стоимость: $0.002345
Средняя стоимость: $0.000469

====================================================================================================
AUDIT ЗАВЕРШЁН
====================================================================================================

Просмотрите детальные трейсы в Langfuse: https://cloud.langfuse.com
```

## Структура трейсов в Langfuse

```
Marvel_RAG_Chain (root trace)
├── ChromaDB_Search
│   ├── Embedding generation (OpenAI)
│   ├── Vector search (ChromaDB)
│   └── Keyword boosting & re-ranking
└── LLM_Generation
    └── Chat completion (OpenAI gpt-4o-mini)
```

## Что можно анализировать

1. **Latency Bottlenecks**: Где больше всего времени (retrieval vs generation)?
2. **Token Efficiency**: Сколько токенов используется на контекст vs ответ?
3. **Cost Optimization**: Какие запросы самые дорогие?
4. **Quality vs Cost**: Связь между количеством токенов и качеством ответа
5. **History Impact**: Как история диалога влияет на стоимость?

## Файлы проекта

- `src/rag_orchestrator.py` - RAG движок с декораторами @observe
- `src/monitor_rag_hw.py` - Скрипт мониторинга с 5 сценариями
- `src/config.py` - Конфигурация Langfuse и cost rates
- `docker-compose.test.yml` - Docker service для monitor_rag_hw
- `.env.example` - Пример переменных окружения
- `CHANGELOG.md` - История изменений (v0.97)
- `README.md` - Обновлённая документация

## Следующие шаги

1. Запустите мониторинг и соберите метрики
2. Проанализируйте трейсы в Langfuse Dashboard
3. Оптимизируйте узкие места (latency, cost)
4. Экспериментируйте с параметрами (top_k, temperature, chunk_size)
5. Создайте финальный отчёт с выводами

---

**Версия**: v0.97  
**Дата**: 2026-01-05  
**Статус**: ✅ Готово к тестированию
