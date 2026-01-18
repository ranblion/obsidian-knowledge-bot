import asyncio
import logging
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from config import config
from handlers.voice_handler import VoiceHandler
from handlers.text_handler import TextHandler
from handlers.command_handler import CommandHandler
from queue.task_queue import TaskQueue
from services.ftp_sync import FTPSync

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class TelegramObsidianBot:
    def __init__(self):
        self.application = Application.builder().token(config.TELEGRAM_TOKEN).build()
        self.voice_handler = VoiceHandler()
        self.text_handler = TextHandler()
        self.command_handler = CommandHandler()
        self.task_queue = TaskQueue()
        self.ftp_sync = FTPSync()
        
    def setup_handlers(self):
        """Регистрация обработчиков"""
        # Команды
        self.application.add_handler(CommandHandler("start", self.command_handler.start))
        self.application.add_handler(CommandHandler("help", self.command_handler.help))
        self.application.add_handler(CommandHandler("stats", self.command_handler.stats))
        self.application.add_handler(CommandHandler("digest", self.command_handler.create_digest))
        
        # Голосовые сообщения
        self.application.add_handler(
            MessageHandler(filters.VOICE, self.voice_handler.handle_voice_message)
        )
        
        # Аудиофайлы
        self.application.add_handler(
            MessageHandler(filters.AUDIO, self.voice_handler.handle_voice_message)
        )
        
        # Текстовые сообщения
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.text_handler.handle_text_message)
        )
        
        # Обработка ошибок
        self.application.add_error_handler(self.error_handler)
    
    async def error_handler(self, update: object, context):
        """Обработчик ошибок"""
        logger.error(f"Ошибка: {context.error}")
        
        if update and hasattr(update, 'effective_message'):
            await update.effective_message.reply_text(
                "Произошла ошибка при обработке. Попробуйте позже."
            )
    
    async def background_tasks(self):
        """Фоновые задачи"""
        asyncio.create_task(self.ftp_sync.background_sync())
        asyncio.create_task(self._process_queue())
        
    async def _process_queue(self):
        """Обработка задач из очереди"""
        while True:
            task = self.task_queue.get_next_task()
            if task:
                try:
                    if task['type'] == 'process_voice':
                        await self.voice_handler._process_voice_task(task['data'])
                    elif task['type'] == 'process_text':
                        await self.text_handler._process_text_task(task['data'])
                    elif task['type'] == 'sync_ftp':
                        await self.ftp_sync.sync_to_ftp(task['data']['file_path'])
                    
                    # Обновляем статус задачи
                    self._update_task_status(task['id'], 'completed')
                except Exception as e:
                    logger.error(f"Ошибка обработки задачи {task['id']}: {e}")
                    self._update_task_status(task['id'], 'failed')
            
            await asyncio.sleep(1)  # Проверка каждую секунду
    
    def _update_task_status(self, task_id: str, status: str):
        """Обновление статуса задачи"""
        # Реализация сохранения статуса в Redis или БД
        pass
    
    async def run(self):
        """Запуск бота"""
        self.setup_handlers()
        
        # Запуск фоновых задач
        await self.background_tasks()
        
        # Запуск бота
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()
        
        logger.info("Бот запущен и готов к работе")
        
        # Бесконечный цикл
        await asyncio.Event().wait()

if __name__ == '__main__':
    bot = TelegramObsidianBot()
    asyncio.run(bot.run())