import urllib.request
import json

req = urllib.request.Request(
    'https://api.groq.com/openai/v1/models',
    headers={'Authorization': 'Bearer AQ.Ab8RN6IH0mWI4D8m7GOSR0IgyOPp2B3JaJx4NT1gS3JsgVy3gQ'}
)
try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())
        for m in data.get('data', []):
            print(m.get('id'))
except Exception as e:
    print('Error:', e)
