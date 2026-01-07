"""
Telegram Bot для MCU RAG Assistant.
Поддерживает текстовые и голосовые сообщения.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes
)

from rag_orchestrator import MCURAGOrchestrator

# Загружаем переменные окружения
load_dotenv()

# Устанавливаем NO_PROXY
no_proxy = os.getenv('NO_PROXY', 'localhost,127.0.0.1,chromadb,postgres_db')
os.environ['NO_PROXY'] = no_proxy
os.environ['no_proxy'] = no_proxy

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MCUTelegramBot:
    """Telegram Bot для MCU RAG Assistant."""
    
    def __init__(self):
        """Инициализация бота и RAG оркестратора."""
        self.token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not self.token:
            raise ValueError("TELEGRAM_BOT_TOKEN не найден в переменных окружения!")
        
        # Инициализируем RAG оркестратор
        logger.info("Инициализация RAG Orchestrator...")
        self.orchestrator = MCURAGOrchestrator()
        
        # Словарь для хранения оркестраторов по пользователям (для изоляции истории)
        self.user_orchestrators = {}
        
        logger.info("✓ MCU Telegram Bot инициализирован")
    
    def get_user_orchestrator(self, user_id: int) -> MCURAGOrchestrator:
        """
        Получает или создаёт оркестратор для конкретного пользователя.
        
        Args:
            user_id: ID пользователя Telegram
        
        Returns:
            MCURAGOrchestrator: Оркестратор для пользователя
        """
        if user_id not in self.user_orchestrators:
            logger.info(f"Создание нового оркестратора для пользователя {user_id}")
            self.user_orchestrators[user_id] = MCURAGOrchestrator()
        
        return self.user_orchestrators[user_id]
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start."""
        user = update.effective_user
        logger.info(f"Команда /start от пользователя {user.id} (@{user.username})")
        
        welcome_message = """🎬 Привет, Marvel-фанат!

Я — твой личный гид по Кинематографической Вселенной Marvel (Земля-199999)! 🦸

Я знаю всё о фильмах и сериалах MCU с 2008 по 2025 год. Задавай мне любые вопросы о:
• Персонажах и их историях
• Сюжетах фильмов и сериалов
• Пасхалках и отсылках
• Камнях Бесконечности
• Фазах MCU
• И многом другом!

📝 Просто напиши свой вопрос текстом
🎤 Или отправь голосовое сообщение

Команды:
/start - Показать это сообщение
/clear - Очистить историю разговора
/help - Помощь

Давай обсудим эпичную вселенную Marvel! 🔥"""
        
        await update.message.reply_text(welcome_message)
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /help."""
        help_message = """❓ Помощь по использованию бота

**Как задавать вопросы:**
• Просто напиши вопрос текстом
• Или отправь голосовое сообщение

**Примеры вопросов:**
• Как Тони Старк стал Железным Человеком?
• Расскажи про Таноса
• Что такое Камни Бесконечности?
• Кто такой Человек-Паук в MCU?
• Что случилось в битве за Ваканду?

**Команды:**
/start - Приветствие
/clear - Очистить историю разговора
/help - Эта справка

**Особенности:**
✅ Я помню последние 5 сообщений нашего диалога
✅ Могу отвечать на follow-up вопросы
✅ Всегда указываю источники информации
✅ Отвечаю только на основе канона MCU

Если у меня нет информации, я честно об этом скажу! 😊"""
        
        await update.message.reply_text(help_message, parse_mode='Markdown')
    
    async def clear_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /clear."""
        user_id = update.effective_user.id
        logger.info(f"Команда /clear от пользователя {user_id}")
        
        orchestrator = self.get_user_orchestrator(user_id)
        orchestrator.clear_history()
        
        await update.message.reply_text(
            "✅ История разговора очищена! Можем начать с чистого листа. 🎬"
        )
    
    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик текстовых сообщений."""
        user = update.effective_user
        user_message = update.message.text
        
        logger.info(f"Текстовое сообщение от {user.id} (@{user.username}): '{user_message[:50]}...'")
        
        # Отправляем индикатор "печатает..."
        await update.message.chat.send_action(action="typing")
        
        try:
            # Получаем оркестратор для пользователя
            orchestrator = self.get_user_orchestrator(user.id)
            
            # Обрабатываем запрос
            response = orchestrator.process_user_input(user_message, input_type='text')
            
            # Отправляем ответ
            await update.message.reply_text(response)
            
            logger.info(f"✓ Ответ отправлен пользователю {user.id}")
            
        except Exception as e:
            logger.error(f"✗ Ошибка при обработке сообщения: {e}")
            await update.message.reply_text(
                "Упс! Что-то пошло не так. 😅 Попробуй ещё раз или напиши /help для справки."
            )
    
    async def handle_voice_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик голосовых сообщений."""
        user = update.effective_user
        logger.info(f"Голосовое сообщение от {user.id} (@{user.username})")
        
        # Отправляем индикатор "печатает..."
        await update.message.chat.send_action(action="typing")
        
        try:
            # Скачиваем голосовое сообщение
            voice_file = await update.message.voice.get_file()
            
            # Создаём временную директорию для аудио
            temp_dir = Path("temp_audio")
            temp_dir.mkdir(exist_ok=True)
            
            # Сохраняем файл
            audio_path = temp_dir / f"voice_{user.id}_{update.message.message_id}.ogg"
            await voice_file.download_to_drive(audio_path)
            
            logger.info(f"Голосовое сообщение сохранено: {audio_path}")
            
            # Получаем оркестратор для пользователя
            orchestrator = self.get_user_orchestrator(user.id)
            
            # Обрабатываем голосовой запрос
            response = orchestrator.process_user_input(str(audio_path), input_type='voice')
            
            # Удаляем временный файл
            audio_path.unlink()
            
            # Отправляем ответ
            await update.message.reply_text(response)
            
            logger.info(f"✓ Ответ на голосовое сообщение отправлен пользователю {user.id}")
            
        except Exception as e:
            logger.error(f"✗ Ошибка при обработке голосового сообщения: {e}")
            import traceback
            traceback.print_exc()
            
            await update.message.reply_text(
                "Упс! Не смог распознать голосовое сообщение. 😅 Попробуй ещё раз или напиши текстом."
            )
    
    def run(self):
        """Запуск бота."""
        logger.info("="*60)
        logger.info("ЗАПУСК MCU TELEGRAM BOT")
        logger.info("="*60)
        
        # Создаём приложение
        application = Application.builder().token(self.token).build()
        
        # Регистрируем обработчики команд
        application.add_handler(CommandHandler("start", self.start_command))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(CommandHandler("clear", self.clear_command))
        
        # Регистрируем обработчики сообщений
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_message))
        application.add_handler(MessageHandler(filters.VOICE, self.handle_voice_message))
        
        logger.info("✓ Обработчики зарегистрированы")
        logger.info("✓ Бот запущен и готов к работе!")
        logger.info("="*60)
        
        # Запускаем polling
        application.run_polling(allowed_updates=Update.ALL_TYPES)


def main():
    """Главная функция для запуска бота."""
    try:
        bot = MCUTelegramBot()
        bot.run()
    except KeyboardInterrupt:
        logger.info("\n✓ Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"✗ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
