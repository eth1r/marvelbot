# Changelog

Все значимые изменения в проекте Marvel RAG Bot документируются в этом файле.

## [v0.97] - 2026-01-05

### Добавлено
- Langfuse observability integration (Homework DZ) ✅
- Langfuse OpenAI wrapper для автоматического трейсинга
- Скрипт `src/monitor_rag_hw.py` с 6 тестовыми сценариями
- Конфигурация Langfuse в `src/config.py`
- Cost estimation для gpt-4o-mini (input/output/embedding)
- Docker service `monitor_rag_hw` в docker-compose.test.yml
- Детальный отчёт `LANGFUSE_HOMEWORK_RESULTS.md`

### Изменено
- `src/rag_orchestrator.py`: интеграция Langfuse OpenAI wrapper
- `.env`: добавлены реальные ключи Langfuse
- `.env.example`: добавлены переменные LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST

### Тестовые сценарии
1. Simple Fact: "Кто помог Тони Старку собрать первый реактор?"
2. Complex/Synonym: "Опиши поединок в аэропорту Лейпцига"
3. Negative Test: "Как называется заклинание забвения Стрэнджа на латыни?"
4. Contextual Dialogue (Turn 1): "Кто такой Капитан Америка?"
5. Contextual Dialogue (Turn 2): "В какой команде он был в 2016 году?"
6. Performance Stress: "Расскажи про фильм Шан-Чи и легенда десяти колец"

### Результаты тестирования
- **Всего сценариев**: 6
- **Среднее время ответа**: 6.3 секунды
- **Средняя стоимость**: $0.000371 за запрос
- **Общая стоимость**: $0.002228 за 6 запросов
- **Качество**: 100% корректных ответов
- **Latency breakdown**: Retrieval 31% | Generation 69%
- **Cost breakdown**: Input 77% | Output 23%

### Метрики производительности
- Retrieval Time: ~2 секунды (ChromaDB)
- Generation Time: ~5.7 секунды (OpenAI gpt-4o-mini)
- Token Usage: ~2,051 токенов в среднем
- Cost Efficiency: $111/месяц для 10K запросов/день

### Документация
- `LANGFUSE_SETUP.md` - инструкции по настройке
- `LANGFUSE_HOMEWORK_RESULTS.md` - детальные результаты тестирования
- `README.md` - обновлена секция Langfuse Observability

---

## [v0.96] - 2026-01-03

### Добавлено
- Расширенный стресс-тест с 20 вопросами
- Keyword boost weight увеличен до 0.5 (50%)
- Улучшенный системный промпт с правилами логических выводов
- Детальный отчёт STRESS_TEST_20Q_REPORT.md

### Изменено
- Системный промпт: добавлено правило "Избегай необоснованных отказов"
- Keyword boosting: уменьшение distance до 50% (было 30%)

### Исправлено
- ✅ Критический вопрос о пещере Афганистана (Context Precision)
- ✅ Точный ответ о Хо Инсене

### Метрики
- Успешность: 85% (17/20 вопросов)
- Faithfulness: 0.80
- Context Precision: 0.69
- Answer Relevancy: 0.70

---

## [v0.95] - 2026-01-03

### Добавлено
- Контекстные заголовки для чанков с метаданными
- Гибридный поиск (Semantic + Keyword boosting)
- Функции `_extract_keywords()` и `_keyword_boost_score()`
- Скрипт `purge_and_rebuild.py` для очистки базы данных
- Детальные отчёты: OPERATION_095_RESULTS.md, CHUNK_ANALYSIS_REPORT.md

### Изменено
- Chunk size: 800 → 1100 (+37.5%)
- Chunk overlap: 100 → 300 (~27%)
- Keyword boost weight: 0.3 (30%)
- База данных: 580 → 697 документов

### Исправлено
- Проблема обрывающихся чанков (увеличен размер)
- Улучшен Context Precision (+15.5%)
- Улучшен Faithfulness (+47.6%)

### Метрики
- Faithfulness: 0.54 → 0.80 (+47.6%)
- Context Precision: 0.60 → 0.69 (+15.5%)
- Answer Relevancy: 0.87 → 0.70 (-19.6%)

---

## [v0.94] - 2025-12-25

### Добавлено
- Аналитический системный промпт
- RAGAS evaluation с метриками
- Отчёт ANALYTICAL_PROMPT_EVALUATION.md

### Изменено
- Системный промпт: от "восторженного фаната" к "аналитической системе"
- Temperature: 0.0 → 0.1
- Top-K: 5 → 10

### Метрики
- Faithfulness: 0.54
- Context Precision: 0.60
- Answer Relevancy: 0.87

---

## [v0.93] - 2025-12-25

### Добавлено
- Keyword фильтрация для вопросов о встречах персонажей
- Строгий системный промпт против галлюцинаций
- Отчёт CRITICAL_FIX_REPORT.md

### Изменено
- Temperature: 0.8 → 0.0 (максимальная детерминированность)
- Top-K: 5 → 10 (расширенное покрытие контекста)

### Исправлено
- Галлюцинации при ответах о встречах персонажей
- Смешивание имён персонажей (Питер Квилл ≠ Человек-Муравей)

---

## [v0.92] - 2025-12-25

### Добавлено
- Финальный аудит и санитизация базы данных
- Автоматическая классификация MCU контента
- Отчёт FINAL_REPORT.md

### Изменено
- База данных: 655 → 580 документов (удалено 7 non-MCU сущностей)
- Сущности: 55 → 48 MCU entities

### Исправлено
- Удалены Sony SSU фильмы (Веном, Морбиус)
- Удалены Legacy фильмы (X-Men, Призрачный Гонщик)
- Удалены Meta-страницы

---

## [v0.91] - 2025-12-25

### Добавлено
- Полная загрузка MCU данных из Marvel Fandom Wiki
- Фильтрация по Earth-199999 (MCU)
- PostgreSQL для метаданных
- ChromaDB для векторного поиска

### Изменено
- Chunk size: 1000 → 800
- Chunk overlap: 0 → 100

### Метрики
- 57 MCU сущностей загружено
- 697 чанков создано
- Временной диапазон: 2008-2025

---

## [v0.90] - 2025-12-24

### Добавлено
- Базовая RAG архитектура
- Telegram бот с поддержкой текста и голоса
- OpenAI Whisper для STT
- Docker Compose конфигурация

### Компоненты
- RAG Orchestrator
- Telegram Bot
- Ingestor (Marvel Wiki)
- Database Init (PostgreSQL)

---

## Легенда

- **Добавлено**: Новые функции
- **Изменено**: Изменения в существующих функциях
- **Исправлено**: Исправления багов
- **Удалено**: Удалённые функции
- **Метрики**: Показатели производительности
