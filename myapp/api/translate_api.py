from googletrans import Translator
translator=Translator()
def translate_text(text,dest_lang):
    result=translator.translate(text,dest=dest_lang)
    return result.text