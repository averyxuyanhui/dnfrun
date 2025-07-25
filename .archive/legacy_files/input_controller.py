"""
input_controller.py - 输入控制器模块（保持向后兼容）
这个文件保持现有的DefaultInputController，同时导入新的多控制器支持
"""

# 导入新的多控制器模块
from input_controllers import (
    DefaultInputController as NewDefaultInputController,
    GhostInputController,
    create_input_controller,
    get_available_controllers
)

import time
import win32api
import win32con
from pynput.keyboard import Key, Controller as KeyboardController


class KeyMapper:
    @staticmethod
    def get_key_code(key):
        """获取键码映射"""
        key_map = {
            'N': 78,
            'ESC': 27,
            'ESCAPE': 27,
            'ENTER': 13,
            'SPACE': 32,
            'LEFT': 37,
            'UP': 38,
            'RIGHT': 39,
            'DOWN': 40,
            'F1': 112,
            'F2': 113,
            'F3': 114,
            'F4': 115,
            'F5': 116,
            'F6': 117,
            'F7': 118,
            'F8': 119,
            'F9': 120,
            'F10': 121,
            'F11': 122,
            'F12': 123,
        }
        return key_map.get(key.upper(), ord(key.upper()))


# 保持现有的DefaultInputController以确保向后兼容性
class DefaultInputController:
    def __init__(self):
        try:
            self.keyboard = KeyboardController()
            self.function_key_map = {
                121: Key.f10,      # F10
                123: Key.f12,      # F12
                86: 'v',           # V
                88: 'x',           # X
                37: Key.left,      # Left
                38: Key.up,        # Up
                39: Key.right,     # Right
                40: Key.down,      # Down
                32: Key.space,     # Space
                17: Key.ctrl_l,    # Ctrl (左 Ctrl，使用 Key.ctrl_l)
                78: 'n',           # N
                27: Key.esc,       # ESC
            }
        except Exception as e:
            print(f"初始化 pynput KeyboardController 失败: {str(e)}")
            raise RuntimeError(f"初始化 pynput KeyboardController 失败: {str(e)}")

    def press_key(self, key, duration=0.5):
        """按键方法"""
        if key is None:
            print("默认: 键码为 None，无法按下")
            return
        
        # 如果是字符键
        key_char = chr(key).lower() if 65 <= key <= 90 or 48 <= key <= 57 else None
        if key_char:
            self.keyboard.press(key_char)
            time.sleep(duration)
            self.keyboard.release(key_char)
            print(f"默认: 按下并释放键 {key_char}，持续时间: {duration} 秒")
        elif key in self.function_key_map:
            mapped_key = self.function_key_map[key]
            self.keyboard.press(mapped_key)
            time.sleep(duration)
            self.keyboard.release(mapped_key)
            print(f"默认: 按下并释放功能键 {mapped_key} (键码 {key})，持续时间: {duration} 秒")
        else:
            # 使用win32api作为后备
            win32api.keybd_event(key, 0, 0, 0)  # 按下
            time.sleep(duration)
            win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)  # 释放
            print(f"默认: 使用win32api按下键码 {key}，持续时间: {duration} 秒")

    def hold_key(self, key):
        """持续按住键"""
        if key is None:
            print("默认: 键码为 None，无法持续按住")
            return
        if key in self.function_key_map:
            mapped_key = self.function_key_map[key]
            self.keyboard.press(mapped_key)
            print(f"默认: 持续按住功能键 {mapped_key} (键码 {key})")
        else:
            key_char = chr(key).lower() if 65 <= key <= 90 or 48 <= key <= 57 else None
            if key_char:
                self.keyboard.press(key_char)
                print(f"默认: 持续按住键 {key_char}")
            else:
                print(f"默认: 不支持的键码 {key} 用于持续按住")

    def release_key(self, key):
        """释放键"""
        if key is None:
            print("默认: 键码为 None，无需释放")
            return
        key_char = chr(key).lower() if 65 <= key <= 90 or 48 <= key <= 57 else None
        if key_char:
            self.keyboard.release(key_char)
            print(f"默认: 释放键 {key_char}")
        elif key in self.function_key_map:
            mapped_key = self.function_key_map[key]
            self.keyboard.release(mapped_key)
            print(f"默认: 释放功能键 {mapped_key} (键码 {key})")
        else:
            print(f"默认: 不支持的键码 {key}")

    def click(self, x, y, button="left"):
        """点击方法"""
        win32api.SetCursorPos((x, y))
        if button == "left":
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            time.sleep(0.05)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            print(f"默认: 左键点击已执行: ({x}, {y})")
        elif button == "right":
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, x, y, 0, 0)
            time.sleep(0.05)
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, x, y, 0, 0)
            print(f"默认: 右键点击已执行: ({x}, {y})")