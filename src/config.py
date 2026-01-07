"""
Конфигурация для Marvel RAG Bot.
Включает настройки для Langfuse observability.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# OpenAI Configuration
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PROXY_URL = os.getenv('PROXY_URL')

# PostgreSQL Configuration
POSTGRES_HOST = os.getenv('POSTGRES_HOST', 'postgres_db')
POSTGRES_PORT = int(os.getenv('POSTGRES_PORT', '5432'))
POSTGRES_DB = os.getenv('POSTGRES_DB', 'marvel_db')
POSTGRES_USER = os.getenv('POSTGRES_USER')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')

# ChromaDB Configuration
CHROMA_HOST = os.getenv('CHROMA_HOST', 'chromadb')
CHROMA_PORT = int(os.getenv('CHROMA_PORT', '8000'))

# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

# Langfuse Configuration (Observability)
LANGFUSE_PUBLIC_KEY = os.getenv('LANGFUSE_PUBLIC_KEY')
LANGFUSE_SECRET_KEY = os.getenv('LANGFUSE_SECRET_KEY')
LANGFUSE_HOST = os.getenv('LANGFUSE_HOST', 'https://cloud.langfuse.com')

# Application Settings
NO_PROXY = os.getenv('NO_PROXY', 'localhost,127.0.0.1,chromadb,postgres_db')
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
MAX_HISTORY_TURNS = int(os.getenv('MAX_HISTORY_TURNS', '5'))

# RAG Settings
CHUNK_SIZE = 1100
CHUNK_OVERLAP = 300
TOP_K = 10
TEMPERATURE = 0.1
KEYWORD_BOOST_WEIGHT = 0.5

# Cost estimation (gpt-4o-mini rates)
COST_PER_1K_INPUT_TOKENS = 0.00015  # $0.15 per 1M tokens
COST_PER_1K_OUTPUT_TOKENS = 0.0006  # $0.60 per 1M tokens
COST_PER_1K_EMBEDDING_TOKENS = 0.00002  # $0.02 per 1M tokens (text-embedding-3-small)
