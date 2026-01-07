"""
Скрипт для полной очистки и перезагрузки базы данных MCU.
Operation 0.95: Database & Search Engine Reboot
"""

import logging
import chromadb
from chromadb.config import Settings
import os

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def purge_chromadb():
    """Полностью очищает коллекцию marvel_content в ChromaDB."""
    logger.info("="*60)
    logger.info("OPERATION 0.95: DATABASE PURGE")
    logger.info("="*60)
    
    chroma_host = os.getenv('CHROMA_HOST', 'chromadb')
    chroma_port = int(os.getenv('CHROMA_PORT', '8000'))
    
    logger.info(f"Подключение к ChromaDB на {chroma_host}:{chroma_port}...")
    
    try:
        client = chromadb.HttpClient(
            host=chroma_host,
            port=chroma_port,
            settings=Settings(allow_reset=True)
        )
        
        # Проверяем существование коллекции
        try:
            collection = client.get_collection(name="marvel_content")
            count = collection.count()
            logger.info(f"✓ Найдена коллекция 'marvel_content' с {count} документами")
            
            # Удаляем коллекцию
            logger.info("Удаление коллекции...")
            client.delete_collection(name="marvel_content")
            logger.info("✓ Коллекция 'marvel_content' удалена")
            
        except Exception as e:
            logger.info(f"ℹ Коллекция 'marvel_content' не найдена или уже удалена: {e}")
        
        # Создаём новую пустую коллекцию
        logger.info("Создание новой пустой коллекции...")
        new_collection = client.create_collection(
            name="marvel_content",
            metadata={"hnsw:space": "cosine"},
            embedding_function=None
        )
        logger.info("✓ Новая коллекция 'marvel_content' создана")
        
        logger.info("="*60)
        logger.info("DATABASE PURGE ЗАВЕРШЁН")
        logger.info("="*60)
        logger.info("\nСледующий шаг: Запустите ingestion для перезагрузки данных")
        logger.info("Команда: docker-compose up --build run_ingestion")
        
    except Exception as e:
        logger.error(f"✗ Ошибка при очистке базы данных: {e}")
        raise


if __name__ == "__main__":
    purge_chromadb()
