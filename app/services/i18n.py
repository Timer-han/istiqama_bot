"""
Модуль интернационализации
"""
import json
import os
from typing import Dict, Any


class I18n:
    def __init__(self):
        self.translations: Dict[str, Dict[str, str]] = {}
        self.load_translations()
    
    def load_translations(self):
        """Загрузить переводы"""
        i18n_dir = os.path.join(os.path.dirname(__file__), '..', 'i18n')
        
        for lang in ['ru', 'en', 'ar']:
            file_path = os.path.join(i18n_dir, f'{lang}.json')
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.translations[lang] = json.load(f)
        
        print(f"✅ Loaded translations: {list(self.translations.keys())}")
    
    def t(self, lang: str, key: str, **params) -> str:
        """
        Получить перевод
        
        Args:
            lang: Код языка (ru, en, ar)
            key: Ключ перевода
            **params: Параметры для форматирования
        
        Returns:
            Переведённая строка
        """
        # Дефолтный язык
        if lang not in self.translations:
            lang = 'ru'
        
        # Получить перевод
        text = self.translations[lang].get(key, key)
        
        # Форматирование
        if params:
            try:
                text = text.format(**params)
            except (KeyError, ValueError):
                pass
        
        return text
    
    def get_available_languages(self) -> list:
        """Получить доступные языки"""
        return list(self.translations.keys())


# Глобальный экземпляр
i18n = I18n()
