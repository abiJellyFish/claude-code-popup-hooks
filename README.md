# Claude Code Popup Hooks

把 Claude Code 的权限申请和空闲通知变成交互式弹窗，用户可以在弹窗上直接操作选项。

## 效果

![权限申请弹窗](img/屏幕截图.png)

**权限申请弹窗**：显示工具详情 + 三个操作按钮（同意 / 同意并记住 / 拒绝）

**空闲通知弹窗**：Claude 响应完成后弹出提醒

## 安装

1. 复制 `notify.py` 到 `~/.claude/hooks/`（全局）或 `.claude/hooks/`（项目级）

2. 在 `~/.claude/settings.json` 或 `.claude/settings.json` 中添加：

```json
{
  "hooks": {
    "Notification": [
      {
        "matcher": "idle_prompt",
        "hooks": [
          {
            "type": "command",
            "command": "python ~/.claude/hooks/notify.py"
          }
        ]
      }
    ],
    "PermissionRequest": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "python ~/.claude/hooks/notify.py"
          }
        ]
      }
    ]
  }
}
```

> 项目级使用时，将 `~/.claude/hooks/notify.py` 改为 `.claude/hooks/notify.py`

3. 无需 `pip install`，仅依赖 Python 标准库（`tkinter` 等）

## 按钮说明

| 按钮 | 行为 |
|------|------|
| **同意** | 仅本次允许，不保存规则 |
| **同意并记住** | 允许并保存到本地设置（下次自动通过） |
| **拒绝** | 阻止本次操作 |

键盘快捷键：`Enter` = 同意，`Esc` = 拒绝

## 事件说明

| 事件 | Matcher | 触发时机 |
|------|---------|---------|
| `PermissionRequest` | `""`（全部） | 任何工具需要权限时 |
| `Notification` | `idle_prompt` | Claude 响应完成，等待输入时 |

## ⚠️ 免责声明

**本项目为 B 站教学用途制作，未经完整测试，请勿在生产/开发环境中使用。**

教程见 B 站 [Yin_Code](https://space.bilibili.com/3706940936948128)

## 跨平台

`notify.py` 自动适配 Windows / macOS / Linux 的字体和窗口行为。

## License

MIT License
