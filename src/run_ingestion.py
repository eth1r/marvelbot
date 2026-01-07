"""
Точка входа для запуска Marvel Data Ingestion Engine.
"""

import os
import logging
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Устанавливаем NO_PROXY для исключения локальных сервисов из прокси
no_proxy = os.getenv('NO_PROXY', 'localhost,127.0.0.1,chromadb,postgres_db')
os.environ['NO_PROXY'] = no_proxy
os.environ['no_proxy'] = no_proxy

from database_init import init_database
from ingestor import MarvelIngestor

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def main():
    """Главная функция для запуска процесса ingestion."""
    # Загружаем переменные окружения
    load_dotenv()
    
    logger.info("Инициализация базы данных...")
    try:
        init_database()
    except Exception as e:
        logger.error(f"Не удалось инициализировать БД: {e}")
        return
    
    logger.info("Запуск процесса ingestion...")
    try:
        ingestor = MarvelIngestor()
        ingestor.run()
    except Exception as e:
        logger.error(f"Критическая ошибка в процессе ingestion: {e}")
        raise


if __name__ == "__main__":
    main()
