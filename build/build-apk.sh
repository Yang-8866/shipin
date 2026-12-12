#!/usr/bin/env bash
# 构建补丁后的 APK
# 用法: ./build-apk.sh <原始APK> <反编译目录> <输出APK> [keystore] [storepass] [alias]
set -e

ORIG_APK="$1"
DEC_DIR="$2"
OUT_APK="$3"
KEYSTORE="${4:-v6.keystore}"
STOREPASS="${5:-v6pass123}"
KEYPASS="${6:-v6pass123}"
ALIAS="${7:-v6}"

DEXMAP="classes.dex=smali"
DEXMAP="$DEXMAP,classes2.dex=smali_classes2"
DEXMAP="$DEXMAP,classes3.dex=smali_classes3"
DEXMAP="$DEXMAP,classes4.dex=smali_classes4"
DEXMAP="$DEXMAP,classes5.dex=smali_classes5"
DEXMAP="$DEXMAP,classes6.dex=smali_classes6"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "[build] 编译 dex..."
IFS=',' read -ra MAP <<< "$DEXMAP"
declare -A DExmap
for pair in "${MAP[@]}"; do
  dex="${pair%%=*}"; dir="${pair#*=}"
  smali a "$DEC_DIR/$dir" -o "$WORK/$dex"
  DExmap["$dex"]="$WORK/$dex"
done

echo "[build] 注入 dex 与 libbili.so 到原始 APK..."
python3 - "$ORIG_APK" "$OUT_APK" "$WORK" <<'PY'
import sys, zipfile, os, shutil
orig, out, work = sys.argv[1], sys.argv[2], sys.argv[3]
mapping = {
  'classes.dex':'classes.dex','classes2.dex':'classes2.dex','classes3.dex':'classes3.dex',
  'classes4.dex':'classes4.dex','classes5.dex':'classes5.dex','classes6.dex':'classes6.dex',
}
so = open(os.path.join(work, 'libbili.so'), 'rb').read() if os.path.exists(os.path.join(work,'libbili.so')) else None
# so 从反编译目录取
so = None
with zipfile.ZipFile(orig) as zin:
    for n in zin.namelist():
        if n == 'lib/armeabi-v7a/libbili.so':
            so = zin.read(n)
with zipfile.ZipFile(orig) as zin, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zout:
    for it in zin.infolist():
        n = it.filename
        if n.startswith('META-INF/') and n.endswith(('.SF','.RSA','.DSA','.MF')):
            continue
        if n in mapping:
            zout.writestr(it, open(os.path.join(work, n), 'rb').read())
        elif n == 'lib/armeabi-v7a/libbili.so':
            zout.writestr(it, so)
        else:
            zout.writestr(it, zin.read(n))
print('[build] APK 重建完成')
PY

echo "[build] 对齐 + 签名..."
zipalign -f 4 "$OUT_APK" "$OUT_APK.tmp"
mv "$OUT_APK.tmp" "$OUT_APK"
jarsigner -keystore "$KEYSTORE" -storepass "$STOREPASS" -keypass "$KEYPASS" \
  -sigalg SHA256withRSA "$OUT_APK" "$ALIAS"
jarsigner -verify "$OUT_APK"

echo "[build] 完成: $OUT_APK"
