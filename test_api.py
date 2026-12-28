'''接口层边界测试。前置条件：app_time.py 已在 127.0.0.1:5000 运行，MySQL 可连。'''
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
    ("字符串", {"sleep": "abc", "study": 1, "fun": 1, "sport": 1}, 400),
    ("None/null", {"sleep": None, "study": 1, "fun": 1, "sport": 1}, 400),
    ("bool", {"sleep": True, "study": 1, "fun": 1, "sport": 1}, 400),
    ("nan", {"sleep": float('nan'), "study": 1, "fun": 1, "sport": 1}, 400),
    ("inf", {"sleep": float('inf'), "study": 1, "fun": 1, "sport": 1}, 400),
    ("缺字段", {"sleep": 1, "study": 1, "fun": 1}, 400),
    ("负数", {"sleep": -1, "study": 99, "fun": 99, "sport": 99}, 400),
    ("空表单", {"sleep": 0, "study": 0, "fun": 0, "sport": 0}, 400),
    ("睡眠为 0", {"sleep": 0, "study": 99, "fun": 99, "sport": 99}, 400),
    ("学习为 0", {"sleep": 8, "study": 0, "fun": 4, "sport": 1}, 200),
    ("四项超过 24 小时", {"sleep": 8, "study": 9, "fun": 9, "sport": 9}, 400),
    ("单项超过 24 小时", {"sleep": 88, "study": 9, "fun": 9, "sport": 9}, 400),
    ("四项正好 24 小时", {"sleep": 8, "study": 9, "fun": 3, "sport": 4}, 200),
    ("保留一位小数", {"sleep": 8.1, "study": 7.9, "fun": 5, "sport": 2.9}, 200),
    ("浮点总和正好 24 小时", {"sleep": 8.1, "study": 7.9, "fun": 5, "sport": 3}, 200),
    ("浮点总和超过 24 小时，容差内", {"sleep": 0.1, "study": 16.1, "fun": 7.7, "sport": 0.1}, 200),
]

for 名称, p, 期望 in cases:
    code, body = post(p)
    print("=" * 60)
    print('OK  ' if code == 期望 else 'FAIL', 名称, code, body)