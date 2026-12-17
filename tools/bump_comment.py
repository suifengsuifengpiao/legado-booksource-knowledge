#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
修复版本注释工具 —— 在 bookSourceComment 标注/递增「修复第 N 版」。

为什么需要它：
    用户偏好（书源开发项目指令）：每次修复书源，把「第几个修复版本」写进注释，
    便于回溯这一版改了什么、和上一版差在哪。手工改容易忘、容易写错序号（第3版写成第4版）。
    本脚本自动在注释开头插入/递增版本标记，不碰注释正文。

标记格式：`【修复第 N 版】`（可读、醒目、易正则识别）。已有标记时递增 N，没有时插入 N=1
（或用 --set 指定）。识别已有标记的宽松正则同时兼容「修复第N版」「第N版修复」「vN 修复」。

用法:
    python3 bump_comment.py <书源.json>                    # 递增版本标记, 写回原文件
    python3 bump_comment.py <书源.json> -o out.json         # 递增, 写到新文件
    python3 bump_comment.py <书源.json> --set 4             # 强制设为第 4 版
    python3 bump_comment.py <书源.json> --get               # 只打印当前版本号(无标记打印 0)
    python3 bump_comment.py <书源.json> --dry-run           # 预览改动不写文件
    python3 bump_comment.py --self-test                     # 内置用例自检

书源顶层是数组时取第 1 个书源处理（多书源请拆开逐个处理）。
"""
import sys
import re
import json

# 识别已有版本标记：修复第N版 / 第N版修复 / vN 修复 / 修复vN
PAT = re.compile(r"【修复第\s*(\d+)\s*版】|修复第\s*(\d+)\s*版|第\s*(\d+)\s*版修复|v\s*(\d+)\s*修复|修复v\s*(\d+)", re.I)


def current_version(comment):
    if not isinstance(comment, str):
        return 0
    m = PAT.search(comment)
    if not m:
        return 0
    for g in m.groups():
        if g is not None:
            return int(g)
    return 0


def strip_marker(comment):
    """去掉已有的版本标记（含其后的空格/顿号），返回剩余正文。"""
    if not isinstance(comment, str):
        return ""
    return PAT.sub("", comment, count=1).lstrip(" 　:：-—")


def apply(comment, version):
    body = strip_marker(comment)
    marker = "【修复第 %d 版】" % version
    return (marker + (" " + body if body else "")).strip()


def get_source(raw):
    if isinstance(raw, list):
        return raw[0] if raw else None
    return raw


def self_test():
    c1 = ""
    c2 = "2026-12 站点重构，改走 JSON 接口。"
    c3 = "【修复第 3 版】 2026-12 改走 JSON 接口。"
    c4 = "第 2 版修复：目录分页。"
    checks = [
        ("无标记→第1版", current_version(c1) == 0 and apply(c1, 1).startswith("【修复第 1 版】")),
        ("纯正文→插入标记且保留正文", apply(c2, 1).endswith(c2) and "JSON 接口" in apply(c2, 1)),
        ("已有标记→识别版本号", current_version(c3) == 3),
        ("已有标记→递增替换不叠加", apply(c3, 4).count("【修复第") == 1 and "【修复第 4 版】" in apply(c3, 4)),
        ("宽松格式识别", current_version(c4) == 2),
    ]
    for name, ok in checks:
        print("[%s] %s" % ("PASS" if ok else "FAIL", name))
    print("bump_comment 自检: %d/%d 通过" % (sum(1 for _, o in checks if o), len(checks)))
    return all(o for _, o in checks)


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__.strip())
        sys.exit(0)
    if "--self-test" in args:
        sys.exit(0 if self_test() else 1)
    if not args:
        print("用法见 --help"); sys.exit(2)
    path = args[0]
    if not path.endswith(".json") or not __import__("os").path.isfile(path):
        # 允许非 .json 后缀的书源文件
        import os
        if not os.path.isfile(path):
            print("文件不存在: %s" % path); sys.exit(2)

    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default
    try:
        with open(path, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except Exception as e:
        print("无法读取书源: %s" % e); sys.exit(2)
    src = get_source(raw)
    if not isinstance(src, dict):
        print("书源顶层不是对象/非空数组（空数组或标量）: %s" % type(src).__name__); sys.exit(2)
    cur = current_version(src.get("bookSourceComment", ""))
    if "--get" in args:
        print(cur); sys.exit(0)
    if "--set" in args:
        try:
            new = int(opt("--set"))
        except Exception:
            print("--set 需要一个整数"); sys.exit(2)
    else:
        new = cur + 1
    old_comment = src.get("bookSourceComment", "")
    new_comment = apply(old_comment, new)
    src["bookSourceComment"] = new_comment
    print("版本: 第 %d 版 → 第 %d 版" % (cur, new))
    print("新注释: %s" % new_comment[:160])
    if "--dry-run" in args:
        print("(dry-run: 不写文件)")
        sys.exit(0)
    out = opt("-o", path)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2)
    print("已写入: %s" % out)
    sys.exit(0)


if __name__ == "__main__":
    main()
