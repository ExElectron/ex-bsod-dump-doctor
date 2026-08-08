#!/usr/bin/env python3
"""
Windows 崩溃转储头解析 —— 快速读取 bugcheck 代码与参数（Python 标准库，零依赖）。

用法:
    python parse_dump.py <dump.dmp>

支持:
  * "PAGEDU64" 内核/诊断转储（DUMP_HEADER）: 直接读出 bugcheck + 4 参数 + 处理器信息
  * "MDMP" 小转储: 打印基本信息，完整分析交给 WinDbg（scripts/analyze_dump.py）

注意:
  仅用于快速定向。最终结论以 WinDbg 的 !analyze -v 为准（尤其参数偏移在不同转储上
  可能有差异，本脚本同时打印 0x40 与 0x44 两种常见布局以便比对）。
"""
import struct
import sys

# 强制 UTF-8 输出（避免 Windows 控制台 GBK 乱码）
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def u64(b, o):
    return struct.unpack_from('<Q', b, o)[0]


def parse_pagedu64(data):
    valid = data[4:8]
    print('类型      : 内核转储 (PAGEDU64)' if valid == b'DU64' else '类型      : PAGE??')
    major = u32(data, 8)
    minor = u32(data, 12)
    machine = u32(data, 48)
    procs = u32(data, 52)
    bugcode = u32(data, 56)
    print('内核版本  : %d.%d.%d (OS 主/次: %d.%d)' % (major, minor >> 16, minor & 0xFFFF, major, minor))
    print('架构      : 0x%x (%s)' % (machine, 'x64' if machine == 0x8664 else 'unknown'))
    print('处理器数  : %d' % procs)
    print('BugCheck  : 0x%08x' % bugcode)
    print()
    print('参数(偏移 0x40 布局, 与本技能验证案例一致):')
    for i in range(4):
        print('  Arg%d = 0x%016x' % (i + 1, u64(data, 0x40 + i * 8)))
    print('参数(偏移 0x44 布局, 经典 DUMP_HEADER, 供比对):')
    for i in range(4):
        print('  Arg%d = 0x%016x' % (i + 1, u64(data, 0x44 + i * 8)))
    print()
    print('提示: 请用 WinDbg 确认（scripts/analyze_dump.py），并以 !analyze -v 为准。')


def parse_mdmp(data):
    nstreams = u32(data, 8)
    dir_rva = u32(data, 12)
    print('类型      : 小转储 (MDMP)')
    print('流数      : %d   流目录 RVA: 0x%x' % (nstreams, dir_rva))
    print('提示      : 小转储请用 WinDbg 分析（python scripts/analyze_dump.py <file>）')


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    path = sys.argv[1]
    data = open(path, 'rb').read()
    print('文件      : %s' % path)
    print('大小      : %d 字节' % len(data))

    sig = data[0:4]
    if sig == b'PAGE':
        parse_pagedu64(data)
    elif sig == b'MDMP':
        parse_mdmp(data)
    else:
        print('无法识别的转储签名: %r （期望 PAGE / MDMP）' % sig)
        sys.exit(2)


if __name__ == '__main__':
    main()
