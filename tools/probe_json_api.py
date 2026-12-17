#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JSON API 站侦察探针：多镜像探测 + 响应头/票据字段取证 + 返回结构识别。

为什么需要它：
    SPA + /api/v1 站常有多个镜像域名、且带「阅读票据 / X-Reader-Token / 签名」等机制
    （爱丽丝书屋实证：PickApi 多镜像探测 + 票据 + rc4-drop256 解密）。写书源前必须先回答：
      ① 哪些镜像域名真的可达（不是 DNS 解析就算，要带 UA 实请求）？
      ② 响应头/响应体里有哪些票据/token 字段，是每次变还是固定？
      ③ 返回是不是 JSON、顶层结构长什么样（决定 JSONPath 怎么写）？
    本脚本一次性把这三件事取证出来，避免凭 structure 猜规则。

用法:
    python3 probe_json_api.py <url> [<url2> ...] [--cookie "k=v"] [--ua "Mozilla/5.0 ..."]
    python3 probe_json_api.py --self-test

    <url> 可写多个候选镜像；逐个请求并汇总。
    输出每个 URL：HTTP 状态 / 最终 URL(重定向) / 关键响应头 / JSON 顶层字段 / 疑似票据字段。
    疑似票据字段 = 键名含 token/ticket/sign/key/auth/nonce/ts 且值为非空标量的项（递归扫前 3 层）。
"""
import sys
import re
import json
import gzip


def find_headers():
    """返回若干候选键的响应头取证（不打印 cookie 全值，防泄密）。"""
    keys = {"server", "set-cookie", "content-type", "content-encoding", "x-reader-token",
            "x-token", "authorization", "cf-ray", "location"}
    return keys


def collect_tickets(obj, depth=0, maxdepth=3):
    """递归找疑似票据字段：键名含 token/ticket/sign/key/auth/nonce/timestamp 且值为标量。"""
    out = []
    if depth > maxdepth:
        return out
    pat = re.compile(r"token|ticket|sign|secret|auth|nonce|timestamp|\bkey\b|\bts\b", re.I)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if pat.search(str(k)) and isinstance(v, (str, int, bool)) and v not in ("", 0, False):
                sv = str(v)
                out.append("%s=%s" % (k, sv[:40] + ("…" if len(sv) > 40 else "")))
            elif isinstance(v, (dict, list)):
                out.extend(collect_tickets(v, depth + 1, maxdepth))
    elif isinstance(obj, list) and obj:
        out.extend(collect_tickets(obj[0], depth + 1, maxdepth))
    return out[:20]


def probe(url, ua, cookie, timeout):
    import urllib.request
    import urllib.error
    print("=" * 60)
    print("URL:", url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua, **({"Cookie": cookie} if cookie else {})})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            final_url = resp.geturl()
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read()
            if hdrs.get("content-encoding") == "gzip":
                raw = gzip.decompress(raw)
    except urllib.error.HTTPError as e:
        status = e.code
        final_url = url
        hdrs = {k.lower(): v for k, v in e.headers.items()}
        raw = e.read()
    except Exception as e:
        print("  请求失败:", e)
        return False
    print("  状态: %s  最终URL: %s" % (status, final_url))
    for k in sorted(find_headers()):
        if k in hdrs:
            v = hdrs[k]
            if k == "set-cookie":
                v = "; ".join(c.split("=")[0] + "=…" for c in str(v).split(";") if "=" in c)
            print("  header[%s]: %s" % (k, str(v)[:160]))
    text = raw.decode("utf-8", errors="replace")
    try:
        data = json.loads(text)
        print("  JSON: 是  顶层类型: %s" % type(data).__name__)
        if isinstance(data, dict):
            print("  顶层字段: %s" % ", ".join(list(data.keys())[:30]))
        elif isinstance(data, list) and data:
            print("  数组长度: %d  首元素字段: %s" % (len(data), ", ".join(list(data[0].keys())[:20]) if isinstance(data[0], dict) else type(data[0]).__name__))
        tickets = collect_tickets(data)
        print("  疑似票据字段: %s" % (", ".join(tickets) if tickets else "无"))
    except Exception:
        print("  JSON: 否（HTML 或加密串）  前 120 字: %s" % text[:120].replace("\n", " "))
        # 非 JSON 时也扫文本里的 token=... 形态
        toks = re.findall(r"(token|ticket|sign|key|nonce)[\"'=:\s]+([A-Za-z0-9._-]{8,})", text, re.I)
        if toks:
            print("  文本疑似票据: %s" % ", ".join("%s=%s" % (a, b[:30]) for a, b in toks[:10]))
    return status == 200


def self_test():
    # 纯函数自检: collect_tickets 的命中/不命中, 不依赖网络
    hit = collect_tickets({"code": 0, "data": {"x-reader-token": "abc12345",
                                               "token": "xyz", "list": [{"sign": "s1"}]}})
    miss = collect_tickets({"code": 0, "data": {"title": "书名", "chapters": 3}})
    ok1 = any("x-reader-token" in x for x in hit) and any("sign" in x for x in hit)
    ok2 = not miss
    print("[%s] 票据字段命中(token/sign/嵌套)" % ("PASS" if ok1 else "FAIL"))
    print("[%s] 普通字段不误报" % ("PASS" if ok2 else "FAIL"))
    print("probe_json_api 自检: %d/2 通过" % (int(ok1) + int(ok2)))
    return ok1 and ok2


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__.strip())
        sys.exit(0)
    if "--self-test" in args:
        sys.exit(0 if self_test() else 1)
    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default
    ua = opt("--ua", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36")
    cookie = opt("--cookie")
    # 位置参数才是 URL；--ua/--cookie 的值要排除, 否则被当 URL 请求(独立审查 P1)
    value_tokens = {ua, cookie} if cookie else {ua}
    urls = [a for a in args if not a.startswith("--") and a not in value_tokens]
    if not urls:
        print("用法见 --help"); sys.exit(2)
    results = [probe(u, ua, cookie, 20) for u in urls]
    print("\n" + "=" * 60)
    print("汇总: %d/%d 个镜像返回 200" % (sum(1 for r in results if r), len(results)))
    sys.exit(0)


if __name__ == "__main__":
    main()
