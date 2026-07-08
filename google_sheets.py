"""
Модуль для интеграции с Google Sheets
Документация по настройке:
https://developers.google.com/sheets/api/quickstart/python
"""

import os
import json
import logging
from google.auth.transport.requests import Request
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

# Константы
SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SERVICE_ACCOUNT_FILE = 'credentials.json'  # Путь к файлу с ключами


def get_sheets_service():
    """Получить объект сервиса Google Sheets API"""
    try:
        if not os.path.exists(SERVICE_ACCOUNT_FILE):
            logger.warning(f"Файл {SERVICE_ACCOUNT_FILE} не найден. Google Sheets синхронизация отключена.")
            return None
        
        credentials = Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        
        service = build('sheets', 'v4', credentials=credentials)
        return service
    except Exception as e:
        logger.error(f"Ошибка при подключении к Google Sheets: {e}")
        return None


def ensure_sheet_exists(service, spreadsheet_id, sheet_title):
    """Убедиться, что лист существует в таблице"""
    try:
        # Получаем информацию о таблице
        spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        
        # Проверяем, есть ли уже лист с таким названием
        for sheet in spreadsheet.get('sheets', []):
            if sheet['properties']['title'] == sheet_title:
                return sheet['properties']['sheetId']
        
        # Если листа нет, создаем его
        body = {
            'requests': [
                {
                    'addSheet': {
                        'properties': {
                            'title': sheet_title
                        }
                    }
                }
            ]
        }
        response = service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body=body
        ).execute()
        
        sheet_id = response['replies'][0]['addSheet']['properties']['sheetId']
        return sheet_id
    except Exception as e:
        logger.error(f"Ошибка при создании листа: {e}")
        return None


def add_expense_to_sheets(spreadsheet_id, category_name, amount, quantity, description, date_str):
    """Добавить расход в Google Sheets"""
    try:
        service = get_sheets_service()
        if not service or not spreadsheet_id:
            return False
        
        # Используем лист "Расходы"
        sheet_title = "Расходы"
        range_name = f"{sheet_title}!A:F"
        
        # Данные для добавления
        values = [
            [date_str, category_name, amount, quantity, amount * quantity, description]
        ]
        
        body = {
            'values': values
        }
        
        result = service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueInputOption="USER_ENTERED",
            body=body
        ).execute()
        
        logger.info(f"✅ Расход добавлен в Google Sheets: {category_name} {amount}₽")
        return True
    except Exception as e:
        logger.error(f"Ошибка при добавлении расхода в Google Sheets: {e}")
        return False


def add_income_to_sheets(spreadsheet_id, client_name, booking_details, amount, date_str):
    """Добавить доход в Google Sheets"""
    try:
        service = get_sheets_service()
        if not service or not spreadsheet_id:
            return False
        
        # Используем лист "Доходы"
        sheet_title = "Доходы"
        range_name = f"{sheet_title}!A:D"
        
        # Данные для добавления
        values = [
            [date_str, client_name, booking_details, amount]
        ]
        
        body = {
            'values': values
        }
        
        result = service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueInputOption="USER_ENTERED",
            body=body
        ).execute()
        
        logger.info(f"✅ Доход добавлен в Google Sheets: {client_name} {amount}₽")
        return True
    except Exception as e:
        logger.error(f"Ошибка при добавлении дохода в Google Sheets: {e}")
        return False


def init_sheets_headers(spreadsheet_id):
    """Инициализировать заголовки в таблице"""
    try:
        service = get_sheets_service()
        if not service or not spreadsheet_id:
            logger.warning("Google Sheets сервис недоступен или ID не указан")
            return False
        
        # Сначала создаем листы если их нет
        ensure_sheet_exists(service, spreadsheet_id, "Расходы")
        ensure_sheet_exists(service, spreadsheet_id, "Доходы")
        
        # Заголовки для листа "Расходы"
        expenses_headers = [["Дата", "Категория", "Сумма", "Кол-во", "Итого", "Описание"]]
        
        # Заголовки для листа "Доходы"
        income_headers = [["Дата", "Клиент", "Услуга", "Сумма"]]
        
        # Проверяем есть ли уже заголовки (в первой строке)
        try:
            range_name = "Расходы!A1:F1"
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=range_name
            ).execute()
            
            # Если первая строка пустая - добавляем заголовки
            values = result.get('values', [])
            if not values or values[0][0] == '':
                service.spreadsheets().values().update(
                    spreadsheetId=spreadsheet_id,
                    range="Расходы!A1",
                    valueInputOption="USER_ENTERED",
                    body={'values': expenses_headers}
                ).execute()
                logger.info("✅ Заголовки добавлены в лист 'Расходы'")
        except:
            # Если произошла ошибка - просто добавляем заголовки
            service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range="Расходы!A1",
                valueInputOption="USER_ENTERED",
                body={'values': expenses_headers}
            ).execute()
            logger.info("✅ Заголовки добавлены в лист 'Расходы'")
        
        # Добавляем заголовки в лист "Доходы"
        try:
            range_name = "Доходы!A1:D1"
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=range_name
            ).execute()
            
            values = result.get('values', [])
            if not values or values[0][0] == '':
                service.spreadsheets().values().update(
                    spreadsheetId=spreadsheet_id,
                    range="Доходы!A1",
                    valueInputOption="USER_ENTERED",
                    body={'values': income_headers}
                ).execute()
                logger.info("✅ Заголовки добавлены в лист 'Доходы'")
        except:
            service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range="Доходы!A1",
                valueInputOption="USER_ENTERED",
                body={'values': income_headers}
            ).execute()
            logger.info("✅ Заголовки добавлены в лист 'Доходы'")
        
        logger.info("✅ Google Sheets инициализирована успешно")
        return True
    except Exception as e:
        logger.error(f"Ошибка при инициализации заголовков: {e}")
        return False
