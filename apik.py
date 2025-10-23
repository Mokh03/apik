#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
from google import genai
from google.generativeai.types import GenerateContentConfig

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise EnvironmentError("Please set GEMINI_API_KEY environment variable.")

client = genai.Client(api_key=api_key)
model_id = "models/gemini-2.0-flash"

weather_function = {
    "name": "get_weather_forecast",
    "description": "Retrieves weather for a given location and date.",
    "parameters": {
        "type": "object",
        "properties": {
            "location": {"type": "string", "description": "City, e.g., Berlin, DE"},
            "date": {"type": "string", "description": "YYYY-MM-DD"}
        },
        "required": ["location", "date"]
    }
}

config = GenerateContentConfig(
    system_instruction="You are a helpful assistant that uses tools to get weather info.",
    tools=[{"function_declarations": [weather_function]}],
    tool_config={"function_calling_config": {"mode": "AUTO"}}
)

response = client.models.generate_content(
    model=model_id,
    config=config,
    contents="What's the weather in Berlin today?"
)

fn_call = None
cand = response.candidates[0] if response.candidates else None
if cand and cand.content and cand.content.parts:
    for part in cand.content.parts:
        if getattr(part, "function_call", None):
            fn_call = {
                "name": part.function_call.name,
                "arguments": dict(part.function_call.args) if part.function_call.args else {}
            }
            break

print(json.dumps(fn_call or {"error": "No function call returned."}, indent=2))
# Note: The above code assumes that the Google Generative AI library is installed and configured correctly.
# You can install it using pip: `pip install google-generativeai`.