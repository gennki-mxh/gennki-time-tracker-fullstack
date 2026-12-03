import json
import urllib.error
import urllib.request

URL = "http://127.0.0.1:5000/api/time"


def post(payload):
    req = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:     # 4xx / 5xx 走这里
        return e.code, e.read().decode()


cases = [
    {"sleep": "abc", "study": 1, "fun": 1, "sport": 1},   # 字符串
    {"sleep": None, "study": 1, "fun": 1, "sport": 1},    # null
    {"sleep": True, "study": 1, "fun": 1, "sport": 1},    # 布尔
    {"sleep": 1, "study": 1, "fun": 1},                   # 缺字段
]

for p in cases:
    code, body = post(p)
    print("=" * 60)
    print(p)
    print(code, body[:200].replace("\n", " "))
