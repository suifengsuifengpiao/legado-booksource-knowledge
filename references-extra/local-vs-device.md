# 本地验证 → 真机语义差异清单

> 为什么有这份清单：本技能的验证脚本（`validate_booksource.py` / `test_parse.py` / `js_layer_check.py` /
> `verify_booksource.py` / `chain_verify.py` / `realcheck.py` 等）都是在**本地近似**真机行为。
> 近似就必然有边界——「本地全绿、真机取空/400」的每一起事故，根因都是**本地模拟的某个语义与真机不一致**，
> 而当时没登记这条差异。本表把这些已知差异集中成一份清单：写规则/看本地结果时先扫一遍，
> 凡是命中差异项的字段，**本地绿不算验证过，必须真机确认**。
>
> 维护约定：每发现一起「本地绿、真机炸」事故，定位后在这里登记一行；每个验证脚本的边界声明
> 应与本表对应项一致。

## 语义差异表

| 差异点 | 本地模拟怎么做的 | 真机 3.25 实际语义 | 影响 / 何时炸 |
|---|---|---|---|
| **baseUrl 含义** | `chain_verify.py` / `js_layer_check.py` 注入 baseUrl=**当前跳 URL**（detail/detail/toc/chapter 各不同） | baseUrl = 当前请求 url（`legend-js-api.md` 内置变量表）；`AnalyzeRule.evalJS`/`AnalyzeUrl.evalJS` 逐指令同构、`ScriptBindings.set` 注入全部变量（`apk-method-inventory.md`「执行链」节 dex 实证变量名） | 早期手动模拟把站点根当 baseUrl 注入 → 本地全绿、真机详情/目录 URL 拼错（爱丽丝 `undefined/chapters` + 400 + `TocEmptyException`）。**写规则拼绝对 URL 写死域名，别用 baseUrl 当站点根** |
| **相对 URL 拼接基准** | `verify_booksource.py` 用 `urljoin(当前页URL, href)` | 宿主以**当前请求 URL**（非站点根）补全相对路径；详情页→目录、目录→正文各以各自页面为基 | 拿搜索 URL 当基准去拼详情 href → 拼错跳。验证脚本必须按"当前跳"取基准，见 `chain_verify.py` |
| **`src` 变量** | harness 注入 `src`=当前源码快照（`fixtureHtml`） | `scriptBindings.set("src", this.content)`；webView 模式 = DOM outerHTML（JS 执行后）| 早期 harness 完全不注入 src → 合法 `@js:` 规则假报 `src is not defined`（爱丽丝完整源 8 处）。v1.16.0 已修（全局注入 src/baseUrl） |
| **JS 返回 `''` vs `null`**（webJs/webView 时序） | `realcheck.py` 把 `return ''` 判失败 | `evaluateJavascript` 原始值 `""` 被判「成功但 body 空」→ 真机「获取成功/html空/0条」 | webJs 未就绪必须 `return null`；`return ''` 会静默假成功（铁律 13） |
| **cookie 回写时机** | `realcheck.py --poison` 模拟限流 cookie 回种 | 3.25 `help/http/e.java` onPageFinished 里 `CookieStore.setCookie(CookieManager.getCookie(url))` 每页回写；`cookieToMap` 不解析 Expires | 限流 cookie 每次抢先注入 → 反复失败；webView 站靠 URL 选项 `js` 事前清 + webJs 事后清闭环（铁律 16） |
| **`<js>` 求值作用域** | harness 逐片段独立 vm 求值 + jsLib prelude 注入（shareScope 模型） | 每个 `<js>` 新建 ScriptBindings；跨片段共享唯一通道是 jsLib（setPrototype(shareScope)） | helper 定义在 bookList `<js>` 里对子规则不可见 → 真机 ReferenceError 取名空（铁律 26 坑②） |
| **`{{...}}` 模板展开时机** | `validate`/`js_layer_check` 在跑 JS 前把 `{{key}}`/`{{$.x}}` 替换成 0 或值 | Legado 在 evalJS 前先展开占位符，它不是 JS 语法 | 直接用 node --check 校验含占位符的 `<js>` 会假报语法错（话本小说假阳） |
| **content 裸 JS 串**（v1.16.1 新增） | `validate_booksource.py` / `js_layer_check.py` / `test_parse.py` 三道**都不解析** `content` 里的裸 JS（无 `<js>` 标记、非 `@js:` 开头）：`_collect_js_fragments` 只认 `<js>...</js>`，`extract_js_from_source` 只认 `<js>`/`@js:`，裸 IIFE 完全隐身 | 3.25 解析规则里只有 `<js>...</js>` 或 `@js:` 开头的串才走 `evalJS`；**裸 JS 串被当普通规则串（选择器/正则）求值 → 正文取空 → `ContentEmptyException`** | 爱看书吧 v1 第3版、第5版 `content=(function(){...})()` 裸 IIFE：真机两版都正文空，而本地三道全绿。第6版改纯选择器 `div#TextContent@html` 才通。**v1.16.1 起 `validate_booksource.py` 对裸 JS content 报 ERROR**；带 `<js>` 标记的末段纯 JS / 链式形态是合法正例，不扩大 |
| **JSON API + JS 拼 URL 的串联** | `verify_booksource.py` 靠 HTML `urljoin` 抠链，覆盖不到 | 真机 URL 由 `<js>`/`@js:` 现算（带 id/票据/token） | `chain_verify.py` 补此盲区：真跑规则拼 URL、断言每跳干净；JSON API 站必跑（仍须真机五项终验） |

> **使用规则**：每个验证脚本只覆盖上表能覆盖的那部分。**任何脚本全绿 ≠ 真机通过**。
> 交付前仍须真机五项调试（搜索/发现/详情/目录/正文），以 App 实际返回为准。
> 上表是「本地验证的已知边界清单」，不是「免测通行证」。
>
> **证据通道分级（v1.16.1）**：写调试报告时，每项的证据须标注通道——**真机实测 > 交叉验证 > 自查**。
> "交叉验证"若两道脚本共享同一套我写的判据/选择器，仍是**自查两遍**，不是独立复查；
> 真正的独立复查只有 App 内真机实测（或不含我结论的独立审查）。`make_debug_report.py` 会把
> "结论写通过但证据仅自查/交叉"的项显式标为**不算真机通过**，防止把自查全绿写成已验证。