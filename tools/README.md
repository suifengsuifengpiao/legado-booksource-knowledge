# Legado 书源工具链（legado-booksource-debug 技能 v1.16.3）

本地化校验与真机语义对齐工具集。核心原则：**本地不建模的语义如实降级为「需真机验证」，绝不跑出与真机不符的假结果**。

> **同步状态（2026-12-17）**：本目录 21 个脚本已与技能 `scripts/` **逐文件 md5 一致**（对应技能 v1.16.3），`md5_sync_check.py` 门禁 `一致 21 / 漂移 0 / 本地特化 0 / exit=0`；`--run-evals` 真实平铺复跑 `PASS 110 / FAIL 2（豁免 2）exit=0`。
> 本轮（v1.16.3，**前置 @ 规则假 MISS 修复**）同步 2 脚本 + 1 golden：`test_parse.py`（新增 `_trim_legado_leading_at()`，在 `_strip_rule_prefix()` 中只剥一个前置 `@`，`@text→text`/`@a@href→a@href`，不动 `@@`/`@CSS:`/`@JSON:`；对齐 3.25 `RuleAnalyzer.trim()`；`jsoup_self_test` 新增前置@ 50/50 两条 + `@@`/`@CSS:` 不误伤两条）、`check_request_layer.py`（仅版本标注）、`tools/evals/jsoup_realdevice_equiv.py`（新增两条前置@逐值 golden，21/21）；`references-extra/` 更新 parse-paths/workflow-detail 两文档。起因：8382「爱书网」目录子字段 `@text`/`@href` 被本地误报 MISS，真机合法。独立复查自造反例坐实：trim 真值表 13/13、双版本 9 条无前置@规则零副作用、真非法选择器仍拦截、可证伪（回退 trim 后前置@两条 0/50 FAIL）；回归 112/112、golden 21/21。**本版只修本地校验器规则解析语义、非书源规则升级、8382 书源无需改；不替代真机验证；签名/解密/JS 挑战站仍以真机五项调试为准；本地全绿 ≠ 真机通过。**
> 本轮（v1.16.2，**Jsoup 位置伪类本地假 ERR 修复**）同步 2 脚本：`test_parse.py`（新增 `_JSOUP_ONLY_SELECTOR` 识别 `:eq(`/`:gt(`/`:lt(`，`_needs_jsoup_engine()` 把它们与 `~=`/`?=` 统一路由到真 Jsoup 通道；无 Java/jar 时降级 JSOUP_EXT「需真机验证」而不再误报「JSOUP选择器非法」；JSOUP_EXT 文案同步；`jsoup_self_test` 新增 `:eq()` 逐值正例 + 路由识别 + 容器层不误报三项）、`check_request_layer.py`（仅版本标注）；`references-extra/` 更新 parse-paths/workflow-detail/setup-guide 三文档。起因：8404 书源用 `#info p:eq(0) a` 合法伪类被本地误报非法，真 Jsoup 1.17.2 实测能取「甲」/「最新」。独立复查自造反例坐实：路由真值表 10/10、真 Jsoup 逐值取、无 Java 降级不误报非法、非法选择器仍拦截（防过修）；回归 112/112。**本版只修本地校验器语法边界、非书源规则升级、8404 书源无需改；无 Java 时伪类规则降级「需真机验证」不冒充本地已验证；「空选择器 + ## 正则回退整段文本」为既有边界、本版不扩大；本地全绿 ≠ 真机通过。**
> 本轮（v1.16.1，**正文校验假阳性封堵 + 证据分级**）同步 5 脚本：`validate_booksource.py`（新增检查 #14：`ruleContent.content` 裸 IIFE（无 `<js>`/非 `@js:`）报 ERROR，点名 `<js>` 包裹或纯选择器两种改法；`PARSE_JS_FIELDS` 补入 `content`，顶层 return 由静默放过改为 WARN；空数组 `[]` 保持 exit=0 但出 NOTE「无可校验项」不再印「符合规范」）、`js_layer_check.py`（新增 `scan_bare_js_content()` 对裸 IIFE 正文补 NOTE，三道校验不再有任一道沉默）、`make_debug_report.py`（五项调试表加「证据通道」列，结论 pass 但证据仅自查/交叉的项标「不算真机通过」）、`test_parse.py`（`_jsoup_extract` 末段不再把裸 JS 回退取整页文本，消除伪造假绿）、`check_request_layer.py`（版本标注 + `--help` 显式 exit=0）；`tools/evals/validate_cases.json` 夹具主动同步（延续夹具盲点教训，新增 5 条用例，平铺 PASS 105→110）；`references-extra/local-vs-device.md` 同步证据分级口径与 content 裸 JS 差异行。全套回归 112/112。独立复查自己构造反例逐条坐实四条修复且不误伤合法写法。**本版为静态检测 + 降级判据改进，仍是本地近似执行（Node V8 ≠ Rhino），不验 `java.*` 真机存在性；带 `<js>` 标记的末段纯 JS 正文是否真机可用未坐实，按合法正例放行；签名/解密/JS 挑战站仍以真机五项调试为准。**
> 本轮（v1.16.0，**JSON API / JS 拼 URL 站能力补齐 + 本地验证假阳性修复**）同步：新增脚本 `chain_verify.py`（JSON API + `@js:`/`<js>` 现算 URL 的搜索→详情→目录→正文端到端串联，`--fixtures` 离线回放；独立审查修复「URL 判据误杀合法 query `?q=foo/bar`」——改为「以带 query 的上一跳 URL 为前缀」判据，零误杀）、`probe_json_api.py`（多镜像/票据/结构侦察，修复把 `--cookie`/`--ua` 值当 URL 请求）、`make_debug_report.py`（五项调试报告骨架，缺项标未验证、强制列未通过项）、`bump_comment.py`（自动标注/递增「修复第 N 版」）。更新 `validate_booksource.py`（`js_layer_check` harness 依 APK 反编译证据对 baseUrl/src 全局注入内置变量、消除 `xxx is not defined` 假阳性，未知自定义变量仍如实报错；新增「JS 里 `baseUrl + '/...'` 当站点根拼绝对 URL」WARN；comment 声明修复但缺版本序号 WARN）、`js_layer_check.py`、`check_request_layer.py`（版本号）；新增 `references-extra/local-vs-device.md`（本地→真机 8 类语义差异清单），更新 `site-patterns.md`/`workflow-detail.md`。`tools/evals/` 夹具（`validate_cases.json` + `run_evals.py`）一并同步（延续上轮夹具盲点教训）。全套回归 107/107。**本版为本地检测 + 离线串联能力补齐，非真机 App 复测；Node V8 近似执行≠Rhino，不验 `java.*` 真机存在性、不验完整分页/全部章节，签名/解密站仍以真机五项调试为准。**
> 本轮（v1.15.30，**searchUrl 顶层 return 假绿修复**）同步：`validate_booksource.py`（URL 字段 `<js>` 顶层 return 由放行升级为 ERROR——3.25 `AnalyzeUrl.evalJS` 把 URL 字段 `<js>` 当表达式整段 eval，顶层 return 直接 `invalid return` 搜索整站失效；先剥离字符串字面量与注释再判「非 IIFE 上下文 yet 含 return」，合法 IIFE 不误伤；解析规则字段的顶层 return 仍只 WARN，两者执行上下文不同）/ `check_request_layer.py`（仅版本号）。**关键补充**：`evals/validate_cases.json` 是 tools/ 平铺评测夹具，不在 17 项 md5 门禁覆盖内，本轮一并同步（新增 `bad-searchurl-js-topreturn`、三条建在非法写法上的旧用例改 IIFE）——不同步会出现「17 脚本 md5 全一致但平铺 evals 2 条失败」的夹具过期盲点。`references-extra/parse-paths.md` 与 `apk-3.25-verified-facts.md` 的顶层 return 示例同步改为 IIFE 并加 `invalid return` 警示。**本版为工具侧假绿修复，不是书源规则升级、未改任何书源规则；exploreUrl 未单独取证故未加严（如实标注）**。
> 本轮（v1.15.29，**JS 语法校验的 `{{...}}` 模板占位假阳修复**）同步三脚本：`validate_booksource.py`（`_check_js_syntax` 在 `node --check` 前把 `<js>` 内 `{{...}}` 规则层模板占位展开为字面量再校验——宿主本就先展开再执行 JS，老版把合法模板当非法 token 假红，知识库真实样本「话本小说（优++）」`ruleToc.updateTime` 命中；`evals/validate_cases.json` 新增 2 条回归用例，98/98）/ `js_layer_check.py`（补「真机合法形态」互指注释，认知与维护手册 Gotcha 对齐）/ `check_request_layer.py`（仅 docstring 版本号）。**本版为工具侧假阳修复，不是书源规则升级、不涉及字体/站型结论层、未改任何书源规则**。
> 本轮（v1.15.26，**工具侧三处判定失真修复**）同步四处：`test_parse.py`（零样本假绿修复——新增 `verified_regions`，只有传入 HTML/`--json` 样本的区域才计入实测，中性 SKIP 一律不计；退出码改三态 `0`=至少一区真验过且全命中 / `1`=有核心字段 MISS 或 ERR / `2`=零实测区「未验证」，失败优先于零实测，与 `verify_booksource.py` 四态 `UNKNOWN` 对齐）/ `js_layer_check.py`（`@js:` 漏扫修复——`walk()` 识别 `@js:` 前缀标 `url-rule`，`result` 按当前页 HTML 注入、`url-rule` 宿主绑定 `baseUrl` 与 `page`，`_is_search_scope` 认识 `@js:` 后缀，空检出文案补 `@js:`，新增 5 组正反标本 + 抽取断言；`--self-test` 18/18→**23/23**。按 kind 细化 v1.15.24「仅 `loginCheckJs` 注入 `baseUrl`」：pipe/子规则仍一律不注入，其反向标本继续有效）/ `self_audit.py`（3a 判据假红修复——由整行 `re.search(回归|通过|用例|self-test, line)` 收窄为逐数字对调 `_is_count_phrase()`，只认数字对紧邻计数短语，其余降 `[NOTE]` 显式放行不静默吞；`--self-test` 新增第八组正反标本；还原 `test_parse.py` 为规避假红而改的措辞让 `0/1` 回来，证明修的是判据不是文案）/ `check_request_layer.py`（仅 docstring 版本号 1.15.25→1.15.26）。**本版为工具侧修复，不是书源规则升级、不涉及字体/站型结论层、未改任何书源规则**。
> 历史追平脉络：v1.15.16–v1.15.19 请求层闸修复（R2 分隔符 / R5 剥锚点与 host / 选项段 gson lenient / `<js>` 短路 / 类型守卫）、`check_version_sync` 非技能包 exit=1 与 `display_name` 版本比对、`validate_booksource` 类型守卫前置、v1.15.20 四项解析层修复（`ruleExplore` 空对象回退 `ruleSearch` / 列表链接 `//x`→`.//x` / JSOUP 求值兜底 / `@CSS:` 大小写不敏感）、v1.15.21 平铺布局兼容、v1.15.22 `##` 切段 dex 落盘、v1.15.23 判定层三处失真修复（verify 四态 / `--key` 桩 / self_audit 判据收窄）、v1.15.24 字体站型分型与判定层修复、v1.15.25 aaawz 字体结论勘误（结论层更正）、v1.15.26 工具侧三处判定失真修复（零样本假绿 / `@js:` 漏扫 / 计数判据假红）。**旧版会误判正常书源**，已全部替换。
> 注意：本目录脚本平铺在根目录（非 `scripts/` 子目录）。v1.15.21 起 `evals/run_evals.py` 已支持平铺定位，可在本目录原地跑，结果为 **94/98**——差的 2 条恒为 `self_audit`（检的是技能包自身结构，本目录没有 `references/` 文档树）。技能包内跑仍是 **98/98**。
> **防复发门禁**：`python3 tools/md5_sync_check.py <技能包目录> [--run-evals]`
> - 只比 md5：一致 `exit=0`、漂移或缺失 `exit=1`、路径错 `exit=2`
> - 加 `--run-evals`：md5 一致后再在本目录原地跑评测，**豁免名单精确到用例名**，只有 `self_audit.py` 与 `self_audit.py --self-test` 两条（`tools/` 无 `SKILL.md`/`references/`，必然失败），其余任一失败即 `exit=1`
> - 实测基线：正常 `PASS 94 / FAIL 2（豁免 2）exit=0`；删掉 `scripts/jsoup_eval/` 后 `PASS 93 / FAIL 3（豁免 2 + 触发 1）exit=1`——**红三条、只豁免两条**，别把豁免的两条漏记成「只坏一处」
> - 为什么要有第二项：本轮事故正是**文件 md5 全一致、目录结构却不同**，脚本各自没错、合起来跑不起来。md5 抓不到这种，得真跑一遍。
> - 下次升级技能后先跑这条，再谈别的。
> 另：`lint/booksource_lint.py`（知识库侧 lint 工具，非技能脚本）含 `strip_url_options()`。
>
> **最新技能包（v1.15.28）**：`https://gitee.com/z157001/legado-booksource-knowledge/releases/download/v1.15.28/legado-booksource-debug_v1.15.28.skill`（解压即用，内含 `scripts/` 与本目录同名同 md5 的 17 个脚本）。
> **历史独立包**：`releases/legado-tools_v1.14.10.zip`（2.5MB，解压即用，不需要装技能；**不含 b2**）——已过期，仅存档。
> B2 真机引擎单独发包：`legado-tools-b2-runtime_v1.14.10.zip`（27MB，含 APK 转出的 4 个 jar + enjarify 修复包 + 已编译 harness，解压即跑）。
> 下载走 Release 附件（raw 对 >20MB 文件返回 403）：https://gitee.com/z157001/legado-booksource-knowledge/releases/download/v1.14.10-b2.5/legado-tools-b2-runtime_v1.14.10.zip
> ```bash
> curl -L -o legado-tools.zip "https://gitee.com/z157001/legado-booksource-knowledge/raw/main/releases/legado-tools_v1.14.10.zip"
> unzip -o -q legado-tools.zip -d . && python3 legado-tools/validate_booksource.py 你的书源.json
> ```
> 包内 `AI-USAGE.md` 是写给 AI 的完整使用指引（下载方式 / 依赖 / 常用命令 / 症状对照表）。

## 脚本清单

| 脚本 | 用途 |
|---|---|
| `md5_sync_check.py` | **同源同步门禁**：本目录与技能包 `scripts/` 逐文件 md5 比对，任一不一致 `exit=1`（缺失也算）。`python3 md5_sync_check.py <技能包目录>`；加 `--run-evals` 再原地跑评测（`self_audit` 按布局豁免）。存在意义：本目录是技能 `scripts/` 的镜像，一旦漂移，下游会拿到与技能包判定不同的旧工具——比没有工具更坏 |
| `validate_booksource.py` | 书源结构体检：字段校验、铁律检测、searchUrl `<js>` 返回值契约（返回整体 JSON 对象=ERROR；POST body 预编码=WARN）、charset 死字段检测 |
| `test_parse.py` | 本地规则求值：CSS/XPath/Regex/JSONPath 五路径；`:` 正则列表模式与 `<js>` 容器不本地建模，命中即标「需真机验证」。**v1.15.26 起退出码三态**：`0`=至少一区真验过且全命中 / `1`=有核心字段 MISS 或 ERR / `2`=零实测区「未验证：全部为中性 SKIP」；中性 SKIP 不计入通过（消零样本假绿），失败优先于零实测 |
| `verify_booksource.py` | 端到端验证：抓真实页面跑完整规则链。**v1.15.23 起汇总判定为四态** `PASS/PARTIAL/UNKNOWN/FAIL`（退出码 `0/1/2/3`）+ 覆盖度维度：中性 SKIP 与本地不执行的 `<js>` 字段一律不计入 PASS，含 JS 或抓取不全基本落 `PARTIAL`——避免「把没验全判成全绿」 |
| `realcheck.py` | 真机等价检查：带/不带 cookie 对比取证 |
| `bypass_cf.py` | Cloudflare 五秒盾/JS 挑战过法探测 |
| `webview_probe.py` | webView 站点渲染命中探测 |
| `js_layer_check.py` | `<js>` 规则 Node 层执行检查；**列表 `<js>` 返回数组类型闸门**（末段纯 `<js>` 返非数组真机 ClassCastException，链式形态 `<js>…</js>选择器` 不适用）；jsLib 共享作用域建模。**v1.15.23 起注入 `--key` 桩通道**：仅顶层 `searchUrl`/`exploreUrl` 作用域注入搜索上下文变量 `key`（子规则片段不注入、真机无此绑定），消除合法 `searchUrl <js>` 的 `key is not defined` 假红；**v1.15.24 起仅 `loginCheckJs` 作用域注入 `baseUrl`**（取 `cfg.url`），消除合法登录检查片段引用真机绑定的假红，其它作用域不注入防外溢；**v1.15.26 起识别 `@js:` 前缀规则**（URL 规则标 `url-rule`，该作用域按 kind 细化注入 `baseUrl` 与 `page`，pipe/子规则仍一律不注入），`--self-test` 23/23（正例 16/16、反例 7/7） |
| `validate_booksource.py` 补充 | 检查 #12「末段纯 `<js>` 列表 + 纯选择器子规则」WARN（真机不解析字符串元素）；空输入口径：0 字节/纯空白文件 exit 2 报错（不静默放行），`[]` 放行 |
| `reverse_crypto.py` | 加密参数逆向 |
| `reverse_font.py` | 字体反爬(QueryTTF)还原。**v1.15.24 起新增 `classify_font_obfuscation(bestcmap, font_path)` 三态分型**（`pua_codepoint_redirect` / `glyph_shape_cjk_identity` / `no_font_obfuscation`）+ 本地字体文件直通通道（`.woff2/.woff/.ttf/.otf`），消站型 B 被判成「可能非加密字体」的假阴性。**v1.15.25 勘误**：站型 B 的 `rule_layer_recoverable` 由 `False` 改 **`None`（未判定）**、不生成假映射、不下「规则层无法还原」结论——字体文件形态 ≠ 字符置换关系，规则层能否还原须另查响应体有无可按 `font.url` 索引的有限置换表（含目录名）；三态语义 `True`=已反推出可落地映射（仅站型 A）/ `False`=已由独立复算证实不可还原（当前无分支返回）/ `None`=未判定。站型三态判据 / `FONT_RE` / `build_mapping` / `generate_replace_regex` 一行未改 |
| `fetch_page.py` | 页面抓取（UA/编码/重定向处理） |
| `l0_probe.py` | L0 证伪探针：窄范围快速验证假设 |
| `make_probe_source.py` | 生成诊断探针书源 JSON（用户没电脑也能定位问题） |
| `check_environment.py` | 环境/依赖检测（`--capability live-fetch --network`，清单见 `skill-dependencies.json`） |
| `self_audit.py` | 技能自身一致性审计。**v1.15.23 起 `check_cli_args` 判据收窄**：参数若属其它脚本 impl 的并集，判为「跨脚本引用语境」降 `[NOTE]`（并集排除自身），谁都不认的反向标本仍报 `[ERROR]`；`notices` 显式接线，不静默吞 |
| `legado_debug_bridge.py` | 调试桥：与 Legado 调试页日志对接 |
| `jsoup_eval/` | Jsoup 规则 Java 求值器（对齐真机 bookList/chapterList 子规则语义；`elem`/`elemrule` 两种模式）：`JsoupRuleEval.java` 源码 + 已编译 `JsoupRuleEval.class` + 随附 `jsoup-1.17.2.jar`，三者齐备可直接 `java -cp` 跑 |

## 用法示例

```bash
# 结构体检（ERROR=0 才可交付）
python3 validate_booksource.py 书源.json

# 环境检测
python3 check_environment.py --capability live-fetch --network

# 书源含 JS 就必须跑 JS 层检查（与结构体检两道，缺一不可）
python3 js_layer_check.py --source 书源.json [--html 夹具.html] [--url URL] [--code 验证码]

# Jsoup 规则求值（jar 已随附）
java -cp jsoup_eval:jsoup_eval/jsoup-1.17.2.jar JsoupRuleEval page.html "tag.a@text"
```

## 设计红线

1. 本地无 Rhino → `<js>` 一律不假装能跑，标「需真机验证」；
2. `:` 正则模式是书籍/目录列表专用，本地不建模；
3. 顶层 `charset` 是 3.25 死字段，只认 searchUrl 行内 options；
4. 空规则/空文档中性跳过，不计失败。
