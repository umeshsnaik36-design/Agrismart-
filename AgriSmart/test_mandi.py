import requests
import json

url = "https://api.dharun.dev/v1/mandi/commodities"

params = {
    "state": "Karnataka"
}

try:
    response = requests.get(url, params=params, timeout=30)

    print("Status Code:", response.status_code)

    response.raise_for_status()

    data = response.json()

    print(json.dumps(data, indent=4, ensure_ascii=False))

except Exception as e:
    print("API Error:", e)