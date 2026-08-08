#!/usr/bin/env python3
"""
把 msinfo32 / systeminfo 导出转成 UTF-8 文本（自动检测编码）。
中文系统导出常为 UTF-16LE（BOM FF FE），直接用 Read/控制台看会乱码。

用法:
    python convert_sysinfo.py <输入文件> [输出文件，默认 <输入>_utf8.txt]
"""
import os
import sys

# 强制 UTF-8 输出（避免 Windows 控制台 GBK 乱码）
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def detect_and_decode(data):
    if data[:2] == b'\xff\xfe':
        return data.decode('utf-16-le')
    if data[:3] == b'\xef\xbb\xbf':
        return data.decode('utf-8-sig')
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError:
        return data.decode('gb18030', errors='replace')


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    text = detect_and_decode(open(src, 'rb').read())
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + '_utf8.txt'
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(text)
    print('已转换 %s -> %s（%d 字符）' % (src, dst, len(text)))
    print('后续请用: python scripts/mine_sysinfo.py %s all' % dst)


if __name__ == '__main__':
    main()
