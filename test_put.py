"""验证 PUT 接口的 rowcount 语义：改代码前后各跑一次，看 A 的返回值。"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:5000/api/time"


def call(method, url, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=body, method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def main():
    status, data = call("GET", BASE)
    if status != 200 or not data.get("data"):
        print(f"表里没数据，先去前端提交一条。当前 GET 返回 {status}")
        return

    row = data["data"][0]
    rid = row["id"]
    same = {
        "sleep": row["sleep_hours"],
        "study": row["study_hours"],
        "fun": row["fun_hours"],
        "sport": row["sport_hours"],
    }
    diff = dict(same, study=round(same["study"] + 1, 1))

    print(f"目标记录 id={rid}")
    print(f"原值 {same}\n")

    print("A. 传完全相同的一组值 —— 关键项")
    print("   ", call("PUT", f"{BASE}/{rid}", same), "\n")

    print("B. 传不同的值 —— 对照组，验证接口本身是通的")
    print("   ", call("PUT", f"{BASE}/{rid}", diff), "\n")

    print("C. 传一个不存在的 id —— 对照组，验证 404 分支还在")
    print("   ", call("PUT", f"{BASE}/999999", same), "\n")

    print("D. 把 B 改的值改回去，不污染数据")
    print("   ", call("PUT", f"{BASE}/{rid}", same))


if __name__ == "__main__":
    main()
