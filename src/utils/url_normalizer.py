#!/usr/bin/env python3
"""
Модуль для нормализации URL
"""

from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
import re
import hashlib
from typing import Optional, Set

class URLNormalizer:
    """Класс для нормализации URL"""
    
    def __init__(self):
        # Параметры, которые нужно удалить (трекинг, сессии и т.д.)
        self.params_to_remove = {
            'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content',
            'fbclid', 'gclid', 'yclid', 'msclkid', '_ga',
            'ref', 'referrer', 'source', 'campaign',
            'sessionid', 'sid', 'token', 'auth_token',
            'fb_action_ids', 'fb_action_types', 'fb_source',
            'mc_cid', 'mc_eid',
            '_bta_tid', '_bta_c',
            'trk', 'trkCampaign',
            'wt_mc', 'wt_zmc',
            '__twitter_impression',
            'vero_conv', 'vero_id',
            'hmb_campaign', 'hmb_medium', 'hmb_source',
            'oly_anon_id', 'oly_enc_id',
            'rb_clickid',
            'shared',
            'nr_email_referer',
            'mkt_tok',
            'igshid',
            'li_fat_id',
        }
        
        # Домены, где параметры важны (не удаляем)
        self.params_important_domains = {
            'youtube.com': {'v'},  # ID видео
            'vk.com': {'z'},       # VK параметры
        }
    
    def normalize(self, url: str, base_url: Optional[str] = None) -> str:
        """
        Нормализация URL
        
        Args:
            url: URL для нормализации
            base_url: Базовый URL для разрешения относительных путей
        
        Returns:
            Нормализованный URL
        """
        if not url or url.strip() == '':
            return ''
        
        # 1. Преобразуем относительный URL в абсолютный
        if base_url and not url.startswith(('http://', 'https://', '//')):
            if url.startswith('/'):
                parsed_base = urlparse(base_url)
                url = f"{parsed_base.scheme}://{parsed_base.netloc}{url}"
            else:
                # Относительный путь
                if not base_url.endswith('/'):
                    base_url = base_url + '/'
                url = base_url + url
        
        # 2. Парсим URL
        parsed = urlparse(url)
        
        # 3. Приводим схему и хост к нижнему регистру
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        
        # 4. Убираем стандартные порты
        if (scheme == 'http' and parsed.port == 80) or (scheme == 'https' and parsed.port == 443):
            netloc = parsed.hostname
        
        # 5. Убираем лишние слеши в пути
        path = parsed.path
        path = re.sub(r'/{2,}', '/', path)  # Заменяем множественные слеши
        if path.endswith('/') and len(path) > 1:
            path = path.rstrip('/')  # Убираем trailing slash, кроме корня
        
        # 6. Нормализуем параметры запроса
        query = self._normalize_query(parsed.query, netloc)
        
        # 7. Убираем фрагмент (#)
        fragment = ''
        
        # 8. Собираем URL обратно
        normalized = urlunparse((
            scheme,
            netloc,
            path,
            parsed.params,
            query,
            fragment
        ))
        
        return normalized
    
    def _normalize_query(self, query: str, netloc: str) -> str:
        """Нормализация строки запроса"""
        if not query:
            return ''
        
        # Парсим параметры
        params = parse_qs(query, keep_blank_values=True)
        
        # Проверяем, нужно ли сохранять параметры для этого домена
        params_to_keep = set()
        for domain, important_params in self.params_important_domains.items():
            if domain in netloc:
                params_to_keep.update(important_params)
        
        # Удаляем ненужные параметры
        params_to_delete = []
        for param in params.keys():
            param_lower = param.lower()
            if (param_lower in self.params_to_remove or 
                any(remove in param_lower for remove in ['utm_', '_utm', 'tracking', 'click'])):
                if param not in params_to_keep:
                    params_to_delete.append(param)
        
        for param in params_to_delete:
            del params[param]
        
        # Сортируем параметры для канонического вида
        sorted_params = {}
        for key in sorted(params.keys()):
            values = params[key]
            # Убираем пустые значения
            filtered_values = [v for v in values if v is not None and str(v).strip() != '']
            if filtered_values:
                sorted_params[key] = filtered_values
        
        # Кодируем обратно
        if sorted_params:
            return urlencode(sorted_params, doseq=True)
        return ''
    
    def get_url_hash(self, url: str) -> str:
        """Получить хэш URL для использования в качестве ID"""
        normalized = self.normalize(url)
        return hashlib.md5(normalized.encode('utf-8')).hexdigest()
    
    def is_same_domain(self, url1: str, url2: str) -> bool:
        """Проверить, относятся ли URL к одному домену"""
        try:
            domain1 = urlparse(url1).netloc
            domain2 = urlparse(url2).netloc
            return domain1 == domain2
        except:
            return False
    
    def extract_domain(self, url: str) -> str:
        """Извлечь домен из URL"""
        try:
            return urlparse(url).netloc
        except:
            return ''
    
    def is_valid_url(self, url: str) -> bool:
        """Проверить, является ли URL валидным"""
        if not url or len(url) > 2000:  # RFC 3986 ограничение
            return False
        
        try:
            parsed = urlparse(url)
            if not parsed.scheme in ('http', 'https'):
                return False
            if not parsed.netloc:
                return False
            return True
        except:
            return False

# Глобальный экземпляр для удобства
normalizer = URLNormalizer()