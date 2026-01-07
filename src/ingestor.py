"""
Marvel Data Ingestion Engine - парсинг Marvel Fandom Wiki и сохранение в БД.

ВАЖНО: SSL verify=False используется временно для отладки прокси-соединений.
В продакшене следует использовать verify=True или указать путь к сертификатам.
"""

import os
import time
import logging
import re
from typing import List, Dict, Optional
from datetime import datetime
from urllib.parse import urlencode

import requests
import httpx
import mwparserfromhell
import psycopg2
from openai import OpenAI
import chromadb
from chromadb.config import Settings

# Подавляем предупреждения о небезопасных запросах (временно для отладки)
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from database_init import get_db_connection

# Устанавливаем NO_PROXY для исключения локальных сервисов из прокси
if os.getenv('NO_PROXY'):
    os.environ['NO_PROXY'] = os.getenv('NO_PROXY')
    os.environ['no_proxy'] = os.getenv('NO_PROXY')  # Для совместимости

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class MarvelIngestor:
    """Класс для парсинга и сохранения данных из Marvel Fandom Wiki."""
    
    def __init__(self):
        # Устанавливаем NO_PROXY явно для текущего процесса
        no_proxy = os.getenv('NO_PROXY', 'localhost,127.0.0.1,chromadb,postgres_db')
        os.environ['NO_PROXY'] = no_proxy
        os.environ['no_proxy'] = no_proxy
        
        logger.info(f"NO_PROXY установлен: {no_proxy}")
        
        self.proxy_url = os.getenv('PROXY_URL')
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        
        # Настройка прокси для requests (MediaWiki API)
        self.proxies = {
            'http': self.proxy_url,
            'https': self.proxy_url
        } if self.proxy_url else None
        
        # Настройка OpenAI с прокси через httpx
        if self.proxy_url:
            http_client = httpx.Client(proxy=self.proxy_url)
            self.openai_client = OpenAI(api_key=self.openai_api_key, http_client=http_client)
        else:
            self.openai_client = OpenAI(api_key=self.openai_api_key)
        
        # Параметры подключения к ChromaDB
        self.chroma_host = os.getenv('CHROMA_HOST', 'chromadb')
        self.chroma_port = int(os.getenv('CHROMA_PORT', '8000'))
        
        # Подключение к ChromaDB с retry логикой
        self.chroma_client = self._wait_for_chroma()
        
        # Создаем или получаем коллекцию
        try:
            # Сначала пытаемся получить, если уже есть
            self.collection = self.chroma_client.get_collection(name="marvel_content")
            logger.info("✓ Existing collection loaded")
        except Exception:
            # Если нет - создаем с ЯВНЫМ указанием отсутствия функции эмбеддингов
            self.collection = self.chroma_client.create_collection(
                name="marvel_content",
                metadata={"hnsw:space": "cosine"},
                embedding_function=None
            )
            logger.info("✓ New collection created")
        
        self.wiki_api_url = "https://marvel.fandom.com/ru/api.php"
        self.wiki_base_url = "https://marvel.fandom.com/ru/wiki/"
    
    def _wait_for_chroma(self, max_retries: int = 5, delay: int = 3):
        """
        Ожидает доступности ChromaDB с повторными попытками подключения.
        
        Args:
            max_retries: Максимальное количество попыток подключения
            delay: Задержка между попытками в секундах
        
        Returns:
            chromadb.HttpClient: Клиент ChromaDB
        
        Raises:
            ConnectionError: Если не удалось подключиться после всех попыток
        """
        logger.info(f"Подключение к ChromaDB на {self.chroma_host}:{self.chroma_port}...")
        
        for attempt in range(1, max_retries + 1):
            try:
                client = chromadb.HttpClient(
                    host=self.chroma_host,
                    port=self.chroma_port,
                    settings=Settings(allow_reset=True)
                )
                
                # Проверяем подключение через heartbeat
                heartbeat = client.heartbeat()
                logger.info(f"✓ Успешное подключение к ChromaDB (попытка {attempt}/{max_retries})")
                logger.info(f"  Heartbeat: {heartbeat}")
                return client
                
            except Exception as e:
                logger.warning(
                    f"⚠ Попытка {attempt}/{max_retries} не удалась: {type(e).__name__}: {str(e)}"
                )
                
                if attempt < max_retries:
                    logger.info(f"  Повторная попытка через {delay} секунд...")
                    time.sleep(delay)
                else:
                    error_msg = (
                        f"Could not reach ChromaDB at {self.chroma_host}:{self.chroma_port} "
                        f"after {max_retries} retries. Check if the container is in the same network."
                    )
                    logger.error(f"✗ {error_msg}")
                    raise ConnectionError(error_msg)

        
    def get_category_members(self, category: str, limit: int = 500) -> List[str]:
        """Получает список страниц из категории."""
        logger.info(f"Получение страниц из категории: {category}")
        
        members = []
        params = {
            'action': 'query',
            'list': 'categorymembers',
            'cmtitle': category,
            'cmlimit': limit,
            'cmnamespace': 0,  # Только основное пространство имен (исключает User:, Draft:, Category:, File:)
            'cmtype': 'page',  # Только страницы (не подкатегории)
            'format': 'json'
        }
        
        # Browser-like User-Agent для избежания блокировки
        headers = {
            'User-Agent': 'MarvelRAGBot/1.0 (Mozilla/5.0; contact: marvel_bot@example.com)'
        }
        
        try:
            # Формируем полный URL для отладки
            full_url = f"{self.wiki_api_url}?{urlencode(params)}"
            logger.info(f"Запрос к Wiki API: {self.wiki_api_url}")
            logger.info(f"Параметры: {params}")
            logger.debug(f"Полный URL: {full_url}")
            
            response = requests.get(
                self.wiki_api_url,
                params=params,
                proxies=self.proxies,
                headers=headers,
                timeout=30,
                verify=False  # Временно отключаем SSL verify для отладки прокси
            )
            
            # Детальное логирование ответа
            if response.status_code != 200:
                logger.error(f"Wiki API Error {response.status_code}: {response.text[:200]}")
                logger.error(f"Response headers: {dict(response.headers)}")
                response.raise_for_status()
            
            logger.info(f"✓ Успешный ответ от Wiki API (статус: {response.status_code})")
            
            data = response.json()
            
            if 'query' in data and 'categorymembers' in data['query']:
                members = [member['title'] for member in data['query']['categorymembers']]
                logger.info(f"✓ Найдено {len(members)} страниц в категории {category}")
            else:
                logger.warning(f"⚠ Неожиданная структура ответа: {str(data)[:200]}")
            
        except requests.exceptions.RequestException as e:
            logger.error(f"✗ Ошибка HTTP при получении категории {category}: {e}")
            logger.error(f"Тип ошибки: {type(e).__name__}")
        except Exception as e:
            logger.error(f"✗ Общая ошибка при получении категории {category}: {e}")
            logger.error(f"Тип ошибки: {type(e).__name__}")
        
        return members
    
    def get_page_content(self, title: str) -> Optional[str]:
        """Получает содержимое страницы в формате wikitext."""
        params = {
            'action': 'query',
            'titles': title,
            'prop': 'revisions',
            'rvprop': 'content',
            'format': 'json',
            'redirects': 1,  # Автоматически следовать редиректам
            'converttitles': 1  # Нормализация названий
        }
        
        # Browser-like User-Agent для избежания блокировки
        headers = {
            'User-Agent': 'MarvelRAGBot/1.0 (Mozilla/5.0; contact: marvel_bot@example.com)'
        }
        
        try:
            # Формируем полный URL для отладки
            full_url = f"{self.wiki_api_url}?{urlencode(params)}"
            logger.info(f"Запрос содержимого страницы: '{title}'")
            logger.debug(f"Кодировка названия: {title.encode('utf-8')}")
            logger.debug(f"Полный URL: {full_url}")
            
            response = requests.get(
                self.wiki_api_url,
                params=params,
                proxies=self.proxies,
                headers=headers,
                timeout=30,
                verify=False  # Временно отключаем SSL verify для отладки прокси
            )
            
            # Детальное логирование ответа
            if response.status_code != 200:
                logger.error(f"Wiki API Error {response.status_code} для страницы '{title}': {response.text[:200]}")
                logger.error(f"Response headers: {dict(response.headers)}")
                response.raise_for_status()
            
            data = response.json()
            
            pages = data.get('query', {}).get('pages', {})
            for page_id, page_data in pages.items():
                # Проверяем, существует ли страница (красная ссылка)
                if 'missing' in page_data:
                    logger.info(f"ℹ Страница '{title}' является красной ссылкой (пустая страница), пропускаем")
                    return None
                
                if 'revisions' in page_data:
                    logger.debug(f"✓ Получено содержимое страницы: {title}")
                    return page_data['revisions'][0]['*']
                else:
                    logger.warning(f"⚠ Неожиданная структура данных для страницы {title}: {str(page_data)[:200]}")
            
        except requests.exceptions.RequestException as e:
            logger.error(f"✗ Ошибка HTTP при получении содержимого страницы {title}: {e}")
            logger.error(f"Тип ошибки: {type(e).__name__}")
        except Exception as e:
            logger.error(f"✗ Общая ошибка при получении содержимого страницы {title}: {e}")
            logger.error(f"Тип ошибки: {type(e).__name__}")
        
        return None

    
    def clean_wikitext(self, wikitext: str) -> str:
        """
        Очищает wikitext от Wiki-разметки для создания чистых RAG чанков.
        Использует агрессивную очистку с fallback на regex.
        
        Args:
            wikitext: Исходный wikitext
        
        Returns:
            str: Очищенный текст
        """
        try:
            wikicode = mwparserfromhell.parse(wikitext)
            
            # НЕ удаляем ничего через remove() — это может вызвать ValueError для вложенных элементов!
            # Вместо этого используем strip_code() который всё обработает
            
            # Преобразуем Wiki-ссылки (это безопасно)
            # [[Target Page|Display Text]] → Display Text
            # [[Link]] → Link
            for link in wikicode.filter_wikilinks():
                try:
                    if link.text:
                        wikicode.replace(link, str(link.text))
                    else:
                        wikicode.replace(link, str(link.title))
                except ValueError:
                    pass  # Пропускаем если не можем заменить
            
            # Получаем текст без разметки (normalize=True, БЕЗ collapse=True)
            # strip_code() автоматически удалит шаблоны, файлы, категории
            clean_text = wikicode.strip_code(normalize=True, collapse=False)
            
            # АГРЕССИВНАЯ ОЧИСТКА: удаляем остатки разметки через regex
            
            # 1. Удаляем оставшиеся шаблоны {{...}} (рекурсивно, до 10 проходов)
            for _ in range(10):
                prev_text = clean_text
                clean_text = re.sub(r'\{\{[^{}]*\}\}', ' ', clean_text)
                if prev_text == clean_text:
                    break
            
            # 2. Удаляем оставшиеся ссылки [[...]]
            clean_text = re.sub(r'\[\[[^\]]*\]\]', ' ', clean_text)
            
            # 3. Удаляем строки начинающиеся с | (параметры шаблонов)
            clean_text = re.sub(r'^\s*\|.*$', '', clean_text, flags=re.MULTILINE)
            
            # 4. Удаляем одиночные | в середине текста
            clean_text = re.sub(r'\s*\|\s*', ' ', clean_text)
            
            # 5. Удаляем оставшиеся { и }
            clean_text = clean_text.replace('{', ' ').replace('}', ' ')
            
            # Очищаем HTML-артефакты
            clean_text = re.sub(r'<br\s*/?>', '\n', clean_text)
            clean_text = re.sub(r'</?[^>]+>', ' ', clean_text)  # Добавляем пробел после удаления тегов
            clean_text = clean_text.replace('&nbsp;', ' ')
            clean_text = clean_text.replace('&mdash;', '—')
            clean_text = clean_text.replace('&ndash;', '–')
            clean_text = clean_text.replace('&quot;', '"')
            clean_text = clean_text.replace('&amp;', '&')
            
            # Удаляем множественные пробелы и переносы строк
            clean_text = re.sub(r'\n{3,}', '\n\n', clean_text)
            clean_text = re.sub(r' {2,}', ' ', clean_text)
            
            return clean_text.strip()
            
        except Exception as e:
            logger.warning(f"⚠ Ошибка mwparserfromhell при очистке wikitext: {e}")
            logger.info("Переключаюсь на fallback regex очистку...")
            
            # FALLBACK: Простая regex очистка если парсер упал
            clean_text = wikitext
            
            # Удаляем шаблоны (рекурсивно, до 10 проходов для вложенных)
            for _ in range(10):
                prev_text = clean_text
                clean_text = re.sub(r'\{\{[^{}]*\}\}', ' ', clean_text)
                if prev_text == clean_text:
                    break
            
            # Удаляем ссылки, оставляя текст
            clean_text = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]+)\]\]', r'\1', clean_text)
            
            # Удаляем строки с |
            clean_text = re.sub(r'^\s*\|.*$', '', clean_text, flags=re.MULTILINE)
            clean_text = re.sub(r'\s*\|\s*', ' ', clean_text)
            
            # Удаляем оставшиеся { и }
            clean_text = clean_text.replace('{', ' ').replace('}', ' ')
            
            # HTML
            clean_text = re.sub(r'<br\s*/?>', '\n', clean_text)
            clean_text = re.sub(r'</?[^>]+>', ' ', clean_text)
            
            # Entities
            clean_text = clean_text.replace('&nbsp;', ' ')
            clean_text = clean_text.replace('&mdash;', '—')
            clean_text = clean_text.replace('&ndash;', '–')
            clean_text = clean_text.replace('&quot;', '"')
            clean_text = clean_text.replace('&amp;', '&')
            
            # Пробелы
            clean_text = re.sub(r'\n{3,}', '\n\n', clean_text)
            clean_text = re.sub(r' {2,}', ' ', clean_text)
            
            return clean_text.strip()
    
    def parse_metadata(self, wikitext: str, title: str) -> Optional[Dict]:
        """
        Парсит метаданные из wikitext с использованием mwparserfromhell.
        Проверяет принадлежность к Earth-199999 (MCU).
        Использует многоуровневый поиск года и фазы.
        """
        try:
            wikicode = mwparserfromhell.parse(wikitext)
            templates = wikicode.filter_templates()
            
            # DEBUG: Показываем первые несколько шаблонов
            if templates:
                logger.info(f"DEBUG: Найдено {len(templates)} шаблонов")
                for i, tmpl in enumerate(templates[:3], 1):
                    logger.info(f"  Шаблон {i}: {str(tmpl.name).strip()}")
            else:
                logger.warning(f"DEBUG: Шаблоны не найдены в wikitext")
            
            metadata = {
                'title': title,
                'release_year': None,
                'phase': None,
                'summary': None,
                'is_mcu': False  # Флаг принадлежности к MCU
            }
            
            # ========== СТРОГАЯ ПРОВЕРКА ПРИНАДЛЕЖНОСТИ К MCU ==========
            # ПРИОРИТЕТ 1: Проверяем поле "вселенная" в шаблоне Infobox (case-insensitive)
            for template in templates:
                # Проверяем все параметры шаблона (case-insensitive)
                for param in template.params:
                    param_name = str(param.name).strip().lower()
                    if param_name in ['вселенная', 'universe']:
                        universe_value = str(param.value).strip()
                        if '199999' in universe_value or 'Earth-199999' in universe_value or 'Земля-199999' in universe_value:
                            metadata['is_mcu'] = True
                            logger.info(f"✓ MCU подтверждён через поле '{param_name}': {universe_value}")
                            break
                
                if metadata['is_mcu']:
                    break
            
            # ПРИОРИТЕТ 2: Если не найдено в шаблоне, проверяем первый абзац
            if not metadata['is_mcu']:
                # Получаем очищенный текст и берём первый абзац (лид-секцию)
                plain_text = wikicode.strip_code()
                paragraphs = [p.strip() for p in plain_text.split('\n\n') if p.strip() and len(p.strip()) > 50]
                
                if paragraphs:
                    first_paragraph = paragraphs[0][:500]  # Первые 500 символов первого абзаца
                    
                    if 'Земля-199999' in first_paragraph or 'Earth-199999' in first_paragraph:
                        metadata['is_mcu'] = True
                        logger.info(f"✓ MCU подтверждён через первый абзац")
                    else:
                        logger.debug(f"⊗ 'Земля-199999' не найдена в первом абзаце")
                else:
                    logger.debug(f"⊗ Первый абзац не найден")
            
            # НЕ проверяем весь текст — это может дать ложные срабатывания из секций "Trivia" или "См. также"
            
            # ========== ИЗВЛЕЧЕНИЕ ИЗ ШАБЛОНОВ ==========
            for template in templates:
                template_name = str(template.name).strip().lower()
                
                # === ГОД ===
                if not metadata['release_year']:
                    year_keys = ['год', 'премьера', 'дата выхода', 'выход', 'год выпуска', 'дата премьеры',
                                'year', 'release', 'released', 'date', 'first_aired']
                    
                    for key in year_keys:
                        if template.has(key):
                            year_value = str(template.get(key).value).strip()
                            logger.debug(f"  Найдено поле '{key}': '{year_value}'")
                            
                            year_match = re.search(r'(20\d{2})', year_value)
                            if year_match:
                                year = int(year_match.group(1))
                                if 2008 <= year <= 2030:
                                    metadata['release_year'] = year
                                    logger.info(f"✓ Год извлечен из поля '{key}': {year}")
                                    break
                
                # === ФАЗА (case-insensitive) ===
                if not metadata['phase']:
                    # Проверяем все параметры шаблона
                    for param in template.params:
                        param_name = str(param.name).strip().lower()
                        if param_name in ['фаза', 'phase']:
                            phase_value = str(param.value).strip()
                            logger.info(f"✓ Найдено поле фазы: '{param_name}' = '{phase_value}'")
                            
                            # Извлекаем номер фазы
                            phase_number = self._extract_phase_number(phase_value)
                            if phase_number:
                                metadata['phase'] = phase_number
                                logger.info(f"✓ Извлечена фаза: {phase_number}")
                                break
            
            # ========== FALLBACK: ПОИСК ФАЗЫ В ТЕКСТЕ ==========
            if not metadata['phase'] and metadata['is_mcu']:
                logger.info("Поиск фазы в тексте (первые 500 символов)...")
                text_sample = wikitext[:500].lower()
                
                # Паттерны для поиска фазы
                phase_patterns = [
                    r'перв(?:ой|ая|ый)\s+фаз',
                    r'втор(?:ой|ая|ый)\s+фаз',
                    r'трет(?:ьей|ья|ий)\s+фаз',
                    r'четв[её]рт(?:ой|ая|ый)\s+фаз',
                    r'пят(?:ой|ая|ый)\s+фаз',
                    r'phase\s+(?:one|1|i\b)',
                    r'phase\s+(?:two|2|ii\b)',
                    r'phase\s+(?:three|3|iii\b)',
                    r'phase\s+(?:four|4|iv\b)',
                    r'phase\s+(?:five|5|v\b)',
                ]
                
                for i, pattern in enumerate(phase_patterns, 1):
                    if re.search(pattern, text_sample):
                        metadata['phase'] = str((i - 1) % 5 + 1) if i <= 5 else str(i - 5)
                        logger.info(f"✓ Фаза извлечена из текста: {metadata['phase']}")
                        break
            
            # ========== УРОВЕНЬ 2: ПОИСК ГОДА В ТЕКСТЕ ==========
            if not metadata['release_year']:
                logger.info(f"УРОВЕНЬ 2: Поиск года в тексте...")
                plain_text = wikicode.strip_code()
                lead_text = plain_text[:1000]
                
                year_match = re.search(r'\b(20\d{2})\b', lead_text)
                if year_match:
                    year = int(year_match.group(1))
                    if 2008 <= year <= 2030:
                        metadata['release_year'] = year
                        logger.info(f"✓ УРОВЕНЬ 2: Год извлечен из текста: {year}")
            
            # ========== ОБРАБОТКА ОТСУТСТВУЮЩЕГО ГОДА ДЛЯ MCU ==========
            if not metadata['release_year'] and metadata['is_mcu']:
                logger.warning(f"⚠ MCU контент без года! Устанавливаем release_year=0")
                metadata['release_year'] = 0
            
            # ========== ИЗВЛЕЧЕНИЕ SUMMARY ИЗ ОЧИЩЕННОГО ТЕКСТА (В КОНЦЕ!) ==========
            # Сначала извлекаем все метаданные из сырого wikitext,
            # только потом очищаем текст для summary
            logger.info("Очистка wikitext для извлечения summary...")
            clean_text = self.clean_wikitext(wikitext)
            paragraphs = [p.strip() for p in clean_text.split('\n\n') if p.strip()]
            if paragraphs:
                for para in paragraphs:
                    if len(para) >= 50:
                        metadata['summary'] = para[:500]
                        logger.debug(f"Summary (первые 100 символов): {metadata['summary'][:100]}...")
                        break
            
            return metadata
            
        except Exception as e:
            logger.error(f"✗ Ошибка при парсинге метаданных для {title}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _extract_phase_number(self, phase_value: str) -> Optional[str]:
        """
        Извлекает номер фазы из различных форматов.
        Поддерживает: арабские цифры, римские цифры, текстовые названия, ссылки [[Первая фаза|1]].
        
        Args:
            phase_value: Значение поля фазы
        
        Returns:
            str: Номер фазы или None
        """
        # 1. Ссылки формата [[Первая фаза|1]] или [[Phase One|I]]
        link_match = re.search(r'\[\[.*?\|([IVXivx\d]+)\]\]', phase_value)
        if link_match:
            extracted = link_match.group(1)
            # Проверяем, римская это цифра или арабская
            if extracted.upper() in ['I', 'II', 'III', 'IV', 'V']:
                roman_map = {'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5'}
                return roman_map.get(extracted.upper())
            elif extracted.isdigit():
                return extracted
        
        # 2. Арабские цифры (вне ссылок)
        arabic_match = re.search(r'(\d+)', phase_value)
        if arabic_match:
            return arabic_match.group(1)
        
        # 3. Римские цифры (как отдельные слова)
        roman_map = {
            'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5',
            'i': '1', 'ii': '2', 'iii': '3', 'iv': '4', 'v': '5'
        }
        # Ищем римские цифры как отдельные слова (с границами)
        for roman, arabic in roman_map.items():
            if re.search(rf'\b{roman}\b', phase_value):
                return arabic
        
        # 4. Текстовые названия
        text_map = {
            'перв': '1', 'one': '1', 'first': '1',
            'втор': '2', 'two': '2', 'second': '2',
            'трет': '3', 'three': '3', 'third': '3',
            'четв': '4', 'four': '4', 'fourth': '4',
            'пят': '5', 'five': '5', 'fifth': '5',
        }
        phase_lower = phase_value.lower()
        for text, number in text_map.items():
            if text in phase_lower:
                return number
        
        return None
    
    def save_to_postgres(self, metadata: Dict, content_type: str, wiki_url: str) -> Optional[int]:
        """Сохраняет метаданные в PostgreSQL и возвращает entity_id."""
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            insert_query = """
            INSERT INTO marvel_entities (wiki_url, title, release_year, content_type, phase, summary, last_updated)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (wiki_url) 
            DO UPDATE SET 
                title = EXCLUDED.title,
                release_year = EXCLUDED.release_year,
                content_type = EXCLUDED.content_type,
                phase = EXCLUDED.phase,
                summary = EXCLUDED.summary,
                last_updated = EXCLUDED.last_updated
            RETURNING id;
            """
            
            cursor.execute(insert_query, (
                wiki_url,
                metadata['title'],
                metadata['release_year'],
                content_type,
                metadata['phase'],
                metadata['summary'],
                datetime.now()
            ))
            
            entity_id = cursor.fetchone()[0]
            conn.commit()
            
            cursor.close()
            conn.close()
            
            logger.info(f"✓ Сохранено в PostgreSQL: {metadata['title']} (ID: {entity_id})")
            return entity_id
            
        except Exception as e:
            logger.error(f"✗ Ошибка при сохранении в PostgreSQL: {e}")
            return None
    
    def _create_contextual_header(self, metadata: Dict) -> str:
        """
        Создаёт контекстный заголовок для чанка с метаданными.
        Специальная обработка для фильма "Противостояние" с составом команд.
        
        Args:
            metadata: Словарь с метаданными (title, release_year)
        
        Returns:
            str: Форматированный заголовок
        """
        title = metadata.get('title', 'Неизвестный фильм')
        year = metadata.get('release_year', 'Неизвестный год')
        
        # Добавляем информацию о командах специально для "Противостояния"
        teams = ""
        if "Противостояние" in title or "Civil War" in title:
            teams = " | Состав команд: Команда Кэпа (Стив Роджерс, Баки Барнс, Скотт Лэнг/Человек-Муравей, Сэм Уилсон/Сокол, Ванда Максимофф, Клинт Бартон); Команда Старка (Тони Старк, Джеймс Роудс/Воитель, Наташа Романофф, Т'Чалла/Чёрная Пантера, Питер Паркер/Человек-Паук, Вижн)"
        
        return f"[ФИЛЬМ: {title} ({year}){teams}]\n\n"
    
    def chunk_text(self, text: str, chunk_size: int = 1100, chunk_overlap: int = 300) -> List[str]:
        """
        Разбивает текст на чанки с overlap для сохранения контекста.
        
        Args:
            text: Текст для разбиения
            chunk_size: Размер чанка в символах (по умолчанию 1100)
            chunk_overlap: Размер overlap в символах (по умолчанию 300, ~27%)
        
        Returns:
            List[str]: Список чанков
        """
        # Удаляем лишние пробелы и переносы строк
        text = re.sub(r'\s+', ' ', text).strip()
        
        chunks = []
        words = text.split()
        current_chunk = []
        current_length = 0
        
        for word in words:
            word_length = len(word) + 1  # +1 для пробела
            if current_length + word_length > chunk_size and current_chunk:
                # Сохраняем текущий чанк
                chunk_text = ' '.join(current_chunk)
                chunks.append(chunk_text)
                
                # Создаём overlap: берём последние слова текущего чанка
                overlap_words = []
                overlap_length = 0
                for w in reversed(current_chunk):
                    w_len = len(w) + 1
                    if overlap_length + w_len <= chunk_overlap:
                        overlap_words.insert(0, w)
                        overlap_length += w_len
                    else:
                        break
                
                # Начинаем новый чанк с overlap
                current_chunk = overlap_words + [word]
                current_length = overlap_length + word_length
            else:
                current_chunk.append(word)
                current_length += word_length
        
        # Добавляем последний чанк
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return chunks

    
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Получает embeddings через OpenAI API с использованием прокси."""
        try:
            response = self.openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=texts
            )
            return [item.embedding for item in response.data]
        except Exception as e:
            logger.error(f"✗ Ошибка при получении embeddings: {e}")
            raise
    
    def save_to_chromadb(self, chunks: List[str], entity_id: int, title: str, metadata: Dict, batch_size: int = 30):
        """
        Сохраняет текстовые чанки с контекстными заголовками и embeddings в ChromaDB батчами.
        
        Args:
            chunks: Список текстовых чанков
            entity_id: ID сущности в PostgreSQL
            title: Название фильма/сериала
            metadata: Метаданные для создания контекстного заголовка
            batch_size: Размер батча для обработки
        """
        logger.info(f"Сохранение {len(chunks)} чанков в ChromaDB для {title}...")
        
        # Создаём контекстный заголовок один раз
        contextual_header = self._create_contextual_header(metadata)
        logger.info(f"Контекстный заголовок: {contextual_header.strip()}")
        
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            
            try:
                # Добавляем контекстный заголовок к каждому чанку
                batch_with_context = [contextual_header + chunk for chunk in batch]
                
                # Получаем embeddings для батча С контекстными заголовками
                embeddings = self.get_embeddings(batch_with_context)
                
                # Генерируем уникальные ID для чанков
                ids = [f"entity_{entity_id}_chunk_{i + j}" for j in range(len(batch))]
                
                # Метаданные для каждого чанка
                metadatas = [
                    {
                        'entity_id': entity_id,
                        'title': title,
                        'chunk_index': i + j
                    }
                    for j in range(len(batch))
                ]
                
                # Сохраняем в ChromaDB (с контекстными заголовками)
                self.collection.add(
                    ids=ids,
                    embeddings=embeddings,
                    documents=batch_with_context,  # Сохраняем с заголовками
                    metadatas=metadatas
                )
                
                logger.info(f"✓ Сохранен батч {i // batch_size + 1}/{(len(chunks) + batch_size - 1) // batch_size}")
                
                # Небольшая задержка между батчами для избежания rate limiting
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"✗ Ошибка при сохранении батча в ChromaDB: {e}")
                # Продолжаем со следующим батчем
                continue
    
    def process_page(self, title: str, content_type: str) -> bool:
        """
        Обрабатывает одну страницу: парсинг, фильтрация, сохранение.
        Фильтрует только контент из Earth-199999 (MCU).
        
        Args:
            title: Название страницы (точное, как получено из API)
            content_type: Тип контента ('movie' или 'tv')
        
        Returns:
            bool: True если обработка успешна, False иначе
        """
        logger.info(f"{'='*60}")
        logger.info(f"Обработка: {title} (тип: {content_type})")
        
        # Получаем содержимое страницы (используем точное название из API)
        wikitext = self.get_page_content(title)
        if not wikitext:
            logger.warning(f"⚠ Не удалось получить содержимое страницы: {title}")
            return False
        
        # Парсим метаданные
        metadata = self.parse_metadata(wikitext, title)
        if not metadata:
            logger.warning(f"⚠ Не удалось распарсить метаданные: {title}")
            return False
        
        # КРИТИЧЕСКИЙ ФИЛЬТР: Проверяем принадлежность к Earth-199999 (MCU)
        if not metadata.get('is_mcu', False):
            logger.info(f"⊗ Фильтр: {title} не принадлежит к Earth-199999 (MCU), пропускаем")
            logger.debug(f"  Это может быть контент из других вселенных (X-Men, Sony, и т.д.)")
            return False
        
        logger.info(f"✓ Подтверждена принадлежность к Earth-199999 (MCU)")
        
        # Фильтрация по году
        if metadata['release_year'] is None:
            logger.warning(f"⚠ Год выпуска не найден для {title}, пропускаем")
            return False
        
        # Специальная обработка для года = 0 (MCU контент без года)
        if metadata['release_year'] == 0:
            logger.warning(f"⚠ MCU контент без года: {title}")
            logger.info(f"  Сохраняем с release_year=0 для последующей фильтрации в SQL")
        elif metadata['release_year'] < 2008:
            logger.info(f"⊗ Фильтр: {title} ({metadata['release_year']}) < 2008, пропускаем")
            return False
        else:
            logger.info(f"✓ Год выпуска: {metadata['release_year']} >= 2008, продолжаем обработку")
        
        # Сохраняем в PostgreSQL
        wiki_url = self.wiki_base_url + title.replace(' ', '_')
        entity_id = self.save_to_postgres(metadata, content_type, wiki_url)
        
        if not entity_id:
            logger.error(f"✗ Не удалось сохранить в PostgreSQL: {title}")
            return False
        
        # Очищаем wikitext от разметки для создания чистых RAG чанков
        logger.info("Очистка wikitext от Wiki-разметки...")
        clean_text = self.clean_wikitext(wikitext)
        logger.info(f"✓ Очистка завершена. Первые 200 символов: {clean_text[:200]}")
        
        # Разбиваем очищенный текст на чанки с увеличенным размером и overlap
        chunks = self.chunk_text(clean_text, chunk_size=1100, chunk_overlap=300)
        logger.info(f"Создано {len(chunks)} текстовых чанков из очищенного текста")
        logger.info(f"✓ Первый чанк (первые 150 символов): {chunks[0][:150] if chunks else 'НЕТ ЧАНКОВ'}")
        
        # Сохраняем в ChromaDB с метаданными для контекстных заголовков
        if chunks:
            self.save_to_chromadb(chunks, entity_id, title, metadata)
        
        logger.info(f"✓ Успешно обработано: {title}")
        return True
    
    def run(self):
        """Запускает процесс ingestion для MCU контента из широких категорий."""
        logger.info("="*60)
        logger.info("Запуск Marvel Data Ingestion Engine (MCU Earth-199999)")
        logger.info("="*60)
        logger.info("Стратегия: Широкие категории + фильтрация по Earth-199999")
        
        # Получаем страницы из широких категорий
        logger.info("\nСбор контента из категорий...")
        movies = self.get_category_members("Категория:Фильмы", limit=500)
        tv_series = self.get_category_members("Категория:Телесериалы", limit=500)
        
        logger.info(f"\nНайдено фильмов: {len(movies)}")
        logger.info(f"Найдено сериалов: {len(tv_series)}")
        logger.info(f"Всего элементов для проверки: {len(movies) + len(tv_series)}\n")
        
        # Обрабатываем контент
        success_count = 0
        failed_count = 0
        filtered_count = 0
        mcu_count = 0
        non_mcu_count = 0
        
        total_items = len(movies) + len(tv_series)
        current_item = 0
        
        logger.info("="*60)
        logger.info("НАЧАЛО ОБРАБОТКИ КОНТЕНТА")
        logger.info("="*60)
        
        # Обрабатываем фильмы
        logger.info("\nОбработка фильмов...")
        for movie in movies:
            current_item += 1
            logger.info(f"\n[{current_item}/{total_items}] Проверка: {movie}")
            
            try:
                result = self.process_page(movie, 'movie')
                if result:
                    success_count += 1
                    mcu_count += 1
                else:
                    filtered_count += 1
                    # Проверяем, была ли это фильтрация по MCU
                    # (это будет видно в логах process_page)
                
                # Задержка между запросами
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"✗ Критическая ошибка при обработке {movie}: {e}")
                failed_count += 1
        
        # Обрабатываем сериалы
        logger.info("\n\nОбработка сериалов...")
        for series in tv_series:
            current_item += 1
            logger.info(f"\n[{current_item}/{total_items}] Проверка: {series}")
            
            try:
                result = self.process_page(series, 'tv')
                if result:
                    success_count += 1
                    mcu_count += 1
                else:
                    filtered_count += 1
                
                # Задержка между запросами
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"✗ Критическая ошибка при обработке {series}: {e}")
                failed_count += 1
        
        # Итоговая статистика
        logger.info("\n" + "="*60)
        logger.info("ЗАВЕРШЕНИЕ РАБОТЫ MARVEL DATA INGESTION ENGINE")
        logger.info("="*60)
        logger.info(f"Всего проверено элементов: {total_items}")
        logger.info(f"Успешно обработано (MCU): {success_count}")
        logger.info(f"Отфильтровано (не MCU, год < 2008, нет данных): {filtered_count}")
        logger.info(f"Ошибок: {failed_count}")
        logger.info("="*60)
