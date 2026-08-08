---
name: Ex-BSOD-Dump-Doctor
description: Windows 蓝屏(BSOD)分析。当用户提供 .dmp 转储（Minidump / PAGEDU64 / MEMORY.DMP）或 systeminfo / msinfo32 导出、想排查蓝屏根因时使用。端到端流程：解析转储头 → bugcheck 解读 → WinDbg 堆栈分析 → WER 故障桶交叉验证 → 系统上下文挖掘 → 根因与分级处理建议 → 产出报告。
---

# 🩺 Ex-BSOD-Dump-Doctor — Windows 蓝屏(BSOD)分析技能

排查 Windows 崩溃转储，定位故障驱动，输出根因分析与可执行的修复建议。
适用：64 位 Windows 10/11。内置工具：Python 3（标准库，零第三方依赖）+ WinDbg（可自动安装）。

## 输入
- **转储文件** `*.dmp`：来自 `C:\Windows\Minidump\` 的小转储，或 `PAGEDU64` 内核/诊断转储。命名形如 `MMDDYY-xxxx-nn.dmp`。
- **系统信息**（可选）：`systeminfo` 或 `msinfo32` 导出。中文系统导出常为 **UTF-16LE 编码**，需先转换，否则乱码。

## 流程（严格按序）

### 1. 盘点输入
列出项目目录中的 `.dmp` / `.txt` 文件，确认转储与系统信息是否齐全、由谁提供。

### 2. 解析转储头 —— 先拿 bugcheck 概览（离线、快速）
```bash
python scripts/parse_dump.py <dump.dmp>
```
得到 **bugcheck 代码 + 4 个参数**。对照 `references/bugcheck-cheatsheet.md` 解读参数含义。
> 这一步只读头信息用于快速定向；**结论必须以第 3 步 WinDbg 为准**。

### 3. WinDbg 深度分析（核心）
```bash
python scripts/analyze_dump.py <dump.dmp> [符号缓存目录，默认 ./symbols]
```
脚本自动：找不到 WinDbg 时 `winget install Microsoft.WinDbg` → 配置微软符号服务器 →
运行 `cdb -z <dump> -y srv*<sym>*https://msdl.microsoft.com/download/symbols -c ".bugcheck; vertarget; !analyze -v; lm n; q"`
→ 保存 `<dump>.analysis.log` 并打印关键结论。

**读日志重点**：
- `Bugcheck code` + `Arguments`（与第 2 步对照，确认无误）
- `MODULE_NAME` / `IMAGE_NAME` / `SYMBOL_NAME`（故障模块）
- `FAILURE_BUCKET_ID`（微软故障桶）
- `PROCESS_NAME`（崩溃时前台进程）
- `STACK_TEXT` —— 定位故障点，找**第一个非 `nt!` 的第三方模块帧**
- `Debug session time`（崩溃时间，含时区）与 `System Uptime`
- 0x133 时额外看 `DPC_TIMEOUT_TYPE`

**已知坑**：
- `lm t n` 会逐模块解析时间戳，可能卡死 —— 用 `lm n` 或 `lm`。
- 小转储会提示 `Mini Kernel Dump File: Only registers and stack trace are available`，属正常；此时读不到 KPRCB / DPC 列表，深度受限。
- 符号下载慢：确认网络，或把符号缓存换成新目录重试。
- **`WRONG_SYMBOLS_X64_TIMESTAMP_..._nt_wrong_symbols`**（`IMAGE_NAME: ntoskrnl.wrong.symbols.exe`）：符号缓存里内核 PDB 与镜像不匹配（缓存损坏，或微软符号服务器偶发返回错版 PDB）。**analyze_dump.py 已内置自愈**：检测到后自动换全新符号目录重试一次。若重试仍失败，多半是 msdl 对该 build 的 PDB 有误 —— 换符号源，或接受堆栈降级到 `nt+0x...`，直接改看第三方模块帧/故障桶定位。

### 4. 交叉验证 WER 故障桶（防止误判）
```bash
python scripts/convert_sysinfo.py <sysinfo>        # 若乱码先转 UTF-8
python scripts/mine_sysinfo.py <sysinfo_utf8.txt> wer
```
在 `[Windows 错误报告]` 里找 `事件名称: BlueScreen` 条目：
- `故障存储段` 形如 `0x133_DPC_wintun!unknown_function`（`<bugcheck>_<上下文>_<模块>!<符号>`）
- `P1..P5` 应与转储的 bugcheck + 参数一致
- `附加文件` 中的 `Minidump\xxx.dmp` 与正在分析的转储**同名** → 实锤
- 同时留意 `LiveKernelEvent`（GPU TDR 0x141、0x1B0 等）—— 它们是**另一类**问题（非硬蓝屏），不要混淆。

### 5. 挖掘系统上下文
```bash
python scripts/mine_sysinfo.py <sysinfo_utf8.txt> all
```
输出：系统摘要 / 显卡 / 网卡（自动标记 TUN/VPN 特征）/ 第三方驱动 / WER / 启动项 / 近期安装时间线。
**重点识别**：
- **TUN/VPN 代理**：网卡 IP 在 `198.18.0.0/15`（Clash/Mihomo fake-ip）、驱动 `wintun`、进程 mihomo/clash/v2ray/tailscale/wireguard → 内核隧道正在接管流量。
- **第三方内核驱动**（杀软网络过滤、网银/游戏保护、虚拟网卡）→ 见 `references/known-drivers.md`。
- **近期变更时间线**：崩溃前 1~4 周新装/更新的软件，往往就是触发源或促成因素。

### 6. 综合根因
- 故障模块 + 堆栈 + WER 桶 + 系统上下文 **四者对齐**后再下结论。
- **诚实校准**：0x133 的 Arg1=1（累计 DISPATCH_LEVEL 过长）时故障模块可能是「受害者」；Arg1=0（单 DPC 超时）时堆栈通常能定位元凶。其它 bugcheck 同理 —— 区分「故障点」与「触发条件」。
- 给出促成因素排序，而非只报一个模块。

### 7. 产出报告
- `BSOD分析报告.md`：结论表 + 证据链 + 环境 + 根因 + 分级处理建议 + 参考来源。
- 可再生成 `bsod-report.html`（自包含、可分享/打印）。
- 建议分层：🥇 立即规避（如关 TUN 换系统代理）→ 🥈 更新到当前版本 → 🥉 定向排查 → 独立问题单列。
- 报告附上分析生成的文件清单（WinDbg 日志、转换后的系统信息等）。

## 技能文件结构
```
bsod-analysis/
├── SKILL.md                          # 本文件
├── scripts/
│   ├── parse_dump.py                 # 转储头解析（零依赖）
│   ├── analyze_dump.py               # WinDbg 全自动分析（自动安装 + 符号服务器）
│   ├── convert_sysinfo.py            # UTF-16/GB 系统信息 → UTF-8
│   └── mine_sysinfo.py               # 系统信息挖掘（摘要/显卡/网卡/驱动/WER/时间线）
└── references/
    ├── bugcheck-cheatsheet.md        # 常见 bugcheck 参数速查
    └── known-drivers.md              # 已知问题驱动档案
```
