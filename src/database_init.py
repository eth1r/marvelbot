"""
Инициализация схемы базы данных для хранения метаданных Marvel сущностей.
"""

import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import logging

# Устанавливаем NO_PROXY для исключения локальных сервисов из прокси
if os.getenv('NO_PROXY'):
    os.environ['NO_PROXY'] = os.getenv('NO_PROXY')
    os.environ['no_proxy'] = os.getenv('NO_PROXY')

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def get_db_connection():
    """Создает подключение к PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv('DB_HOST'),
        port=os.getenv('DB_PORT'),
        database=os.getenv('DB_NAME'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD')
    )


def init_database():
    """Инициализирует таблицу marvel_entities."""
    try:
        conn = get_db_connection()
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Создаем таблицу для хранения метаданных Marvel сущностей
        create_table_query = """
        CREATE TABLE IF NOT EXISTS marvel_entities (
            id SERIAL PRIMARY KEY,
            wiki_url TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            release_year INTEGER,
            content_type TEXT CHECK (content_type IN ('movie', 'tv')),
            phase TEXT,
            summary TEXT,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_release_year ON marvel_entities(release_year);
        CREATE INDEX IF NOT EXISTS idx_content_type ON marvel_entities(content_type);
        """
        
        cursor.execute(create_table_query)
        logger.info("✓ Таблица marvel_entities успешно создана/проверена")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        logger.error(f"✗ Ошибка при инициализации БД: {type(e).__name__}: {str(e)}")
        raise


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    init_database()
