import sys

from argostranslate import package, translate

sys.stdout.reconfigure(encoding="utf-8")

installed_languages = translate.get_installed_languages()
from_lang = next(l for l in installed_languages if l.code == "en")
to_lang = next(l for l in installed_languages if l.code == "uk")

translation = from_lang.get_translation(to_lang)
print(translation.translate("Hello, this is a test"))
