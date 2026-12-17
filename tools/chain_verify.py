#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JSON API + @js:/<js> 拼 URL 书源的「端到端串联验证器」——补 verify_booksource.py 的盲区。

为什么需要它：
    verify_booksource.py 靠 first_match / urljoin 从 HTML 里抠相对链接来串
    搜索→详情→目录→正文。但全链路 JSON API 站（Next.js/Vue SPA + /api/v1）里
    URL 是 <js>/@js: 规则**现算**出来的（带 book id / 票据 / token），HTML 里根本没有
    href 可抠 —— 那条链直接失效，只能靠真机。本脚本真跑规则拼 URL，把这条链补上：
      1. 搜索接口 → ruleSearch 求值出 bookUrl（含 JS/JSONPath）
      2. bookUrl → ruleBookInfo 求值出 tocUrl
      3. tocUrl → ruleToc 求值出 chapterUrl
      4. chapterUrl → ruleContent 求值出正文 + nextContentUrl
    每一跳打印真实 URL 与合法性断言（绝对地址 / 不含 undefined / 不混拼搜索 URL 后面）。

baseUrl 语义（关键）：JS 规则里 baseUrl = 当前请求 URL（detail/toc/chapter 各不同），
    不是站点根。本脚本按真机语义注入（见 EVAL_JS 的 ctx.baseUrl = 当前跳 URL）。
    若书源把 baseUrl 当站点根拼，本脚本会在对应跳报 FAIL —— 这正是本地模拟该抓的。

边界（诚实声明）：
    - Node V8 ≠ Rhino：只做 URL 拼接/字段求值的近似执行，抓不了 java.* 在 3.25 是否真存在。
    - 签名/票据/多镜像站：JS 若调 java.connect/ajax 取票据，桩返回空 → 可能 FAIL；这类站
      仍以真机五项调试为准，本脚本给的是「离线能验的部分」。
    - 只验 4 条链接链 + 首章正文非空，不验发现/完整分页/全部章节。

用法:
    python3 chain_verify.py <书源.json> [--keyword 系统] [--fixtures DIR] [--timeout 30]
    python3 chain_verify.py --self-test        # 内置夹具自检, 全过 exit 0

    --fixtures DIR: 离线回放模式。目录里放 search.json / book.json / toc.json / content.json,
                    用它们代替真实 HTTP（无网络/CI 回归用）。文件名对应四跳。
"""
import sys
import os
import re
import json
import shutil
import subprocess
import tempfile


def find_node():
    return shutil.which("node")


# ---- 轻量 JSONPath 子集: $.a.b / $[0] / $.data.items / 数组索引。覆盖书源常见形态, ----
# ---- 不引第三方依赖(unittest/CI 环境可能没装 jsonpath_ng)。复杂表达式回退 "@js:" 由用户自己写。 ----
def jpath(obj, expr):
    if not isinstance(expr, str):
        return None
    e = expr.strip()
    if e.startswith("@json:"):
        e = e[6:]
    if e.startswith("@js:"):
        return None  # JS 走 EVAL_JS
    e = re.sub(r"^\$", "", e)
    cur = obj
    # 逐段解析: .name 或 [0] 或 ['key']
    for m in re.finditer(r"\.([A-Za-z_$][\w$]*)|\[(\d+)\]|\['([^']+)'\]", e):
        if cur is None:
            return None
        if m.group(1) is not None:
            key = m.group(1)
            cur = cur.get(key) if isinstance(cur, dict) else None
        elif m.group(2) is not None:
            idx = int(m.group(2))
            cur = cur[idx] if isinstance(cur, (list, str)) and idx < len(cur) else None
        else:
            key = m.group(3)
            cur = cur.get(key) if isinstance(cur, dict) else None
    return cur


# ---- Node vm 执行单条 JS 规则; ctx 注入 baseUrl/result/key/page(真机内置变量) ----
NODE_EVAL = r"""
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const cfg = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const ctx = {
  result: cfg.result, baseUrl: String(cfg.baseUrl || ''), src: String(cfg.src || ''),
  key: String(cfg.key || ''), page: Number(cfg.page || 1),
  java: { connect: () => ({ body: () => '', url: () => cfg.baseUrl || '' }),
          ajax: () => '', get: () => '', getString: () => '', getVariable: () => '' },
  source: { getKey: () => String(cfg.baseUrl || ''), getVariable: () => '', setVariable: () => {} },
  cookie: { getCookie: () => '', getKey: () => '', setCookie: () => {}, replaceCookie: () => {}, removeCookie: () => {} },
  cache: { get: () => '', put: () => {}, delete: () => {} },
  console: { log: () => {} },
};
let out;
try { out = vm.runInNewContext(cfg.code, ctx, { timeout: 5000 }); }
catch (e) { process.stdout.write(JSON.stringify({ ok: false, error: String(e && e.message || e) })); process.exit(0); }
let ser;
try { ser = JSON.stringify(out === undefined ? null : out); }
catch (e) { ser = JSON.stringify(String(out)); }
process.stdout.write(JSON.stringify({ ok: true, value: out === undefined ? null : out, ser: ser }));
"""


def eval_js(node, code, result, base_url, key="", page=1, src=""):
    d = tempfile.mkdtemp(prefix="chain_js_")
    try:
        cfg = {"code": code, "result": result, "baseUrl": base_url, "key": key, "page": page, "src": src}
        with open(os.path.join(d, "cfg.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
        with open(os.path.join(d, "eval.js"), "w", encoding="utf-8") as f:
            f.write(NODE_EVAL)
        try:
            p = subprocess.run([node, os.path.join(d, "eval.js"), os.path.join(d, "cfg.json")],
                               capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            return None, "JS 执行超时(20s)，可能有死循环或 java.* 桩卡住"
        if p.returncode != 0 or not p.stdout.strip():
            return None, "JS 执行失败: " + (p.stderr or "")[:200]
        r = json.loads(p.stdout)
        if not r.get("ok"):
            return None, "JS 异常: " + r.get("error", "")
        return r.get("value"), None
    finally:
        shutil.rmtree(d, ignore_errors=True)


def eval_rule(node, rule, data, base_url, key="", page=1):
    """对一段规则求值。rule 可为 @json: / @js: / <js>...</js> / 普通 JSONPath / 字面串。"""
    if rule is None:
        return None, None
    r = str(rule).strip()
    if r.startswith("@json:") or r.startswith("$"):
        return jpath(data, r), None
    if r.startswith("@js:"):
        return eval_js(node, r[4:], data, base_url, key, page, src=json.dumps(data, ensure_ascii=False) if isinstance(data, (dict, list)) else str(data))
    m = re.search(r"<js>(.*?)</js>", r, re.S)
    if m:
        return eval_js(node, m.group(1), data, base_url, key, page, src=json.dumps(data, ensure_ascii=False) if isinstance(data, (dict, list)) else str(data))
    # 普通选择器在本脚本里不解析（那是 test_parse 的活）; JSON 数据下当 key 取一次
    return jpath(data, r), None


def bare_url(u):
    """剥 URL 行内选项 ,{...} 与 {{page}}/{{key}} 模板 -> 可请求 URL。"""
    if not isinstance(u, str):
        return ""
    i = u.find(",{")
    s = u[:i] if i > -1 else u
    return s.replace("{{page}}", "1")


def http_get(url, ua, timeout):
    import urllib.request
    import gzip
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/json, text/html, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    return raw.decode("utf-8", errors="replace")


def as_json(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def is_abs(u):
    return isinstance(u, str) and bool(re.match(r"^https?://[^/]+/", u))


def is_clean_url(u, base_url=""):
    """真机可用的绝对 API URL。判据（避免误杀合法 query）：
      - 不含 undefined/null（拼串时字段缺失的典型症状）；
      - **baseUrl 当站点根的症状**：baseUrl = 当前请求 URL（常带 `?q=xxx`），拿它拼
        `+ '/api/x'` 得到 `...?q=xxx/api/x` —— 结果 URL 会以「当前跳 URL」为完整前缀。
        例：base=`https://host/api/search?q=系统` → 错拼 `...?q=系统/api/books/1`。
        只认“结果以带查询串的 base 为前缀”，不认“query 值里含 /”——因为 `?q=foo/bar`
        这类合法 query 完全正常，早期版本按 query 里有 / 一刀切属于误杀（独立审查发现）。
    正常 API URL 不以「带 ? 的上一跳 URL」为前缀，故该判据零误杀。"""
    if not is_abs(u):
        return False
    if "undefined" in u or "null" in u:
        return False
    if base_url and "?" in base_url and u.startswith(base_url) and u != base_url:
        return False  # 以带查询串的上一跳 URL 为前缀 = 把 baseUrl 当站点根拼了
    return True


def run_chain(src, node, keyword, fixtures_dir, timeout):
    """返回 (results, ok)。results 为逐跳断言列表。"""
    results = []
    def check(name, cond, detail=""):
        results.append((name, bool(cond), detail))
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
    try:
        hdr = json.loads(src.get("header", "{}") or "{}")
        ua = hdr.get("User-Agent", ua)
    except Exception:
        pass

    def fetch(url, fixture_name):
        if fixtures_dir:
            fp = os.path.join(fixtures_dir, fixture_name)
            with open(fp, encoding="utf-8") as f:
                return f.read()
        return http_get(url, ua, timeout)

    # 1) 搜索
    su_raw = src.get("searchUrl", "")
    su = bare_url(su_raw).replace("{{key}}", __import__("urllib.parse", fromlist=["quote"]).quote(keyword))
    print("[1/4 搜索]", su)
    d1 = as_json(fetch(su, "search.json"))
    if d1 is None:
        check("搜索接口返回 JSON", False, "非 JSON（可能需 cookie/签名，本脚本只验 JSON API 站）")
        return results, False
    rs = src.get("ruleSearch") or {}
    if isinstance(rs, str):
        try: rs = json.loads(rs)
        except Exception: rs = {}
    bl = jpath(d1, rs.get("bookList", "$.data.items")) or (d1.get("data", {}).get("items") if isinstance(d1.get("data"), dict) else None) or []
    check("搜索返回 >=1 条", len(bl) >= 1, "本页 %d 条" % (len(bl) if bl else 0))
    if not bl:
        return results, False
    item = bl[0]
    row = {}
    for k, v in rs.items():
        if k == "bookList":
            continue
        row[k], _ = eval_rule(node, v, item, su)
    book_url = row.get("bookUrl")
    print("  首条:", row.get("name"), "|", row.get("author"))
    print("  bookUrl =>", book_url)
    check("bookUrl 非空", bool(book_url))
    check("bookUrl 是干净的绝对地址", is_clean_url(book_url, su), str(book_url))
    check("bookUrl 不含 undefined", not (isinstance(book_url, str) and "undefined" in book_url))

    # 2) 详情
    if not is_clean_url(book_url, su):
        check("bookUrl 可用于下一跳", False, str(book_url))
        return results, False
    print("[2/4 详情]", book_url)
    d2 = as_json(fetch(book_url, "book.json"))
    if d2 is None:
        check("详情接口返回 JSON", False)
        return results, False
    bi = src.get("ruleBookInfo") or {}
    if isinstance(bi, str):
        try: bi = json.loads(bi)
        except Exception: bi = {}
    info = {}
    for k, v in bi.items():
        info[k], _ = eval_rule(node, v, d2, book_url)
    toc_url = info.get("tocUrl")
    print("  书名:", info.get("name"), "| 作者:", info.get("author"))
    print("  tocUrl =>", toc_url)
    check("详情 name 非空", bool(info.get("name")))
    check("tocUrl 是干净的绝对地址", is_clean_url(toc_url, book_url), str(toc_url))
    check("tocUrl 不含 undefined", not (isinstance(toc_url, str) and "undefined" in toc_url))

    # 3) 目录
    if not is_clean_url(toc_url, book_url):
        check("tocUrl 可用于下一跳", False, str(toc_url))
        return results, False
    print("[3/4 目录]", toc_url)
    d3 = as_json(fetch(toc_url, "toc.json"))
    if d3 is None:
        check("目录接口返回 JSON", False)
        return results, False
    tc = src.get("ruleToc") or {}
    if isinstance(tc, str):
        try: tc = json.loads(tc)
        except Exception: tc = {}
    chap_list = jpath(d3, tc.get("chapterList", "$.data")) or (d3.get("data") if isinstance(d3.get("data"), list) else None) or []
    check("目录章节 >=1", len(chap_list) >= 1, "%d 章" % len(chap_list))
    if not chap_list:
        return results, False
    c0 = {}
    for k, v in tc.items():
        if k == "chapterList":
            continue
        c0[k], _ = eval_rule(node, v, chap_list[0], toc_url)
    ch_url = c0.get("chapterUrl")
    print("  首章:", c0.get("chapterName"))
    print("  chapterUrl =>", ch_url)
    check("chapterUrl 是干净的绝对地址", is_clean_url(ch_url, toc_url), str(ch_url))
    check("chapterUrl 不含 undefined", not (isinstance(ch_url, str) and "undefined" in ch_url))

    # 4) 正文
    if not is_clean_url(ch_url, toc_url):
        check("chapterUrl 可用于下一跳", False, str(ch_url))
        return results, False
    print("[4/4 正文]", ch_url)
    d4 = as_json(fetch(ch_url, "content.json"))
    if d4 is None:
        check("正文接口返回 JSON", False)
        return results, False
    rc = src.get("ruleContent") or {}
    if isinstance(rc, str):
        try: rc = json.loads(rc)
        except Exception: rc = {}
    content, err = eval_rule(node, rc.get("content", ""), d4, ch_url)
    if err:
        check("正文求值无异常", False, err)
    content_s = str(content or "")
    print("  正文长度=", len(content_s), " 前50字:", re.sub(r"<br>", " ", content_s)[:50])
    check("正文非空", len(content_s) > 20)
    check("正文无错误响应", not re.search(r"分页参数无效|not-found|404|章节不存在", content_s))
    return results, all(ok for _, ok, _ in results)


def self_test():
    # 判据单测(不依赖 Node): is_clean_url 必须拦「以带 query 的 base 为前缀」的错拼,
    # 同时放行「query 值里含 / 的合法 URL」(独立审查 P0: 早期按 query 里有 / 一刀切会误杀)。
    _judge = [
        ("错拼: baseURL当站点根", is_clean_url("https://h/api/search?q=x/api/books/1", "https://h/api/search?q=x"), False),
        ("合法: query 值含 /", is_clean_url("https://h/api/search?q=foo/bar", "https://h/api/books/1"), True),
        ("合法: redirect 参数带路径", is_clean_url("https://h/go?id=a&redirect=/novel/1", "https://h/search?q=x"), True),
        ("含 undefined", is_clean_url("https://h/api/books/undefined", ""), False),
        ("干净绝对地址", is_clean_url("https://h/api/books/1/chapters", "https://h/search?q=x"), True),
    ]
    judge_ok = all(got == want for _, got, want in _judge)
    print("[%s] is_clean_url 判据单测(%d 项)" % ("PASS" if judge_ok else "FAIL", len(_judge)))
    if not judge_ok:
        return 1  # 判据坏了, 无论有没有 Node 都红

    node = find_node()
    if not node:
        print("[SKIP] 未检测到 Node, 跳过 chain_verify 串联自检")
        return 2  # rc=2 = SKIP, run_evals 的 --self-test 分支据此不计失败（与 js_layer 对齐）
    # 内置夹具: 一个最小 JSON API 书源 + 四份响应, 模拟爱丽丝书屋形态
    src = {
        "bookSourceName": "self-test", "bookSourceUrl": "https://example.com", "bookSourceType": 0,
        "header": '{"User-Agent":"Mozilla/5.0"}',
        "searchUrl": "https://example.com/api/search?q={{key}}",
        "ruleSearch": {"bookList": "$.data.items", "name": "@js:result.title",
                       "author": "@js:result.author",
                       "bookUrl": "@js:'https://example.com/api/books/'+result.id"},
        "ruleBookInfo": {"name": "@js:result.title", "author": "@js:result.author",
                         "tocUrl": "@js:'https://example.com/api/books/'+result.id+'/chapters'"},
        "ruleToc": {"chapterList": "$.data", "chapterName": "@js:result.title",
                    "chapterUrl": "@js:'https://example.com/api/chapters/'+result.id"},
        "ruleContent": {"content": "@js:result.text"},
    }
    fixtures = {
        "search.json": json.dumps({"data": {"items": [
            {"id": 1, "title": "书1", "author": "甲"},
            {"id": 2, "title": "书2", "author": "乙"},
            {"id": 3, "title": "书3", "author": "丙"},
            {"id": 4, "title": "书4", "author": "丁"},
            {"id": 5, "title": "书5", "author": "戊"}]}}),
        "book.json": json.dumps({"id": 1, "title": "书1", "author": "甲"}),
        "toc.json": json.dumps({"data": [{"id": 10, "title": "第1章"}, {"id": 11, "title": "第2章"}]}),
        "content.json": json.dumps({"text": "第一章正文内容" * 20}),
    }
    d = tempfile.mkdtemp(prefix="chain_selftest_")
    try:
        for n, c in fixtures.items():
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                f.write(c)
        res, ok = run_chain(src, node, "系统", d, 10)
        passed = sum(1 for _, o, _ in res if o)
        print("=" * 54)
        print("chain_verify 自检: %d/%d 通过" % (passed, len(res)))
        for name, o, detail in res:
            print("[%s] %s%s" % ("PASS" if o else "FAIL", name, (" | " + detail) if detail and not o else ""))
        # 反例标本(护栏的护栏): 把 bookUrl 改成 baseUrl(搜索URL) + '/api/books/'+id 的错误写法,
        # 必须被 is_clean_url 拦下(查询串后混进路径)。若有人把断言放松回 is_abs, 这里立刻变红。
        bad = json.loads(json.dumps(src))
        bad["ruleSearch"]["bookUrl"] = "@js:baseUrl+'/api/books/'+result.id"
        d2 = tempfile.mkdtemp(prefix="chain_selftest_bad_")
        try:
            for n, c in fixtures.items():
                with open(os.path.join(d2, n), "w", encoding="utf-8") as f:
                    f.write(c)
            res2, ok2 = run_chain(bad, node, "系统", d2, 10)
            bad_caught = (not ok2) and any((not o) and ("bookUrl" in n) for n, o, _ in res2)
            print("[%s] 反例: baseUrl当站点根拼bookUrl必须被拦" % ("PASS" if bad_caught else "FAIL"))
            return 0 if (ok and bad_caught) else 1
        finally:
            shutil.rmtree(d2, ignore_errors=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__.strip())
        sys.exit(0)
    if "--self-test" in args:
        sys.exit(self_test())  # 0=全过 1=失败 2=缺Node跳过
    if not args:
        print("用法见 --help"); sys.exit(2)
    path = args[0]
    if not os.path.isfile(path):
        print("书源文件不存在: %s" % path); sys.exit(2)

    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default
    keyword = opt("--keyword", "系统")
    fixtures = opt("--fixtures")
    timeout = int(opt("--timeout", "30"))
    node = find_node()
    if not node:
        print("需要 Node（JS 规则求值）; 请安装 node 或用 --self-test 检查环境")
        sys.exit(2)
    try:
        with open(path, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except Exception as e:
        print("无法解析书源 JSON: %s" % e); sys.exit(2)
    src = raw[0] if (isinstance(raw, list) and raw) else (raw if not isinstance(raw, list) else None)
    if not isinstance(src, dict):
        print("书源顶层不是对象/非空数组（空数组或标量）: %s" % type(src).__name__); sys.exit(2)
    try:
        timeout = int(timeout)
    except Exception:
        print("--timeout 需为整数"); sys.exit(2)
    res, ok = run_chain(src, node, keyword, fixtures, timeout)
    print("\n" + "=" * 54)
    print("结论: %s（%d/%d 断言通过）" % ("串联链全部通过" if ok else "存在失败项",
                                     sum(1 for _, o, _ in res if o), len(res)))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
