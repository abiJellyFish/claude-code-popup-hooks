# Claude Code Popup Hooks

把 Claude Code 的权限申请和空闲通知变成交互式弹窗，用户可以在弹窗上直接操作选项。

## 效果

![权限申请弹窗](img/屏幕截图.png)

**权限申请弹窗**：显示工具详情 + 三个操作按钮（同意 / 同意并记住 / 拒绝）

**空闲通知弹窗**：Claude 响应完成后弹出提醒（6 秒自动关闭）

### ✨ 特性

- **不打断打字**：弹窗置顶显示但不抢夺键盘焦点，你可以继续在终端中输入
- **空闲通知异步化**：空闲提醒不会阻塞 Claude Code，弹窗自动关闭
- **跨平台**：自动适配 Windows / macOS / Linux 的字体和窗口行为
- **零依赖**：仅使用 Python 标准库（`tkinter`），无需 `pip install`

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
            "command": "python ~/.claude/hooks/notify.py",
            "async": true,
            "timeout": 10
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
            "command": "python ~/.claude/hooks/notify.py",
            "timeout": 120
          }
        ]
      }
    ]
  }
}
```

> 项目级使用时，将 `~/.claude/hooks/notify.py` 改为 `.claude/hooks/notify.py`
>
> Windows 用户可将 `python` 替换为 `pythonw` 以避免控制台窗口闪现

3. 无需 `pip install`，仅依赖 Python 标准库（`tkinter` 等）

## 按钮说明

| 按钮 | 行为 |
|------|------|
| **同意** | 仅本次允许，不保存规则 |
| **同意并记住** | 允许并保存到本地设置（下次自动通过） |
| **拒绝** | 阻止本次操作 |

键盘快捷键（需先点击弹窗获取焦点）：`Enter` = 同意，`Esc` = 拒绝

## 事件说明

| 事件 | Matcher | 触发时机 | 是否阻塞 |
|------|---------|---------|---------|
| `PermissionRequest` | `""`（全部） | 任何工具需要权限时 | 是（等待用户决策） |
| `Notification` | `idle_prompt` | Claude 响应完成，等待输入时 | 否（异步，6 秒后自动关闭） |

### Hook 配置说明

| 参数 | 说明 |
|------|------|
| `"async": true` | 异步执行，Claude Code 不等待脚本退出（用于 Notification） |
| `"timeout": 10` | 超时秒数，超时后 Claude Code 继续执行 |

## 设计说明

### 为什么弹窗不会打断打字？

1. **不抢夺键盘焦点**：`notify.py` 不使用 `focus_force()`，在 Windows 上使用 `SetWindowPos(SWP_NOACTIVATE)` 显示窗口但不激活
2. **空闲通知异步化**：`Notification` hook 配置了 `"async": true`，Claude Code 不会阻塞等待
3. **权限请求仍阻塞但不抢焦点**：`PermissionRequest` 需要等待用户决策，但弹窗置顶显示时终端依然保有键盘焦点，你可以在打字完成后再点击按钮

## ⚠️ 免责声明

**本项目为 B 站教学用途制作，未经完整测试，请勿在生产/开发环境中使用。**

教程见 B 站 [Yin_Code](https://space.bilibili.com/3706940936948128)

## 跨平台

`notify.py` 自动适配 Windows / macOS / Linux 的字体和窗口行为。

## License

MIT License
