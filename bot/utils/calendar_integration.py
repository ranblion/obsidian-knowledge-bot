from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from icalendar import Calendar, Event
import datetime
from typing import List

class CalendarIntegration:
    def __init__(self):
        self.scopes = ['https://www.googleapis.com/auth/calendar']
        
    async def create_daily_digest(self, notes: List[dict]):
        """Создание ежедневного дайджеста в Google Calendar"""
        creds = self._get_credentials()
        service = build('calendar', 'v3', credentials=creds)
        
        event = {
            'summary': f'Дайджест заметок - {datetime.date.today()}',
            'description': self._format_digest(notes),
            'start': {
                'dateTime': datetime.datetime.now().isoformat(),
                'timeZone': 'Europe/Moscow',
            },
            'end': {
                'dateTime': (datetime.datetime.now() + datetime.timedelta(hours=1)).isoformat(),
                'timeZone': 'Europe/Moscow',
            },
        }
        
        service.events().insert(calendarId='primary', body=event).execute()
    
    def _format_digest(self, notes: List[dict]) -> str:
        """Форматирование дайджеста"""
        digest = "📚 Ежедневный дайджест заметок:\n\n"
        for note in notes[:10]:  # Последние 10 заметок
            digest += f"• {note['summary'][:50]}...\n"
        return digest