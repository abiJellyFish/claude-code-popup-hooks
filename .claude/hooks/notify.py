#!/usr/bin/env python3
"""
Claude Code Popup Hooks — notify.py
Shows interactive popup for PermissionRequest and idle Notification.

Key features:
- Popup stays on top of all windows but does NOT steal keyboard focus
- You can keep typing in the terminal while deciding
- Global hotkeys (Ctrl+Shift+Y = Allow, Ctrl+Shift+N = Deny) work from ANY window
- Idle notification auto-closes after 6 seconds

Usage: python notify.py
Reads hook JSON from stdin, prints decision JSON to stdout for PermissionRequest.
"""

import sys
import os
import json
import traceback
import tkinter as tk

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ERROR_LOG = os.path.join(SCRIPT_DIR, 'notify_error.log')

# ── platform setup ─────────────────────────────────────────────────────

IS_WIN = sys.platform == 'win32'
IS_MAC = sys.platform == 'darwin'

if IS_WIN:
    try:
        import ctypes
        ctypes.windll.user32.ShowWindow(
            ctypes.windll.kernel32.GetConsoleWindow(), 0
        )
    except Exception:
        pass

# Cross-platform fonts
if IS_WIN:
    FONT = 'Microsoft YaHei UI'
    MONO = 'Consolas'
elif IS_MAC:
    FONT = 'Helvetica Neue'
    MONO = 'Menlo'
else:
    FONT = 'Noto Sans'
    MONO = 'DejaVu Sans Mono'

C = {
    'bg':      '#f8f9fa',
    'card':    '#ffffff',
    'text':    '#212529',
    'accent':  '#4361ee',
    'accent2': '#3a56d4',
    'danger':  '#e63946',
    'danger2': '#c5303c',
    'border':  '#dee2e6',
    'bar_bg':  '#f1f3f5',
}

IDLE_AUTO_CLOSE_MS = 6000

REMEMBER_COLOR = '#2d6a4f'
REMEMBER_HOVER = '#40916c'

# ── global hotkeys (Windows) ───────────────────────────────────────────
# Uses GetAsyncKeyState polling via tkinter's after() loop.
# Ctrl+Shift+Y = Allow, Ctrl+Shift+N = Deny — works from ANY window.
# Much simpler and more reliable than RegisterHotKey + background thread:
# no message pump issues, no admin rights needed, no hotkey conflicts.

def _install_global_hotkeys(root, on_allow, on_deny):
    """
    Poll for Ctrl+Shift+Y / Ctrl+Shift+N via GetAsyncKeyState.
    Works system-wide (GetAsyncKeyState reads physical key state even
    when our window is inactive).
    Returns a cancel callable; returns None on non-Windows.
    """
    if not IS_WIN:
        return None

    VK_CTRL = 0x11
    VK_SHIFT = 0x10
    VK_Y = 0x59
    VK_N = 0x4E

    # Track edge transitions: only fire once per key-down while modifiers held
    state = {'y': False, 'n': False}
    cancelled = False

    def poll():
        nonlocal cancelled
        if cancelled:
            return

        try:
            mods = (ctypes.windll.user32.GetAsyncKeyState(VK_CTRL) & 0x8000
                    and ctypes.windll.user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)

            y_held = bool(ctypes.windll.user32.GetAsyncKeyState(VK_Y) & 0x8000)
            n_held = bool(ctypes.windll.user32.GetAsyncKeyState(VK_N) & 0x8000)

            if mods:
                if y_held and not state['y']:
                    state['y'] = True
                    if not cancelled:
                        on_allow()
                        return
                if n_held and not state['n']:
                    state['n'] = True
                    if not cancelled:
                        on_deny()
                        return
            else:
                # Modifiers released — reset all tracking
                state['y'] = False
                state['n'] = False

            # Only update tracking when modifiers are held (prevents stuck states)
            if mods:
                state['y'] = y_held
                state['n'] = n_held
        except Exception:
            pass

        try:
            root.after(50, poll)
        except Exception:
            pass  # root destroyed

    root.after(100, poll)  # Start after window is visible

    def cancel():
        nonlocal cancelled
        cancelled = True

    return cancel


# ── window helpers ─────────────────────────────────────────────────────

def _center(root, w, h):
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f'{w}x{h}+{(sw-w)//2}+{(sh-h)//2}')


def _show_gentle(root):
    """
    Show window ALWAYS-ON-TOP without stealing keyboard focus.

    Like the desktop pet's permission bubble:
      - Always visible above other windows (topmost)
      - Does NOT activate → terminal keeps keyboard focus
      - Mouse clicks work normally
      - Other windows remain fully interactive behind the popup
    """
    root.lift()
    root.attributes('-topmost', True)

    if IS_WIN:
        try:
            hwnd = root.winfo_id()
            HWND_TOPMOST = -1
            # SWP_NOACTIVATE: don't activate (keep terminal focus)
            # SWP_NOMOVE | SWP_NOSIZE: preserve geometry
            SWP_NOSIZE = 0x0001
            SWP_NOMOVE = 0x0002
            SWP_NOACTIVATE = 0x0010
            flags = SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
            ctypes.windll.user32.SetWindowPos(
                hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags
            )
        except Exception:
            pass


def _extract_detail(tool_input):
    lines = []
    for k, v in tool_input.items():
        if k == 'description':
            continue
        if isinstance(v, str):
            lines.append(f'{k}: {v}')
        elif isinstance(v, (int, float, bool)):
            lines.append(f'{k}: {v}')
        elif isinstance(v, dict):
            lines.append(f'{k}: {json.dumps(v, ensure_ascii=False)}')
        elif isinstance(v, list):
            lines.append(f'{k}: {json.dumps(v, ensure_ascii=False)}')
    return '\n'.join(lines)


# ── dialogs ────────────────────────────────────────────────────────────

def show_permission_dialog(data):
    """
    Show a permission request popup.

    - Always-on-top, does NOT steal keyboard focus
    - Global hotkeys Ctrl+Shift+Y (Allow) / Ctrl+Shift+N (Deny) work from any window
    - Local shortcuts Enter (Allow) / Esc (Deny) work when popup is focused
    - Blocks until user decides (Claude Code awaits the response)
    """
    tool_name = data.get('tool_name', 'Unknown')
    tool_input = data.get('tool_input', {})
    suggestions = data.get('permission_suggestions', [])

    decision = {'behavior': 'deny'}

    root = tk.Tk()
    root.title('Claude Code · 权限申请')
    root.resizable(False, False)
    root.configure(bg=C['bg'])

    n = len(suggestions)
    win_h = 280 + min(n, 4) * 38
    _center(root, 480, win_h)

    # Header
    header = tk.Frame(root, bg=C['bg'])
    header.pack(fill='x', padx=20, pady=(18, 10))
    tk.Label(header, text='Claude 需要授权',
             font=(FONT, 12, 'bold'), fg=C['text'], bg=C['bg']).pack(anchor='w')

    # Card with tool details
    card = tk.Frame(root, bg=C['card'], padx=14, pady=10,
                    highlightbackground=C['border'], highlightthickness=1)
    card.pack(fill='x', padx=16, pady=(0, 10))

    tk.Label(card, text=tool_name,
             font=(MONO, 10, 'bold'), fg=C['accent'], bg=C['card']).pack(anchor='w')

    detail = _extract_detail(tool_input)
    if detail:
        detail_frame = tk.Frame(card, bg=C['card'])
        detail_frame.pack(fill='x', pady=(4, 0))

        detail_text = tk.Text(detail_frame, font=(MONO, 13), fg=C['text'], bg=C['card'],
                              wrap='word', height=4, bd=0, padx=0, pady=0,
                              cursor='arrow', relief='flat')
        detail_text.insert('1.0', detail)
        detail_text.configure(state='disabled')
        detail_text.pack(side='left', fill='both', expand=True)

        scrollbar = tk.Scrollbar(detail_frame, command=detail_text.yview, bd=0,
                                 elementborderwidth=0, highlightthickness=0)
        scrollbar.pack(side='right', fill='y')
        detail_text.configure(yscrollcommand=scrollbar.set)

    # Hotkey hint
    hotkey_hint = '🌐 全局快捷键: Ctrl+Shift+Y 同意 | Ctrl+Shift+N 拒绝（可在任意窗口使用）'
    hint = tk.Label(root, text=hotkey_hint,
                    font=(FONT, 8), fg='#6c757d', bg=C['bg'])
    hint.pack(pady=(0, 2))

    def on_allow_once():
        decision['behavior'] = 'allow'
        root.destroy()

    def on_allow_rule(sugg):
        decision['behavior'] = 'allow'
        decision['updatedPermissions'] = [sugg]
        root.destroy()

    def on_deny():
        root.destroy()

    # Register global hotkeys BEFORE mainloop
    hotkey_cleanup = _install_global_hotkeys(root, on_allow_once, on_deny)

    # Ensure hotkeys are unregistered when the window closes
    def _on_destroy():
        if hotkey_cleanup:
            hotkey_cleanup()
        root.destroy()
    root.protocol('WM_DELETE_WINDOW', _on_destroy)

    # Bottom button bar
    bar = tk.Frame(root, bg=C['bar_bg'], padx=16, pady=12)
    bar.pack(fill='x', side='bottom')

    tk.Frame(root, bg=C['border'], height=1).pack(fill='x', side='bottom')

    btn_deny = tk.Button(bar, text='拒绝 (Ctrl+Shift+N)', command=on_deny,
                         bg=C['bar_bg'], fg=C['danger'],
                         font=(FONT, 10, 'bold'),
                         activebackground=C['bar_bg'], activeforeground=C['danger2'],
                         relief='flat', padx=16, pady=6, cursor='hand2', bd=0)
    btn_deny.pack(side='right', padx=(8, 0))

    if not suggestions:
        suggestions = [{
            'type': 'addRules',
            'rules': [{'toolName': tool_name}],
            'behavior': 'allow',
            'destination': 'localSettings',
        }]
    btn_remember = tk.Button(bar, text='同意并记住',
                    command=lambda s=suggestions[0]: on_allow_rule(s),
                    bg=REMEMBER_COLOR, fg='#ffffff',
                    font=(FONT, 10),
                    activebackground=REMEMBER_HOVER, activeforeground='#ffffff',
                    relief='flat', padx=14, pady=6, cursor='hand2', bd=0)
    btn_remember.pack(side='right', padx=(0, 6))

    btn_allow = tk.Button(bar, text='同意 (Ctrl+Shift+Y)', command=on_allow_once,
                          bg=C['accent'], fg='#ffffff',
                          font=(FONT, 10, 'bold'),
                          activebackground=C['accent2'], activeforeground='#ffffff',
                          relief='flat', padx=20, pady=6, cursor='hand2', bd=0)
    btn_allow.pack(side='right', padx=(0, 8))

    # Show window always-on-top WITHOUT stealing focus
    _show_gentle(root)

    # Local keyboard shortcuts (work when popup is focused/clicked)
    root.bind('<Escape>', lambda e: on_deny())
    root.bind('<Return>', lambda e: on_allow_once())

    root.mainloop()
    return decision


def show_idle_dialog(data):
    """
    Show an idle notification popup.

    - Always-on-top, does NOT steal keyboard focus
    - Auto-closes after IDLE_AUTO_CLOSE_MS (default 6 seconds)
    - Since the hook is async, Claude Code continues immediately
    """
    root = tk.Tk()
    root.title('Claude Code')
    root.resizable(False, False)
    root.configure(bg=C['bg'])
    _center(root, 320, 140)

    main = tk.Frame(root, bg=C['bg'], padx=24, pady=20)
    main.pack(fill='both', expand=True)

    tk.Label(main, text='✅ Claude 已完成，等待输入',
             font=(FONT, 11), fg=C['text'], bg=C['bg']).pack()

    hint = tk.Label(main,
                    text='弹窗将自动关闭，不会打断打字',
                    font=(FONT, 8), fg='#6c757d', bg=C['bg'])
    hint.pack(pady=(4, 0))

    def close():
        root.destroy()

    btn = tk.Button(main, text='知道了', command=close,
                    bg=C['accent'], fg='#ffffff',
                    font=(FONT, 9, 'bold'),
                    activebackground=C['accent2'], activeforeground='#ffffff',
                    relief='flat', padx=24, pady=5, cursor='hand2', bd=0)
    btn.pack(pady=(14, 0))

    # Show always-on-top without stealing focus
    _show_gentle(root)

    root.bind('<Escape>', lambda e: close())
    root.bind('<Return>', lambda e: close())

    # Auto-close after timeout
    if IDLE_AUTO_CLOSE_MS > 0:
        root.after(IDLE_AUTO_CLOSE_MS, close)

    root.mainloop()


# ── entry ──────────────────────────────────────────────────────────────
def main():
    try:
        raw = sys.stdin.buffer.read()
        if not raw:
            return
        data = json.loads(raw.decode())
    except Exception:
        with open(ERROR_LOG, 'a', encoding='utf-8') as f:
            f.write(f'[stdin-error] {traceback.format_exc()}\n')
        return

    event = data.get('hook_event_name', '')

    try:
        if event == 'PermissionRequest':
            decision = show_permission_dialog(data)
            output = {
                'hookSpecificOutput': {
                    'hookEventName': 'PermissionRequest',
                    'decision': decision,
                }
            }
            print(json.dumps(output, ensure_ascii=False))
        elif event == 'Notification':
            show_idle_dialog(data)
    except Exception:
        with open(ERROR_LOG, 'a', encoding='utf-8') as f:
            f.write(f'[gui-error] {traceback.format_exc()}\n')


if __name__ == '__main__':
    main()
