import asyncio
import subprocess
import os
from pathlib import Path
import tempfile
from typing import Optional

class AudioCompressor:
    def __init__(self):
        self.supported_formats = ['.mp3', '.wav', '.ogg', '.m4a', '.flac']
        
    async def compress_audio(self, input_path: str, 
                           quality: str = 'medium',
                           target_format: str = 'mp3') -> Optional[str]:
        """
        Сжатие аудиофайла с оптимизацией для распознавания речи
        
        quality: 'low', 'medium', 'high'
        target_format: 'mp3', 'wav', 'ogg'
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Файл не найден: {input_path}")
        
        # Проверяем, нужна ли компрессия
        if await self._needs_compression(input_path, quality):
            return await self._compress_with_ffmpeg(input_path, quality, target_format)
        
        return input_path
    
    async def _needs_compression(self, file_path: str, quality: str) -> bool:
        """Проверка необходимости сжатия"""
        file_size = os.path.getsize(file_path)
        
        # Пороги сжатия для разных уровней качества
        thresholds = {
            'low': 1024 * 1024,      # 1 MB
            'medium': 5 * 1024 * 1024,  # 5 MB
            'high': 10 * 1024 * 1024    # 10 MB
        }
        
        return file_size > thresholds.get(quality, 5 * 1024 * 1024)
    
    async def _compress_with_ffmpeg(self, input_path: str, 
                                  quality: str, 
                                  target_format: str) -> str:
        """Сжатие аудио с помощью ffmpeg"""
        # Настройки качества
        quality_settings = {
            'low': {
                'bitrate': '32k',
                'samplerate': '16000',
                'channels': '1'
            },
            'medium': {
                'bitrate': '64k',
                'samplerate': '22050',
                'channels': '1'
            },
            'high': {
                'bitrate': '128k',
                'samplerate': '44100',
                'channels': '1'
            }
        }
        
        settings = quality_settings.get(quality, quality_settings['medium'])
        
        # Создаем временный файл для выходного аудио
        temp_dir = tempfile.gettempdir()
        output_filename = f"compressed_{Path(input_path).stem}.{target_format}"
        output_path = os.path.join(temp_dir, output_filename)
        
        # Команда ffmpeg для сжатия
        cmd = [
            'ffmpeg',
            '-i', input_path,
            '-acodec', 'libmp3lame' if target_format == 'mp3' else 'libvorbis',
            '-ab', settings['bitrate'],
            '-ar', settings['samplerate'],
            '-ac', settings['channels'],
            '-y',  # Перезапись без подтверждения
            output_path
        ]
        
        try:
            # Запуск ffmpeg
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                # Проверяем размер сжатого файла
                if os.path.exists(output_path):
                    original_size = os.path.getsize(input_path)
                    compressed_size = os.path.getsize(output_path)
                    
                    print(f"Сжатие аудио: {original_size/1024:.1f}KB -> "
                          f"{compressed_size/1024:.1f}KB "
                          f"({compressed_size/original_size*100:.1f}%)")
                    
                    return output_path
                else:
                    raise Exception("Сжатый файл не создан")
            else:
                raise Exception(f"Ошибка ffmpeg: {stderr.decode()}")
                
        except Exception as e:
            print(f"Ошибка сжатия аудио: {e}")
            # В случае ошибки возвращаем оригинальный файл
            return input_path
    
    async def batch_compress(self, file_paths: list, **kwargs) -> dict:
        """Пакетное сжатие аудиофайлов"""
        results = {
            'success': [],
            'failed': [],
            'skipped': []
        }
        
        tasks = [self.compress_audio(path, **kwargs) for path in file_paths]
        compressed_paths = await asyncio.gather(*tasks, return_exceptions=True)
        
        for i, result in enumerate(compressed_paths):
            if isinstance(result, Exception):
                results['failed'].append({
                    'path': file_paths[i],
                    'error': str(result)
                })
            elif result == file_paths[i]:
                results['skipped'].append(file_paths[i])
            else:
                results['success'].append({
                    'original': file_paths[i],
                    'compressed': result
                })
        
        return results
    
    def cleanup_temp_files(self, file_paths: list):
        """Очистка временных файлов"""
        for path in file_paths:
            try:
                if os.path.exists(path) and 'compressed_' in os.path.basename(path):
                    os.remove(path)
                    print(f"Удален временный файл: {path}")
            except Exception as e:
                print(f"Ошибка удаления файла {path}: {e}")