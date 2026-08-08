# 🩺 Ex-BSOD-Dump-Doctor

> **一款开箱即用的 Windows 蓝屏（BSOD）转储深度分析 Claude Code Skill。**  
> 输入一个 `.dmp` 崩溃转储（外加可选的系统信息导出），即可端到端地解析转储头 → 用 WinDbg 做堆栈级定位 → 交叉验证微软 WER 故障桶 → 挖掘系统上下文 → 输出根因结论与分级处理建议。内置全套零依赖 Python 工具脚本，无需手工安装 WinDbg，也无需记忆繁琐的调试命令。

[![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6.svg)](https://microsoft.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Skill](https://img.shields.io/badge/Claude%20Code-Skill-8A2BE2.svg)](https://claude.com)

> [!IMPORTANT]
> **💡 AI 提示 / AI Generation Notice**  
> 本项目均由 **Claude Code + DeepSeek-V4-Flash-0731** 协同生成；人类作者负责创意把控、需求定义、技术 Review 与最终决策。  
> 本项目仍应被视为一个由人类维护的开源项目：任何安全相关用途都建议先进行独立审计与充分测试。

---

## 1. 项目简介

电脑蓝屏后，最让人头疼的不是崩溃本身，而是**不知道是谁干的**。`C:\Windows\Minidump\` 里留下的小转储看起来像天书，用 WinDbg 手敲命令又需要记忆大量指令与参数含义。

**Ex-BSOD-Dump-Doctor** 把整套「蓝屏取证」流程封装成一个可直接调用的 Claude Code Skill，并把每一步需要用到的脚本、参数速查表、已知问题驱动档案全部内置。你只需要提供一个 `.dmp` 文件，剩下的事交给它：

- 解析转储头，读取出 **bugcheck 代码 + 4 个参数**；
- 自动安装 / 定位 WinDbg，用微软符号服务器做 `!analyze -v` 深度分析；
- 交叉验证 **微软 WER 故障桶**，防止误判；
- 挖掘系统信息中的 **显卡、网卡、TUN/VPN 代理、第三方驱动、近期软件变更**；
- 综合给出**根因结论**与**分级处理建议**，并生成可分享的分析报告。

> **适用场景**：Windows 10/11 桌面机的蓝屏排查、崩溃转储分析、驱动冲突定位、系统稳定性调研。

## 2. 功能亮点

- **一键式转储头解析**：`PAGEDU64` 内核转储可直接离线读出 `0x133 DPC_WATCHDOG_VIOLATION` 等 bugcheck 及其参数，无需安装任何工具。
- **WinDbg 全自动深度分析**：自动通过 `winget` 安装 WinDbg、自动配置微软符号服务器、自动执行 `!analyze -v` 并提取关键结论。
- **WER 故障桶交叉验证**：从系统信息中提取 `BlueScreen` / `LiveKernelEvent` 记录，与转储结论互相印证（故障桶形如 `0x133_DPC_wintun!unknown_function`）。
- **智能系统上下文挖掘**：自动标记 **TUN/VPN 隧道特征**（如 Clash/Mihomo 的 fake-ip `198.18.0.0/15` 网段、`wintun` 适配器），并列出第三方内核驱动与近期安装时间线。
- **内置知识库**：常见 bugcheck 参数速查表 + 已知问题驱动档案（wintun、Intel Arc、网银/游戏保护驱动、杀软过滤等）。
- **零第三方依赖**：所有脚本仅用 Python 标准库；WinDbg 若缺失会自动安装。
- **诚实校准**：内置「故障点 vs 触发条件」判断框架，区分 0x133 等 bugcheck 的多种形态，避免冤枉/漏判驱动。

## 3. 工作原理（端到端流程）

```text
  .dmp 转储
     │
     ▼
┌─ ① 解析转储头 ──────────── parse_dump.py ──  bugcheck 代码 + 4 参数
│
├─ ② WinDbg 深度分析 ─────── analyze_dump.py ── 故障模块 / 堆栈 / 故障桶
│      （自动安装 WinDbg + 微软符号服务器 + WRONG_SYMBOLS 自愈重试）
│
├─ ③ WER 故障桶交叉验证 ───── mine_sysinfo.py ── 与转储结论互证，防误判
│
├─ ④ 系统上下文挖掘 ───────── mine_sysinfo.py ── 显卡/网卡/驱动/TUN/时间线
│
└─ ⑤ 根因综合 + 报告 ──────── 产出 BSOD分析报告.md / .html
                                  │
                                  ▼
                        根因结论 + 分级处理建议
```

## 4. 安装与使用

### 4.1. 作为 Claude Code Skill 安装

将本项目克隆到本地，然后把整个目录放入你的 Claude Code 技能目录：

```bash
git clone https://github.com/<你的用户名>/ex-bsod-dump-doctor.git
# 项目级技能目录：
mkdir -p .claude/skills
cp -r ex-bsod-dump-doctor .claude/skills/ex-bsod-dump-doctor
```

> 也可以直接复制到用户级技能目录 `~/.claude/skills/`，使该技能在所有项目中可用。

安装后，在 Claude Code 中直接说：

> **「帮我分析这个蓝屏转储」** / 输入 **`/Ex-BSOD-Dump-Doctor`**，或通过 Skill 工具调用 `Ex-BSOD-Dump-Doctor`。

Claude 会加载技能并按内置流程执行分析。

### 4.2. 直接运行脚本

不想用 Skill 时，也可以单独运行内置脚本（任意目录）：

```bash
# ① 解析转储头，快速拿到 bugcheck + 参数
python scripts/parse_dump.py C:\Windows\Minidump\080926-4984-01.dmp

# ② 全自动 WinDbg 深度分析（自动装 WinDbg + 符号服务器 + 自愈重试）
python scripts/analyze_dump.py C:\Windows\Minidump\080926-4984-01.dmp .\symbols

# ③ 转换中文系统信息（UTF-16 → UTF-8，避免乱码）
python scripts/convert_sysinfo.py sysinfo.txt

# ④ 挖掘系统信息关键线索
python scripts/mine_sysinfo.py sysinfo_utf8.txt all
```

## 5. 项目结构

```text
ex-bsod-dump-doctor/
|-- README.md                    # 本文件
|-- LICENSE                      # MIT 开源协议
|-- SKILL.md                     # Skill 主文档（7 步方法论 + 已知坑）
|-- scripts/                     # 可复用分析工具（Python 标准库，零依赖）
|   |-- parse_dump.py            # 转储头解析 → bugcheck + 4 参数
|   |-- analyze_dump.py          # WinDbg 全自动分析（自动安装 + 符号服务器 + 自愈）
|   |-- convert_sysinfo.py       # UTF-16 / GB 系统信息 → UTF-8
|   `-- mine_sysinfo.py          # 系统信息挖掘（显卡/网卡/驱动/WER/时间线）
`-- references/                  # 内置知识库
    |-- bugcheck-cheatsheet.md   # 常见 bugcheck 参数速查表
    `-- known-drivers.md         # 已知问题驱动档案
```

## 6. 脚本速查

| 脚本 | 作用 | 典型用法 |
|---|---|---|
| `parse_dump.py` | 离线读取转储头，输出 bugcheck 代码与 4 个参数 | `python parse_dump.py crash.dmp` |
| `analyze_dump.py` | 调 WinDbg 做 `!analyze -v`，打印故障模块/堆栈/故障桶 | `python analyze_dump.py crash.dmp [符号缓存目录]` |
| `convert_sysinfo.py` | 自动识别并转换系统信息编码为 UTF-8 | `python convert_sysinfo.py sysinfo.txt` |
| `mine_sysinfo.py` | 提取摘要/显卡/网卡/驱动/WER/启动项/时间线 | `python mine_sysinfo.py sysinfo.txt all` |

> `analyze_dump.py` 内置了微软符号服务器偶发返回错版 PDB（`WRONG_SYMBOLS`）的**自愈逻辑**：检测到后自动换全新符号目录重试最多 3 次，仍失败则降级提示改看第三方模块帧 / 故障桶。

## 7. 环境要求

- **Python 3.7+**（仅标准库，无第三方依赖）
- **Windows 10 / 11**（x64）
- 联网（用于自动安装 WinDbg 与下载微软符号；`parse_dump.py` 可完全离线使用）
- 可选：`winget`（WinDbg 缺失时用于自动安装）

## 8. 已知限制与注意事项

- **小转储信息有限**：小转储只有寄存器与堆栈，`!analyze` 会提示 `Only registers and stack trace are available`，此时读不到 KPRCB / DPC 列表，深度受限。
- **诚实校准**：0x133 的 `Arg1=1`（累计 DISPATCH_LEVEL 过长）形态下，故障模块可能是「受害者」而非元凶；`Arg1=0`（单 DPC 超时）时堆栈通常能定位元凶。其它 bugcheck 同理 —— 区分「故障点」与「触发条件」。
- **符号服务器偶发问题**：`WRONG_SYMBOLS` 多源于微软符号服务器对该 build 的 PDB 有误或缓存损坏，脚本已内置自愈重试；仍失败时建议依赖 WER 故障桶交叉验证。
- 本工具输出的是**分析建议**，不保证 100% 定位所有蓝屏；驱动与硬件问题往往需要多次转储对比与复现。

## 9. License

本项目采用 **MIT License** 开源许可证。
欢迎任何人进行 Fork、修改，或将其集成到自己的项目或技能库中。

---

## 💬 关于本项目

本项目由作者在排查一次真实 Windows 11 蓝屏（`0x133 DPC_WATCHDOG_VIOLATION`，故障驱动 `wintun.sys`）的过程中沉淀而成：把整套「蓝屏取证」流程 —— 转储头解析、WinDbg 堆栈定位、WER 交叉验证、系统上下文挖掘、根因综合与报告生成 —— 封装成可复用、可分享、可审计的标准化 Skill。

> 输出报告的标准结构详见 `SKILL.md` 第 7 步：结论表 + 证据链 + 系统环境 + 根因与促成因素 + 分级处理建议 + 参考来源。
