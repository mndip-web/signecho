import speech_recognition as sr
def speech_to_text(lang_code='en-US'):
    recognizer=sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print(f"Adjusting for ambient noise... ({lang_code})")
            recognizer.adjust_for_ambient_noise(source, duration=1)
            print("speak now.....")
            # Relaxed timing for better user experience
            # timeout: wait up to 8 seconds for speech to start
            # phrase_time_limit: listen for up to 15 seconds
            audio=recognizer.listen(source, timeout=8, phrase_time_limit=15)
            print("Recognizing...")
            text=recognizer.recognize_google(audio, language=lang_code)
            print(f"Recognized: {text}")
            return text
    except sr.WaitTimeoutError:
        print("Listening timed out while waiting for phrase to start")
        return "Error: Listening timed out. Please try again."
    except Exception as e:
        print(f"Error: {e}")
        return f"Error: {str(e)}"