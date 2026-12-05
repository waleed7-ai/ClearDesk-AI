import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=api_key)

try:
    print("\nAvailable Gemini models:\n")

    for model in client.models.list():
        actions = model.supported_actions or []

        if "generateContent" in actions:
            print(model.name)

    print("\nGemini API connection successful!")

except Exception as error:
    print(f"\nGemini API connection failed: {error}")
    raise SystemExit(1)