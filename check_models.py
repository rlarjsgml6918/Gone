import os
import urllib.request
import json
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    raise SystemExit("GROQ_API_KEY가 설정되지 않았습니다. .env 파일을 확인해주세요.")

req = urllib.request.Request(
    'https://api.groq.com/openai/v1/models',
    headers={'Authorization': f'Bearer {api_key}', 'User-Agent': 'geonis-stock-vibe/1.0'}
)
try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())
        for m in data.get('data', []):
            print(m.get('id'))
except Exception as e:
    print('Error:', e)
