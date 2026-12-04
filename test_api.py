import json
import urllib.error
from urllib.request import Request, urlopen

url = "http://127.0.0.1:5000/api/time"
data = {"sleep": 8, "study": 3, "fun": 2, "sport": 1}

request = Request(
    url,
    data=json.dumps(data).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

try:
    with urlopen(request) as response:
        body = json.loads(response.read().decode("utf-8"))
        print(response.status, json.dumps(body, ensure_ascii=False, indent=2))
        assert response.status == 200, f"期望 200，实际 {response.status}"
except urllib.error.HTTPError as e:
    print(e.code, e.read().decode("utf-8"))
