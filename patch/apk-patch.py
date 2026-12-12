#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BiliTV Relay APK 补丁脚本
把官方 TV 版 APK 的请求路由改写到自建中转服务，并打反篡改 + 软解补丁。

用法:
    python3 apk-patch.py --apk 原.apk --out 输出目录 --relay-ip 192.168.31.15

说明:
    - 需要先 apktool 反编译原 APK
    - 脚本对反编译目录做 smali 修改 + libbili.so 补丁
    - 域名映射见下方 PORT_MAP
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

# 中转端口映射: 官方子域 -> 中转端口
PORT_MAP = {
    'api': 8601, 'app': 8602, 'passport': 8603,
    'account': 8604, 'bangumi': 8605, 'member': 8606,
    # yst/广电 OTT 链路
    'gtm': 8611, 'gtmnb': 8612, 'ottaaa': 8613, 'ottaanb': 8614,
    'ottpauth': 8615, 'ystmember': 8616, 'proving': 8617, 'ystlogin': 8618,
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apk', required=True, help='原始 APK 路径')
    ap.add_argument('--out', default='patched', help='输出目录(存放反编译+补丁结果)')
    ap.add_argument('--relay-ip', default='192.168.31.15', help='中转服务内网IP')
    ap.add_argument('--apktool', default='apktool', help='apktool 命令')
    args = ap.parse_args()

    IP = args.relay_ip
    dec = os.path.join(args.out, 'apk_dec')

    # 1. 反编译
    if os.path.isdir(dec):
        shutil.rmtree(dec)
    subprocess.run([args.apktool, 'd', '-f', '-o', dec, args.apk], check=True)

    # 2. 替换域名: 所有 *.snm0516.aisee.tv / *.bilibili.com / yst 域 -> 中转
    #    带 https:// 前缀的 URL 改 scheme 为 http 并带端口
    def repl_url(m):
        sub = m.group(1)
        port = PORT_MAP.get(sub, 8601)
        return f'http://{IP}:{port}'

    changed = []
    for f in glob.glob(os.path.join(dec, '**', '*.smali'), recursive=True):
        s = open(f, encoding='utf-8', errors='ignore').read()
        orig = s
        # https://X.域/... -> http://IP:port/...
        s = re.sub(r'https://([a-z-]+)\.(snm0516\.aisee\.tv|bilibili\.(com|tv|cn|co|net)|yst\.aisee\.tv|cooperation\.aisee\.tv)', repl_url, s)
        # 裸域名 X.域 -> IP:port
        s = re.sub(r'([a-z-]+)\.(snm0516\.aisee\.tv|bilibili\.(com|tv|cn|co|net)|yst\.aisee\.tv|cooperation\.aisee\.tv)', repl_url, s)
        if s != orig:
            open(f, 'w', encoding='utf-8').write(s)
            changed.append(os.path.relpath(f, dec))

    # 3. yf4.smali 拦截器: 强制 scheme http + 端口(上述已覆盖, 此处补 scheme)
    yf4 = os.path.join(dec, 'smali_classes4/bl/yf4.smali')
    if os.path.exists(yf4):
        s = open(yf4, encoding='utf-8').read()
        # 拦截器分支里 host() 后补 scheme http
        s = re.sub(
            r'(invoke-virtual \{v3, v4\}, Lokhttp3/HttpUrl\$Builder;->host\(Ljava/lang/String;\)Lokhttp3/HttpUrl\$Builder;\s*\n\s*move-result-object v3\s*\n)(\s*const/16 v4, 0x219[0-9a-f])',
            r'\1    const-string v4, "http"\n    invoke-virtual {v3, v4}, Lokhttp3/HttpUrl$Builder;->scheme(Ljava/lang/String;)Lokhttp3/HttpUrl$Builder;\n    move-result-object v3\n\2',
            s)
        open(yf4, 'w', encoding='utf-8').write(s)

    # 4. libbili.so 反篡改补丁: 0x19ba -> bx lr; nop (防闪退)
    so = os.path.join(dec, 'lib/armeabi-v7a/libbili.so')
    if os.path.exists(so):
        d = bytearray(open(so, 'rb').read())
        d[0x19ba:0x19be] = bytes.fromhex('704700bf')
        open(so, 'wb').write(bytes(d))

    # 5. 软解补丁: 强制 use-mediacodec=0 (绕过硬解 -100)
    ijk = os.path.join(dec, 'smali_classes6/tv/danmaku/ijk/media/player/IjkMediaPlayerItem.smali')
    if os.path.exists(ijk):
        s = open(ijk, encoding='utf-8').read()
        s = s.replace(
            'iget-boolean v8, v8, Ltv/danmaku/ijk/media/player/IjkMediaConfigParams;->mEnableHwCodec:Z',
            'const/4 v8, 0x0')
        open(ijk, 'w', encoding='utf-8').write(s)

    print(f'[patch] 修改 smali 文件数: {len(changed)}')
    for c in changed:
        print('  ', c)
    print(f'[patch] libbili.so 反篡改补丁完成')
    print(f'[patch] 软解补丁完成')
    print(f'[patch] 反编译目录: {dec}')

if __name__ == '__main__':
    main()
