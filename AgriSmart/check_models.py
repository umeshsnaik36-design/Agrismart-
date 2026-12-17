import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv(".env", override=True)

key = os.getenv("GEMINI_API_KEY", "").strip()

if not key:
    print("API KEY MISSING")
    raise SystemExit

url = "https://generativelanguage.googleapis.com/v1beta/models"

req = urllib.request.Request(
    url,
    headers={"x-goog-api-key": key}
)

try:
    with urllib.request.urlopen(req, timeout=45) as response:
        result = json.loads(response.read().decode())

    print("GEMINI MODELS AVAILABLE:")

    for model in result.get("models", []):
        if "generateContent" in model.get("supportedGenerationMethods", []):
            print(model["name"])

except Exception as e:
    print("ERROR:", str(e))