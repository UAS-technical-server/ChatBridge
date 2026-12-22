# OneBot v11 适配器

ChatBridge 的 OneBot v11 适配器是一个反向 WebSocket 服务端。LLBOT 的
`plugin-onebot11` 主动连接到 ChatBridge，并通过同一连接接收 API 调用。

## 启动

安装 OneBot 附加依赖：

```text
python -m pip install -e ".[onebot11]"
```

启动适配器：

```text
python ChatBridge.pyz onebot11_bot
```

首次启动会生成 `ChatBridge_onebot11.json` 并退出。填写后再次启动。

## 配置

```json5
{
    "aes_key": "ChatBridge Hub 共用的加密密钥",
    "name": "qq-onebot",
    "password": "该 ChatBridge 客户端的密码",
    "server_hostname": "127.0.0.1",
    "server_port": 30001,
    "listen_host": "127.0.0.1",
    "listen_port": 30002,
    "path": "/onebot/v11/ws/",
    "access_token": "LLBOT 反向 WebSocket Token",
    "react_group_ids": [123456789],
    "mc_to_qq_forward_all": false,
    "qq_to_mc_forward_all": false,
    "mc_message_prefix": "!!mc",
    "qq_message_prefix": "!!qq",
    "image_view": false,
    "max_message_length": 500,
    "max_message_bytes": 1048576,
    "api_timeout": 10,
    "client_to_query_stats": "",
    "client_to_query_online": ""
}
```

`react_group_ids` 为空时不会转发任何群消息，避免误接入其他群。

将 `image_view` 设为 `true` 时，带 URL 的 QQ 图片会转换为
`[[CICode, url=..., name=图片]]`，供安装了 ChatImage 的 Minecraft 客户端
显示；Minecraft 消息中的同类 CICode 也会转换为 OneBot 图片消息段。

## LLBOT

LLBOT OneBot v11 插件应配置一条反向 WebSocket：

```text
ws://127.0.0.1:30002/onebot/v11/ws/
```

Token 与 `access_token` 相同。监听地址和端口应只对 LLBOT 所在主机或
受控私有网络开放，不得暴露公网。

适配器同时支持：

- `Authorization: Bearer <token>`
- URL 查询参数 `access_token=<token>`

## 消息行为

两个方向分别配置“主动全量推送”或“被动命令转发”。

### Minecraft -> QQ

- `mc_to_qq_forward_all=false`（被动，默认）：只有 Minecraft 中形如
  `!!qq <内容>` 的聊天会转发到 QQ，`!!qq` 本身不会出现在 QQ 消息里；
- `mc_to_qq_forward_all=true`（主动）：每条普通 Minecraft 聊天都会自动转发到
  配置的 QQ 群。

### QQ -> Minecraft

- `qq_to_mc_forward_all=false`（被动，默认）：只有 QQ 群中形如
  `!!mc <内容>` 的消息会转发到 Minecraft，`!!mc` 本身不会出现在游戏聊天里；
- `qq_to_mc_forward_all=true`（主动）：每条普通 QQ 群聊都会自动转发到
  Minecraft。

两个开关互相独立，因此可以配置为：

- 两端都主动：双向普通聊天自动转发；
- 两端都被动：恢复原始插件的 `!!qq` / `!!mc` 指令行为；
- Minecraft 主动、QQ 被动：游戏聊天自动去 QQ，但 QQ 必须用 `!!mc`；
- Minecraft 被动、QQ 主动：QQ 消息自动进游戏，但游戏必须用 `!!qq`。

`!!help`、`!!ping`、`!!online`、`!!stats` 仍作为命令处理，不会因为主动模式
而重复广播。命令前缀分别由 `qq_message_prefix`（Minecraft 发往 QQ）和
`mc_message_prefix`（QQ 发往 Minecraft）配置。

旧配置中的 `forward_all_messages` 不再使用；升级后默认恢复上述命令驱动的
被动行为，配置文件会自动写入两个新的独立开关。

适配器会忽略机器人自身消息，并按消息 ID 做短期去重，以降低消息回环和
重连后的重复上报。
