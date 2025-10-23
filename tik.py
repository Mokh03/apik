import os
from google import genai
from google.genai.types import GenerateContentConfig, ToolConfig, FunctionCallingConfig, FunctionCallingConfigMode

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise EnvironmentError("GEMINI_API_KEY environment variable is not set. Please set it to your Gemini API key.")
client = genai.Client(api_key=api_key)

# List models (handy to confirm 2.0 access)
models = list(client.models.list())
print("[INFO] Available models:", [m.name for m in models])

# ✅ Use the full model id
model_id = "models/gemini-2.0-flash"

# Quick text-only call (no tools) – fine as a smoke test
res = client.models.generate_content(
    model=model_id,
    contents="Tell me 1 good fact about Nuremberg."
)
print("FACT:", res.text)

# ✅ Define tool
weather_function = {
    "name": "get_weather_forecast",
    "description": "Retrieves the weather for a given location and date.",
    "parameters": {
        "type": "object",
        "properties": {
            "location": {"type": "string", "description": "City, e.g., Berlin, DE"},
            "date": {"type": "string", "description": "YYYY-MM-DD"},
        },
        "required": ["location", "date"],
    },
}

# ✅ Config with tools; optionally force a tool call
config = GenerateContentConfig(
    system_instruction="You are a helpful assistant that uses tools to access weather.",
    tools=[{"function_declarations": [weather_function]}],
    tool_config=ToolConfig(function_calling_config=FunctionCallingConfig(mode=FunctionCallingConfigMode.ANY)),  # force a tool call
)

# ❌ Previously you called without config; that returns plain text.
# ✅ Call WITH config so the model can emit a function call
response = client.models.generate_content(
    model=model_id,
    config=config,
    contents="What's the weather in Berlin today?"
)

# Print the function call (if any)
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
print("TOOL CALL:", fn_call or "No function call")
