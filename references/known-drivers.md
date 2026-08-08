# 已知问题驱动档案（蓝屏高发 / 易误判）

> 依据公开案例（WireGuard 邮件列表、微软 Q&A、Intel 社区、火绒论坛、联想 KB 等）整理。
> 故障桶/堆栈指向某模块 ≠ 它一定是根因 —— 结合系统上下文与 WER 历史判断。

## 隧道 / 代理 / VPN
- **wintun.sys**（WireGuard LLC 的 TUN 驱动）—— **0x133 DPC_WATCHDOG 高频来源**。
  - 机制：排队自旋锁下自锁/锁层次死锁（获取锁前提升 IRQL 排空 DPC 队列）；高吞吐/多并发 UDP 下环形缓冲竞态、5 秒级吞吐停滞（WireGuard 邮件列表 2026-02）。
  - **多应用共用版本冲突是重点**：Bitdefender VPN（适配器名 "Unified Wintun"）、Clash/Mihomo、Cloudflare WARP、Tailscale、WireGuard 官方、OpenVPN(WG 模式) 都会安装 `wintun.sys`。同一文件名不同版本互相覆盖 = 已知冲突。
  - 修复：升到官方 **0.14.1**（wintun.net 签名版）；同一时刻只让一个应用用；**Mihomo/Clash 切「系统代理」模式则不加载该驱动**。
- **clash/mihomo TUN + 杀软网络过滤** → `netio.sys` BSOD 的已知组合（火绒、AdGuard WFP、Avast `aswstm`、Kaspersky）。卸载/停用杀软过滤后消失。
- **fake-ip 特征网段**：Clash/Mihomo TUN 默认 `198.18.0.0/15`（网卡 IP `198.18.0.1`、网关 `198.18.0.2`）——看到即知有 TUN 代理在接管全机流量。

## 显卡
- **igdkmdnd64.sys**（Intel Arc / 核显）—— 0x141 TDR、`GEN12_DX12COMPUTE_BBHANG`（DX12 计算挂起，DX11/Vulkan 通常正常）。**BETA 驱动易翻车**；回退稳定 WHQL（Arc A750 参考 32.0.101.8247 / 8425），用 DDU 安全模式卸载重装；保持 Resizable BAR 开启、BIOS 更新。
- **nvlddmkm.sys**（NVIDIA）—— 0x133 DPC / 0x141 TDR 高发；DDU 重装 + 用稳定 WHQL。
- **amdkmdag.sys**（AMD）

## 网卡
- **e1d.sys / e1i68x64.sys**（Intel Ethernet）—— 旧版有 DPC/锁问题，优先更新（本技能案例中 I219-V 用了 2022 年旧版）。

## 杀软 / 安全过滤
- **bddci4.sys / bdprivmon.sys**（Bitdefender）—— 与 TUN/VPN 并存易冲突；**其 VPN 组件亦用 wintun**，双应用争用同一驱动，高嫌疑。
- **火绒 / AdGuard WFP / Avast aswstm** —— 与 TUN 并存 → `netio.sys` BSOD 已证实。

## 中国网银 / 游戏保护（常见于中文系统）
- **PECKP_x64.SYS**（服务名 PECKbdProtector；PowerEnter Keyboard Protector，多家银行网银键盘保护插件）—— 0x133/0x0A 高发，且**会拦截 Windows 更新**。卸载对应网银控件可移除。
- **semav6msr64.sys** —— 实为 **Intel System Usage Report** 的 MSR 遥测驱动（**不是**银行驱动）。过旧时已知 0x133；用 Intel 驱动与支持助手更新或卸载 Intel SUR。
- **qmprotectordriver.sys / QQProtect**（腾讯 QQ 保护）—— 有启动/运行蓝屏记录，难卸载（需安全模式删驱动）。
- 银行官方要求：网银会话前退出 VPN/代理/TUN。

## 存储
- **stornvme / iastorA / iastorAC / storahci** —— 0x133 的统计最常见来源。更新 SSD/NVMe 固件、换「标准 SATA AHCI 控制器」模式。

## 其它
- **googledrivefs*.sys**（Google Drive 文件流过滤）—— 0x3B / DPC 蓝屏来源；注意存在**误判案例**（dump 里是它，真凶其实是别的杀软）。

## 判断技巧
- 同一模块被多个应用以不同版本安装 = 高嫌疑（如 wintun）。
- 崩溃前 1~4 周新装/更新的软件优先列为触发源或促成因素。
- BETA/非 WHQL 驱动是 TDR/蓝屏常客，优先回退。
