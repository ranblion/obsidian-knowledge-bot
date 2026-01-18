import speech_recognition as sr
from pydub import AudioSegment
import tempfile
import os
from typing import Optional
from .audio_compressor import AudioCompressor

class AudioProcessor:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.compressor = AudioCompressor()
        
    async def process_voice_message(self, voice_file_path: str) -> Optional[str]:
        """Обработка голосового сообщения с оптимизацией"""
        try:
            # Сжатие аудио перед обработкой
            compressed_path = await self.compressor.compress_audio(voice_file_path)
            
            # Конвертация в формат для распознавания
            audio = AudioSegment.from_file(compressed_path)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                audio.export(tmp.name, format="wav")
                
                with sr.AudioFile(tmp.name) as source:
                    audio_data = self.recognizer.record(source)
                    text = self.recognizer.recognize_google(audio_data, language="ru-RU")
                    
            # Очистка временных файлов
            os.unlink(compressed_path)
            os.unlink(tmp.name)
            
            return text
            
        except Exception as e:
            print(f"Ошибка обработки аудио: {e}")
            return None