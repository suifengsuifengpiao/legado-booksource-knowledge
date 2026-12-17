#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五项调试报告生成器 —— 把「搜索/发现/详情/目录/正文」的实际返回整理成结构化报告骨架。

为什么需要它：
    项目交付要求报告逐项写明「输入 → App 实际返回摘要 → 结论」+ 截图清单 + 未通过项/风险。
    手工拼容易漏项，尤其容易只报通过项、隐去失败项。本脚本强制五项齐全：任何一项没喂数据
    就标「未验证」，并在末尾列出所有未通过/未验证项，**不允许静默省略**。

输入: 一个 JSON 文件（每项可选）：
  {
    "source_name": "🌸爱丽丝书屋", "site": "https://...", "app_version": "legado 3.25",
    "device": "Android 12 模拟器 / 真机", "say": "第4版",
    "items": {
      "search":  {"input": "系统", "summary": "返回 20 条，首条《XXX》/作者", "verdict": "pass", "shot": "调试-01-搜索.png"},
      "explore": {"input": "系统::https://...", "summary": "...", "verdict": "pass", "shot": "调试-02-发现.png"},
      "detail":  {"input": "https://...", "summary": "书名/作者/封面/最新章节齐全", "verdict": "pass", "shot": "调试-03-详情.png"},
      "toc":     {"input": "++https://...", "summary": "共 320 章，与页面一致", "verdict": "fail", "reason": "只出第一页", "shot": "调试-04-目录.png"},
      "content": {"input": "--https://...", "summary": "正文首 50 字...", "verdict": "pending", "reason": "目录未过，正文待验", "shot": ""}
    },
    "risks": ["该站新增 Cloudflare，需人工过盾"]
  }
  verdict: pass=通过 / fail=未通过 / pending 或缺项=未验证。
  summary 填「App 实际返回摘要」（前几条书名/章节名/正文前50字），不是规则描述。
  evidence(可选, v1.16.1 新增): 证据通道分级, 防把「自查全绿」写成「已验证」——
    device=真机实测(App 内实际返回/截图) / cross=交叉验证(两道本地脚本互证) /
    self=自查(单道本地脚本)。缺省按 device 处理以兼容旧输入, 但**强烈建议逐项显式填写**。
    视觉/文本复核等人工二次确认属于 cross 或 device, 需在 note 里写明复核人/方式。

用法:
    python3 make_debug_report.py <input.json> [-o 报告.md]
    python3 make_debug_report.py --self-test       # 内置用例自检, 全过 exit 0

输出: Markdown 报告文本（stdout 或 -o 指定文件）。缺项自动标未验证并计入末尾清单。
"""
import sys
import json

ITEMS = [
    ("search", "调试搜索", "直接输入关键字"),
    ("explore", "调试发现", "系统:: + 发现页 URL"),
    ("detail", "调试详情页", "直接输入详情页 URL"),
    ("toc", "调试目录页", "++ + 目录页 URL"),
    ("content", "调试正文页", "-- + 正文页 URL"),
]
VERDICT_CN = {"pass": "通过", "fail": "未通过", "pending": "未验证"}
# 证据通道分级: 交付结论必须真机实测, 自查/交叉验证不得冒充通过(v1.16.1)
EVIDENCE_CN = {
    "device": "真机实测",
    "cross": "交叉验证",
    "self": "自查",
}
EVIDENCE_RANK = {"device": 3, "cross": 2, "self": 1}
SHOT_DEFAULT = {
    "search": "调试-01-搜索.png", "explore": "调试-02-发现.png",
    "detail": "调试-03-详情.png", "toc": "调试-04-目录.png", "content": "调试-05-正文.png",
}


def build(data):
    items = data.get("items") or {}
    if not isinstance(items, dict):
        items = {}  # items 畸形（数组/标量）时按"全未验证"处理，不崩
    lines = []
    lines.append("# 调试报告：%s" % data.get("source_name", "（未命名书源）"))
    lines.append("")
    lines.append("- 目标站点：%s" % data.get("site", "（未填写）"))
    lines.append("- App 版本：%s" % data.get("app_version", "（未填写）"))
    lines.append("- 设备/环境：%s" % data.get("device", "（未填写）"))
    if data.get("say"):
        lines.append("- 修复版本：%s" % data["say"])
    lines.append("")
    lines.append("## 五项调试")
    lines.append("")
    lines.append("| 调试项 | 输入约定 | 实际输入 | App 返回摘要 | 结论 | 证据通道 | 截图 |")
    lines.append("|---|---|---|---|---|---|---|")
    problems = []
    weak_pass = []   # verdict=pass 但证据通道非真机 —— 不算交付通过,必须显式列出
    for key, name, convention in ITEMS:
        it = items.get(key)
        if not isinstance(it, dict) or not it.get("summary"):
            verdict, summary, inp, shot, ev = "pending", "（未提供实际返回，判未验证）", "（未填写）", "", ""
        else:
            verdict = it.get("verdict", "pending")
            summary = it.get("summary", "")
            inp = it.get("input", "（未填写）")
            shot = it.get("shot", "")
            ev = it.get("evidence", "device")  # 缺省 device 兼容旧输入
        vcn = VERDICT_CN.get(verdict, "未验证")
        ecn = EVIDENCE_CN.get(ev, "真机实测(缺省)")
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" %
                     (name, convention, inp, summary, vcn, ecn, shot or "（无）"))
        if verdict != "pass":
            reason = (it.get("reason") if isinstance(it, dict) else "") or ""
            problems.append("- **%s**：%s%s" % (name, vcn, ("—— " + reason) if reason else ""))
        elif EVIDENCE_RANK.get(ev, 3) < EVIDENCE_RANK["device"]:
            weak_pass.append("- **%s**：结论写\"通过\"，但证据通道仅为%s——**不算真机通过**，交付时不得标为已验证" %
                             (name, ecn))
    lines.append("")
    # 证据分级小结: 明确「自查/交叉验证 ≠ 真机通过」,这是「只有自查没有独立复查」质疑的护栏
    lines.append("## 证据分级小结")
    lines.append("")
    lines.append("> 证据通道：**真机实测 > 交叉验证 > 自查**。交付结论必须以真机实测为准；"
                 "仅本地脚本自查/交叉验证通过的项，不能冒充「App 内已验证」。")
    lines.append("")
    if weak_pass:
        lines.extend(weak_pass)
    else:
        lines.append("- 所有标\"通过\"的项均注明为真机实测（或已逐项显式填写证据通道）。")
    lines.append("")
    # 截图清单
    lines.append("## 截图文件清单")
    lines.append("")
    for key, name, _ in ITEMS:
        it = items.get(key) if isinstance(items.get(key), dict) else {}
        shot = (it or {}).get("shot") or SHOT_DEFAULT[key]
        got = "有" if (it or {}).get("shot") else "缺"
        lines.append("- %s：%s（%s）" % (name, shot, got))
    lines.append("")
    # 未通过/未验证项 —— 强制列出, 不许隐去
    lines.append("## 未通过项与已知风险")
    lines.append("")
    if problems:
        lines.extend(problems)
    else:
        lines.append("- 五项均通过，无未通过项。")
    for r in (data.get("risks") or []):
        lines.append("- 已知风险：%s" % r)
    lines.append("")
    lines.append("> 结论以 App 内实际返回为准；「未验证」不等于「通过」。")
    return "\n".join(lines), problems


def self_test():
    # 正例: 五项齐全且全通过 → 无未通过项
    good = {"source_name": "T", "items": {
        k: {"input": "x", "summary": "返回正常", "verdict": "pass"} for k, _, _ in ITEMS}}
    gtext, gp = build(good)
    ok1 = ("五项均通过" in gtext) and not gp
    # 反例: 故意缺 content + 一项 fail → 必须列出未验证/未通过，不许静默省略
    bad = {"source_name": "T", "items": {
        "search": {"input": "x", "summary": "20条", "verdict": "pass"},
        "toc": {"input": "x", "summary": "只出第一页", "verdict": "fail", "reason": "分页漏了"}}}
    btext, bp = build(bad)
    ok2 = (len(bp) == 4) and any("未验证" in p for p in bp) and any("未通过" in p for p in bp)
    # 反例(v1.16.1): 五项都写 pass, 但正文证据通道只有 self(自查) → 必须被标「不算真机通过」
    weak = {"source_name": "T", "items": {
        k: {"input": "x", "summary": "正常", "verdict": "pass", "evidence": "self"} for k, _, _ in ITEMS}}
    wtext, _ = build(weak)
    ok3 = ("不算真机通过" in wtext) and ("自查" in wtext)
    # 正例: 五项 pass 且全部 device → 不得出现 weak_pass 警示
    strong = {"source_name": "T", "items": {
        k: {"input": "x", "summary": "正常", "verdict": "pass", "evidence": "device"} for k, _, _ in ITEMS}}
    stext, _ = build(strong)
    ok4 = ("不算真机通过" not in stext) and ("均注明为真机实测" in stext)
    print("[%s] 正例: 五项通过 → 无未通过项" % ("PASS" if ok1 else "FAIL"))
    print("[%s] 反例: 缺项+失败 → 强制列出(不静默省略)" % ("PASS" if ok2 else "FAIL"))
    print("[%s] 反例: pass 但仅自查 → 标不算真机通过" % ("PASS" if ok3 else "FAIL"))
    print("[%s] 正例: pass 且真机 → 无自查警示" % ("PASS" if ok4 else "FAIL"))
    print("make_debug_report 自检: %d/4 通过" % (int(ok1) + int(ok2) + int(ok3) + int(ok4)))
    return ok1 and ok2 and ok3 and ok4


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
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception as e:
        print("无法读取输入 JSON: %s" % e); sys.exit(2)
    if not isinstance(data, dict):
        print("输入顶层不是对象（应为含 items 字段的 JSON 对象）: %s" % type(data).__name__); sys.exit(2)
    text, problems = build(data)
    out = None
    if "-o" in args and args.index("-o") + 1 < len(args):
        out = args[args.index("-o") + 1]
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("报告已写入: %s（未通过/未验证 %d 项）" % (out, len(problems)))
    else:
        print(text)
    sys.exit(0)


if __name__ == "__main__":
    main()
