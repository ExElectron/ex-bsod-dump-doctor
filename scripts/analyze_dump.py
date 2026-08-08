#!/usr/bin/env python3
"""
用 WinDbg (cdb) 对 Windows 崩溃转储做完整分析。
自动：安装 WinDbg（若缺失）→ 配置微软符号服务器 → 运行
      ".bugcheck; vertarget; !analyze -v; lm n; q"
→ 保存 <dump>.analysis.log 并打印关键结论。

用法:
    python analyze_dump.py <dump.dmp> [符号缓存目录]

输出:
    <dump>.analysis.log            完整 WinDbg 日志（保留备查）
    控制台                         打印 bugcheck / 故障模块 / 故障桶 / 进程 / 关键堆栈

依赖:
    WinDbg（自动 winget 安装，或已存在 cdbX64.exe / kdX64.exe / WinDbgX）
"""
import glob
import os
import re
import subprocess
import sys

# 强制 UTF-8 输出（避免 Windows 控制台 GBK 乱码）
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WINDBG_PACKAGE = 'Microsoft.WinDbg'
SYMSRV = 'https://msdl.microsoft.com/download/symbols'


def find_cdb():
    """在常见位置找 cdb/kd 可执行文件。"""
    candidates = []
    la = os.environ.get('LOCALAPPDATA', '')
    if la:
        candidates.append(os.path.join(la, 'Microsoft', 'WindowsApps', 'cdbX64.exe'))
        candidates.append(os.path.join(la, 'Microsoft', 'WindowsApps', 'kdX64.exe'))
    prog = r'C:\Program Files\WindowsApps'
    for d in sorted(glob.glob(os.path.join(prog, 'Microsoft.WinDbg_*'))):
        candidates.append(os.path.join(d, 'amd64', 'cdb.exe'))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def ensure_cdb():
    cdb = find_cdb()
    if cdb:
        print('使用 WinDbg: %s' % cdb)
        return cdb
    print('未找到 WinDbg，正在通过 winget 安装 %s ...' % WINDBG_PACKAGE)
    subprocess.run(
        ['winget', 'install', WINDBG_PACKAGE, '--silent',
         '--accept-package-agreements', '--accept-source-agreements',
         '--disable-interactivity'],
        check=False)
    cdb = find_cdb()
    if not cdb:
        print('WinDbg 安装失败或未找到 cdb.exe。请手动安装 Debugging Tools for Windows 后重试。')
        sys.exit(1)
    print('WinDbg 已安装: %s' % cdb)
    return cdb


def run_cdb(cdb, dump, symdir, commands, logfile):
    sympath = 'srv*%s*%s' % (symdir, SYMSRV)
    cmd = [cdb, '-z', dump, '-y', sympath, '-c', commands + '; q', '-logo', logfile]
    print('运行: %s' % ' '.join(cmd))
    print('（符号首次下载可能较慢，请耐心等待）')
    subprocess.run(cmd, check=False)


def extract(logfile):
    """从 WinDbg 日志中提取关键结论。"""
    txt = open(logfile, encoding='utf-8', errors='replace').read()

    def grab(pattern, flags=0):
        m = re.search(pattern, txt, flags)
        return m.group(1).strip() if m else None

    print()
    print('=' * 70)
    print('关键结论（!analyze -v）')
    print('=' * 70)
    bc = grab(r'Bugcheck code (\S+)') or grab(r'BUGCHECK_CODE:\s*(\S+)')
    args = grab(r'Arguments (.*)') or grab(r'BUGCHECK_P1:\s*(\S+)')
    print('Bugcheck  : %s' % bc)
    if args:
        print('Arguments : %s' % args)
    for key in ('DPC_TIMEOUT_TYPE', 'PROCESS_NAME', 'MODULE_NAME',
                'IMAGE_NAME', 'SYMBOL_NAME', 'FAILURE_BUCKET_ID'):
        v = grab(r'%s:\s*(\S+)' % key)
        if v:
            print('%-14s: %s' % (key, v))
    st = grab(r'STACK_TEXT:\s*\n(.*?)(?=\n\S|$)', re.S)
    if st:
        print()
        print('堆栈 (STACK_TEXT):')
        print(st.rstrip())
    ver = grab(r'Windows 10 Kernel Version (\S+)')
    if ver:
        print('内核版本  : %s' % ver)
    return txt


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    dump = sys.argv[1]
    if not os.path.isfile(dump):
        print('转储文件不存在: %s' % dump)
        sys.exit(2)
    symdir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.getcwd(), 'symbols')
    os.makedirs(symdir, exist_ok=True)
    logfile = os.path.splitext(dump)[0] + '.analysis.log'

    cdb = ensure_cdb()
    # 主分析：bugcheck + 版本 + 完整分析 + 模块列表（注意: 用 'lm n' 避免 'lm t' 卡死）
    run_cdb(cdb, dump, symdir,
            '.bugcheck; vertarget; !analyze -v; lm n',
            logfile)
    txt = extract(logfile)

    # 自愈：微软符号服务器偶发返回错版内核 PDB → WRONG_SYMBOLS（间歇性），
    # 用全新符号目录最多重试 3 次，通常会命中正常节点。
    attempts = 0
    while ('WRONG_SYMBOLS' in txt or 'wrong.symbols' in txt) and attempts < 3:
        attempts += 1
        print('\n检测到符号不匹配 (WRONG_SYMBOLS)，改用全新符号目录重试 (%d/3)...' % attempts)
        fresh = os.path.join(symdir, '_fresh_%d_%d' % (os.getpid(), attempts))
        os.makedirs(fresh, exist_ok=True)
        logfile2 = os.path.splitext(dump)[0] + '.analysis2.log'
        run_cdb(cdb, dump, fresh,
                '.bugcheck; vertarget; !analyze -v; lm n',
                logfile2)
        txt2 = extract(logfile2)
        if 'WRONG_SYMBOLS' in txt2 or 'wrong.symbols' in txt2:
            os.remove(logfile2)
            txt = txt2
        else:
            os.replace(logfile2, logfile)
            print('已用全新符号目录重试成功，日志更新: %s' % logfile)
            txt = txt2
            break

    if 'WRONG_SYMBOLS' in txt or 'wrong.symbols' in txt:
        print('\n注意: 多次重试仍 WRONG_SYMBOLS —— 微软符号服务器对该 build 的 PDB 疑似有误，'
              '堆栈可能降级为 nt+0x...，请改看第三方模块帧/故障桶定位。')

    print()
    print('完整日志已保存: %s' % logfile)


if __name__ == '__main__':
    main()
