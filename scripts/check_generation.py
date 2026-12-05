import os
import time
from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL")

if not api_key or not model_name:
    raise RuntimeError(
        "GEMINI_API_KEY or GEMINI_MODEL is missing from .env"
    )


class RequestAnalysis(BaseModel):
    category: Literal[
        "IT Support",
        "Access Management",
        "Finance",
        "Human Resources",
        "Compliance",
        "Other"
    ]
    priority: Literal["Low", "Medium", "High"]
    summary: str
    missing_information: list[str]
    recommended_action: str
    requires_human_review: bool


client = genai.Client(api_key=api_key)

prompt = """
You are an enterprise operations assistant for ClearDesk AI.

Analyse the following synthetic employee request.

Employee request:
A new employee joining the Finance department on Monday
requires access to the internal financial reporting system.
The request does not include manager approval or an
employee identification number.

Classify the request, summarise it, identify missing
information and recommend the next appropriate action.

Do not approve or grant access.
All access requests require human review.
"""

print(f"\nTesting model: {model_name}")
print("Sending synthetic enterprise request...\n")

start_time = time.perf_counter()

try:
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RequestAnalysis,
            temperature=0.1
        )
    )

    result = RequestAnalysis.model_validate_json(
        response.text
    )

    elapsed_time = time.perf_counter() - start_time

    print("Structured AI response:\n")
    print(result.model_dump_json(indent=4))

    print(f"\nResponse time: {elapsed_time:.2f} seconds")
    print("Schema validation successful!")
    print("ClearDesk AI generation test passed!")

except Exception as error:
    print(f"\nGeneration test failed: {error}")
    raise SystemExit(1)