#!/usr/bin/env python3
"""
从 msinfo32 导出（UTF-8 文本）中挖掘蓝屏分析相关的关键信息。
兼容中文版 msinfo32 的节标题。

用法:
    python mine_sysinfo.py <sysinfo_utf8.txt> [section]

section 可选:
    all       全部（默认）
    summary   系统摘要（OS/BIOS/CPU/内存/主板）
    gpu       显卡
    net       网络适配器（自动标记 TUN/VPN 特征）
    drivers   系统驱动程序（重点：第三方/非标准路径）
    wer       Windows 错误报告（BlueScreen / LiveKernelEvent）
    startup   启动程序
    recent    近期安装时间线（[加载的模块] 中按日期）
"""
import re
import sys

# 强制 UTF-8 输出（避免 Windows 控制台 GBK 乱码）
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TUN_SIGNS = ('wintun', 'wireguard', 'tap', '198.18', 'tun', 'clash', 'mihomo',
             'v2ray', 'sing-box', 'tailscale', 'vpn', 'forge', 'meta tunnel')
THIRD_PARTY_PATH_SIGNS = (r'\\??\\',)  # 原始设备路径前缀 \??\


def load(path):
    return open(path, encoding='utf-8').read().split('\n')


def find_sec(lines, name):
    for i, l in enumerate(lines):
        if l.strip() == name:
            return i
    return -1


def dump(lines, start, stop=None, label=''):
    if start < 0:
        print('未找到节: %s' % label)
        return
    print('=' * 70)
    print(label or lines[start].strip())
    print('=' * 70)
    for i in range(start + 1, stop if stop is not None else len(lines)):
        l = lines[i]
        if not l.strip():
            continue
        if l.strip().startswith('[') and l.strip().endswith(']'):
            break
        print(l.rstrip())


# ---------- 各节 ----------

def summary(lines):
    dump(lines, find_sec(lines, '[系统摘要]'), label='[系统摘要]')


def gpu(lines):
    dump(lines, find_sec(lines, '[显示]'), label='[显示]')


def net(lines):
    i = find_sec(lines, '[适配器]')
    if i < 0:
        i = find_sec(lines, '[网络]')
    if i < 0:
        print('未找到网络适配器节'); return
    print('=' * 70)
    print('[适配器]（TUN/VPN 特征已标记）')
    print('=' * 70)
    cur = []
    for j in range(i + 1, len(lines)):
        l = lines[j].rstrip()
        if not l.strip():
            continue
        if l.strip().startswith('[') and l.strip().endswith(']'):
            break
        if l.startswith('名称\t'):
            if cur:
                _print_adapter(cur)
            cur = [l]
        elif cur:
            cur.append(l)
    if cur:
        _print_adapter(cur)


def _print_adapter(rows):
    info = {}
    for l in rows:
        parts = l.split('\t', 1)
        if len(parts) == 2:
            info[parts[0].strip()] = parts[1].strip()
    name = info.get('名称', '?')
    joined = ' '.join(info.values()).lower()
    flagged = [s for s in TUN_SIGNS if s in joined]
    flag = ('  <== TUN/VPN 特征: %s' % ', '.join(flagged)) if flagged else ''
    print('-' * 60)
    print('名称: %s%s' % (name, flag))
    for k in ('IP 地址', '默认 IP 网关', '服务名称', '驱动程序', 'PNP 设备 ID'):
        if k in info:
            print('  %-14s %s' % (k, info[k]))


def drivers(lines):
    i = find_sec(lines, '[系统驱动程序]')
    if i < 0:
        print('未找到系统驱动程序节'); return
    print('=' * 70)
    print('[系统驱动程序]（第三方 / 非标准路径 / 运行中）')
    print('=' * 70)
    # 表头行示例：名称\t描述\t文件\t类型\t已启动\t启动模式\t状态\t...
    rows = []
    for j in range(i + 1, len(lines)):
        l = lines[j].rstrip()
        if not l.strip():
            continue
        if l.strip().startswith('[') and l.strip().endswith(']'):
            break
        cols = l.split('\t')
        if len(cols) >= 7 and cols[0].strip() not in ('名称', ''):
            rows.append((cols[0].strip(), cols[2].strip(), cols[6].strip()))

    def std_path(p):
        pl = p.lower()
        return pl.startswith('c:\\windows\\system32\\drivers') or pl.startswith('c:\\windows\\system32\\driverstore')

    third = [r for r in rows if not std_path(r[1])]
    running = [r for r in rows if '运行' in r[2]]
    print('\n-- 非标准路径驱动（第三方高嫌疑）--')
    for name, p, st in third:
        print('%-28s %-70s %s' % (name, p, st))
    print('\n-- 运行中的内核驱动 --')
    for name, p, st in running:
        print('%-28s %-70s %s' % (name, p, st))
    print('\n共 %d 条驱动记录, 运行中 %d, 非标准路径 %d' % (len(rows), len(running), len(third)))


def wer(lines):
    i = find_sec(lines, '[Windows 错误报告]')
    if i < 0:
        print('未找到 Windows 错误报告节'); return
    print('=' * 70)
    print('[Windows 错误报告] 关键事件 (BlueScreen / LiveKernelEvent / 崩溃应用)')
    print('=' * 70)
    show_next = False
    for j in range(i + 1, len(lines)):
        l = lines[j].rstrip()
        if not l.strip():
            continue
        if l.strip().startswith('[') and l.strip().endswith(']'):
            break
        # 每行 = 时间\t类型\t详情(内含换行转义 &#x000d;&#x000a;)
        parts = l.split('\t')
        if len(parts) >= 3 and re.match(r'\d{4}/\d{1,2}/\d{1,2}', parts[0].strip()):
            detail = parts[2]
            if 'BlueScreen' in detail or 'LiveKernelEvent' in detail:
                # 提取 bucket / 问题签名 / 事件
                print('-' * 60)
                print('时间: %s   类型: %s' % (parts[0].strip(), parts[1].strip()))
                for pat in (r'故障存储段[^\u0000]*?，类型', r'P\d: [^\u0000]*?P10',
                            r'事件名称: [^\u0000]*?Cab'):
                    m = re.search(pat, detail)
                    if m:
                        frag = m.group(0).replace('&#x000d;&#x000a;', ' | ')
                        print('  ' + frag[:400])
                m = re.search(r'附加文件.*?\\\\?[?]?[A-Za-z]:\\\\[^\u0000]*?\.dmp', detail)
                if m:
                    print('  dump: ' + m.group(0).replace('&#x000d;&#x000a;', ' ')[:200])
            elif 'Application Error' in detail:
                app = re.search(r'出错应用程序名称： ([^\u0000]*)', detail)
                mod = re.search(r'出错模块名称： ([^\u0000]*)', detail)
                code = re.search(r'异常代码： ([^\u0000]*)', detail)
                print('  [AppErr] %s  %s  %s'
                      % (app.group(1) if app else '?',
                         mod.group(1) if mod else '?',
                         code.group(1) if code else '?'))


def startup(lines):
    dump(lines, find_sec(lines, '[启动程序]'), label='[启动程序]')


def recent(lines, months=(7, 8)):
    i = find_sec(lines, '[加载的模块]')
    if i < 0:
        print('未找到加载的模块节'); return
    print('=' * 70)
    print('[加载的模块] 近期安装（日期命中 %s 月）' % ('/'.join(str(m) for m in months)))
    print('=' * 70)
    seen = set()
    for j in range(i + 1, len(lines)):
        l = lines[j].rstrip()
        if not l.strip():
            continue
        if l.strip().startswith('[') and l.strip().endswith(']'):
            break
        cols = l.split('\t')
        if len(cols) >= 6:
            date = cols[3].strip()
            if re.match(r'\d{4}/(%s)/\d+' % '|'.join('%d' % m for m in months), date):
                key = (cols[0].strip(), cols[5].strip()[:60])
                if key in seen:
                    continue
                seen.add(key)
                print('%s  %-22s %s' % (date, cols[0].strip()[:22], cols[5].strip()[:95]))


SECTIONS = {
    'summary': summary, 'gpu': gpu, 'net': net,
    'drivers': drivers, 'wer': wer, 'startup': startup, 'recent': recent,
}


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    path = sys.argv[1]
    sec = sys.argv[2].lower() if len(sys.argv) > 2 else 'all'
    lines = load(path)
    if sec == 'all':
        summary(lines); gpu(lines); net(lines); drivers(lines)
        wer(lines); startup(lines); recent(lines)
    elif sec in SECTIONS:
        SECTIONS[sec](lines)
    else:
        print('未知节: %s，可选: %s' % (sec, ', '.join(['all'] + list(SECTIONS))))
        sys.exit(2)


if __name__ == '__main__':
    main()
