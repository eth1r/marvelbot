"""
RAG Orchestrator для MCU бота с поддержкой STT и восторженного фаната.
Обрабатывает текстовые и голосовые запросы, выполняет семантический поиск,
генерирует ответы в стиле фаната КВМ с цитированием источников.
"""

import os
import logging
from typing import List, Dict, Optional, Literal
from pathlib import Path
from dotenv import load_dotenv

import httpx
import chromadb
from chromadb.config import Settings

# Подавляем предупреждения о небезопасных запросах
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from database_init import get_db_connection

# Загружаем переменные окружения
load_dotenv()

# Langfuse OpenAI wrapper для автоматического трейсинга
try:
    from langfuse.openai import OpenAI
    LANGFUSE_ENABLED = True
except ImportError:
    from openai import OpenAI
    LANGFUSE_ENABLED = False

# Устанавливаем NO_PROXY
no_proxy = os.getenv('NO_PROXY', 'localhost,127.0.0.1,chromadb,postgres_db')
os.environ['NO_PROXY'] = no_proxy
os.environ['no_proxy'] = no_proxy

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

if LANGFUSE_ENABLED:
    logger.info("✓ Langfuse OpenAI wrapper активирован для трейсинга")
else:
    logger.warning("⚠ Langfuse не найден, трейсинг отключен")


class MCURAGOrchestrator:
    """
    Оркестратор RAG для MCU бота.
    Поддерживает STT, семантический поиск, генерацию ответов в стиле фаната.
    """
    
    # Системный промпт для аналитической работы с контекстом
    SYSTEM_PROMPT = """Ты — аналитическая система ответов на вопросы по Кинематографической Вселенной Marvel (Земля-199999). Твоя задача — предоставлять точную информацию на основе предоставленного КОНТЕКСТА.

ПРАВИЛА ОТВЕТА:

1. ИСПОЛЬЗОВАНИЕ КОНТЕКСТА:
   Внимательно проанализируй все предоставленные фрагменты текста. Если в них содержится информация, прямо или косвенно отвечающая на вопрос — используй её для формирования ответа.

2. ЛОГИЧЕСКИЙ ВЫВОД:
   Тебе разрешено делать выводы на основе фактов из контекста. (Например, если в одном чанке указано, что персонажи сражались в 2016 году, а в другом чанке это их первое взаимодействие — ты должен объединить эти факты).
   
   ВАЖНО: Если информация в предоставленном контексте не является прямой, но позволяет сделать уверенный логический вывод — сделай его, обязательно сославшись на факты из контекста. Избегай необоснованных отказов "информации нет", если герои или события упомянуты.

3. ОТКАЗ ОТ ОТВЕТА:
   Формулу "Информации в базе данных нет" используй ТОЛЬКО в том случае, если в предоставленном контексте нет вообще никаких упоминаний искомых персонажей или событий.

4. СТИЛЬ:
   Соблюдай нейтральный, информативный и лаконичный тон. Убери приветствия, восклицания и посторонние фразы.

5. ИСТОЧНИКИ:
   В конце ответа всегда перечисляй названия фильмов и годы из метаданных использованных чанков."""
    
    def __init__(self):
        """Инициализация оркестратора с подключениями к OpenAI и ChromaDB."""
        # Настройка прокси
        self.proxy_url = os.getenv('PROXY_URL')
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        
        # Настройка OpenAI с прокси через httpx
        if self.proxy_url:
            http_client = httpx.Client(proxy=self.proxy_url, verify=False)
            self.openai_client = OpenAI(api_key=self.openai_api_key, http_client=http_client)
        else:
            self.openai_client = OpenAI(api_key=self.openai_api_key)
        
        # Подключение к ChromaDB
        self.chroma_host = os.getenv('CHROMA_HOST', 'chromadb')
        self.chroma_port = int(os.getenv('CHROMA_PORT', '8000'))
        
        logger.info(f"Подключение к ChromaDB на {self.chroma_host}:{self.chroma_port}...")
        self.chroma_client = chromadb.HttpClient(
            host=self.chroma_host,
            port=self.chroma_port,
            settings=Settings(allow_reset=True)
        )
        
        # Получаем коллекцию
        try:
            self.collection = self.chroma_client.get_collection(name="marvel_content")
            collection_count = self.collection.count()
            logger.info(f"✓ Подключено к коллекции 'marvel_content' ({collection_count} документов)")
        except Exception as e:
            logger.error(f"✗ Не удалось получить коллекцию: {e}")
            raise
        
        # История разговора (последние 5 пар User/Assistant)
        self.conversation_history: List[Dict[str, str]] = []
        self.max_history_turns = 5
    
    def transcribe_audio(self, file_path: str) -> str:
        """
        Транскрибирует аудиофайл в текст с помощью OpenAI Whisper-1.
        
        Args:
            file_path: Путь к аудиофайлу
        
        Returns:
            str: Распознанный текст
        
        Raises:
            FileNotFoundError: Если файл не найден
            Exception: При ошибке транскрипции
        """
        logger.info(f"Транскрипция аудио: {file_path}")
        
        # Проверяем существование файла
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Аудиофайл не найден: {file_path}")
        
        try:
            with open(file_path, 'rb') as audio_file:
                # Используем Whisper-1 для транскрипции
                transcript = self.openai_client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language="ru"  # Указываем русский язык для лучшего качества
                )
            
            transcribed_text = transcript.text
            logger.info(f"✓ Транскрипция завершена: '{transcribed_text[:100]}...'")
            
            return transcribed_text
            
        except Exception as e:
            logger.error(f"✗ Ошибка при транскрипции аудио: {e}")
            raise
    
    def embed_query(self, query: str) -> List[float]:
        """
        Преобразует текстовый запрос в вектор через OpenAI API.
        
        Args:
            query: Текстовый запрос пользователя
        
        Returns:
            List[float]: Вектор эмбеддинга
        """
        try:
            response = self.openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=query
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"✗ Ошибка при получении эмбеддинга: {e}")
            raise
    
    def _extract_keywords(self, query: str) -> List[str]:
        """
        Извлекает ключевые слова из запроса для keyword boosting.
        
        Args:
            query: Запрос пользователя
        
        Returns:
            List[str]: Список ключевых слов
        """
        query_lower = query.lower()
        keywords = []
        
        # Специфичные термины для MCU
        specific_terms = {
            'пещер': ['пещер', 'cave', 'афганистан'],
            'костюм': ['костюм', 'броня', 'suit', 'armor'],
            'первый': ['первый', 'first', 'origin'],
            'танос': ['танос', 'thanos'],
            'камн': ['камн', 'stone', 'infinity'],
            'ваканд': ['ваканд', 'wakanda'],
            'вижн': ['вижн', 'vision'],
            'капитан америка': ['капитан америка', 'captain america', 'стив роджерс', 'кэп'],
            'человек-муравей': ['человек-муравей', 'ant-man', 'скотт лэнг'],
            'железный человек': ['железный человек', 'iron man', 'тони старк'],
        }
        
        for key, terms in specific_terms.items():
            if any(term in query_lower for term in terms):
                keywords.extend(terms)
        
        return list(set(keywords))  # Убираем дубликаты
    
    def _keyword_boost_score(self, text: str, keywords: List[str]) -> float:
        """
        Вычисляет boost score на основе наличия ключевых слов в тексте.
        
        Args:
            text: Текст чанка
            keywords: Список ключевых слов
        
        Returns:
            float: Boost score (0.0 - 1.0)
        """
        if not keywords:
            return 0.0
        
        text_lower = text.lower()
        matches = sum(1 for kw in keywords if kw in text_lower)
        
        # Нормализуем: 0.0 если нет совпадений, 1.0 если все ключевые слова найдены
        return min(matches / len(keywords), 1.0)
    
    def search_context(self, query: str, top_k: int = 10) -> List[Dict]:
        """
        Выполняет гибридный поиск (semantic + keyword boosting) по базе знаний MCU.
        
        Args:
            query: Текстовый запрос пользователя
            top_k: Количество результатов для возврата (по умолчанию 10)
        
        Returns:
            List[Dict]: Список найденных результатов с метаданными
        """
        logger.info(f"Поиск контекста для запроса: '{query}'")
        
        # Извлекаем ключевые слова для keyword boosting
        keywords = self._extract_keywords(query)
        if keywords:
            logger.info(f"Извлечены ключевые слова: {keywords[:5]}...")  # Показываем первые 5
        
        # Получаем эмбеддинг запроса
        query_embedding = self.embed_query(query)
        
        # Выполняем поиск в ChromaDB с увеличенным количеством результатов
        # для последующей фильтрации и ре-ранкинга
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=50,  # Берём больше для фильтрации и ре-ранкинга
            include=["documents", "metadatas", "distances"]
        )
        
        # Форматируем результаты
        formatted_results = []
        if results and results['ids'] and results['ids'][0]:
            for doc, metadata, distance in zip(
                results['documents'][0],
                results['metadatas'][0],
                results['distances'][0]
            ):
                # Получаем детали из PostgreSQL
                entity_details = self._get_entity_details(metadata.get('entity_id'))
                
                # Вычисляем keyword boost score
                keyword_score = self._keyword_boost_score(doc, keywords) if keywords else 0.0
                
                # Комбинированный score: semantic distance + keyword boost
                # Уменьшаем distance на основе keyword_score (чем больше keywords, тем меньше distance)
                # Keyword boost может уменьшить distance до 50% (увеличено с 30%)
                boosted_distance = distance * (1.0 - 0.5 * keyword_score)
                
                formatted_results.append({
                    'text': doc,
                    'title': metadata.get('title', 'Неизвестно'),
                    'entity_id': metadata.get('entity_id'),
                    'distance': boosted_distance,  # Используем boosted distance для сортировки
                    'original_distance': distance,  # Сохраняем оригинальный для отладки
                    'keyword_score': keyword_score,
                    'year': entity_details.get('release_year') if entity_details else None,
                    'type': entity_details.get('content_type') if entity_details else None
                })
        
        # Применяем keyword filtering для вопросов о встречах персонажей
        query_lower = query.lower()
        if any(word in query_lower for word in ['познакомились', 'встретились', 'встреча', 'впервые']):
            # Извлекаем ключевые слова из запроса
            character_keywords = []
            
            if 'капитан америка' in query_lower or 'кэп' in query_lower:
                character_keywords.append(['капитан америка', 'captain america', 'стив роджерс', 'кэп'])
            
            if 'человек-муравей' in query_lower or 'муравей' in query_lower:
                character_keywords.append(['человек-муравей', 'ant-man', 'скотт', 'лэнг'])
            
            # Если нашли несколько персонажей, фильтруем чанки, содержащие ВСЕ из них
            if len(character_keywords) >= 2:
                logger.info(f"Применяем keyword фильтр для {len(character_keywords)} персонажей")
                
                filtered_results = []
                for result in formatted_results:
                    text_lower = result['text'].lower()
                    
                    # Проверяем наличие всех персонажей
                    has_all = all(
                        any(kw in text_lower for kw in kw_group)
                        for kw_group in character_keywords
                    )
                    
                    if has_all:
                        filtered_results.append(result)
                        logger.info(f"✓ Найден чанк с обоими персонажами: {result['title']} ({result['year']})")
                
                # Если нашли чанки с обоими персонажами, используем их
                if filtered_results:
                    logger.info(f"✓ Keyword фильтр: найдено {len(filtered_results)} чанков с обоими персонажами")
                    formatted_results = filtered_results
                else:
                    logger.warning(f"⚠ Keyword фильтр: чанки с обоими персонажами НЕ найдены")
        
        # Сортируем по boosted distance и берём top_k
        formatted_results = sorted(formatted_results, key=lambda x: x['distance'])[:top_k]
        
        # Логируем топ-3 результата с keyword scores
        if formatted_results:
            logger.info("Топ-3 результата после ре-ранкинга:")
            for i, result in enumerate(formatted_results[:3], 1):
                logger.info(f"  {i}. {result['title']} ({result['year']}) | "
                          f"Distance: {result['distance']:.4f} (orig: {result['original_distance']:.4f}) | "
                          f"Keyword score: {result['keyword_score']:.2f}")
        
        logger.info(f"✓ Найдено {len(formatted_results)} релевантных результатов")
        return formatted_results
    
    def _get_entity_details(self, entity_id: int) -> Optional[Dict]:
        """
        Получает детальную информацию о сущности из PostgreSQL.
        
        Args:
            entity_id: ID сущности в PostgreSQL
        
        Returns:
            Dict: Информация о сущности или None
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            query = """
            SELECT id, title, release_year, content_type, phase
            FROM marvel_entities
            WHERE id = %s;
            """
            
            cursor.execute(query, (entity_id,))
            result = cursor.fetchone()
            
            cursor.close()
            conn.close()
            
            if result:
                return {
                    'id': result[0],
                    'title': result[1],
                    'release_year': result[2],
                    'content_type': result[3],
                    'phase': result[4]
                }
            return None
            
        except Exception as e:
            logger.error(f"✗ Ошибка при получении данных из PostgreSQL: {e}")
            return None
    
    def _format_context(self, search_results: List[Dict]) -> str:
        """
        Форматирует результаты поиска в контекст для LLM.
        
        Args:
            search_results: Список результатов поиска
        
        Returns:
            str: Отформатированный контекст
        """
        if not search_results:
            return "Контекст не найден."
        
        context_parts = []
        for i, result in enumerate(search_results, 1):
            year_str = f" ({result['year']})" if result['year'] else ""
            context_parts.append(
                f"[Источник {i}: {result['title']}{year_str}]\n{result['text']}\n"
            )
        
        return "\n".join(context_parts)
    
    def _format_history(self) -> str:
        """
        Форматирует историю диалога для передачи в промпт.
        
        Returns:
            str: Отформатированная история
        """
        if not self.conversation_history:
            return "История диалога пуста (это первое сообщение)."
        
        history_parts = []
        for i, turn in enumerate(self.conversation_history, 1):
            history_parts.append(f"Сообщение {i}:")
            history_parts.append(f"Пользователь: {turn['user']}")
            history_parts.append(f"Ассистент: {turn['assistant']}\n")
        
        return "\n".join(history_parts)
    
    def _format_sources(self, search_results: List[Dict]) -> str:
        """
        Форматирует источники для добавления в конец ответа.
        
        Args:
            search_results: Список результатов поиска
        
        Returns:
            str: Отформатированные источники
        """
        if not search_results:
            return ""
        
        # Убираем дубликаты по title
        unique_sources = {}
        for result in search_results:
            title = result['title']
            if title not in unique_sources:
                unique_sources[title] = result
        
        sources = []
        for result in unique_sources.values():
            year_str = f" ({result['year']})" if result['year'] else ""
            sources.append(f"{result['title']}{year_str}")
        
        return "\n\n---\n📚 Источники: " + ", ".join(sources)
    
    def generate_response(self, user_query: str, search_results: List[Dict]) -> str:
        """
        Генерирует ответ в стиле восторженного фаната КВМ.
        
        Args:
            user_query: Запрос пользователя
            search_results: Результаты поиска по базе знаний
        
        Returns:
            str: Сгенерированный ответ с источниками
        """
        logger.info("Генерация ответа с помощью LLM...")
        
        # Логируем чанки, отправляемые в LLM
        logger.debug("="*60)
        logger.debug("ЧАНКИ, ОТПРАВЛЯЕМЫЕ В LLM:")
        for i, result in enumerate(search_results, 1):
            year_str = f" ({result['year']})" if result['year'] else ""
            logger.debug(f"  [{i}] {result['title']}{year_str} | ID: {result.get('entity_id')} | Distance: {result['distance']:.4f}")
        logger.debug("="*60)
        
        # Форматируем контекст
        context = self._format_context(search_results)
        
        # Форматируем историю диалога
        history = self._format_history()
        
        # Формируем сообщения для LLM
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT}
        ]
        
        # Добавляем историю разговора как контекст
        for turn in self.conversation_history:
            messages.append({"role": "user", "content": turn['user']})
            messages.append({"role": "assistant", "content": turn['assistant']})
        
        # Добавляем текущий запрос с контекстом и историей
        user_message = f"""КОНТЕКСТ ДАННЫХ:
{context}

ИСТОРИЯ ДИАЛОГА:
{history}

Вопрос пользователя: {user_query}"""
        
        messages.append({"role": "user", "content": user_message})
        
        try:
            # Генерируем ответ с низкой температурой для точности
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                temperature=0.1,  # Низкая температура для детерминированности
                max_tokens=800,
                top_p=0.1  # Дополнительное ограничение креативности
            )
            
            answer = response.choices[0].message.content
            
            # Проверяем, есть ли уже источники в ответе
            if "📚 Источники:" not in answer:
                # Добавляем источники, если их нет
                answer = answer + self._format_sources(search_results)
            
            logger.info("✓ Ответ сгенерирован")
            
            return answer
            
        except Exception as e:
            logger.error(f"✗ Ошибка при генерации ответа: {e}")
            raise
    
    def _update_history(self, user_query: str, assistant_response: str):
        """
        Обновляет историю разговора.
        
        Args:
            user_query: Запрос пользователя
            assistant_response: Ответ ассистента (без источников)
        """
        # Удаляем источники из ответа для истории
        response_without_sources = assistant_response.split("\n\n---\n")[0]
        
        self.conversation_history.append({
            'user': user_query,
            'assistant': response_without_sources
        })
        
        # Ограничиваем историю последними N парами
        if len(self.conversation_history) > self.max_history_turns:
            self.conversation_history = self.conversation_history[-self.max_history_turns:]
    
    def clear_history(self):
        """Очищает историю разговора."""
        self.conversation_history = []
        logger.info("История разговора очищена")
    
    def process_user_input(
        self,
        input_data: str,
        input_type: Literal['text', 'voice'] = 'text'
    ) -> str:
        """
        Главный обработчик пользовательского ввода.
        
        Args:
            input_data: Текстовый запрос или путь к аудиофайлу
            input_type: Тип ввода ('text' или 'voice')
        
        Returns:
            str: Финальный ответ в стиле фаната с источниками
        """
        logger.info("="*60)
        logger.info(f"Обработка пользовательского ввода (тип: {input_type})")
        logger.info("="*60)
        
        try:
            # Шаг 1: Получаем текстовый запрос
            if input_type == 'voice':
                logger.info("Шаг 1: Транскрипция аудио...")
                user_query = self.transcribe_audio(input_data)
            else:
                user_query = input_data
            
            logger.info(f"Запрос пользователя: '{user_query}'")
            
            # Шаг 2: Семантический поиск
            logger.info("Шаг 2: Семантический поиск по базе знаний...")
            search_results = self.search_context(user_query, top_k=10)  # Увеличено с 5 до 10
            
            if not search_results:
                logger.warning("⚠ Релевантный контекст не найден")
                return "Оу, мои гик-сенсоры молчат! В базе данных Щ.И.Т. об этом ничего нет, но это отличный повод пересмотреть фильм! 🎬"
            
            # Шаг 3: Генерация ответа
            logger.info("Шаг 3: Генерация ответа в стиле фаната...")
            response = self.generate_response(user_query, search_results)
            
            # Шаг 4: Обновление истории
            self._update_history(user_query, response)
            
            logger.info("✓ Обработка завершена успешно")
            logger.info("="*60)
            
            return response
            
        except Exception as e:
            logger.error(f"✗ Ошибка при обработке ввода: {e}")
            import traceback
            traceback.print_exc()
            raise


def main():
    """Демонстрация работы RAG Orchestrator."""
    logger.info("="*60)
    logger.info("ДЕМОНСТРАЦИЯ RAG ORCHESTRATOR")
    logger.info("="*60)
    
    try:
        # Инициализируем оркестратор
        orchestrator = MCURAGOrchestrator()
        
        # Тестовые запросы
        test_queries = [
            "Как Тони Старк стал Железным Человеком?",
            "Расскажи про Таноса",
            "Что такое Камни Бесконечности?",
        ]
        
        for i, query in enumerate(test_queries, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"ТЕСТ {i}/{len(test_queries)}")
            logger.info(f"{'='*60}")
            
            response = orchestrator.process_user_input(query, input_type='text')
            
            print(f"\n🎬 Вопрос: {query}")
            print(f"\n🦸 Ответ:\n{response}\n")
            
            # Небольшая пауза между запросами
            import time
            time.sleep(2)
        
        logger.info("\n" + "="*60)
        logger.info("ДЕМОНСТРАЦИЯ ЗАВЕРШЕНА")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"✗ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
