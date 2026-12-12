# BiliTV Relay

B 站 TV 版（云视听小电视）解析中转服务 + 配套 APK 补丁。

把 TV 版 APK 的所有请求路由到自建中转，中转转发到 B 站上游并注入会员身份；
对无 TV 权益的会员内容，用网页端接口取正片 DASH 流覆盖官方试看响应，实现会员正片播放。

## 目录结构

```
server.js          服务端中转（Node.js），部署在备用机
patch/apk-patch.py APK 补丁脚本（smali 域名改写 + libbili.so 反篡改 + 软解）
build/build-apk.sh APK 构建脚本（编译 dex + 注入 + 签名）
```

## 架构

```
盒子(TV APK) ──所有请求──> 中转服务(server.js) ──转发+注入──> B站上游
                              │
                              ├─ 会员试看判定 → web接口取正片DASH → 覆盖给盒子
                              └─ 流代理(8620) 代拉CDN(带Referer, 多CDN择优)
```

## 端口映射

| 端口 | 用途 |
|------|------|
| 80 | API 按路径分流 |
| 8601~8606 | api/app/passport/account/bangumi/member |
| 8611~8618 | gtm/ottaaa 等 yst 广电链路 |
| 8620 | 流代理（代拉 CDN） |

## 服务端部署

```bash
npm install  # 依赖见 package.json
RELAY_DEBUG=1 node server.js
```

配置在 `data.json`（账号 cookie、shareMode、qualityMode 等）。
账号通过面板扫码/短信登录注入。

## APK 补丁

```bash
# 1. 反编译 + 打补丁
python3 patch/apk-patch.py --apk 原.apk --out patched --relay-ip 192.168.31.15

# 2. 构建
bash build/build-apk.sh 原.apk patched/apk_dec 输出.apk
```

补丁内容：
- 域名改写：`*.snm0516.aisee.tv` / `*.bilibili.com` / yst 域 → 中转内网 IP:端口
- okretro/moss baseUrl → 中转
- `libbili.so` 0x19ba 反篡改绕过（防闪退）
- 软解补丁（强制 use-mediacodec=0）

## 试看替换机制

1. 盒子请求 playurl，中转转发官方 TV 上游
2. 官方对无 TV 权益会员返回 720P 试看（`quality<112`）
3. 中转判定试看 → 用账号 Cookie 调 `/pgc/player/web/playurl`（带 ep_id）拿正片 DASH
4. 以官方响应为骨架，用正片 dash 覆盖，保留 durl 兼容
5. CDN URL 包装到 8620 流代理（带 Referer 代拉，多 CDN 择优）

## 说明

- 仅用于自建中转场景，需自备 B 站账号 Cookie
- APK 与服务端版本需匹配内网地址
