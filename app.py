import requests
import json
import re
from urllib.parse import urljoin, unquote
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

BASE_URL = "https://qpartners.kz"
API_BASE_URL = "https://api.qpartners.kz"

session = requests.Session()
session.verify = False

def manual_trade_analysis(trade_id):
    """Ручной анализ конкретной закупки"""
    print(f"🔍 РУЧНОЙ АНАЛИЗ закупки {trade_id}")
    print("=" * 60)
    
    # 1. Проверяем основную страницу
    page_url = f"{BASE_URL}/public/buys/show/{trade_id}"
    print(f"📄 Страница: {page_url}")
    
    try:
        response = session.get(page_url)
        print(f"   Статус: {response.status_code}")
        
        if response.status_code == 200:
            # Ищем все возможные данные на странице
            content = response.text
            
            # Ищем все ссылки
            links = re.findall(r'href="([^"]*)"', content)
            print(f"   Всего ссылок на странице: {len(links)}")
            
            # Фильтруем документы
            doc_links = []
            for link in links:
                if any(ext in link.lower() for ext in ['.pdf', '.doc', '.docx', '.xls', '.xlsx']):
                    doc_links.append(link)
                    print(f"   📎 ДОКУМЕНТ: {link}")
            
            # Ищем API endpoints в JavaScript
            api_patterns = [
                r'api/files/([a-f0-9]{64})',
                r'/api/public/trade/buy/\d+/([^"\']+)',
                r'fileHash["\']?\s*:\s*["\']([^"\']+)["\']',
                r'hash["\']?\s*:\s*["\']([^"\']+)["\']',
            ]
            
            for pattern in api_patterns:
                matches = re.findall(pattern, content)
                if matches:
                    print(f"   🔍 Найдено по паттерну {pattern}: {matches}")
            
            # Ищем JSON данные
            json_patterns = [
                r'window\.data\s*=\s*({[^;]+});',
                r'var\s+data\s*=\s*({[^;]+});',
                r'JSON\.parse\(\'([^\']+)\'\)',
            ]
            
            for pattern in json_patterns:
                matches = re.findall(pattern, content, re.DOTALL)
                for match in matches:
                    try:
                        if isinstance(match, tuple):
                            json_str = match[0]
                        else:
                            json_str = match
                        
                        # Чистим JSON
                        json_str = json_str.replace('\\', '')
                        data = json.loads(json_str)
                        print(f"   📊 JSON данные найдены!")
                        search_in_json_for_files(data)
                    except:
                        continue
                        
    except Exception as e:
        print(f"   ❌ Ошибка: {e}")
    
    print("\n" + "=" * 60)
    
    # 2. Проверяем все возможные API endpoints
    endpoints = [
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}",
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}/documents",
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}/files", 
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}/attachments",
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}/lots",
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}/lots/documents",
        f"{API_BASE_URL}/api/public/trade/buy/{trade_id}/items",
    ]
    
    print("🔌 Проверяем API endpoints:")
    for endpoint in endpoints:
        try:
            response = session.get(endpoint, timeout=5)
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ {endpoint} - ДОСТУПЕН")
                if data:
                    search_in_json_for_files(data)
            else:
                print(f"   ❌ {endpoint} - {response.status_code}")
        except:
            print(f"   ❌ {endpoint} - ОШИБКА")

def search_in_json_for_files(data, path=""):
    """Рекурсивно ищет файлы в JSON"""
    if isinstance(data, dict):
        for key, value in data.items():
            current_path = f"{path}.{key}" if path else key
            
            # Хэши файлов
            if isinstance(value, str) and re.match(r'^[a-f0-9]{64}$', value):
                file_url = f"{API_BASE_URL}/api/files/{value}"
                print(f"      🔑 ХЭШ ФАЙЛА: {current_path} = {value}")
                print(f"         📎 URL: {file_url}")
            
            # Прямые URL файлов
            elif isinstance(value, str) and any(ext in value.lower() for ext in ['.pdf', '.doc', '.docx', '.xls', '.xlsx']):
                print(f"      🌐 ПРЯМОЙ URL: {current_path} = {value}")
            
            # Рекурсивный поиск
            elif isinstance(value, (dict, list)):
                search_in_json_for_files(value, current_path)
    
    elif isinstance(data, list):
        for i, item in enumerate(data):
            search_in_json_for_files(item, f"{path}[{i}]")

if __name__ == '__main__':
    # Анализируем конкретную закупку
    trade_id = "10404"  # Замени на нужный ID
    manual_trade_analysis(trade_id)