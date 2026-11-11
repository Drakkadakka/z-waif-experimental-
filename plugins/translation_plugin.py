"""
Translation Plugin for Z-Waif SDK
Demonstrates advanced plugin functionality with external API integration
"""

from API.Oogabooga_Api_Support import PluginBase
import logging
import requests
from typing import Optional

class TranslationPlugin(PluginBase):
    """A translation plugin that integrates with translation APIs"""

    def __init__(self):
        self.api_key = None
        self.base_url = "https://api.mymemory.translated.net/get"

    @property
    def name(self) -> str:
        return "translation_plugin"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "Translation plugin using MyMemory Translation API"

    def execute(self, *args, **kwargs):
        """
        Execute translation functionality

        Args:
            text (str): Text to translate
            from_lang (str): Source language code (default: 'en')
            to_lang (str): Target language code (default: 'es')

        Returns:
            dict: Translation result
        """
        text = kwargs.get('text', '')
        from_lang = kwargs.get('from_lang', 'en')
        to_lang = kwargs.get('to_lang', 'es')

        if not text:
            return {
                'status': 'error',
                'message': 'No text provided for translation'
            }

        try:
            translation = self._translate_text(text, from_lang, to_lang)
            return {
                'status': 'success',
                'original_text': text,
                'translated_text': translation,
                'from_lang': from_lang,
                'to_lang': to_lang,
                'plugin': self.name
            }
        except Exception as e:
            logging.error(f"Translation error: {e}")
            return {
                'status': 'error',
                'message': f'Translation failed: {str(e)}'
            }

    def _translate_text(self, text: str, from_lang: str, to_lang: str) -> str:
        """Translate text using MyMemory API"""
        params = {
            'q': text,
            'langpair': f'{from_lang}|{to_lang}',
            'de': 'your-email@example.com'  # Optional: helps with rate limits
        }

        response = requests.get(self.base_url, params=params, timeout=10)
        response.raise_for_status()

        data = response.json()
        return data['responseData']['translatedText']

    def on_load(self):
        """Called when plugin is loaded"""
        logging.info(f"TranslationPlugin {self.version} loaded successfully!")
        print(f"🌐 Translation Plugin loaded: {self.description}")

    def on_enable(self):
        """Called when plugin is enabled"""
        logging.info("TranslationPlugin enabled - ready to translate!")
        print("✅ Translation Plugin enabled and ready!")

    def on_disable(self):
        """Called when plugin is disabled"""
        logging.info("TranslationPlugin disabled")
        print("⏸️  Translation Plugin disabled")
