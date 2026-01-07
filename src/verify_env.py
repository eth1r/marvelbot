"""
Скрипт для проверки переменных окружения, особенно NO_PROXY.
"""

import os
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Устанавливаем NO_PROXY
no_proxy = os.getenv('NO_PROXY', 'localhost,127.0.0.1,chromadb,postgres_db')
os.environ['NO_PROXY'] = no_proxy
os.environ['no_proxy'] = no_proxy

print("=" * 60)
print("ПРОВЕРКА ПЕРЕМЕННЫХ ОКРУЖЕНИЯ")
print("=" * 60)

# Проверяем основные переменные
env_vars = [
    'DB_HOST',
    'DB_PORT',
    'DB_NAME',
    'DB_USER',
    'CHROMA_HOST',
    'CHROMA_PORT',
    'PROXY_URL',
    'HTTP_PROXY',
    'HTTPS_PROXY',
    'NO_PROXY',
    'OPENAI_API_KEY'
]

for var in env_vars:
    value = os.getenv(var)
    if value:
        # Скрываем чувствительные данные
        if 'KEY' in var or 'PASSWORD' in var or 'TOKEN' in var:
            display_value = value[:10] + '...' if len(value) > 10 else '***'
        elif 'PROXY' in var and '@' in value:
            # Скрываем пароль в прокси URL
            parts = value.split('@')
            display_value = '***@' + parts[1] if len(parts) > 1 else value
        else:
            display_value = value
        
        print(f"✓ {var}: {display_value}")
    else:
        print(f"✗ {var}: НЕ УСТАНОВЛЕНА")

print("\n" + "=" * 60)
print("ПРОВЕРКА os.environ")
print("=" * 60)

# Проверяем, что NO_PROXY действительно установлен в os.environ
print(f"os.environ['NO_PROXY']: {os.environ.get('NO_PROXY', 'НЕ УСТАНОВЛЕНА')}")
print(f"os.environ['no_proxy']: {os.environ.get('no_proxy', 'НЕ УСТАНОВЛЕНА')}")

print("\n" + "=" * 60)
print("ПРОВЕРКА ЗАВЕРШЕНА")
print("=" * 60)
