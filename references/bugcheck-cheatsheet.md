# Bugcheck 速查表（常见蓝屏代码）

> 用法：转储头/`!analyze` 给出 `0xNNN` + 4 个参数，对照下表解读。
> 参数含义以微软文档为准；本表收录排查中高频遇到的。

## 0x133 DPC_WATCHDOG_VIOLATION — DPC 看门狗
- **Arg1**: `0` = 单个 DPC/ISR 超过时间配额（此类可用堆栈定位元凶）；`1` = 系统累计在 DISPATCH_LEVEL 及以上过久（此时故障模块可能是「受害者」，须结合多个转储判断）
- **Arg2**: DPC 已运行时间（ticks）
- **Arg3**: DPC 时间配额（ticks）；**Arg2==Arg3 ⇒ 配额耗尽，真实卡死**
- **Arg4**: 指向 `nt!DPC_WATCHDOG_GLOBAL_TRIAGE_BLOCK`
- 常见元凶：显卡驱动长中断/DPC、存储（NVMe/RST）、TUN 隧道（wintun）、杀软网络过滤
- `!analyze` 会给出 `DPC_TIMEOUT_TYPE: SINGLE_DPC_TIMEOUT_EXCEEDED`
- tick 换算：`!dpcwatchdog` 可能提示 `1 tick = 15.625ms`；配额常为 ~5s / 0x500 ticks
- 看堆栈：找 `wintun+0x11b1` 这类「第三方模块+偏移」，向下追 `KeAcquire...SpinLock` / 长循环

## 0x141 VIDEO_TDR_FAILURE — 显卡超时(TDR)
- 显卡驱动 ~2s 未响应，系统重置显卡（**LiveKernelEvent，非硬蓝屏**）
- Arg1/2/4: 内部结构指针；配合 `C:\Windows\LiveKernelReports\WATCHDOG\` 的 dump 分析
- 常见：NVIDIA `nvlddmkm` / Intel `igdkmdnd` / AMD `amdkmdag`；DX12 特定挂起、BETA 驱动、超频、ReBar 问题
- 故障桶常含特征：`LKD_0x141_Tdr:6_IMAGE_igdkmdnd64.sys_GEN12_DX12COMPUTE_BBHANG`

## 0x1B0 VIDEO_MINIPORT_FAILED_LIVEDUMP
- Dxgkrnl 捕获显卡 miniport 失败（live dump），常伴随 0x141；同样是 GPU 侧问题

## 0x0A / 0xD1 IRQL_NOT_LESS_OR_EQUAL / DRIVER_IRQL_NOT_LESS_OR_EQUAL
- 代码在不允许的 IRQL 上访问内存；多为第三方驱动，看故障模块

## 0x1E / 0x7E / 0x3B KMODE / SYSTEM_THREAD / SYSTEM_SERVICE_EXCEPTION
- 内核/系统线程/系统调用未处理异常；驱动 bug、内存损坏、硬件

## 0x50 PAGE_FAULT_IN_NONPAGED_AREA
- 访问非分页区中的无效内存；驱动或内存故障

## 0x7F UNEXPECTED_KERNEL_MODE_TRAP
- 陷阱异常；多为硬件（CPU/内存）或驱动

## 0x100 / 0x101 CLOCK_WATCHDOG_TIMEOUT
- 处理器未响应时钟中断；超频、CPU/主板、驱动

## 0xEF CRITICAL_PROCESS_DIED
- 关键系统进程死亡

## 0x9F DRIVER_POWER_STATE_FAILURE
- 电源状态转换失败；驱动、睡眠唤醒

## 0x24 / 0x7A NTFS_FILE_SYSTEM / KERNEL_DATA_INPAGE_ERROR
- 文件系统 / 页面读入错误；磁盘、存储、内存

## 0xC000021A STATUS_SYSTEM_PROCESS_TERMINATED

## 通用分析要点
1. **先定故障模块**：`MODULE_NAME` + 堆栈中第一个非 `nt!` 的第三方帧。
2. **WER 交叉验证**：故障桶形如 `0x133_DPC_wintun!unknown_function`
   = `<bugcheck>_<上下文>_<模块>!<符号>`；`P1..P5` 应匹配转储参数；`附加文件` 里的 Minidump 应与被分析转储同名。
3. **区分故障点与触发条件**：模块 X 在堆栈上 ≠ X 是根因，可能只是被锁/被拖。结合系统上下文（新装软件、驱动版本、TUN/VPN、杀软）判断。
4. **查看历史**：`[Windows 错误报告]` 里有无同类/异类崩溃；GPU TDR(LiveKernelEvent) 与硬蓝屏分开统计。
5. **第三方驱动档案**见 `known-drivers.md`。
