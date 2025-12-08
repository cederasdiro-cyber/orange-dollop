from flask import Flask, render_template, jsonify, send_file, request
import os
import json
import requests
from datetime import datetime
import time
import re
import zipfile
from io import BytesIO
from urllib.parse import urljoin, unquote, quote
import logging
import base64
from bs4 import BeautifulSoup
import urllib3

# Отключаем предупреждения о SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DATA_FILE = 'procurements_cache.json'
BASE_URL = "https://qpartners.kz"
API_BASE_URL = "https://api.qpartners.kz"

# Создаем сессию
session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'ru-RU,ru;q=0.9,en;q=0.8',
    'Referer': 'https://qpartners.kz/',
    'Origin': 'https://qpartners.kz',
})
session.verify = False

# ==== ТВОИ COOKIES ====
COOKIES = {
    'i18n_redirected': 'ru',
    '_ga': 'GA1.1.1512509498.1758280468',
    'auth': '%7B%22authenticated%22%3Atrue%2C%22profile%22%3A%7B%22id%22%3A4613%2C%22first_name%22%3A%224321%22%2C%22middle_name%22%3A%22321321%22%2C%22last_name%22%3A%22321321%22%2C%22identifier%22%3A%22%22%2C%22email%22%3A%22tegati7116%40okcdeals.com%22%2C%22phone%22%3A%22123321321%22%2C%22created_at%22%3A%2220.11.2025%22%2C%22permissions%22%3A%5B%7B%22id%22%3A3870%2C%22name%22%3A%22Ameriabank%20CJSC%22%2C%22roles%22%3A%5B%7B%22id%22%3A3%2C%22code%22%3A%22admin%22%2C%22name%22%3A%22%D0%90%D0%B4%D0%BC%D0%B8%D0%BD%D0%B8%D1%81%D1%82%D1%80%D0%B0%D1%82%D0%BE%D1%80%20%D0%BA%D0%BE%D0%BC%D0%BF%D0%B0%D0%BD%D0%B8%D0%B8%22%7D%2C%7B%22id%22%3A4%2C%22code%22%3A%22employee%22%2C%22name%22%3A%22%D0%A1%D0%BE%D1%82%D1%80%D1%83%D0%B4%D0%BD%D0%B8%D0%BA%22%7D%2C%7B%22id%22%3A5%2C%22code%22%3A%22supplier%22%2C%22name%22%3A%22%D0%9F%D0%BE%D1%81%D1%82%D0%B0%D0%B2%D1%89%D0%B8%D0%BA%22%7D%5D%7D%5D%2C%22roles%22%3A%5B%7B%22id%22%3A1%2C%22code%22%3A%22user%22%2C%22name%22%3A%22%D0%9F%D0%BE%D0%BB%D1%8C%D0%B7%D0%BE%D0%B2%D0%B0%D1%82%D0%B5%D0%BB%D1%8C%22%7D%5D%2C%22links%22%3A%5B%5D%2C%22userCompany%22%3A%7B%22id%22%3A4681%2C%22sys_companies_units_id%22%3Anull%2C%22sys_companies_id%22%3A3870%2C%22sys_users_id%22%3A4613%2C%22position%22%3Anull%2C%22created_at%22%3A%222025-11-20T10%3A47%3A28.000000Z%22%2C%22updated_at%22%3A%222025-11-20T10%3A47%3A28.000000Z%22%2C%22deleted_at%22%3Anull%2C%22is_active%22%3A1%7D%7D%2C%22company%22%3A%7B%22id%22%3A3870%2C%22name%22%3A%22Ameriabank%20CJSC%22%2C%22identifier%22%3A%22240140012345%22%2C%22country%22%3A%22%D0%90%D0%92%D0%A1%D0%A2%D0%A0%D0%98%D0%AF%22%2C%22created_at%22%3A%2220.11.2025%22%2C%22is_customer%22%3Afalse%2C%22is_supplier%22%3Atrue%7D%2C%22token%22%3A%22231076%7C1egXnnm9CWYNvConUJzULLRMtfHZgiQMP9syFZC9%22%7D',
    '_ga_WCLLT03GTJ': 'GS2.1.s1763635467$o42$g1$t1763635717$j57$l0$h0'
}

def setup_authentication():
    """Настраиваем авторизацию через cookies"""
    try:
        # Добавляем cookies в сессию
        for name, value in COOKIES.items():
            session.cookies.set(name, value, domain='.qpartners.kz')
        
        logger.info("✅ Cookies добавлены в сессию")
        
        # Проверяем авторизацию
        test_url = f"{API_BASE_URL}/api/public/trade/buys"
        response = session.get(test_url, params={"page": 1, "per_page": 1}, timeout=10)
        
        if response.status_code == 200:
            logger.info("✅ Авторизация успешна! API доступен")
            return True
        else:
            logger.error(f"❌ Ошибка авторизации: {response.status_code}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Ошибка настройки авторизации: {e}")
        return False

def save_cache(data):
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.info(f"✅ Кэш сохранен: {len(data)} записей")
        return True
    except Exception as e:
        logger.error(f"❌ Ошибка сохранения кэша: {e}")
        return False

def load_cache():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                logger.info(f"✅ Кэш загружен: {len(data)} записей")
                return data
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки кэша: {e}")
    return []

def fetch_procurements_from_api():
    """Получаем данные закупок через API с авторизацией"""
    logger.info("🚀 Загружаем данные через API...")
    
    # Настраиваем авторизацию
    is_authenticated = setup_authentication()
    
    if not is_authenticated:
        logger.error("❌ Не удалось авторизоваться. Проверь cookies.")
        return []
    
    all_data = []
    page = 1
    per_page = 20

    while True:
        try:
            url = f"{API_BASE_URL}/api/public/trade/buys"
            params = {"page": page, "per_page": per_page}
            
            logger.info(f"📄 Запрашиваем страницу {page}...")
            response = session.get(url, params=params, timeout=30)
            
            if response.status_code == 401:
                logger.error("❌ Ошибка 401 - Требуется авторизация!")
                break
            elif response.status_code != 200:
                logger.error(f"❌ Ошибка {response.status_code} при запросе страницы {page}")
                break
            
            data = response.json()
            if not data or 'data' not in data or not data['data']:
                logger.info("📭 Больше нет данных")
                break
            
            items = data['data']
            logger.info(f"✅ Страница {page}: {len(items)} закупок")
            
            for item in items:
                try:
                    trade_id = item.get('id', '')
                    logger.info(f"🔍 Обрабатываем закупку {trade_id}...")
                    
                    # Получаем документы с авторизацией - КАЖДУЮ ЗАКУПКУ ОТДЕЛЬНО!
                    documents = fetch_documents_for_procurement_authenticated(trade_id)
                    
                    # Получаем полные детали со страницы
                    full_details = fetch_procurement_full_details(trade_id)
                    
                    # Используем даты с публичной страницы, если они найдены
                    sd = full_details.get('start_date') if isinstance(full_details, dict) and full_details.get('start_date') else parse_date(item.get('start_date', ''))
                    ed = full_details.get('end_date') if isinstance(full_details, dict) and full_details.get('end_date') else parse_date(item.get('end_date', ''))

                    procurement = {
                        "id": str(trade_id),
                        "number": item.get("code", item.get("number", "")),
                        "title": item.get("name", ""),
                        "amount": item.get("amount", ""),
                        "method": item.get("method", {}).get("name", "") if isinstance(item.get("method"), dict) else "",
                        "start_date": sd,
                        "end_date": ed,
                        "status": item.get("status", {}).get("name", "") if isinstance(item.get("status"), dict) else "",
                        "link": f"{BASE_URL}/public/buys/show/{trade_id}",
                        "organizer": item.get("organizer", {}).get("name", "АО QARMET") if isinstance(item.get("organizer"), dict) else "АО QARMET",
                        "category": "Прочее",
                        "description": item.get("description", ""),
                        "full_details": full_details,  # Новые подробные данные
                        "documents": documents,  # РЕАЛЬНЫЕ документы для ЭТОЙ закупки
                        "raw_amount": extract_numeric_amount(item.get("amount", ""))
                    }
                    all_data.append(procurement)
                    
                    logger.info(f"✅ Закупка {trade_id} обработана, документов: {len(documents)}")
                    time.sleep(0.5)  # Чтобы не заDDOSить
                    
                except Exception as e:
                    logger.error(f"❌ Ошибка обработки закупки: {e}")
                    continue

            page += 1
            time.sleep(0.5)

        except Exception as e:
            logger.error(f"❌ Ошибка при запросе страницы {page}: {e}")
            break
    
    logger.info(f"🎉 Всего закупок: {len(all_data)}")
    return all_data

def fetch_documents_for_procurement_authenticated(trade_id):
    """Получаем реальные документы для конкретной закупки через правильный API эндпойнт"""
    documents = []
    
    # ✅ ГЛАВНЫЙ ЭНДПОЙНТ - `/api/public/trade/buys/{ID}/files` возвращает файлы с прямыми URL
    try:
        files_url = f"{API_BASE_URL}/api/public/trade/buys/{trade_id}/files"
        logger.info(f"📄 Получаем файлы закупки {trade_id} из {files_url}...")
        response = session.get(files_url, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success') and data.get('data'):
                files_list = data['data']
                logger.info(f"✅ API вернул {len(files_list)} файлов")
                
                for file_data in files_list:
                    try:
                        doc = {
                            'id': f"file_{file_data.get('id', '')}",
                            'name': file_data.get('name', 'Документ без имени'),
                            'url': file_data.get('url', ''),
                            'download_url': file_data.get('url', ''),  # URL с подписью готов к скачиванию
                            'type': get_file_type(file_data.get('name', '')),
                            'icon': get_file_icon(file_data.get('name', '')),
                            'size': file_data.get('size', ''),
                            'mime': file_data.get('mime', ''),
                            'source': 'api_files',
                            'real_document': True
                        }
                        documents.append(doc)
                        logger.info(f"✅ Добавлен документ: {doc['name']}")
                    except Exception as e:
                        logger.error(f"❌ Ошибка при обработке файла: {e}")
                        continue
            else:
                logger.info(f"ℹ️ API вернул пустой список файлов")
        
        elif response.status_code == 404:
            logger.warning(f"⚠️ Файлы для {trade_id} не найдены (404)")
        else:
            logger.error(f"❌ Ошибка при получении файлов {trade_id}: статус {response.status_code}")
                
    except Exception as e:
        logger.error(f"❌ Ошибка получения файлов через API: {e}")
    
    # Если файлы не найдены - пробуем парсинг публичной страницы
    if len(documents) == 0:
        logger.info(f"🔄 Файлов не найдено, пробуем парсинг публичной страницы...")
        try:
            public_docs = fetch_documents_from_public_page(trade_id)
            documents.extend(public_docs)
            if public_docs:
                logger.info(f"✅ Публичная страница: найдено {len(public_docs)} документов")
        except Exception as e:
            logger.debug(f"Ошибка парсинга публичной страницы: {e}")
    
    # Итоговый лог
    if len(documents) == 0:
        logger.info(f"📭 Для закупки {trade_id} документов не найдено")
    else:
        logger.info(f"🎉 Всего найдено {len(documents)} документов для {trade_id}")
    
    return documents


def parse_and_format_date(raw):
    """Парсинг даты с поддержкой времени: 'DD.MM.YYYY HH:MM' или 'YYYY-MM-DD HH:MM:SS'"""
    if not raw:
        return None
    raw = raw.strip()
    
    # ПРИОРИТЕТ: сначала ищем YYYY-MM-DD формат (он чаще всего из API)
    m = re.search(r"(\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2})?)?)", raw)
    if m:
        s = m.group(1).strip()
        # Для YYYY-MM-DD формата пробуем эти форматы
        fmts = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"]
        for fmt in fmts:
            try:
                dt = datetime.strptime(s, fmt)
                # Форматируем с часами и минутами, если они есть
                if any(h in fmt for h in ['%H', '%M']):
                    return dt.strftime('%d.%m.%Y %H:%M')
                return dt.strftime('%d.%m.%Y')
            except:
                continue
    
    # ВТОРИЧНЫЙ: ищем DD.MM.YYYY формат
    m = re.search(r"(\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?)", raw)
    if m:
        s = m.group(1).strip()
        # Попробуем разобрать несколько форматов
        fmts = ["%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%d-%m-%Y"]
        for fmt in fmts:
            try:
                dt = datetime.strptime(s, fmt)
                # Форматируем с часами и минутами, если они есть
                if any(h in fmt for h in ['%H', '%M']):
                    return dt.strftime('%d.%m.%Y %H:%M')
                return dt.strftime('%d.%m.%Y')
            except:
                continue

    # ТРЕТИЧНЫЙ: пытаемся распарсить дату типа '12 января 2025' с возможным временем рядом
    m2 = re.search(r"(\d{1,2})\s+([а-яА-ЯёЁ]+)\s+(\d{4})(?:\s+(\d{1,2}:\d{2}(?::\d{2})?))?", raw)
    if m2:
        day = int(m2.group(1))
        month_name = m2.group(2).lower()
        year = int(m2.group(3))
        time_part = m2.group(4)
        months = {
            'января':1,'февраля':2,'марта':3,'апреля':4,'мая':5,'июня':6,
            'июля':7,'августа':8,'сентября':9,'октября':10,'ноября':11,'декабря':12,
            'янв':1,'фев':2,'мар':3,'апр':4,'май':5,'июн':6,'июл':7,'авг':8,'сен':9,'окт':10,'ноя':11,'дек':12
        }
        mval = months.get(month_name)
        if mval:
            try:
                if time_part:
                    hhmm = time_part.split(':')
                    hour = int(hhmm[0])
                    minute = int(hhmm[1])
                    dt = datetime(year, mval, day, hour, minute)
                    return dt.strftime('%d.%m.%Y %H:%M')
                dt = datetime(year, mval, day)
                return dt.strftime('%d.%m.%Y')
            except:
                pass

    return None


def fetch_procurement_full_details(trade_id):
    """Получаем полную информацию о закупке со страницы qpartners.kz"""
    try:
        page_url = f"{BASE_URL}/public/buys/show/{trade_id}"
        logger.info(f"🔍 Получаем полные детали закупки {trade_id} со страницы...")
        try:
            setup_authentication()
        except Exception:
            pass
        response = session.get(page_url, timeout=15)
        
        if response.status_code != 200:
            logger.debug(f"Страница закупки {trade_id} вернула статус {response.status_code}")
            return {}
        
        details = {}
        
        # ✅ ПРИОРИТЕТ #1: Получаем данные напрямую через API Кармета
        logger.info(f"📡 Запрашиваем API: {API_BASE_URL}/api/public/trade/buys/{trade_id}")
        try:
            api_url = f"{API_BASE_URL}/api/public/trade/buys/{trade_id}"
            api_resp = session.get(api_url, timeout=10)
            logger.info(f"📡 API status: {api_resp.status_code}")
            if api_resp.status_code == 200:
                try:
                    api_json = api_resp.json()
                    logger.info(f"📊 API Response: {api_json}")
                    # Формат может быть {"data": {...}} или прямой объект
                    api_item = api_json.get('data') if isinstance(api_json, dict) and api_json.get('data') else api_json
                    if isinstance(api_item, dict):
                        # ✅ Берем даты из API (started_at и closed_at)
                        sd = api_item.get('started_at') or api_item.get('start_date') or api_item.get('date_start')
                        ed = api_item.get('closed_at') or api_item.get('end_date') or api_item.get('date_end')
                        
                        logger.info(f"🔎 Найдены raw даты: started_at='{sd}', closed_at='{ed}'")
                        
                        if sd:
                            parsed = parse_and_format_date(sd)
                            if parsed:
                                details['start_date'] = parsed
                                logger.info(f"✅ API start_date = {parsed} (из '{sd}')")
                            else:
                                logger.info(f"⚠️ Не удалось распарсить start_date: '{sd}'")
                        
                        if ed:
                            parsed = parse_and_format_date(ed)
                            if parsed:
                                details['end_date'] = parsed
                                logger.info(f"✅ API end_date = {parsed} (из '{ed}')")
                            else:
                                logger.info(f"⚠️ Не удалось распарсить end_date: '{ed}'")
                except Exception as e:
                    logger.info(f"⚠️ Ошибка парсинга API: {e}; текст ответа: {api_resp.text[:500]}")
            else:
                logger.info(f"⚠️ API вернул статус {api_resp.status_code}; текст: {api_resp.text[:200]}")
        except Exception as e:
            logger.info(f"⚠️ Ошибка получения API: {e}")
        
        # ✅ Парсим HTML-страницу
        soup = BeautifulSoup(response.text, 'html.parser')
        page_text = soup.get_text(separator='\n')
        
        # Если даты не получены из API — пытаемся найти их на HTML-странице
        if not details.get('start_date') or not details.get('end_date'):
            logger.info("🔍 Даты не найдены в API, ищем на HTML-странице...")
            try:
                # Ищем input[type="datetime-local"] на странице
                datetime_inputs = soup.find_all('input', attrs={'type': 'datetime-local'})
                
                for input_tag in datetime_inputs:
                    if not input_tag.has_attr('value'):
                        continue
                        
                    raw_val = input_tag['value'].strip()
                    parsed = parse_and_format_date(raw_val)
                    if not parsed:
                        continue
                    
                    # Пытаемся получить метку для этого input'а
                    label_text = ''
                    parent_label = input_tag.find_parent('label')
                    if parent_label:
                        spans = parent_label.find_all('span')
                        if spans:
                            label_text = spans[0].get_text(strip=True)
                    
                    lt = label_text.lower()
                    if 'начала' in lt or 'дата начала' in lt:
                        if not details.get('start_date'):
                            details['start_date'] = parsed
                            logger.info(f"✅ HTML start_date = {parsed}")
                    elif 'окончания' in lt or 'дата окончания' in lt:
                        if not details.get('end_date'):
                            details['end_date'] = parsed
                            logger.info(f"✅ HTML end_date = {parsed}")
            except Exception as e:
                logger.debug(f"⚠️ Ошибка при поиске input полей: {e}")
        
        # Ищем основное описание
        description_section = soup.find('div', class_=re.compile(r'description|content|info', re.I))
        if description_section:
            details['full_description'] = description_section.get_text(strip=True)[:2000]
        
        # Ищем все текстовые поля с информацией
        info_sections = soup.find_all('div', class_=re.compile(r'section|field|item|card', re.I))
        sections_text = []
        for section in info_sections:
            text = section.get_text(strip=True)
            if text and len(text) > 20:
                sections_text.append(text[:500])
        
        if sections_text:
            details['additional_info'] = ' | '.join(sections_text[:5])
        
        # Ищем таблицы
        tables = soup.find_all('table')
        if tables:
            table_data = []
            for table in tables[:2]:
                rows = table.find_all('tr')
                for row in rows[:10]:
                    cells = row.find_all(['td', 'th'])
                    row_text = ' | '.join([cell.get_text(strip=True) for cell in cells])
                    if row_text:
                        table_data.append(row_text)
            if table_data:
                details['tables_info'] = ' | '.join(table_data)
        
        # Ищем контактную информацию
        contact_section = soup.find(string=re.compile(r'контакт|телефон|email', re.I))
        if contact_section:
            parent = contact_section.parent
            if parent:
                details['contact_info'] = parent.get_text(strip=True)[:500]
        
        # Ищем ссылки на дополнительные документы/информацию
        links = []
        for a in soup.find_all('a', href=True):
            href = a['href'].strip()
            text = a.get_text(strip=True)
            if href and text and len(text) > 3:
                links.append(f"{text}: {href}")
        if links:
            details['related_links'] = ' | '.join(links[:10])
        
        return details
        
    except Exception as e:
        logger.debug(f"Ошибка при получении полных деталей закупки {trade_id}: {e}")
        return {}


def fetch_documents_from_public_page(trade_id):
    """Парсим публичную HTML-страницу закупки и ищем прямые ссылки на файлы"""
    documents = []
    try:
        page_url = f"{BASE_URL}/public/buys/show/{trade_id}"
        logger.info(f"🌐 Парсим публичную страницу: {page_url}")
        response = session.get(page_url, timeout=15)

        if response.status_code != 200:
            logger.debug(f"Публичная страница {trade_id} вернула статус {response.status_code}")
            return []

        soup = BeautifulSoup(response.text, 'html.parser')

        # 1) Ссылки <a href>
        for a in soup.find_all('a', href=True):
            href = a['href'].strip()
            if not href:
                continue

            # Ищем расширения файлов или пути к файлам
            if re.search(r'\.(pdf|docx?|xlsx?|xls|zip|rar|jpg|jpeg|png)(?:\?|$)', href, flags=re.I) or '/files/' in href or '/uploads/' in href:
                full_url = href if href.startswith('http') else urljoin(BASE_URL, href)
                name = a.get_text(strip=True) or os.path.basename(unquote(full_url.split('?')[0]))
                document = {
                    'id': f"public_{hash(full_url) & 0xFFFFFFFF}",
                    'name': name,
                    'url': full_url,
                    'download_url': full_url,
                    'type': get_file_type(name),
                    'icon': get_file_icon(name),
                    'size': '',
                    'source': 'public_page',
                    'real_document': True
                }
                documents.append(document)

        # 2) Теги <img src> — могут быть полезны для изображений
        for img in soup.find_all('img', src=True):
            src = img['src'].strip()
            if not src:
                continue
            if re.search(r'\.(jpg|jpeg|png)(?:\?|$)', src, flags=re.I):
                full_url = src if src.startswith('http') else urljoin(BASE_URL, src)
                name = img.get('alt', '') or os.path.basename(unquote(full_url.split('?')[0]))
                document = {
                    'id': f"public_{hash(full_url) & 0xFFFFFFFF}",
                    'name': name or full_url.split('/')[-1],
                    'url': full_url,
                    'download_url': full_url,
                    'type': get_file_type(name),
                    'icon': get_file_icon(name),
                    'size': '',
                    'source': 'public_page',
                    'real_document': True
                }
                documents.append(document)

        # 3) Атрибуты data-* и скрипты — искать простые ключи с URL
        for tag in soup.find_all(attrs=True):
            for attr in ('data-file', 'data-href', 'data-url', 'data-src'):
                if attr in tag.attrs:
                    val = tag.attrs.get(attr)
                    if not val:
                        continue
                    if isinstance(val, (list, tuple)):
                        val = val[0]
                    if re.search(r'\.(pdf|docx?|xlsx?|xls|zip|rar|jpg|jpeg|png)(?:\?|$)', str(val), flags=re.I) or '/files/' in str(val):
                        full_url = val if str(val).startswith('http') else urljoin(BASE_URL, str(val))
                        name = os.path.basename(unquote(full_url.split('?')[0]))
                        document = {
                            'id': f"public_{hash(full_url) & 0xFFFFFFFF}",
                            'name': name,
                            'url': full_url,
                            'download_url': full_url,
                            'type': get_file_type(name),
                            'icon': get_file_icon(name),
                            'size': '',
                            'source': 'public_page',
                            'real_document': True
                        }
                        documents.append(document)

        # Убираем дубли по download_url
        unique = {}
        for d in documents:
            key = d.get('download_url')
            if key and key not in unique:
                unique[key] = d

        result = list(unique.values())
        logger.info(f"🔎 Публичная страница {trade_id}: найдено уникальных файлов {len(result)}")
        return result

    except Exception as e:
        logger.debug(f"Ошибка при парсинге публичной страницы {trade_id}: {e}")
        return []


def download_document_content(download_url, doc_name):
    """Скачиваем содержимое документа с авторизацией"""
    try:
        logger.info(f"📥 Скачиваем: {doc_name}")
        
        response = session.get(download_url, timeout=30, stream=True)
        
        if response.status_code == 200:
            content = response.content
            logger.info(f"✅ Успешно скачан: {doc_name} ({len(content)} bytes)")
            return content
        else:
            logger.error(f"❌ Ошибка скачивания {doc_name}: {response.status_code}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Ошибка при скачивании {doc_name}: {e}")
        return None

def get_file_type(filename):
    """Определяем тип файла"""
    if not filename:
        return 'file'
    
    ext = filename.split('.')[-1].lower() if '.' in filename else ''
    type_map = {
        'pdf': 'PDF', 'doc': 'Word', 'docx': 'Word',
        'xls': 'Excel', 'xlsx': 'Excel', 'zip': 'Archive',
        'rar': 'Archive', 'jpg': 'Image', 'jpeg': 'Image',
        'png': 'Image'
    }
    return type_map.get(ext, 'File')

def get_file_icon(filename):
    """Определяем иконку файла"""
    if not filename:
        return 'file'
    
    ext = filename.split('.')[-1].lower() if '.' in filename else ''
    icon_map = {
        'pdf': 'file-pdf', 'doc': 'file-word', 'docx': 'file-word',
        'xls': 'file-excel', 'xlsx': 'file-excel', 'zip': 'file-archive',
        'rar': 'file-archive', 'jpg': 'file-image', 'jpeg': 'file-image',
        'png': 'file-image'
    }
    return icon_map.get(ext, 'file')

def parse_date(date_string):
    if not date_string:
        return ""
    try:
        if 'T' in date_string:
            return date_string.split('T')[0]
        elif ' ' in date_string:
            return date_string.split(' ')[0]
        else:
            return date_string
    except:
        return date_string

def extract_numeric_amount(amount_str):
    if not amount_str:
        return 0.0
    try:
        clean_str = re.sub(r'[^\d,.]', '', str(amount_str))
        if not clean_str:
            return 0.0
        if ',' in clean_str and '.' in clean_str:
            if clean_str.rfind(',') > clean_str.rfind('.'):
                clean_str = clean_str.replace('.', '').replace(',', '.')
            else:
                clean_str = clean_str.replace(',', '')
        elif ',' in clean_str:
            clean_str = clean_str.replace(',', '.')
        return float(clean_str)
    except:
        return 0.0

def safe_filename(filename):
    if not filename:
        return "document"
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    if len(filename) > 150:
        name, ext = os.path.splitext(filename)
        filename = name[:150-len(ext)] + ext
    return filename

# ========== РОУТЫ ==========
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/debug/refresh')
def debug_refresh():
    """Страница диагностики обновления данных."""
    with open('debug_refresh.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/api/procurements')
def get_procurements():
    data = load_cache()
    return jsonify({
        "success": True,
        "count": len(data),
        "procurements": data
    })

@app.route('/cache/meta')
def cache_meta():
    """Возвращает информацию о состоянии кэша."""
    import os
    cache_file = 'procurements_cache.json'
    
    if os.path.exists(cache_file):
        stat = os.stat(cache_file)
        cached_data = load_cache()
        return jsonify({
            "success": True,
            "cache_exists": True,
            "file_size": stat.st_size,
            "modified": stat.st_mtime,
            "record_count": len(cached_data),
            "last_modified_human": str(stat.st_mtime)
        })
    else:
        return jsonify({
            "success": True,
            "cache_exists": False,
            "record_count": 0
        })

@app.route('/refresh')
def refresh():
    try:
        logger.info("🟢 >>> REFRESH ЗАПРОС ПОЛУЧЕН <<<")
        logger.info("🔄 Запущено обновление данных...")
        data = fetch_procurements_from_api()
        logger.info(f"📊 fetch_procurements_from_api() вернул: {type(data)}, элементов: {len(data) if data else 0}")
        
        if data:
            logger.info(f"💾 Сохраняю {len(data)} записей в кэш...")
            save_cache(data)
            logger.info(f"✅ REFRESH УСПЕШЕН: {len(data)} записей обновлено")
            return jsonify({
                "success": True,
                "message": f"Обновлено: найдено {len(data)} закупок",
                "count": len(data),
                "procurements": data
            })
        else:
            logger.warning("⚠️ fetch_procurements_from_api вернул пустой результат")
            cached_data = load_cache()
            return jsonify({
                "success": False,
                "error": "Не удалось загрузить новые данные",
                "count": len(cached_data),
                "procurements": cached_data
            })
            
    except Exception as e:
        logger.error(f"❌ ОШИБКА в refresh(): {type(e).__name__}: {e}", exc_info=True)
        cached_data = load_cache()
        return jsonify({
            "success": False,
            "error": str(e),
            "count": len(cached_data),
            "procurements": cached_data
        })

@app.route('/api/procurement/<trade_id>/documents')
def get_procurement_documents(trade_id):
    """Получаем документы для конкретной закупки"""
    try:
        documents = fetch_documents_for_procurement_authenticated(trade_id)
        
        return jsonify({
            "success": True,
            "documents": documents,
            "count": len(documents),
            "trade_id": trade_id
        })
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/debug/procurement_html/<trade_id>')
def debug_procurement_html(trade_id):
    """Возвращает сырую HTML-страницу закупки (для отладки)"""
    try:
        setup_authentication()
    except Exception:
        pass
    page_url = f"{BASE_URL}/public/buys/show/{trade_id}"
    resp = session.get(page_url, timeout=15)
    return resp.text, 200, {'Content-Type': 'text/html; charset=utf-8'}


@app.route('/api/procurement/<trade_id>/info')
def get_procurement_info(trade_id):
    """Получаем полную информацию о закупке"""
    try:
        data = load_cache()
        procurement = None
        
        for p in data:
            if p.get('id') == trade_id:
                procurement = p
                break
        
        if not procurement:
            return jsonify({"success": False, "error": "Закупка не найдена"})
        
        # Если у закупки нет подробных данных или дат, попробуем получить их с публичной страницы в реальном времени
        try:
            need_update = False
            if not procurement.get('full_details') or not isinstance(procurement.get('full_details'), dict):
                need_update = True
            if not procurement.get('start_date') or not procurement.get('end_date'):
                need_update = True

            if need_update:
                logger.info(f"⚡ Обновляем детали закупки {trade_id} напрямую со страницы")
                live = fetch_procurement_full_details(trade_id)
                if live:
                    # Обновляем поля
                    procurement.setdefault('full_details', {}).update(live)
                    if live.get('start_date'):
                        procurement['start_date'] = live.get('start_date')
                    if live.get('end_date'):
                        procurement['end_date'] = live.get('end_date')
                    # Сохраняем в кэше
                    try:
                        data = load_cache()
                        for i, p in enumerate(data):
                            if p.get('id') == trade_id:
                                data[i] = procurement
                                break
                        save_cache(data)
                    except Exception:
                        logger.debug('Не удалось сохранить обновленные данные в кэш')

        except Exception as e:
            logger.debug(f"Ошибка при динамическом обновлении деталей: {e}")

        return jsonify({
            "success": True,
            "procurement": procurement
        })
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/download-procurement-documents/<trade_id>')
def download_procurement_documents(trade_id):
    """Скачиваем документы закупки - ТОЛЬКО РЕАЛЬНЫЕ ФАЙЛЫ"""
    try:
        documents = fetch_documents_for_procurement_authenticated(trade_id)
        
        # Фильтруем ТОЛЬКО реальные документы (не информационные)
        real_documents = [doc for doc in documents if doc.get('real_document', False)]
        
        if not real_documents:
            return jsonify({"success": False, "error": "Реальные документы для скачивания не найдены"})
        
        zip_buffer = BytesIO()
        successful_downloads = 0
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for doc in real_documents:
                try:
                    doc_name = doc.get('name', 'document')
                    download_url = doc.get('download_url')
                    
                    if download_url:
                        content = download_document_content(download_url, doc_name)
                        if content:
                            safe_name = safe_filename(doc_name)
                            zip_file.writestr(safe_name, content)
                            successful_downloads += 1
                            logger.info(f"✅ Добавлен в архив: {doc_name}")
                        else:
                            # Если не удалось скачать, создаем файл с информацией
                            info_content = f"Не удалось скачать: {doc_name}\nURL: {download_url}".encode('utf-8')
                            zip_file.writestr(f"ОШИБКА_{safe_filename(doc_name)}.txt", info_content)
                except Exception as e:
                    logger.error(f"❌ Ошибка обработки документа: {e}")
                    error_content = f"Ошибка: {str(e)}".encode('utf-8')
                    zip_file.writestr(f"ОШИБКА_{safe_filename(doc_name)}.txt", error_content)
        
        if successful_downloads == 0:
            return jsonify({"success": False, "error": "Не удалось скачать ни одного документа"})
        
        zip_buffer.seek(0)
        filename = f"документы_закупки_{trade_id}.zip"
        
        return send_file(
            zip_buffer,
            as_attachment=True,
            download_name=filename,
            mimetype='application/zip'
        )
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/download-all')
def download_all_data():
    """Скачать все данные в CSV"""
    try:
        data = load_cache()
        
        if not data:
            return jsonify({"success": False, "error": "Нет данных для скачивания"})
        
        # Создаем CSV
        import csv
        csv_buffer = BytesIO()
        csv_writer = csv.writer(csv_buffer, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)
        
        # Заголовки
        headers = ['ID', 'Номер', 'Наименование', 'Сумма', 'Метод', 'Дата начала', 
                  'Дата окончания', 'Статус', 'Ссылка', 'Документов']
        csv_writer.writerow(headers)
        
        # Данные
        for item in data:
            csv_writer.writerow([
                item.get('id', ''),
                item.get('number', ''),
                item.get('title', '')[:100],
                item.get('amount', ''),
                item.get('method', ''),
                item.get('start_date', ''),
                item.get('end_date', ''),
                item.get('status', ''),
                item.get('link', ''),
                len(item.get('documents', []))
            ])
        
        csv_buffer.seek(0)
        
        return send_file(
            csv_buffer,
            as_attachment=True,
            download_name='закупки_qpartners.csv',
            mimetype='text/csv'
        )
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/stats')
def get_stats():
    """Статистика"""
    data = load_cache()
    
    stats = {
        "total": len(data),
        "with_documents": len([p for p in data if p.get('documents')]),
        "total_documents": sum(len(p.get('documents', [])) for p in data)
    }
    
    return jsonify({"success": True, "stats": stats})

@app.route('/debug-auth')
def debug_auth():
    """Отладка авторизации"""
    try:
        is_authenticated = setup_authentication()
        
        # Проверяем доступ к API
        test_url = f"{API_BASE_URL}/api/public/trade/buys"
        response = session.get(test_url, params={"page": 1, "per_page": 1}, timeout=10)
        
        return jsonify({
            "authenticated": is_authenticated,
            "test_api_status": response.status_code,
            "cookies_count": len(session.cookies)
        })
        
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route('/test-real-documents/<trade_id>')
def test_real_documents(trade_id):
    """Тестируем поиск РЕАЛЬНЫХ документов"""
    try:
        documents = fetch_documents_for_procurement_authenticated(trade_id)
        real_documents = [doc for doc in documents if doc.get('real_document', False)]
        
        return jsonify({
            "trade_id": trade_id,
            "all_documents_count": len(documents),
            "real_documents_count": len(real_documents),
            "real_documents": real_documents,
            "all_documents": documents
        })
    except Exception as e:
        return jsonify({"error": str(e)})

if __name__ == '__main__':
    if not os.path.exists('templates'):
        os.makedirs('templates')
        print("📁 Создана папка templates")

    # Создаем НОРМАЛЬНЫЙ HTML шаблон
    template_path = os.path.join('templates', 'index.html')
    if not os.path.exists(template_path):
        with open(template_path, 'w', encoding='utf-8') as f:
            f.write('''<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Парсер закупок QPartners</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        :root {
            --primary: #2c3e50;
            --secondary: #3498db;
            --success: #27ae60;
            --warning: #f39c12;
            --danger: #e74c3c;
        }
        
        body {
            background: #f8f9fa;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            min-height: 100vh;
        }
        
        .navbar {
            background: linear-gradient(135deg, var(--primary), #34495e);
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        
        .stats-card {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 3px 10px rgba(0,0,0,0.08);
            transition: transform 0.3s;
            border-top: 4px solid var(--secondary);
        }
        
        .stats-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 5px 15px rgba(0,0,0,0.12);
        }
        
        .stats-icon {
            font-size: 2.5rem;
            margin-bottom: 15px;
            opacity: 0.9;
        }
        
        .procurement-item {
            background: white;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 15px;
            border-left: 4px solid var(--secondary);
            box-shadow: 0 2px 5px rgba(0,0,0,0.05);
            transition: all 0.3s;
        }
        
        .procurement-item:hover {
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            transform: translateY(-2px);
            border-left-color: var(--success);
        }
        
        .procurement-number {
            font-weight: 700;
            color: var(--primary);
            font-size: 1.1rem;
        }
        
        .document-badge {
            font-size: 0.8rem;
            padding: 4px 8px;
            border-radius: 20px;
        }
        
        .btn-action {
            border-radius: 20px;
            padding: 8px 20px;
            font-weight: 500;
            transition: all 0.3s;
            margin-right: 8px;
            margin-bottom: 8px;
        }
        
        .btn-action:hover {
            transform: scale(1.05);
        }
        
        .btn-primary {
            background: linear-gradient(135deg, var(--secondary), #2980b9);
            border: none;
        }
        
        .btn-success {
            background: linear-gradient(135deg, var(--success), #229954);
            border: none;
        }
        
        .btn-warning {
            background: linear-gradient(135deg, var(--warning), #e67e22);
            border: none;
        }
        
        .search-box {
            position: relative;
        }
        
        .search-box i {
            position: absolute;
            left: 15px;
            top: 50%;
            transform: translateY(-50%);
            color: #6c757d;
        }
        
        .search-box input {
            padding-left: 40px;
            border-radius: 20px;
        }
        
        .filter-btn {
            background: white;
            border: 2px solid #e9ecef;
            border-radius: 20px;
            padding: 6px 15px;
            margin-right: 10px;
            margin-bottom: 10px;
            transition: all 0.3s;
            font-size: 0.9rem;
        }
        
        .filter-btn:hover, .filter-btn.active {
            background: var(--secondary);
            color: white;
            border-color: var(--secondary);
        }
        
        .loading-overlay {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.7);
            display: flex;
            justify-content: center;
            align-items: center;
            z-index: 9999;
            flex-direction: column;
            color: white;
        }
        
        .spinner-border {
            width: 3rem;
            height: 3rem;
        }
        
        .document-item {
            padding: 12px 15px;
            background: #f8f9fa;
            border-radius: 8px;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            border: 1px solid #e9ecef;
        }
        
        .file-icon {
            width: 40px;
            height: 40px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 8px;
            margin-right: 15px;
        }
        
        .pdf-icon {
            background: #ffebee;
            color: #f44336;
        }
        
        .word-icon {
            background: #e8f0fe;
            color: #4285f4;
        }
        
        .excel-icon {
            background: #e8f5e9;
            color: #0f9d58;
        }
        
        .archive-icon {
            background: #fff3e0;
            color: #ff9800;
        }
        
        .status-badge {
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.85rem;
            font-weight: 500;
        }
        
        .status-active {
            background: #d4edda;
            color: #155724;
        }
        
        .status-completed {
            background: #e2e3e5;
            color: #383d41;
        }
        
        .status-draft {
            background: #fff3cd;
            color: #856404;
        }
        
        .status-cancelled {
            background: #f8d7da;
            color: #721c24;
        }
        
        .table th {
            font-weight: 600;
            background: #f8f9fa;
            border-bottom: 2px solid #dee2e6;
        }
        
        .table-hover tbody tr:hover {
            background-color: rgba(52, 152, 219, 0.05);
        }
        
        .progress {
            height: 8px;
            border-radius: 4px;
            margin-top: 10px;
        }
        
        .toast {
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 9999;
            min-width: 300px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.2);
        }
        
        .modal-header {
            background: linear-gradient(135deg, var(--primary), #34495e);
            color: white;
        }
        
        .last-update {
            font-size: 0.9rem;
            color: #6c757d;
        }
    </style>
</head>
<body>
    <!-- Навигация -->
    <nav class="navbar navbar-expand-lg navbar-dark">
        <div class="container">
            <a class="navbar-brand" href="#">
                <i class="fas fa-file-contract me-2"></i>Парсер закупок QPartners
            </a>
            <div class="d-flex align-items-center">
                <span class="text-light me-3 d-none d-md-block last-update">
                    <i class="fas fa-clock me-1"></i>Обновлено: <span id="last-update">-</span>
                </span>
                <button class="btn btn-outline-light btn-sm" onclick="testAuth()">
                    <i class="fas fa-wifi me-1"></i>Проверить
                </button>
            </div>
        </div>
    </nav>

    <!-- Основной контент -->
    <div class="container py-4">
        <!-- Статистика -->
        <div class="row mb-4">
            <div class="col-md-3">
                <div class="stats-card text-center">
                    <div class="stats-icon text-primary">
                        <i class="fas fa-list-alt"></i>
                    </div>
                    <h3 id="total-count">0</h3>
                    <p class="text-muted mb-0">Всего закупок</p>
                </div>
            </div>
            <div class="col-md-3">
                <div class="stats-card text-center">
                    <div class="stats-icon text-success">
                        <i class="fas fa-file-pdf"></i>
                    </div>
                    <h3 id="documents-count">0</h3>
                    <p class="text-muted mb-0">Документов</p>
                </div>
            </div>
            <div class="col-md-3">
                <div class="stats-card text-center">
                    <div class="stats-icon text-warning">
                        <i class="fas fa-filter"></i>
                    </div>
                    <h3 id="filtered-count">0</h3>
                    <p class="text-muted mb-0">Отфильтровано</p>
                </div>
            </div>
            <div class="col-md-3">
                <div class="stats-card text-center">
                    <div class="stats-icon text-info">
                        <i class="fas fa-database"></i>
                    </div>
                    <h3 id="cache-size">-</h3>
                    <p class="text-muted mb-0">Размер кэша</p>
                </div>
            </div>
        </div>

        <!-- Панель управления -->
        <div class="card mb-4">
            <div class="card-header" style="background: linear-gradient(135deg, var(--primary), #34495e); color: white;">
                <i class="fas fa-cogs me-2"></i>Управление парсингом
            </div>
            <div class="card-body">
                <div class="d-flex flex-wrap gap-2 mb-3">
                    <button class="btn btn-primary btn-action" onclick="refreshData()">
                        <i class="fas fa-sync-alt me-2"></i>Обновить данные
                    </button>
                    <button class="btn btn-success btn-action" onclick="loadData()">
                        <i class="fas fa-download me-2"></i>Загрузить из кэша
                    </button>
                    <button class="btn btn-warning btn-action" onclick="downloadAll()">
                        <i class="fas fa-file-excel me-2"></i>Экспорт в CSV
                    </button>
                    <button class="btn btn-info btn-action" onclick="window.location.href='/stats'">
                        <i class="fas fa-chart-bar me-2"></i>Статистика
                    </button>
                    <button class="btn btn-secondary btn-action" onclick="clearFilters()">
                        <i class="fas fa-times me-2"></i>Сбросить фильтры
                    </button>
                </div>
                
                <!-- Прогресс бар -->
                <div id="progress-container" class="mt-3" style="display: none;">
                    <div class="d-flex justify-content-between mb-2">
                        <span id="progress-text">Парсинг данных...</span>
                        <span id="progress-percent">0%</span>
                    </div>
                    <div class="progress">
                        <div id="progress-bar" class="progress-bar progress-bar-striped progress-bar-animated" 
                             role="progressbar" style="width: 0%"></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Фильтры -->
        <div class="card mb-4">
            <div class="card-header" style="background: linear-gradient(135deg, #f8f9fa, #e9ecef);">
                <i class="fas fa-filter me-2 text-primary"></i>Фильтры и поиск
            </div>
            <div class="card-body">
                <div class="row mb-3">
                    <div class="col-md-8">
                        <div class="search-box">
                            <i class="fas fa-search"></i>
                            <input type="text" class="form-control" id="search-input" placeholder="Поиск по номеру или названию...">
                        </div>
                    </div>
                    <div class="col-md-4">
                        <select class="form-control" id="status-filter" style="border-radius: 20px;">
                            <option value="">Все статусы</option>
                            <option value="Активна">Активные</option>
                            <option value="Завершена">Завершенные</option>
                            <option value="Отменена">Отмененные</option>
                            <option value="Черновик">Черновики</option>
                        </select>
                    </div>
                </div>
                
                <div class="mb-3">
                    <label class="form-label fw-bold">Категории:</label>
                    <div class="d-flex flex-wrap">
                        <button class="filter-btn active" data-category="">Все</button>
                        <button class="filter-btn" data-category="Технологические и сырьевые материалы">Сырье</button>
                        <button class="filter-btn" data-category="Вспомогательные и строительные материалы">Строительные</button>
                        <button class="filter-btn" data-category="Запасные части к автотранспорту">Запчасти</button>
                        <button class="filter-btn" data-category="Работы и услуги">Услуги</button>
                        <button class="filter-btn" data-category="Прочее">Прочее</button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Загрузка -->
        <div id="loading" class="text-center py-5" style="display: none;">
            <div class="spinner-border text-primary"></div>
            <p class="mt-3 fs-5">Загрузка данных...</p>
        </div>

        <!-- Таблица закупок -->
        <div class="card">
            <div class="card-header d-flex justify-content-between align-items-center" 
                 style="background: linear-gradient(135deg, #f8f9fa, #e9ecef);">
                <div>
                    <i class="fas fa-list me-2 text-primary"></i>Список закупок
                    <span class="badge bg-primary ms-2" id="table-count">0</span>
                </div>
                <div class="btn-group">
                    <button class="btn btn-sm btn-outline-primary" onclick="showAll()">Все</button>
                    <button class="btn btn-sm btn-outline-success" onclick="showWithDocs()">С документами</button>
                </div>
            </div>
            <div class="card-body p-0">
                <div class="table-responsive">
                    <table class="table table-hover mb-0">
                        <thead class="table-light">
                            <tr>
                                <th width="12%">Номер</th>
                                <th width="35%">Наименование</th>
                                <th width="12%">Сумма</th>
                                <th width="10%">Метод</th>
                                <th width="10%">Статус</th>
                                <th width="10%">Дата</th>
                                <th width="11%">Действия</th>
                            </tr>
                        </thead>
                        <tbody id="procurements-table">
                            <tr>
                                <td colspan="7" class="text-center py-5">
                                    <div class="spinner-border text-primary"></div>
                                    <p class="mt-3">Загрузка данных...</p>
                                </td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
            <div class="card-footer">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        Показано <span id="showing-count">0</span> из <span id="total-showing">0</span> закупок
                    </div>
                    <nav>
                        <ul class="pagination pagination-sm mb-0" id="pagination">
                            <!-- Пагинация будет здесь -->
                        </ul>
                    </nav>
                </div>
            </div>
        </div>
    </div>

    <!-- Модальное окно документов -->
    <div class="modal fade" id="documentsModal" tabindex="-1">
        <div class="modal-dialog modal-lg">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title">
                        <i class="fas fa-folder-open me-2"></i>Документы закупки
                    </h5>
                    <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
                </div>
                <div class="modal-body" id="documentsContent">
                    <div class="text-center py-4">
                        <div class="spinner-border text-primary"></div>
                        <p class="mt-3">Загрузка документов...</p>
                    </div>
                </div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Закрыть</button>
                    <button type="button" class="btn btn-primary" id="downloadAllBtn">
                        <i class="fas fa-download me-1"></i>Скачать все
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- Загрузка -->
    <div id="loadingOverlay" class="loading-overlay" style="display: none;">
        <div class="spinner-border"></div>
        <h4 class="mt-3" id="loadingText">Загрузка...</h4>
        <div class="progress mt-3" style="width: 300px;">
            <div class="progress-bar progress-bar-striped progress-bar-animated" style="width: 100%"></div>
        </div>
    </div>

    <!-- Toasts -->
    <div id="toastContainer" class="toast-container position-fixed top-0 end-0 p-3"></div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // Глобальные переменные
        let allProcurements = [];
        let filteredProcurements = [];
        let currentProcurementId = null;
        let currentPage = 1;
        let itemsPerPage = 20;

        // Инициализация
        document.addEventListener('DOMContentLoaded', function() {
            loadData();
            setupEventListeners();
        });

        // Настройка обработчиков
        function setupEventListeners() {
            // Поиск
            document.getElementById('search-input').addEventListener('input', function() {
                filterProcurements();
            });

            // Фильтр статуса
            document.getElementById('status-filter').addEventListener('change', function() {
                filterProcurements();
            });

            // Категории
            document.querySelectorAll('.filter-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
                    this.classList.add('active');
                    filterProcurements();
                });
            });
        }

        // Загрузка данных
        function loadData() {
            showLoading('Загрузка данных...');
            
            fetch('/api/procurements')
                .then(response => {
                    if (!response.ok) {
                        throw new Error('Ошибка сети: ' + response.status);
                    }
                    return response.json();
                })
                .then(data => {
                    hideLoading();
                    
                    if (data.success) {
                        allProcurements = data.procurements;
                        filteredProcurements = [...allProcurements];
                        
                        updateStats();
                        displayProcurementsTable();
                        updateLastUpdate();
                        showToast('✅ Данные успешно загружены', 'success');
                    } else {
                        showToast('❌ Ошибка: ' + data.error, 'danger');
                    }
                })
                .catch(error => {
                    hideLoading();
                    showToast('❌ Ошибка сети: ' + error.message, 'danger');
                    console.error('Ошибка:', error);
                });
        }

        // Обновление данных
        function refreshData() {
            showLoading('Парсинг данных с сайта...');
            document.getElementById('progress-container').style.display = 'block';
            
            fetch('/refresh')
                .then(response => {
                    if (!response.ok) {
                        throw new Error('Ошибка сервера: ' + response.status);
                    }
                    return response.json();
                })
                .then(data => {
                    hideLoading();
                    document.getElementById('progress-container').style.display = 'none';
                    
                    if (data.success) {
                        allProcurements = data.procurements;
                        filteredProcurements = [...allProcurements];
                        
                        updateStats();
                        displayProcurementsTable();
                        updateLastUpdate();
                        showToast('✅ ' + data.message, 'success');
                    } else {
                        showToast('❌ ' + data.error, 'danger');
                    }
                })
                .catch(error => {
                    hideLoading();
                    document.getElementById('progress-container').style.display = 'none';
                    showToast('❌ Ошибка: ' + error.message, 'danger');
                });
        }

        // Фильтрация
        function filterProcurements() {
            const searchTerm = document.getElementById('search-input').value.toLowerCase();
            const statusFilter = document.getElementById('status-filter').value;
            const activeCategoryBtn = document.querySelector('.filter-btn.active');
            const category = activeCategoryBtn ? activeCategoryBtn.dataset.category : '';

            filteredProcurements = allProcurements.filter(procurement => {
                // Поиск по тексту
                if (searchTerm) {
                    const searchInNumber = (procurement.number || '').toLowerCase().includes(searchTerm);
                    const searchInTitle = (procurement.title || '').toLowerCase().includes(searchTerm);
                    if (!searchInNumber && !searchInTitle) return false;
                }

                // Фильтр по статусу
                if (statusFilter && procurement.status !== statusFilter) return false;

                // Фильтр по категории
                if (category && procurement.category !== category) return false;

                return true;
            });

            currentPage = 1;
            displayProcurementsTable();
            updateStats();
        }

        // Показать все
        function showAll() {
            filteredProcurements = [...allProcurements];
            document.getElementById('search-input').value = '';
            document.getElementById('status-filter').value = '';
            document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
            document.querySelector('.filter-btn[data-category=""]').classList.add('active');
            
            currentPage = 1;
            displayProcurementsTable();
            updateStats();
        }

        // Показать с документами
        function showWithDocs() {
            filteredProcurements = allProcurements.filter(p => 
                p.documents && p.documents.length > 0
            );
            currentPage = 1;
            displayProcurementsTable();
            updateStats();
            showToast(`Показаны закупки с документами: ${filteredProcurements.length} шт.`, 'info');
        }

        // Очистить фильтры
        function clearFilters() {
            showAll();
            showToast('✅ Фильтры очищены', 'success');
        }

        // Отображение таблицы
        function displayProcurementsTable() {
            const tbody = document.getElementById('procurements-table');
            
            if (filteredProcurements.length === 0) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center py-5">
                            <i class="fas fa-inbox fa-3x text-muted mb-3"></i>
                            <h5>Закупки не найдены</h5>
                            <p class="text-muted">Попробуйте изменить параметры поиска</p>
                            <button class="btn btn-primary" onclick="showAll()">
                                <i class="fas fa-times me-1"></i>Сбросить фильтры
                            </button>
                        </td>
                    </tr>
                `;
                updatePagination();
                return;
            }

            // Пагинация
            const startIndex = (currentPage - 1) * itemsPerPage;
            const endIndex = startIndex + itemsPerPage;
            const currentItems = filteredProcurements.slice(startIndex, endIndex);

            tbody.innerHTML = currentItems.map(procurement => {
                const docCount = procurement.documents ? procurement.documents.length : 0;
                const docBadge = docCount > 0 ? 
                    `<span class="badge bg-success document-badge">${docCount}</span>` : 
                    `<span class="badge bg-secondary document-badge">0</span>`;

                const statusClass = getStatusClass(procurement.status);
                const statusText = procurement.status || 'Неизвестно';

                return `
                    <tr>
                        <td class="procurement-number">${procurement.number || 'Без номера'}</td>
                        <td>
                            <div class="d-flex align-items-start">
                                <div class="flex-grow-1">
                                    <div class="fw-semibold">${procurement.title || 'Без названия'}</div>
                                    <small class="text-muted">${procurement.organizer || ''}</small>
                                </div>
                                <a href="${procurement.link}" target="_blank" class="ms-2" title="Открыть на сайте">
                                    <i class="fas fa-external-link-alt text-primary"></i>
                                </a>
                            </div>
                        </td>
                        <td>${procurement.amount || 'Не указана'}</td>
                        <td>${procurement.method || 'Не указан'}</td>
                        <td>
                            <span class="status-badge ${statusClass}">${statusText}</span>
                        </td>
                        <td>${procurement.start_date || ''}</td>
                        <td>
                            <div class="btn-group btn-group-sm">
                                <button class="btn btn-outline-info" onclick="showDocuments('${procurement.id}')" 
                                        title="Документы">
                                    <i class="fas fa-folder-open"></i> ${docBadge}
                                </button>
                                ${docCount > 0 ? `
                                    <button class="btn btn-outline-success" onclick="downloadProcurementDocuments('${procurement.id}')" 
                                            title="Скачать все">
                                        <i class="fas fa-download"></i>
                                    </button>
                                ` : ''}
                            </div>
                        </td>
                    </tr>
                `;
            }).join('');

            updatePagination();
            updateShowingCount();
        }

        // Класс для статуса
        function getStatusClass(status) {
            if (!status) return 'status-draft';
            
            const s = status.toLowerCase();
            if (s.includes('актив') || s.includes('open')) return 'status-active';
            if (s.includes('заверш') || s.includes('complete')) return 'status-completed';
            if (s.includes('отмен') || s.includes('cancel')) return 'status-cancelled';
            if (s.includes('чернов') || s.includes('draft')) return 'status-draft';
            return 'status-draft';
        }

        // Пагинация
        function updatePagination() {
            const totalPages = Math.ceil(filteredProcurements.length / itemsPerPage);
            const pagination = document.getElementById('pagination');
            
            if (totalPages <= 1) {
                pagination.innerHTML = '';
                return;
            }

            let paginationHTML = '';
            
            // Предыдущая
            paginationHTML += `
                <li class="page-item ${currentPage === 1 ? 'disabled' : ''}">
                    <a class="page-link" href="#" onclick="changePage(${currentPage - 1}); return false;">
                        <i class="fas fa-chevron-left"></i>
                    </a>
                </li>
            `;

            // Страницы
            for (let i = 1; i <= totalPages; i++) {
                if (i === 1 || i === totalPages || (i >= currentPage - 2 && i <= currentPage + 2)) {
                    paginationHTML += `
                        <li class="page-item ${i === currentPage ? 'active' : ''}">
                            <a class="page-link" href="#" onclick="changePage(${i}); return false;">${i}</a>
                        </li>
                    `;
                } else if (i === currentPage - 3 || i === currentPage + 3) {
                    paginationHTML += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
                }
            }

            // Следующая
            paginationHTML += `
                <li class="page-item ${currentPage === totalPages ? 'disabled' : ''}">
                    <a class="page-link" href="#" onclick="changePage(${currentPage + 1}); return false;">
                        <i class="fas fa-chevron-right"></i>
                    </a>
                </li>
            `;

            pagination.innerHTML = paginationHTML;
        }

        function changePage(page) {
            currentPage = page;
            displayProcurementsTable();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }

        // Показать документы
        function showDocuments(procurementId) {
            currentProcurementId = procurementId;
            const modal = new bootstrap.Modal(document.getElementById('documentsModal'));
            
            // Загружаем документы
            const content = document.getElementById('documentsContent');
            content.innerHTML = `
                <div class="text-center py-4">
                    <div class="spinner-border text-primary"></div>
                    <p class="mt-3">Загрузка документов...</p>
                </div>
            `;
            
            fetch(`/api/procurement/${procurementId}/documents`)
                .then(response => response.json())
                .then(data => {
                    if (data.success && data.documents.length > 0) {
                        let html = `
                            <p class="text-muted mb-3">Найдено документов: ${data.documents.length}</p>
                            <div class="documents-list">
                        `;
                        
                        data.documents.forEach(doc => {
                            const iconClass = getDocumentIconClass(doc.icon || 'file');
                            const iconText = getDocumentIconText(doc.icon || 'file');
                            
                            html += `
                                <div class="document-item">
                                    <div class="d-flex align-items-center">
                                        <div class="file-icon ${iconClass}">
                                            <i class="fas fa-${doc.icon || 'file'}"></i>
                                        </div>
                                        <div class="flex-grow-1">
                                            <h6 class="mb-1">${doc.name || 'Документ'}</h6>
                                            <div class="d-flex align-items-center">
                                                <span class="badge bg-light text-dark me-2">${doc.type || 'Файл'}</span>
                                                <small class="text-muted">${doc.size || ''}</small>
                                            </div>
                                        </div>
                                    </div>
                                    <div>
                                        <button class="btn btn-sm btn-outline-primary" 
                                                onclick="downloadSingleDocument('${doc.url}', '${doc.name}')">
                                            <i class="fas fa-download"></i>
                                        </button>
                                    </div>
                                </div>
                            `;
                        });
                        
                        html += '</div>';
                        content.innerHTML = html;
                    } else {
                        content.innerHTML = `
                            <div class="text-center py-4">
                                <i class="fas fa-folder-open fa-3x text-muted mb-3"></i>
                                <h5>Документы не найдены</h5>
                                <p class="text-muted">Для этой закупки не найдено документов.</p>
                            </div>
                        `;
                    }
                })
                .catch(error => {
                    content.innerHTML = `
                        <div class="alert alert-danger">
                            <i class="fas fa-exclamation-triangle me-2"></i>
                            Ошибка загрузки документов: ${error.message}
                        </div>
                    `;
                });
            
            // Настраиваем кнопку скачивания
            document.getElementById('downloadAllBtn').onclick = () => 
                downloadProcurementDocuments(procurementId);
            
            modal.show();
        }

        // Классы иконок документов
        function getDocumentIconClass(icon) {
            const map = {
                'file-pdf': 'pdf-icon',
                'file-word': 'word-icon',
                'file-excel': 'excel-icon',
                'file-archive': 'archive-icon'
            };
            return map[icon] || 'pdf-icon';
        }

        function getDocumentIconText(icon) {
            const map = {
                'file-pdf': 'PDF',
                'file-word': 'Word',
                'file-excel': 'Excel',
                'file-archive': 'Архив'
            };
            return map[icon] || 'Файл';
        }

        // Скачать документы закупки
        function downloadProcurementDocuments(procurementId) {
            showToast('📦 Подготовка архива...', 'info');
            window.open(`/download-procurement-documents/${procurementId}`, '_blank');
        }

        // Скачать один документ
        function downloadSingleDocument(url, name) {
            const a = document.createElement('a');
            a.href = url;
            a.download = name || 'document';
            a.target = '_blank';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            showToast('✅ Документ скачивается...', 'success');
        }

        // Экспорт в CSV
        function downloadAll() {
            showToast('📊 Подготовка CSV файла...', 'info');
            window.location.href = '/download-all';
        }

        // Тест авторизации
        function testAuth() {
            fetch('/debug-auth')
                .then(response => response.json())
                .then(data => {
                    if (data.authenticated) {
                        showToast(`✅ Авторизация успешна! Статус API: ${data.test_api_status}`, 'success');
                    } else {
                        showToast(`❌ Ошибка авторизации. Статус API: ${data.test_api_status}`, 'danger');
                    }
                })
                .catch(error => {
                    showToast('❌ Ошибка сети: ' + error.message, 'danger');
                });
        }

        // Обновление статистики
        function updateStats() {
            document.getElementById('total-count').textContent = allProcurements.length;
            document.getElementById('filtered-count').textContent = filteredProcurements.length;
            document.getElementById('table-count').textContent = filteredProcurements.length;
            
            const totalDocs = allProcurements.reduce((sum, p) => 
                sum + (p.documents ? p.documents.length : 0), 0);
            document.getElementById('documents-count').textContent = totalDocs;
            
            // Размер кэша (примерный)
            const size = JSON.stringify(allProcurements).length;
            const sizeKB = (size / 1024).toFixed(1);
            document.getElementById('cache-size').textContent = sizeKB + ' KB';
        }

        function updateShowingCount() {
            const startIndex = (currentPage - 1) * itemsPerPage + 1;
            const endIndex = Math.min(currentPage * itemsPerPage, filteredProcurements.length);
            document.getElementById('showing-count').textContent = `${startIndex}-${endIndex}`;
            document.getElementById('total-showing').textContent = filteredProcurements.length;
        }

        function updateLastUpdate() {
            const now = new Date();
            const timeStr = now.toLocaleTimeString('ru-RU');
            const dateStr = now.toLocaleDateString('ru-RU');
            document.getElementById('last-update').textContent = `${dateStr} ${timeStr}`;
        }

        // Утилиты
        function showLoading(text) {
            const overlay = document.getElementById('loadingOverlay');
            document.getElementById('loadingText').textContent = text || 'Загрузка...';
            overlay.style.display = 'flex';
        }

        function hideLoading() {
            document.getElementById('loadingOverlay').style.display = 'none';
        }

        function showToast(message, type) {
            const container = document.getElementById('toastContainer');
            const toastId = 'toast-' + Date.now();
            
            const toast = document.createElement('div');
            toast.className = `toast show bg-${type} text-white`;
            toast.innerHTML = `
                <div class="toast-body">
                    ${message}
                    <button type="button" class="btn-close btn-close-white ms-2" onclick="document.getElementById('${toastId}').remove()"></button>
                </div>
            `;
            toast.id = toastId;
            
            container.appendChild(toast);
            
            // Автоматическое удаление через 5 секунд
            setTimeout(() => {
                if (document.getElementById(toastId)) {
                    document.getElementById(toastId).remove();
                }
            }, 5000);
        }

        function updateProgress(percent, text) {
            const bar = document.getElementById('progress-bar');
            const percentEl = document.getElementById('progress-percent');
            const textEl = document.getElementById('progress-text');
            
            if (bar) bar.style.width = percent + '%';
            if (percentEl) percentEl.textContent = percent + '%';
            if (textEl) textEl.textContent = text || 'Парсинг данных...';
        }
    </script>
</body>
</html>''')
        print("📄 Создан нормальный HTML шаблон")

    # Загружаем или обновляем кэш
    if not os.path.exists(DATA_FILE):
        print("🔄 Загружаем данные через API...")
        data = fetch_procurements_from_api()
        if data:
            save_cache(data)
            print(f"✅ Кэш создан: {len(data)} записей")
        else:
            print("❌ Не удалось загрузить данные")
    else:
        data = load_cache()
        print(f"✅ Используем кэш: {len(data)} записей")

    port = int(os.environ.get('PORT', 5001))
    print(f"🚀 Сервер запущен: http://localhost:{port}")
    print(f"🔐 Проверить авторизацию: http://localhost:{port}/debug-auth")
    print(f"🔍 Тест документов: http://localhost:{port}/test-real-documents/10404")
    print(f"🔄 Обновить данные: http://localhost:{port}/refresh")
    
    app.run(debug=True, host='0.0.0.0', port=port)