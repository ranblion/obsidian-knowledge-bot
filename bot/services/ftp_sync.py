import paramiko
import asyncio
from pathlib import Path
import aiofiles
from typing import Optional
from config import config

class FTPSync:
    def __init__(self):
        self.host = config.FTP_HOST
        self.username = config.FTP_USER
        self.password = config.FTP_PASS
        self.vault_path = Path(config.OBSIDIAN_VAULT_PATH)
        
    async def sync_to_ftp(self, file_path: str):
        """Фоновая синхронизация с FTP"""
        transport = paramiko.Transport((self.host, 22))
        transport.connect(username=self.username, password=self.password)
        sftp = paramiko.SFTPClient.from_transport(transport)
        
        try:
            remote_path = f"/obsidian_vault/{Path(file_path).name}"
            sftp.put(file_path, remote_path)
            print(f"Файл {file_path} синхронизирован с FTP")
        finally:
            sftp.close()
            transport.close()
    
    async def background_sync(self):
        """Фоновая синхронизация всей папки"""
        while True:
            await asyncio.sleep(300)  # Синхронизация каждые 5 минут
            await self.sync_entire_vault()