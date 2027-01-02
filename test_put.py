"""验证 PUT 接口的 rowcount 语义：改代码前后各跑一次，看 A 的返回值。"""
import json
import urllib.error
import urllib.request
from typing import Any

BASE = "http://127.0.0.1:5000/api/time"

# 成功返回响应 JSON 字典；解析失败时返回 {"raw": 原始文本}
def call(method, url, payload=None, show_body=True)  -> tuple[int, dict[str, Any]]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"},
    )

    if show_body and body is not None:
        print(f"发送体(JSON): {body.decode('utf-8')}")
    elif show_body and body is None:
        print("发送体(JSON): <无请求体>")

    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode("utf-8")
            return r.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"raw": raw}
        return e.code, data

def show_result(name, expected, status, data):
    actual_status = data.get("status")
    msg = data.get("msg", "")
    ok = (status == expected)
    print(f"{name} 结果: HTTP {status}, status={actual_status}, msg={msg}")
    print(f"{name} 判定: {'OK' if ok else 'FAIL'}（预期 HTTP {expected}）")
    return ok

def make_safe_diff(same):
    """找一个不会破坏合法范围、且与 same 不同的值。"""
    total = round(sum(same.values()), 1)
    for delta in (1.0, 0.5, 0.1, -0.1, -0.5, -1.0):
        new_study = round(same["study"] + delta, 1)
        if new_study < 0 or new_study > 24:
            continue
        if round(total + delta, 1) > 24:
            continue
        if new_study == same["study"]:
            continue
        diff = dict(same)
        diff["study"] = new_study
        return diff
    raise RuntimeError("找不到安全的 diff 值，请检查数据库记录是否已经贴近边界")

def find_record(record_id):
    status, data = call("GET", BASE, show_body=False)
    if status != 200:
        return None
    for row in data.get("data", []):
        if row.get("id") == record_id:
            return row
    return None

def main():
    print("=== 0. 获取最新记录 ===")
    status, data = call("GET", BASE, show_body=False)
    if status != 200 or not data.get("data"):
        print(f"表里没数据，先去前端提交一条。当前 GET 返回 {status}")
        return

    print(f"GET 状态码: {status}, 当前数据库记录一共有 {data.get('total')} 条\n")

    row = data["data"][0]
    rid = row["id"]
    same = {
        "sleep": row["sleep_hours"],
        "study": row["study_hours"],
        "fun": row["fun_hours"],
        "sport": row["sport_hours"],
    }
    diff = make_safe_diff(same)
    missing_id = rid + 100000

    print(f"DB 原始行: {row}")
    print(f"目标记录 id={rid}")
    print(f"原值 same={same}")
    print(f"对照组 diff={diff}\n")

    results = []

    print("=== A. 传完全相同的一组值 —— 关键项 ===")
    print("说明：正常情况下应 200；若注释掉 CLIENT.FOUND_ROWS，这里应变成 404")
    s, d = call("PUT", f"{BASE}/{rid}", same)
    results.append(("A 同值更新", show_result("A", 200, s, d)))

    print("\n=== B. 传不同的值 —— 对照组，验证接口本身是通的 ===")
    s, d = call("PUT", f"{BASE}/{rid}", diff)
    results.append(("B 不同值更新", show_result("B", 200, s, d)))

    print(f"\n=== C. 传一个不存在的 id={missing_id} —— 对照组，验证 404 分支还在 ===")
    s, d = call("PUT", f"{BASE}/{missing_id}", same)
    results.append(("C 不存在 id", show_result("C", 404, s, d)))

    print("\n=== D. 把 B 改的值改回去，不污染数据 ===")
    s, d = call("PUT", f"{BASE}/{rid}", same)
    results.append(("D 恢复原值", show_result("D", 200, s, d)))

    print("\n=== E. 恢复后校验 ===")
    restored = find_record(rid)
    restored_ok = (
        restored is not None
        and round(restored["sleep_hours"], 1) == round(same["sleep"], 1)
        and round(restored["study_hours"], 1) == round(same["study"], 1)
        and round(restored["fun_hours"], 1) == round(same["fun"], 1)
        and round(restored["sport_hours"], 1) == round(same["sport"], 1)
    )
    print(f"恢复校验: {'OK' if restored_ok else 'FAIL'}（当前行={restored}）")
    results.append(("E 恢复校验", restored_ok))

    print("\n=== 汇总 ===")
    for name, ok in results:
        print(f"{'OK  ' if ok else 'FAIL'} {name}")
    print(f"通过 {sum(1 for _, ok in results if ok)}/{len(results)}")

if __name__ == "__main__":
    main()