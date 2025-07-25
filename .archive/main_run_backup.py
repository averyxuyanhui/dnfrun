import sys
import threading
import queue
import cv2
import numpy as np
import time
import random
import os
import subprocess
import hashlib
import win32gui
import win32con
import win32api
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit, QPushButton,
                             QVBoxLayout, QHBoxLayout, QMessageBox, QComboBox, QTextEdit, QCheckBox)
from PyQt5.QtCore import QTimer, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap, QImage
from pathlib import Path
import json
import requests
from datetime import datetime
import mss
import pygetwindow as gw
from pynput.keyboard import Key, Controller as KeyboardController
from ctypes import *
from ultralytics import YOLO
import openvino as ov
import xml.etree.ElementTree as ET
import yaml
import math
import easyocr
import re
# scene_navigation 导入已移到具体使用的函数中

class IntelModel:
    def __init__(self, model_path, conf_threshold=0.5, nms_threshold=0.4):
        self.conf_threshold = conf_threshold
        self.nms_threshold = nms_threshold
        
        # 加载类别名称
        metadata_path = model_path.replace('.xml', '') + '.yaml'
        if 'best' in model_path:
            metadata_path = model_path.replace('best.xml', 'metadata.yaml')
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = yaml.safe_load(f)
            self.names = metadata['names']
            self.input_size = tuple(metadata['imgsz'])
        except:
            print(f"无法加载元数据文件: {metadata_path}，使用默认设置")
            self.names = {
                0: 'monster',
                1: 'boss', 
                2: 'cheng_hao'
            }
            self.input_size = (640, 640)
        
        # 初始化OpenVINO
        self.core = ov.Core()
        self.model = self.core.read_model(model_path)
        self.compiled_model = self.core.compile_model(self.model, "CPU")
        
        # 获取输入输出信息
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)
        
        print(f"Intel模型加载成功: {model_path}")
        print(f"输入尺寸: {self.input_size}")
        print(f"类别数量: {len(self.names)}")
        
    def preprocess_image(self, image):
        # 调整图像大小
        resized = cv2.resize(image, self.input_size)
        # 归一化到0-1
        normalized = resized.astype(np.float32) / 255.0
        # 转换为CHW格式 (Channel, Height, Width)
        transposed = np.transpose(normalized, (2, 0, 1))
        # 添加batch维度
        batched = np.expand_dims(transposed, axis=0)
        return batched
    
    def postprocess_output(self, output, original_shape):
        # YOLO输出格式: [batch, 84, 8400] (对于YOLO v8)
        # 前4个是坐标 (x_center, y_center, width, height)
        # 后面的是类别概率
        
        predictions = output[0]  # 移除batch维度
        predictions = predictions.T  # 转置为 [8400, 84]
        
        boxes = []
        scores = []
        class_ids = []
        
        orig_h, orig_w = original_shape[:2]
        input_h, input_w = self.input_size
        
        # 计算缩放比例
        scale_x = orig_w / input_w
        scale_y = orig_h / input_h
        
        for detection in predictions:
            # 提取坐标和类别概率
            x_center, y_center, width, height = detection[:4]
            class_probs = detection[4:]
            
            # 找到最高概率的类别
            class_id = np.argmax(class_probs)
            confidence = class_probs[class_id]
            
            if confidence > self.conf_threshold:
                # 转换为边界框格式 (x1, y1, x2, y2)
                x1 = int((x_center - width / 2) * scale_x)
                y1 = int((y_center - height / 2) * scale_y)
                x2 = int((x_center + width / 2) * scale_x)
                y2 = int((y_center + height / 2) * scale_y)
                
                boxes.append([x1, y1, x2, y2])
                scores.append(float(confidence))
                class_ids.append(class_id)
        
        # 应用非最大抑制
        if len(boxes) > 0:
            indices = cv2.dnn.NMSBoxes(
                boxes, scores, self.conf_threshold, self.nms_threshold
            )
            
            if len(indices) > 0:
                indices = indices.flatten()
                return (
                    [boxes[i] for i in indices],
                    [scores[i] for i in indices],
                    [class_ids[i] for i in indices]
                )
        
        return [], [], []
    
    def predict(self, image):
        # 预处理
        input_tensor = self.preprocess_image(image)
        
        # 推理
        result = self.compiled_model([input_tensor])
        output = result[self.output_layer]
        
        # 后处理
        boxes, scores, class_ids = self.postprocess_output(output, image.shape)
        
        # 转换为与YOLO兼容的格式
        class MockResult:
            def __init__(self, boxes, names):
                self.boxes = boxes
                self.names = names
        
        class MockBox:
            def __init__(self, xyxy, cls, conf):
                self.xyxy = [xyxy]
                self.cls = cls
                self.conf = conf
        
        # 构建检测结果
        detected_boxes = []
        for box, score, class_id in zip(boxes, scores, class_ids):
            # 动态添加未知类别ID到names字典
            if class_id not in self.names:
                self.names[class_id] = f'unknown_{class_id}'
                print(f"发现新的类别ID: {class_id}，标记为 unknown_{class_id}")
            
            detected_boxes.append(MockBox(box, class_id, score))
        
        return [MockResult(detected_boxes, self.names)]

# 游戏区域和随机延迟定义
region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
random1_time = round(random.uniform(0.1311, 0.1511), 4)
random5_time = round(random.uniform(0.4011, 0.6011), 4)
random6_time = round(random.uniform(2.0111, 2.3011), 4)


def get_skill_key_regions():
    # 技能区域定义 - 在函数内部定义以避免引用问题
    SKILL_AREA_X1, SKILL_AREA_Y1 = 434, 534
    SKILL_AREA_X2, SKILL_AREA_Y2 = 619, 593
    
    skill_width = (SKILL_AREA_X2 - SKILL_AREA_X1) // 6
    skill_height = (SKILL_AREA_Y2 - SKILL_AREA_Y1) // 2
    convergence_y = 9
    convergence_x = 4

    skill_regions = {}
    row1_keys = ['q', 'w', 'e', 'r', 't', 'y']
    for i, key in enumerate(row1_keys):
        x1 = SKILL_AREA_X1 + i * skill_width + convergence_x
        y1 = SKILL_AREA_Y1 + convergence_y
        x2 = SKILL_AREA_X1 + (i + 1) * skill_width - convergence_x
        y2 = SKILL_AREA_Y1 + skill_height - convergence_y
        skill_regions[key] = (x1, y1, x2, y2)

    row2_keys = ['a', 's', 'd', 'f', 'g', 'h']
    for i, key in enumerate(row2_keys):
        x1 = SKILL_AREA_X1 + i * skill_width + convergence_x
        y1 = SKILL_AREA_Y1 + skill_height + convergence_y
        x2 = SKILL_AREA_X1 + (i + 1) * skill_width - convergence_x
        y2 = SKILL_AREA_Y2 - convergence_y
        skill_regions[key] = (x1, y1, x2, y2)

    return skill_regions

def is_skill_available(frame, region, target_color=(106, 230, 248), tolerance=20):
    try:
        x1, y1, x2, y2 = region
        
        # 确保坐标在合理范围内
        if x1 < 0 or y1 < 0 or x2 <= x1 or y2 <= y1:
            return False
            
        # 确保不超出frame边界
        if y2 > frame.shape[0] or x2 > frame.shape[1]:
            return False
            
        skill_patch = frame[y1:y2, x1:x2]
        
        # 检查patch是否为空
        if skill_patch.size == 0:
            return False
            
        lower_color = np.array([max(0, c - tolerance) for c in target_color])
        upper_color = np.array([min(255, c + tolerance) for c in target_color])

        for py in range(skill_patch.shape[0]):
            for px in range(skill_patch.shape[1]):
                bgr_value = skill_patch[py, px]
                if (lower_color[0] <= bgr_value[0] <= upper_color[0] and
                    lower_color[1] <= bgr_value[1] <= upper_color[1] and
                    lower_color[2] <= bgr_value[2] <= upper_color[2]):
                    return True
        return False
    except Exception as e:
        print(f"技能检测错误: {e}")
        return False


def resource_path(relative_path):
    """获取资源的绝对路径，适用于开发和 PyInstaller"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

def get_machine_code():
    cmd = 'wmic cpu get ProcessorId'
    output = subprocess.check_output(cmd, shell=True).decode().split('\n')[1].strip()
    return hashlib.sha256(output.encode()).hexdigest()

class Utils:
    def __init__(self, input_controller):
        self.input_controller = input_controller
        self.last_activate_time = 0
        self.activate_cooldown = 5

    def activate_window(self, game_window):
        current_time = time.time()
        if current_time - self.last_activate_time < self.activate_cooldown:
            print("窗口激活冷却中，跳过")
            return
        try:
            win32gui.ShowWindow(game_window._hWnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(game_window._hWnd)
            win32gui.SetActiveWindow(game_window._hWnd)
            time.sleep(1)
            current_foreground = win32gui.GetWindowText(win32gui.GetForegroundWindow())
            print(f"当前前台窗口: {current_foreground}")
            if "地下城与勇士：创新世纪" in current_foreground:
                print("已激活窗口: 地下城与勇士：创新世纪")
                self.last_activate_time = current_time
            else:
                print("窗口激活可能失败")
        except Exception as e:
            print(f"激活窗口失败: {e}")

    def detect_template(self, gray_frame, template, threshold=0.9):
        if template is None:
            print("模板为空，无法检测")
            return []

        result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)
        h, w = template.shape
        return [(pt[0], pt[1], pt[0] + w, pt[1] + h) for pt in zip(*locations[::-1])]

    def press_key(self, key, duration=0.5):
        self.input_controller.press_key(key, duration)

    def hold_key(self, key):
        self.input_controller.hold_key(key)

    def release_key(self, key):
        self.input_controller.release_key(key)

    def click(self, x, y, button="left"):
        self.input_controller.click(x, y, button)

class InputController:
    def press_key(self, key, duration=0.5):
        raise NotImplementedError

    def hold_key(self, key):
        raise NotImplementedError

    def release_key(self, key):
        raise NotImplementedError

    def click(self, x, y, button="left"):
        raise NotImplementedError

class DefaultInputController(InputController):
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
                17: Key.ctrl_l     # Ctrl (左 Ctrl，使用 Key.ctrl_l)
            }
        except Exception as e:
            print(f"初始化 pynput KeyboardController 失败: {str(e)}")
            raise RuntimeError(f"初始化 pynput KeyboardController 失败: {str(e)}")

    def press_key(self, key, duration=0.5):
        if key is None:
            print("默认: 键码为 None，无法按下")
            return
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
            print(f"默认: 不支持的键码 {key}")

    def hold_key(self, key):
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
        win32api.SetCursorPos((x, y))
        if button == "left":
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            time.sleep(random1_time)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            print(f"默认: 左键点击已执行: ({x}, {y})")
        elif button == "right":
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, x, y, 0, 0)
            time.sleep(random1_time)
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, x, y, 0, 0)
            print(f"默认: 右键点击已执行: ({x}, {y})")

class GhostInputController(InputController):
    def __init__(self):
        try:
            print("正在加载幽灵键鼠DLL...")
            self.dll = cdll.LoadLibrary('./gbild64.dll')
            print("DLL加载成功，正在初始化设备...")
            print(f"Open device: {self.dll.opendevice(0)}")
            print(f"Connected: {self.dll.isconnected()}")
            print(f"Model: {self.dll.getmodel()}")
            print("幽灵键鼠初始化完成")
        except Exception as e:
            print(f"加载幽灵键鼠 DLL 失败: {e}")
            raise RuntimeError(f"加载幽灵键鼠 DLL 失败: {e}")

    def press_key(self, key, duration=0.5):
        if key is None:
            print("幽灵: 键码为 None，无法按下")
            return
        print(self.dll.presskeybyvalue(key))
        time.sleep(duration)
        print(self.dll.releasekeybyvalue(key))
        print(f"幽灵: 按下并释放键 {key}，持续时间: {duration} 秒")

    def hold_key(self, key):
        if key is None:
            print("幽灵: 键码为 None，无法持续按住")
            return
        print(self.dll.presskeybyvalue(key))
        print(f"幽灵: 持续按住键 {key}")

    def release_key(self, key):
        if key is None:
            print("幽灵: 键码为 None，无需释放")
            return
        print(self.dll.releasekeybyvalue(key))
        print(f"幽灵: 释放键 {key}")

    def click(self, x, y, button="left"):
        print(self.dll.movemouseto(int(x), int(y)))
        if button == "left":
            print(self.dll.pressmousebutton(1))
            time.sleep(random1_time)
            print(self.dll.releasemousebutton(1))
            print(f"幽灵: 左键点击已执行: ({x}, {y})")
        elif button == "right":
            win32api.SetCursorPos((x, y))
            time.sleep(random1_time)
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, x, y, 0, 0)
            time.sleep(random1_time)
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, x, y, 0, 0)
            print(f"幽灵: 右键点击已执行 (win32api): ({x}, {y})")

class SceneNavigator:
    def __init__(self, game_title="地下城与勇士：创新世纪", input_controller=None):
        self.game_title = game_title
        self.utils = Utils(input_controller)
        self.templates = {
            'sailiya': cv2.imread(resource_path('image/sailiya.png'), 0),
            'shenyuan': cv2.imread(resource_path('image/shenyuan.png'), 0),
            'diedangquandao_menkou': cv2.imread(resource_path('image/diedangqundao_menkou.png'), 0),
            'shenyuan_xuanze': cv2.imread(resource_path('image/shenyuan_xuanze.png'), 0),
            'zhongmochongbaizhe': cv2.imread(resource_path('image/zhongmochongbaizhe.png'), 0),
            'youxicaidan': cv2.imread(resource_path('image/youxicaidan.png'), 0),
            'shijieditu': cv2.imread(resource_path('image/shijieditu.png'), 0),
            'yincangshangdian': cv2.imread(resource_path('image/yincangshangdian.png'), 0),
            'xuanzejuese': cv2.imread(resource_path('image/xuanzejuese.png'), 0),
            'xuanzejuese_jiemian': cv2.imread(resource_path('image/xuanzejuese_jiemian.png'), 0),
            'yaoqizhuizongxuanze': cv2.imread(resource_path('image/yaoqizhuizongxuanze.png'), 0),
            'yaoqizhuizongpindao': cv2.imread(resource_path('image/yaoqizhuizongpindao.png'), 0)
        }
        for key, template in self.templates.items():
            if template is None:
                print(f"模板加载失败: {key} (路径: {resource_path(f'image/{key}.png')})")
            else:
                print(f"模板加载成功: {key}, 尺寸: {template.shape}")
        if any(t is None for t in self.templates.values()):
            raise ValueError("无法加载模板图像，请检查路径！")
        self.last_right_press_time = 0
        self.right_key_duration = 5
        self.right_key_active = False
        self.last_shenyuan_click_time = 0
        self.shenyuan_click_cooldown = 3
        self.in_town = True
        self.clicked_youxicaidan = False
        self.clicked_shijieditu = False

    def move_to_shenyuan_map(self, frame, gray_frame):
        game_window = gw.getWindowsWithTitle(self.game_title)[0]
        current_time = time.time()
        town_detected = False

        sailiya_locations = self.utils.detect_template(gray_frame, self.templates['sailiya'])
        print(f"检测到塞利亚房间: {len(sailiya_locations)} 个位置")
        for x1, y1, x2, y2 in sailiya_locations:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, f"塞丽亚: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            if not self.clicked_youxicaidan:
                youxicaidan_locations = self.utils.detect_template(gray_frame, self.templates['youxicaidan'])
                print(f"检测到游戏菜单: {len(youxicaidan_locations)} 个位置")
                for yx1, yy1, yx2, yy2 in youxicaidan_locations:
                    cv2.rectangle(frame, (yx1, yy1), (yx2, yy2), (255, 255, 0), 2)
                    cv2.putText(frame, f"游戏菜单: ({yx1},{yy1})", (yx1, yy1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 2)
                    click_x = yx1 + (yx2 - yx1) // 2
                    click_y = yy1 + (yy2 - yy1) // 2
                    print(f"检测到 youxicaidan.png，点击坐标 ({click_x}, {click_y})")
                    self.utils.activate_window(game_window)
                    self.utils.click(click_x, click_y, "left")
                    self.clicked_youxicaidan = True
                    time.sleep(1)
                    break
            town_detected = True

        if self.clicked_youxicaidan and not self.clicked_shijieditu:
            shijieditu_locations = self.utils.detect_template(gray_frame, self.templates['shijieditu'])
            print(f"检测到世界地图: {len(shijieditu_locations)} 个位置")
            for sx1, sy1, sx2, sy2 in shijieditu_locations:
                cv2.rectangle(frame, (sx1, sy1), (sx2, sy2), (0, 255, 255), 2)
                cv2.putText(frame, f"世界地图: ({sx1},{sy1})", (sx1, sy1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
                click_x = sx1 + (sx2 - sx1) // 2
                click_y = sy1 + (sy2 - sy1) // 2
                print(f"检测到 shijieditu.png，点击坐标 ({click_x}, {click_y})")
                self.utils.activate_window(game_window)
                self.utils.click(click_x, click_y, "left")
                self.clicked_shijieditu = True
                time.sleep(1)
                break

        shenyuan_locations = self.utils.detect_template(gray_frame, self.templates['shenyuan'])
        print(f"检测到深渊: {len(shenyuan_locations)} 个位置")
        for x1, y1, x2, y2 in shenyuan_locations:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
            cv2.putText(frame, f"深渊: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
            if current_time - self.last_shenyuan_click_time >= self.shenyuan_click_cooldown:
                click_x = x1 + (x2 - x1) // 2
                click_y = y1 + (y2 - y1) // 2
                print(f"检测到 shenyuan.png，点击坐标 ({click_x}, {click_y})")
                self.utils.activate_window(game_window)
                self.utils.click(click_x, click_y, "left")
                self.last_shenyuan_click_time = current_time
                time.sleep(random6_time)
            town_detected = True

        diedang_locations = self.utils.detect_template(gray_frame, self.templates['diedangquandao_menkou'])
        print(f"检测到跌宕群岛门口: {len(diedang_locations)} 个位置")
        for x1, y1, x2, y2 in diedang_locations:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
            cv2.putText(frame, f"跌宕群岛门口: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
            print("已经移动到跌宕群岛门口")
            self.utils.activate_window(game_window)
            time.sleep(random6_time)
            
            # 在右击前先按下右方向键0.5秒
            print("按下右方向键0.5秒调整位置")
            self.utils.press_key(39, 0.5)  # 39是右方向键
            time.sleep(0.1)  # 短暂等待
            
            self.utils.click(45, 315, "right")
            town_detected = True

        shenyuan_xuanze_locations = self.utils.detect_template(gray_frame, self.templates['shenyuan_xuanze'])
        print(f"检测到深渊选择: {len(shenyuan_xuanze_locations)} 个位置")
        for x1, y1, x2, y2 in shenyuan_xuanze_locations:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
            cv2.putText(frame, f"深渊选择: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
            print("检测到 shenyuan_xuanze.png，左击 (717, 471)")
            self.utils.activate_window(game_window)
            self.utils.click(717, 471, "left")
            town_detected = True

        self.in_town = town_detected
        return self.in_town

class MonsterAttack:
    def __init__(self, utils, yolo_model_path, monsters_data, skill_keys):
        self.utils = utils
        print(f"正在加载YOLO模型: {yolo_model_path}")
        try:
            # 直接使用YOLO模型
            self.yolo_model = YOLO(yolo_model_path)
            print("YOLO模型加载成功")
        except Exception as e:
            print(f"YOLO模型加载失败: {e}")
            raise
        self.monsters = monsters_data
        self.skill_keys = skill_keys
        self.skill_key_map = {
            'a': 65, 's': 83, 'd': 68, 'f': 70, 'g': 71, 'h': 72,
            'q': 81, 'w': 87, 'e': 69, 'r': 82, 't': 84, 'x': 88, 'y': 89
        }
        self.current_direction = None
        # 添加速度相关属性，这些值会从MonsterFighterA传递过来
        self.speed = None
        self.speed_detected = False
        print("正在初始化技能区域...")
        try:
            self.skill_regions = get_skill_key_regions()
            print("技能区域初始化完成")
        except Exception as e:
            print(f"技能区域初始化失败: {e}")
            raise

    def get_available_skills(self, frame):
        available_skills = []
        try:
            for skill_key in self.skill_keys:
                if skill_key in self.skill_regions:
                    region = self.skill_regions[skill_key]
                    if is_skill_available(frame, region):
                        available_skills.append(skill_key)
            print(f"可用技能: {available_skills}")
        except Exception as e:
            print(f"获取可用技能错误: {e}")
        return available_skills

    def get_positions(self, frame_rgb):
        if self.yolo_model is not None:
            results = self.yolo_model.predict(frame_rgb)
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls)
                    # 安全地获取类别名称
                    if cls_id in result.names:
                        cls_name = result.names[cls_id]
                        # 兼容Intel模型和YOLO模型的chenghao检测
                        if cls_name in ['chenghao', 'cheng_hao']:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            cheng_hao_x = x1 + (x2 - x1) // 2
                            cheng_hao_y = y1 + (y2 - y1) // 2 + 80
                            return cheng_hao_x, cheng_hao_y
        return None, None

    def calculate_move_time(self, distance):
        """根据距离和速度计算移动时间 - 使用统一优化公式"""
        # 使用统一优化公式：跑动时间 = 距离像素 / OCR识别移速 / 10
        speed_value = self.speed if self.speed_detected else 100
        raw_move_time = distance / speed_value / 10.0 if speed_value > 0 else distance / 100.0 / 10.0
        move_time = max(0.05, raw_move_time)  # 最小移动时间0.05秒，避免过短移动
        
        print(f"📏 距离计算详情:")
        print(f"   ├─ 目标距离: {distance:.1f} 像素")
        print(f"   ├─ OCR识别移速: {speed_value}% ({'检测到' if self.speed_detected else '默认值'})")
        print(f"   ├─ 原始计算时间: {raw_move_time:.3f} 秒 (公式: {distance:.1f}/{speed_value}/10)")
        print(f"   └─ 最终移动时间: {move_time:.3f} 秒 ({'应用最小值限制' if move_time != raw_move_time else '无调整'})")
        return move_time

    def calculate_distance(self, pos1, pos2):
        """计算两点之间的欧几里德距离"""
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)

    def calculate_angle(self, dx, dy):
        """计算向量与X轴正方向的夹角（度数）"""
        angle_rad = math.atan2(dy, dx)
        angle_deg = math.degrees(angle_rad)
        # 将角度转换为0-360度范围
        if angle_deg < 0:
            angle_deg += 360
        return angle_deg

    def is_near_45_degree_angle(self, angle, tolerance=10):
        """判断角度是否接近45度的倍数"""
        target_angles = [0, 45, 90, 135, 180, 225, 270, 315]
        for target in target_angles:
            if abs(angle - target) <= tolerance or abs(angle - target - 360) <= tolerance:
                return True, target
        return False, None

    def calculate_movement_to_45_degree(self, dx, dy):
        """
        计算如何移动到最接近的45度角位置
        返回: (primary_direction, primary_time, diagonal_direction, diagonal_time)
        """
        current_angle = self.calculate_angle(dx, dy)
        print(f"🧭 当前角度: {current_angle:.1f}度")
        
        # 检查是否已经接近45度角
        is_near, target_angle = self.is_near_45_degree_angle(current_angle, tolerance=15)
        if is_near:
            print(f"✅ 角度已接近45度角({target_angle}度)，直接斜向移动")
            return self.get_movement_for_angle(target_angle), 0, None, 0
        
        # 找到最近的45度角
        target_angles = [0, 45, 90, 135, 180, 225, 270, 315, 360]
        closest_angle = min(target_angles, key=lambda x: min(abs(current_angle - x), abs(current_angle - x + 360), abs(current_angle - x - 360)))
        
        print(f"🎯 目标45度角: {closest_angle}度")
        
        # 计算需要调整的方向和距离
        abs_dx, abs_dy = abs(dx), abs(dy)
        total_distance = math.sqrt(dx*dx + dy*dy)
        
        # 根据目标角度计算主要移动方向和距离
        if closest_angle in [0, 180]:  # 水平移动到45度
            # 需要先水平移动，直到 |dx| = |dy|
            target_dx = abs_dy if dx > 0 else -abs_dy
            adjustment_distance = abs(abs_dx - abs_dy)
            primary_direction = ['right'] if dx > 0 else ['left']
            remaining_dx = target_dx
            remaining_dy = dy
            
        elif closest_angle in [90, 270]:  # 垂直移动到45度
            # 需要先垂直移动，直到 |dx| = |dy|
            target_dy = abs_dx if dy > 0 else -abs_dx
            adjustment_distance = abs(abs_dy - abs_dx)
            primary_direction = ['down'] if dy > 0 else ['up']
            remaining_dx = dx
            remaining_dy = target_dy
            
        else:  # 斜向角度 (45, 135, 225, 315)
            # 计算到最近45度角需要的调整
            if abs_dx > abs_dy:  # X方向距离更大，需要先水平移动
                adjustment_distance = abs_dx - abs_dy
                primary_direction = ['right'] if dx > 0 else ['left']
                remaining_dx = abs_dy if dx > 0 else -abs_dy
                remaining_dy = dy
            else:  # Y方向距离更大，需要先垂直移动
                adjustment_distance = abs_dy - abs_dx
                primary_direction = ['down'] if dy > 0 else ['up']
                remaining_dx = dx
                remaining_dy = abs_dx if dy > 0 else -abs_dx
        
        # 计算移动时间
        primary_time = self.calculate_move_time(adjustment_distance)
        
        # 确定最终的斜向移动方向
        final_angle = self.calculate_angle(remaining_dx, remaining_dy)
        diagonal_direction = self.get_movement_for_angle(final_angle)
        diagonal_distance = math.sqrt(remaining_dx*remaining_dx + remaining_dy*remaining_dy)
        diagonal_time = self.calculate_move_time(diagonal_distance)
        
        print(f"📐 分步移动: 先{primary_direction} {primary_time:.3f}s, 再{diagonal_direction} {diagonal_time:.3f}s")
        
        return primary_direction, primary_time, diagonal_direction, diagonal_time

    def get_movement_for_angle(self, angle):
        """根据角度返回移动方向键组合"""
        # 将角度标准化到0-360范围
        angle = angle % 360
        
        if -22.5 <= angle <= 22.5 or 337.5 <= angle <= 360:
            return ['right']
        elif 22.5 < angle <= 67.5:
            return ['right', 'down']
        elif 67.5 < angle <= 112.5:
            return ['down']
        elif 112.5 < angle <= 157.5:
            return ['left', 'down']
        elif 157.5 < angle <= 202.5:
            return ['left']
        elif 202.5 < angle <= 247.5:
            return ['left', 'up']
        elif 247.5 < angle <= 292.5:
            return ['up']
        elif 292.5 < angle <= 337.5:
            return ['right', 'up']
        else:
            return ['right']  # 默认向右

    def optimized_double_tap_movement(self, direction_key):
        """优化的双击奔跑效果"""
        try:
            # 第一次按键（极短按）
            self.utils.press_key(direction_key, 0.01)
            print(f"第一次按下方向键 {direction_key} 0.01秒")
            
            # 极短间隔
            time.sleep(0.02)
            
            # 第二次按键（按住）
            self.utils.hold_key(direction_key)
            print(f"第二次按下并按住方向键 {direction_key}")
            
            return True
        except Exception as e:
            print(f"双击奔跑失败: {e}")
            return False

    def smooth_diagonal_movement_v1(self, movement_keys):
        """方案1: 快速连续双击 - 几乎同时启动两个方向"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            if len(movement_keys) == 2:
                key1, key2 = movement_keys[0], movement_keys[1]
                key_code1, key_code2 = key_map[key1], key_map[key2]
                
                print(f"🏃‍♂️ 快速连续双击斜向: {key1} + {key2}")
                
                # 第一个方向：快速双击
                self.utils.press_key(key_code1, 0.01)
                time.sleep(0.01)
                self.utils.hold_key(key_code1)
                
                # 极短间隔后第二个方向：快速双击  
                time.sleep(0.005)  # 只有5毫秒间隔
                self.utils.press_key(key_code2, 0.01)
                time.sleep(0.01)
                self.utils.hold_key(key_code2)
                
                # 记录状态
                self.current_movement_keys = [key_code1, key_code2]
                return True
            
        except Exception as e:
            print(f"快速连续双击失败: {e}")
            return False

    def smooth_diagonal_movement_v2(self, movement_keys):
        """方案2: 预启动奔跑 - 先启动奔跑状态再转斜向"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            if len(movement_keys) == 2:
                primary_key, secondary_key = movement_keys[0], movement_keys[1]
                primary_code, secondary_code = key_map[primary_key], key_map[secondary_key]
                
                print(f"🏃‍♂️ 预启动奔跑斜向: {primary_key} → {primary_key}+{secondary_key}")
                
                # 阶段1: 主方向双击启动奔跑
                self.utils.press_key(primary_code, 0.01)
                time.sleep(0.02)
                self.utils.hold_key(primary_code)
                
                # 阶段2: 短暂单向奔跑(让奔跑状态稳定)
                time.sleep(0.05)
                
                # 阶段3: 添加第二个方向键，形成斜向
                self.utils.hold_key(secondary_code)
                print(f"✅ 成功转换为斜向奔跑: {primary_key}+{secondary_key}")
                
                # 记录状态
                self.current_movement_keys = [primary_code, secondary_code]
                return True
                
        except Exception as e:
            print(f"预启动斜向失败: {e}")
            return False

    def smooth_diagonal_movement_v3(self, movement_keys):
        """方案3: 微妙错位双击 - 两个方向键微妙的时间差"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            if len(movement_keys) == 2:
                key1, key2 = movement_keys[0], movement_keys[1]
                key_code1, key_code2 = key_map[key1], key_map[key2]
                
                print(f"🏃‍♂️ 微妙错位斜向: {key1} & {key2}")
                
                # 两个方向几乎同时开始，但稍有错位
                # 方向1: 
                self.utils.press_key(key_code1, 0.01)
                
                # 极短延迟后方向2:
                time.sleep(0.003)  # 3毫秒错位
                self.utils.press_key(key_code2, 0.01)
                
                # 然后几乎同时进入长按状态
                time.sleep(0.02)
                self.utils.hold_key(key_code1)
                time.sleep(0.001)  # 1毫秒错位
                self.utils.hold_key(key_code2)
                
                # 记录状态
                self.current_movement_keys = [key_code1, key_code2]
                return True
                
        except Exception as e:
            print(f"微妙错位失败: {e}")
            return False

    def smooth_diagonal_movement_v4(self, movement_keys):
        """方案4: 传统游戏风格 - 真正的同时按下"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            if len(movement_keys) == 2:
                key1, key2 = movement_keys[0], movement_keys[1]
                key_code1, key_code2 = key_map[key1], key_map[key2]
                
                print(f"🏃‍♂️ 同时按下斜向: {key1}+{key2}")
                
                # 真正的同时按下两个键0.01秒
                self.utils.press_key(key_code1, 0.01)
                self.utils.press_key(key_code2, 0.01)
                
                # 短暂间隔
                time.sleep(0.02)
                
                # 同时按住两个键
                self.utils.hold_key(key_code1)
                self.utils.hold_key(key_code2)
                
                # 记录状态
                self.current_movement_keys = [key_code1, key_code2]
                return True
                
        except Exception as e:
            print(f"同时按下失败: {e}")
            return False

    def get_quadrant_and_movement(self, dx, dy, threshold=30):
        """
        判断目标相对于角色的象限位置，并返回移动方向
        """
        abs_dx = abs(dx)
        abs_dy = abs(dy)
        
        # 如果距离太近，不需要移动
        if abs_dx < threshold and abs_dy < threshold:
            return 0, []
        
        movement_keys = []
        quadrant = 0
        
        # 判断象限和移动方向
        if abs_dx > threshold and abs_dy > threshold:
            # 对角线移动
            if dx > 0 and dy > 0:
                quadrant = 4  # 第四象限(右下)
                movement_keys = ['right', 'down']
            elif dx < 0 and dy > 0:
                quadrant = 3  # 第三象限(左下)
                movement_keys = ['left', 'down']
            elif dx < 0 and dy < 0:
                quadrant = 2  # 第二象限(左上)
                movement_keys = ['left', 'up']
            elif dx > 0 and dy < 0:
                quadrant = 1  # 第一象限(右上)
                movement_keys = ['right', 'up']
        else:
            # 直线移动
            if abs_dx > abs_dy:
                if dx > 0:
                    quadrant = 5  # 正右方
                    movement_keys = ['right']
                else:
                    quadrant = 6  # 正左方
                    movement_keys = ['left']
            else:
                if dy < 0:
                    quadrant = 7  # 正上方
                    movement_keys = ['up']
                else:
                    quadrant = 8  # 正下方
                    movement_keys = ['down']
        
        return quadrant, movement_keys

    def execute_optimized_movement(self, movement_keys, move_time, smooth_method="v2"):
        """
        执行优化的移动操作
        smooth_method: 斜向移动方案选择
        - v1: 快速连续双击
        - v2: 预启动奔跑 (推荐)
        - v3: 微妙错位双击
        - v4: 传统同时按下
        """
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            print(f"🏃‍♂️ 执行优化移动:")
            print(f"   ├─ 移动方向: {' + '.join(movement_keys)}")
            print(f"   ├─ 移动时间: {move_time:.3f} 秒")
            print(f"   └─ 使用方案: {smooth_method}")
            
            movement_start_time = time.time()
            
            # 单方向移动，使用优化的双击奔跑
            if len(movement_keys) == 1:
                key_code = key_map[movement_keys[0]]
                print(f"   🔄 启动单方向移动: {movement_keys[0]} (键码: {key_code})")
                self.optimized_double_tap_movement(key_code)
                self.current_direction = key_code
                
                # 保持移动指定时间
                print(f"   ⏱️ 保持移动 {move_time:.3f} 秒...")
                time.sleep(move_time)
                
                # 释放按键
                self.utils.release_key(key_code)
                self.current_direction = None
                print(f"   ✅ 释放单方向键: {movement_keys[0]}")
                
            else:
                # 斜向移动 - 选择流畅方案
                method_names = {
                    "v1": "快速连续双击",
                    "v2": "预启动奔跑", 
                    "v3": "微妙错位双击",
                    "v4": "传统同时按下"
                }
                print(f"   🔄 启动斜向移动: {method_names.get(smooth_method, smooth_method)}")
                
                success = False
                
                if smooth_method == "v1":
                    success = self.smooth_diagonal_movement_v1(movement_keys)
                elif smooth_method == "v2":
                    success = self.smooth_diagonal_movement_v2(movement_keys)
                elif smooth_method == "v3":
                    success = self.smooth_diagonal_movement_v3(movement_keys)
                elif smooth_method == "v4":
                    success = self.smooth_diagonal_movement_v4(movement_keys)
                else:
                    # 默认使用v2方案
                    success = self.smooth_diagonal_movement_v2(movement_keys)
                
                if not success:
                    print("   ⚠️ 流畅斜向移动失败，使用传统方案")
                    return self.execute_traditional_diagonal(movement_keys, move_time)
                
                # 保持移动指定时间
                print(f"   ⏱️ 保持斜向移动 {move_time:.3f} 秒...")
                time.sleep(move_time)
                
                # 释放所有按键
                self.stop_all_movement()
                print(f"   ✅ 完成流畅斜向移动: {' + '.join(movement_keys)}")
            
            total_execution_time = time.time() - movement_start_time
            print(f"   🎯 移动总耗时: {total_execution_time:.3f} 秒")
            
            return True
        except Exception as e:
            print(f"执行移动失败: {e}")
            return False

    def execute_traditional_diagonal(self, movement_keys, move_time):
        """传统的斜向移动方案（作为备选）"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            pressed_keys = []
            
            # 先按第一个方向键启动奔跑
            first_key = movement_keys[0]
            first_key_code = key_map[first_key]
            self.optimized_double_tap_movement(first_key_code)
            
            # 短间隔后释放第一个键
            time.sleep(0.02)
            self.utils.release_key(first_key_code)
            
            # 同时按下所有方向键
            for key in movement_keys:
                if key in key_map:
                    key_code = key_map[key]
                    self.utils.hold_key(key_code)
                    pressed_keys.append(key_code)
            
            # 保持移动指定时间
            time.sleep(move_time)
            
            # 释放所有按键
            for key_code in pressed_keys:
                self.utils.release_key(key_code)
            
            return True
        except Exception as e:
            print(f"传统斜向移动失败: {e}")
            return False

    def execute_smart_angle_movement(self, primary_direction, primary_time, diagonal_direction, diagonal_time):
        """执行智能角度移动：先单向到45度角，再斜向移动"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            # 第一阶段：单向移动到45度角
            if primary_direction and primary_time > 0:
                print(f"🚀 第一阶段：{primary_direction} 方向移动 {primary_time:.3f}秒")
                primary_key_code = key_map[primary_direction[0]]
                self.optimized_double_tap_movement(primary_key_code)
                self.current_direction = primary_key_code
                
                # 保持移动指定时间
                time.sleep(primary_time)
                
                # 释放按键
                self.utils.release_key(primary_key_code)
                self.current_direction = None
                print(f"✅ 第一阶段完成，释放 {primary_direction[0]} 键")
                
                # 短暂间隔
                time.sleep(0.05)
            
            # 第二阶段：斜向移动
            if diagonal_direction and diagonal_time > 0:
                print(f"🚀 第二阶段：{diagonal_direction} 方向移动 {diagonal_time:.3f}秒")
                
                if len(diagonal_direction) == 1:
                    # 单方向移动
                    key_code = key_map[diagonal_direction[0]]
                    self.optimized_double_tap_movement(key_code)
                    self.current_direction = key_code
                    
                    time.sleep(diagonal_time)
                    
                    self.utils.release_key(key_code)
                    self.current_direction = None
                else:
                    # 斜向移动 - 使用流畅移动方案
                    print(f"🚀 第二阶段使用流畅斜向移动: {' + '.join(diagonal_direction)}")
                    success = self.execute_optimized_movement(diagonal_direction, diagonal_time, "v2")
                    if not success:
                        print("⚠️ 流畅斜向移动失败，使用传统方案")
                        # 传统备选方案
                        first_key = diagonal_direction[0]
                        first_key_code = key_map[first_key]
                        self.optimized_double_tap_movement(first_key_code)
                        
                        time.sleep(0.02)
                        self.utils.release_key(first_key_code)
                        
                        pressed_keys = []
                        for key in diagonal_direction:
                            if key in key_map:
                                key_code = key_map[key]
                                self.utils.hold_key(key_code)
                                pressed_keys.append(key_code)
                        
                        time.sleep(diagonal_time)
                        
                        for key_code in pressed_keys:
                            self.utils.release_key(key_code)
                
                print(f"✅ 第二阶段完成")
            
            return True
            
        except Exception as e:
            print(f"执行智能角度移动失败: {e}")
            return False

    def test_diagonal_movement_methods(self, monster_x, monster_y, cheng_hao_x, cheng_hao_y):
        """
        测试不同的斜向移动方案，用于优化选择最佳方案
        性能优化版本：减少计算和日志输出
        """
        # 快速距离检查（避免开方运算）
        dx = monster_x - cheng_hao_x
        dy = monster_y - cheng_hao_y
        distance_squared = dx*dx + dy*dy
        
        if distance_squared < 900:  # 30*30=900，避免开方
            return "v2"  # 距离太近，直接返回默认方案
        
        # 快速角度判断（避免复杂计算）
        if abs(dx) > abs(dy):
            # 主要是水平移动
            return "v2" if abs(dy) < abs(dx) * 0.5 else "v1"
        else:
            # 主要是垂直移动
            return "v2" if abs(dx) < abs(dy) * 0.5 else "v3"

    def manual_test_diagonal_approaches(self):
        """
        手动测试不同斜向移动方案的效果
        用于调试和比较不同方案的流畅度
        """
        print("🎮 手动测试模式：斜向移动方案对比")
        print("=" * 50)
        
        # 测试用的移动组合
        test_movements = [
            (['right', 'down'], "右下移动"),
            (['left', 'up'], "左上移动"),
            (['right', 'up'], "右上移动"),
            (['left', 'down'], "左下移动")
        ]
        
        test_time = 0.5  # 测试时间0.5秒
        
        for movement_keys, description in test_movements:
            print(f"\n🧭 测试 {description}: {' + '.join(movement_keys)}")
            
            for method in ["v1", "v2", "v3", "v4"]:
                method_names = {
                    "v1": "快速连续双击",
                    "v2": "预启动奔跑",
                    "v3": "微妙错位双击", 
                    "v4": "传统同时按下"
                }
                
                print(f"\n  🔬 方案 {method} - {method_names[method]}:")
                print(f"     开始执行 {description}...")
                
                try:
                    success = self.execute_optimized_movement(movement_keys, test_time, method)
                    if success:
                        print(f"     ✅ {method} 方案执行成功")
                    else:
                        print(f"     ❌ {method} 方案执行失败")
                except Exception as e:
                    print(f"     ⚠️ {method} 方案异常: {e}")
                
                # 短暂休息确保完全停止
                time.sleep(0.2)
                self.stop_all_movement()
                time.sleep(0.3)
        
        print("\n🎯 测试完成！请观察哪种方案的移动最流畅")
        print("建议：")
        print("- v2 (预启动奔跑) 通常提供最流畅的体验")
        print("- v1 (快速连续) 适合需要快速响应的场景")
        print("- v3 (微妙错位) 提供精确控制")
        print("- v4 (传统同时) 最稳定但可能不够流畅")

    def move_to_monster_optimized(self, monster_x, monster_y, cheng_hao_x, cheng_hao_y, use_smart_method_selection=True):
        """
        使用优化的智能角度移动系统移动到怪物位置
        use_smart_method_selection: 是否使用智能方案选择
        """
        # 计算移动向量（以角色为中心）
        dx = monster_x - cheng_hao_x
        dy = monster_y - cheng_hao_y
        
        print(f"🧮 移动向量: dx={dx}, dy={dy}")
        
        # 计算距离，如果太近则无需移动
        real_distance = math.sqrt(dx*dx + dy*dy)
        if real_distance < 30:
            print("怪物距离太近，无需移动")
            return True
        
        # 使用智能角度计算
        primary_direction, primary_time, diagonal_direction, diagonal_time = self.calculate_movement_to_45_degree(dx, dy)
        
        # 如果不需要分步移动（已经接近45度角）
        if primary_time == 0 and diagonal_direction:
            print(f"🎯 直接斜向移动: {' + '.join(diagonal_direction)}")
            
            # 智能选择移动方案
            if use_smart_method_selection and len(diagonal_direction) == 2:
                smooth_method = self.test_diagonal_movement_methods(monster_x, monster_y, cheng_hao_x, cheng_hao_y)
                print(f"🎯 选择流畅方案: {smooth_method}")
            else:
                smooth_method = "v2"  # 默认推荐方案
            
            # 输出象限信息
            current_angle = self.calculate_angle(dx, dy)
            quadrant_names = {
                (0, 45): "右方到右下", (45, 90): "右下到下方", (90, 135): "下方到左下",
                (135, 180): "左下到左方", (180, 225): "左方到左上", (225, 270): "左上到上方",
                (270, 315): "上方到右上", (315, 360): "右上到右方"
            }
            for (start, end), name in quadrant_names.items():
                if start <= current_angle < end:
                    print(f"🎯 怪物位于: {name}({current_angle:.1f}度)")
                    break
            
            move_time = self.calculate_move_time(real_distance)
            success = self.execute_optimized_movement(diagonal_direction, move_time, smooth_method)
            
            if success:
                print(f"✅ 直接斜向移动完成")
                return True
            else:
                print("❌ 直接斜向移动失败，降级到传统移动")
                return self.move_to_target(monster_x, monster_y)
        else:
            # 需要分步移动：先单向到45度角，再斜向移动
            print(f"🎯 智能分步移动")
            
            try:
                success = self.execute_smart_angle_movement(primary_direction, primary_time, diagonal_direction, diagonal_time)
                
                if success:
                    print(f"✅ 智能角度移动完成")
                    return True
                else:
                    print("❌ 智能角度移动失败，降级到传统移动")
                    return self.move_to_target(monster_x, monster_y)
                    
            except Exception as e:
                print(f"❌ 智能角度移动异常: {e}")
                return self.move_to_target(monster_x, monster_y)

    def move_to_fixed_point(self, target_x=1060, target_y=369, direction=39):
        """
        智能移动到固定坐标点，支持斜向移动
        direction参数现在只作为后备方案，优先使用智能角度计算
        """
        frame_counter = 0
        update_interval = 3
        movement_started = False
        current_movement_keys = []

        with mss.mss() as sct:
            self.current_direction = None
            
            while True:
                if frame_counter % update_interval == 0:
                    screenshot = sct.grab(region)
                    frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                    
                    # 首先检测是否有怪物，如果有则立即停止
                    if self.yolo_model is not None:
                        results = self.yolo_model.predict(frame_rgb)
                        for result in results:
                            for box in result.boxes:
                                cls_id = int(box.cls)
                                if cls_id in result.names:
                                    cls_name = result.names[cls_id]
                                    if cls_name in ['monster', 'boss']:
                                        # 停止所有移动
                                        self.stop_all_movement()
                                        print(f"检测到 {cls_name}，停止奔跑")
                                        return True
                    
                    # 获取角色当前位置
                    cheng_hao_x, cheng_hao_y = self.get_positions(frame_rgb)
                    
                    if cheng_hao_x is not None and cheng_hao_y is not None:
                        # 计算到目标的距离
                        dx = target_x - cheng_hao_x
                        dy = target_y - cheng_hao_y
                        distance = math.sqrt(dx*dx + dy*dy)
                        
                        print(f"🤖 角色位置: ({cheng_hao_x}, {cheng_hao_y})")
                        print(f"🎯 目标位置: ({target_x}, {target_y})")
                        print(f"📏 剩余距离: {distance:.1f}像素")
                        
                        # 如果距离足够近，停止移动
                        if distance < 50:
                            self.stop_all_movement()
                            print("✅ 已到达目标附近，停止移动")
                            return True
                        
                        # 如果还没开始移动，或者需要调整方向
                        if not movement_started or frame_counter % 30 == 0:  # 每30帧重新计算一次路径
                            # 停止当前移动
                            self.stop_all_movement()
                            
                            # 使用智能角度计算移动方案
                            primary_direction, primary_time, diagonal_direction, diagonal_time = self.calculate_movement_to_45_degree(dx, dy)
                            
                            if primary_time == 0 and diagonal_direction:
                                # 直接斜向移动
                                print(f"🚀 直接朝目标斜向移动: {' + '.join(diagonal_direction)}")
                                self.start_movement(diagonal_direction)
                                current_movement_keys = diagonal_direction
                            elif primary_direction and primary_time > 0:
                                # 先单向移动
                                print(f"🚀 先单向移动: {' + '.join(primary_direction)}")
                                self.start_movement(primary_direction)
                                current_movement_keys = primary_direction
                            else:
                                # 使用传统方向作为后备
                                fallback_direction = ['right'] if dx > 0 else ['left'] if dx < 0 else ['down'] if dy > 0 else ['up']
                                print(f"🚀 使用后备方向: {' + '.join(fallback_direction)}")
                                self.start_movement(fallback_direction)
                                current_movement_keys = fallback_direction
                            
                            movement_started = True
                    
                    elif not movement_started:
                        # 如果检测不到角色位置，使用传统方向作为后备
                        fallback_keys = ['right'] if direction == 39 else ['left'] if direction == 37 else ['down'] if direction == 40 else ['up']
                        print(f"⚠️ 未检测到角色位置，使用后备方向: {' + '.join(fallback_keys)}")
                        self.start_movement(fallback_keys)
                        current_movement_keys = fallback_keys
                        movement_started = True

                frame_counter += 1
                time.sleep(0.01)

    def start_movement(self, movement_keys):
        """开始移动，支持单向和斜向"""
        try:
            key_map = {'right': 39, 'left': 37, 'up': 38, 'down': 40}
            
            if len(movement_keys) == 1:
                # 单方向移动
                key_code = key_map[movement_keys[0]]
                self.optimized_double_tap_movement(key_code)
                self.current_direction = key_code
            else:
                # 斜向移动
                # 先按第一个方向键启动奔跑
                first_key = movement_keys[0]
                first_key_code = key_map[first_key]
                self.optimized_double_tap_movement(first_key_code)
                
                # 极短间隔后释放第一个键
                time.sleep(0.02)
                self.utils.release_key(first_key_code)
                
                # 同时按下所有方向键
                for key in movement_keys:
                    if key in key_map:
                        key_code = key_map[key]
                        self.utils.hold_key(key_code)
                
                # 记录当前移动状态（用于停止）
                self.current_direction = key_map[movement_keys[0]]  # 主要方向
                self.current_movement_keys = [key_map[key] for key in movement_keys if key in key_map]
                
        except Exception as e:
            print(f"开始移动失败: {e}")

    def stop_all_movement(self):
        """停止所有移动"""
        try:
            # 释放所有可能的方向键
            all_direction_keys = [37, 38, 39, 40]  # left, up, right, down
            for key_code in all_direction_keys:
                self.utils.release_key(key_code)
            
            if hasattr(self, 'current_movement_keys'):
                # 清空记录的移动键
                self.current_movement_keys = []
            
            if self.current_direction is not None:
                self.current_direction = None
                
            print("✅ 已停止所有移动")
                
        except Exception as e:
            print(f"停止移动失败: {e}")

    def move_to_target(self, target_x, target_y, stop_offset=50):
        direction = None
        with mss.mss() as sct:
            while True:
                screenshot = sct.grab(region)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                cheng_hao_x, cheng_hao_y = self.get_positions(frame_rgb)
                if cheng_hao_x is None or cheng_hao_y is None:
                    print("未检测到 cheng_hao，停止奔跑")
                    if direction:
                        self.utils.release_key(direction)
                    break

                print(f"cheng_hao: ({cheng_hao_x}, {cheng_hao_y}), 目标: ({target_x}, {target_y})")
                dx = abs(cheng_hao_x - target_x)
                dy = abs(cheng_hao_y - target_y)

                # 使用新的移动计算方式
                distance = self.calculate_distance((cheng_hao_x, cheng_hao_y), (target_x, target_y))
                if distance <= stop_offset:
                    if direction:
                        self.utils.release_key(direction)
                        print("到达目标位置，松开方向键")
                    return True

                new_direction = 39 if target_x > cheng_hao_x else 37
                if direction != new_direction:
                    if direction:
                        self.utils.release_key(direction)
                    
                    # 使用计算的移动时间
                    move_time = self.calculate_move_time(distance)
                    move_time = min(move_time, 0.2)  # 限制单次移动时间不超过0.2秒
                    
                    self.utils.press_key(new_direction, move_time)
                    direction = new_direction
                
                time.sleep(0.05)
        return False

    def face_monster(self, cheng_hao_x, monster_x):
        """面向怪物方向"""
        direction = 39 if monster_x > cheng_hao_x else 37
        direction_name = 'right' if direction == 39 else 'left'
        face_duration = 0.1
        
        print(f"🎯 面向怪物方向:")
        print(f"   ├─ 角色X坐标: {cheng_hao_x}")
        print(f"   ├─ 怪物X坐标: {monster_x}")
        print(f"   ├─ 转向方向: {direction_name} (键码: {direction})")
        print(f"   └─ 转向时长: {face_duration} 秒")
        
        # 按方向键0.1秒来转向
        face_start_time = time.time()
        self.utils.press_key(direction, face_duration)
        face_execution_time = time.time() - face_start_time
        print(f"   ✅ 转向完成，实际用时: {face_execution_time:.4f} 秒")

    def attack_monster(self, frame, x1, y1, x2, y2, is_boss=False):
        monster_x = x1 + (x2 - x1) // 2
        monster_y = y1 + (y2 - y1) // 2
        print(f"检测到 {'Boss' if is_boss else '怪物'} 位置: ({monster_x}, {monster_y})")

        try:
            self.utils.activate_window(gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0])
            print("游戏窗口已激活")
        except Exception as e:
            print(f"激活窗口失败: {e}")

        cheng_hao_x, cheng_hao_y = self.get_positions(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB))
        if cheng_hao_x is not None and cheng_hao_y is not None:
            initial_distance = self.calculate_distance((cheng_hao_x, cheng_hao_y), (monster_x, monster_y))
            print(f"🤖 角色初始位置: ({cheng_hao_x}, {cheng_hao_y})")
            print(f"📍 怪物目标位置: ({monster_x}, {monster_y})")
            print(f"📏 初始距离: {initial_distance:.1f} 像素")
            
            # 使用优化的象限移动系统
            print("🚀 使用象限移动系统")
            # 使用实际检测到的OCR移速值，如果没有检测到则使用默认值100
            self.move_to_monster_optimized(monster_x, monster_y, cheng_hao_x, cheng_hao_y)
        else:
            print("⚠️ 初始未检测到角色，但因检测到怪物，继续尝试移动并攻击")

        return self._attack_monster(frame, monster_x, monster_y, is_boss)

    def get_available_skills(self, frame):
        available_skills = []
        for skill_key in self.skill_keys:
            if skill_key in self.skill_regions:
                region = self.skill_regions[skill_key]
                if is_skill_available(frame, region):
                    available_skills.append(skill_key)
        return available_skills

    def _attack_monster(self, frame, monster_x, monster_y, is_boss=False):
        with mss.mss() as sct:
            while True:
                screenshot = sct.grab(region)
                frame_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
                cheng_hao_x, cheng_hao_y = self.get_positions(frame_rgb)
                if cheng_hao_x is not None and cheng_hao_y is not None:
                    current_distance = self.calculate_distance((cheng_hao_x, cheng_hao_y), (monster_x, monster_y))
                    self.face_monster(cheng_hao_x, monster_x)
                    print(f"🤖 cheng_hao 当前位置: ({cheng_hao_x}, {cheng_hao_y})")
                    print(f"📍 怪物位置: ({monster_x}, {monster_y})")
                    print(f"📏 当前距离: {current_distance:.1f} 像素，开始攻击")
                else:
                    print("未检测到 cheng_hao，默认朝怪物方向攻击")

                available_skills = self.get_available_skills(frame_bgr)
                print(f"可用技能: {available_skills}")
                
                skill_count = random.randint(2, 3)
                print(f"计划释放 {skill_count} 个技能")
                used_skills = []
                for i in range(skill_count):
                    qianjin_locations = self.utils.detect_template(gray_frame, self.monsters['qianjin']['template'])
                    if qianjin_locations:
                        print("检测到 qianjin，表示小怪已死，立即停止攻击")
                        return True
                    
                    if available_skills:
                        skill_key = random.choice(available_skills)
                        available_skills.remove(skill_key)
                        used_skills.append(skill_key)
                    else:
                        skill_key = random.choice(self.skill_keys)
                        
                    key_code = self.skill_key_map[skill_key]
                    press_duration = random.uniform(0.1311, 0.1511)
                    sleep_duration = random.uniform(0.1011, 0.1511)
                    print(f"⚔️ 释放技能 {skill_key} (第 {i+1}/{skill_count})")
                    print(f"   ├─ 按键代码: {key_code}")
                    print(f"   ├─ 按键时长: {press_duration:.4f} 秒")
                    print(f"   └─ 间隔时间: {sleep_duration:.4f} 秒")
                    
                    skill_start_time = time.time()
                    self.utils.press_key(key_code, press_duration)
                    skill_execution_time = time.time() - skill_start_time
                    print(f"   ✅ 技能 {skill_key} 执行完成，实际用时: {skill_execution_time:.4f} 秒")
                    
                    time.sleep(sleep_duration)
                    screenshot = sct.grab(region)
                    frame_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                    gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
                    
                    # 重新检测可用技能，排除已使用的技能
                    available_skills = self.get_available_skills(frame_bgr)
                    for used_skill in used_skills:
                        if used_skill in available_skills:
                            available_skills.remove(used_skill)

                qianjin_locations = self.utils.detect_template(gray_frame, self.monsters['qianjin']['template'])
                if qianjin_locations:
                    print("检测到 qianjin，表示小怪已死，立即停止攻击")
                    return True
                x_press_duration = random.uniform(0.01011, 0.03011)
                x_sleep_duration = random.uniform(0.01011, 0.03011)
                print("🗡️ 技能释放完毕，执行一次普通攻击 X")
                print(f"   ├─ X键按键时长: {x_press_duration:.4f} 秒")
                print(f"   └─ 攻击间隔: {x_sleep_duration:.4f} 秒")
                
                x_attack_start_time = time.time()
                self.utils.press_key(88, x_press_duration)  # X 键普通攻击
                x_attack_execution_time = time.time() - x_attack_start_time
                print(f"   ✅ X键攻击执行完成，实际用时: {x_attack_execution_time:.4f} 秒")
                
                time.sleep(x_sleep_duration)
                screenshot = sct.grab(region)
                gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)

                current_frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                monster_still_exists = False
                monster_type = 'boss' if is_boss else 'monster'
                if self.yolo_model is not None:
                    results = self.yolo_model.predict(current_frame_rgb)
                    for result in results:
                        for box in result.boxes:
                            cls_id = int(box.cls)
                            if cls_id in result.names and result.names[cls_id] == monster_type:
                                mx1, my1, mx2, my2 = map(int, box.xyxy[0])
                                if abs(monster_x - (mx1 + (mx2 - mx1) // 2)) < 50:
                                    monster_still_exists = True
                                    break

                if not monster_still_exists:
                    print("怪物已消失，停止攻击")
                    return False

                screenshot = sct.grab(region)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
                cheng_hao_x, cheng_hao_y = self.get_positions(frame_rgb)
                if cheng_hao_x is None or cheng_hao_y is None:
                    print("一轮攻击后未检测到 cheng_hao，随机移动以尝试脱离遮挡")
                    direction = random.choice([37, 39])
                    self.utils.press_key(direction, random.uniform(0.4011, 0.6011))
                    time.sleep(random.uniform(0.4011, 0.6011))

class MonsterFighterA:
    def __init__(self, input_controller):
        self.utils = Utils(input_controller)
        self.monsters = {
            'monster': {'action': self.attack_monster, 'type': 'monster'},
            'boss': {'action': self.attack_boss, 'type': 'boss'},
            'qianjin': {'template': cv2.imread(resource_path('image/qianjin.png'), 0), 'action': self.run_to_qianjin, 'type': 'qianjin'},
            'chenghao': {'action': None, 'type': 'player'},  # 使用YOLO检测，不需要模板
            'shifoujixu': {'template': cv2.imread(resource_path('image/shifoujixu.png'), 0), 'action': self.pickup_boss_drops, 'type': 'pickup'},
            'zhongmochongbaizhe': {'template': cv2.imread(resource_path('image/zhongmochongbaizhe.png'), 0), 'type': 'map'}
        }
        self.retry_button_template = cv2.imread(resource_path('image/retry_button.png'), 0)
        if self.retry_button_template is None:
            print("加载失败: retry_button (路径: image/retry_button.png)")
        for name, data in self.monsters.items():
            if 'template' in data:
                if data['template'] is None:
                    print(f"加载失败: {name} (路径: image/{name}.png)")
                else:
                    height, width = data['template'].shape
                    print(f"模板加载成功: {name}, 尺寸: {width}x{height}")
        if any('template' in m and m['template'] is None for m in self.monsters.values()):
            raise ValueError("无法加载模板图像，请检查路径！")
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
        self.boss_skill = 'y'
        self.qianjin_reached = False
        self.boss_dead = False
        self.shifoujixu_detected_time = None
        print("正在初始化MonsterAttack...")
        # 直接使用YOLO模型
        print("使用YOLO模型进行检测")
        self.attacker = MonsterAttack(self.utils, resource_path('models/best.pt'), self.monsters, self.skill_keys)
        print("MonsterAttack初始化完成")
        self.last_display_time = 0
        self.has_applied_buff = False  # 新增：buff 状态变量
        
        # 速度识别相关
        self.speed = None  # 存储角色移动速度
        self.speed_detected = False  # 标志位，记录是否已检测速度
        self.character_switched = False  # 角色切换标志
        
        # 初始化EasyOCR
        try:
            self.ocr_reader = easyocr.Reader(['en'], gpu=True)
            print("EasyOCR 使用 GPU 加速")
        except Exception:
            self.ocr_reader = easyocr.Reader(['en'], gpu=False)
            print("EasyOCR 使用 CPU")
        
        print("MonsterFighterA初始化完成")

    def reset_speed_detection(self):
        """重置速度检测状态（角色切换时调用）"""
        self.speed = None
        self.speed_detected = False
        self.character_switched = True
        self.has_applied_buff = False  # 重置buff状态
        print("角色切换，重置速度检测状态")

    def capture_speed_panel_region(self, game_window):
        """截取速度面板区域"""
        try:
            # 尝试多个可能的速度面板位置
            positions = [
                # 原始位置
                {"x_offset": 330, "y_offset": 465, "width": 46, "height": 14},
                # 扩大区域
                {"x_offset": 320, "y_offset": 460, "width": 80, "height": 25},
                # 稍微偏移的位置
                {"x_offset": 340, "y_offset": 470, "width": 60, "height": 20},
            ]
            
            print(f"游戏窗口信息: 位置({game_window.left}, {game_window.top}), 尺寸({game_window.width}x{game_window.height})")
            
            # 先尝试原始位置
            pos = positions[0]
            speed_panel_x_offset = pos["x_offset"]
            speed_panel_y_offset = pos["y_offset"]
            speed_panel_width = pos["width"]
            speed_panel_height = pos["height"]
            
            speed_region = {
                "top": game_window.top + speed_panel_y_offset,
                "left": game_window.left + speed_panel_x_offset,
                "width": speed_panel_width,
                "height": speed_panel_height
            }
            
            print(f"截取区域: top={speed_region['top']}, left={speed_region['left']}, width={speed_region['width']}, height={speed_region['height']}")
            
            with mss.mss() as sct:
                screenshot = sct.grab(speed_region)
                frame = np.array(screenshot)
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                
                # 检查图像是否为空或全黑
                if frame_bgr.size == 0:
                    print("警告: 截取的图像为空")
                    return None
                
                # 计算图像亮度
                gray_check = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                mean_brightness = np.mean(gray_check)
                print(f"截取图像平均亮度: {mean_brightness:.2f}")
                
                # 如果图像太暗，可能没有截取到正确区域
                if mean_brightness < 10:
                    print("警告: 图像过暗，可能角色面板未打开或坐标不正确")
                    # 尝试扩大区域重新截取
                    pos = positions[1]
                    speed_region = {
                        "top": game_window.top + pos["y_offset"],
                        "left": game_window.left + pos["x_offset"],
                        "width": pos["width"],
                        "height": pos["height"]
                    }
                    print(f"尝试扩大区域重新截取: {speed_region}")
                    screenshot = sct.grab(speed_region)
                    frame = np.array(screenshot)
                    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                
                return frame_bgr
                
        except Exception as e:
            print(f"截取速度面板失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def recognize_speed_text_easyocr(self, image):
        """使用EasyOCR识别速度文本"""
        if image is None:
            return ""
        
        try:
            results = self.ocr_reader.readtext(image, allowlist='0123456789%+-.', detail=1)
            text = "".join([result[1] for result in results]).strip().replace(" ", "")
            return text
        except Exception as e:
            print(f"OCR识别失败: {e}")
            return ""

    def extract_speed_value(self, ocr_text):
        """从OCR文本中提取速度数值"""
        match = re.search(r'([+-]?\d+\.?\d*)', ocr_text)
        if match:
            try:
                value = float(match.group(1).replace(' ', ''))
                # 如果数值大于200，可能是小数点识别错误
                if value > 200:
                    value = value / 10.0
                return value
            except (ValueError, IndexError):
                return None
        return None

    def detect_speed(self, game_window):
        """检测角色移动速度"""
        if not self.speed_detected:
            print("正在检测角色移动速度...")
            
            # 确保游戏窗口激活
            try:
                self.utils.activate_window(game_window)
                print("游戏窗口已激活")
            except Exception as e:
                print(f"激活游戏窗口失败: {e}")
            
            # 尝试打开角色面板（按M键）
            print("尝试打开角色面板（按M键）...")
            self.utils.press_key(77, 0.1)  # M键，键码77
            time.sleep(0.8)  # 等待面板打开稳定
            
            speed_panel_image = self.capture_speed_panel_region(game_window)
            if speed_panel_image is not None:
                print(f"成功截取速度面板，图像尺寸: {speed_panel_image.shape}")
                
                # 保存调试图像
                try:
                    debug_dir = "debug_speed"
                    if not os.path.exists(debug_dir):
                        os.makedirs(debug_dir)
                    debug_path = os.path.join(debug_dir, f"speed_panel_{int(time.time())}.png")
                    cv2.imwrite(debug_path, speed_panel_image)
                    print(f"调试图像已保存: {debug_path}")
                except Exception as e:
                    print(f"保存调试图像失败: {e}")
                
                ocr_text = self.recognize_speed_text_easyocr(speed_panel_image)
                print(f"OCR识别结果: '{ocr_text}'")
                
                speed_value = self.extract_speed_value(ocr_text)
                if speed_value is not None:
                    self.speed = speed_value
                    self.speed_detected = True
                    # 同步速度值到attacker
                    self.attacker.speed = self.speed
                    self.attacker.speed_detected = self.speed_detected
                    print(f"检测到角色移动速度：{self.speed:.2f}%")
                    
                    # 关闭角色面板（再按M键）
                    print("关闭角色面板...")
                    self.utils.press_key(77, 0.1)  # M键关闭面板
                    
                    return self.speed
                else:
                    print("未能提取到有效速度数值")
            else:
                print("无法截取速度面板图像")
            
            # 如果识别失败，关闭可能打开的面板
            print("速度识别失败，关闭可能打开的面板...")
            self.utils.press_key(77, 0.1)  # M键关闭面板
                
        else:
            print(f"已缓存移速: {self.speed:.2f}%，跳过速度检测")
        
        return self.speed

    def run_to_qianjin(self, frame, x1, y1, x2, y2):
        game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
        self.utils.activate_window(game_window)
        qianjin_x = x1 + (x2 - x1) // 2
        qianjin_y = y1 + (y2 - y1) // 2
        target_x = 1060
        target_y = 369

        if qianjin_x < target_x:
            direction = 39  # 向右
        else:
            direction = 37  # 向左

        print(f"检测到 qianjin，开始奔向固定坐标 (1060, 369)，方向: {'right' if direction == 39 else 'left' if direction == 37 else 'up' if direction == 38 else 'down'}")
        self.attacker.move_to_fixed_point(target_x=1060, target_y=369, direction=direction)
        self.qianjin_reached = True
        print("到达固定坐标或检测到小怪/Boss，停止奔跑")

    def attack_monster(self, frame, x1, y1, x2, y2):
        # 同步速度值到attacker
        self.attacker.speed = self.speed
        self.attacker.speed_detected = self.speed_detected
        should_run_to_qianjin = self.attacker.attack_monster(frame, x1, y1, x2, y2, is_boss=False)
        if should_run_to_qianjin:
            self.run_to_qianjin(frame, x1, y1, x2, y2)

    def attack_boss(self, frame, x1, y1, x2, y2):
        # 同步速度值到attacker
        self.attacker.speed = self.speed
        self.attacker.speed_detected = self.speed_detected
        should_run_to_qianjin = self.attacker.attack_monster(frame, x1, y1, x2, y2, is_boss=True)
        if should_run_to_qianjin:
            self.run_to_qianjin(frame, x1, y1, x2, y2)

    def is_gray(self, roi):
        mean_color = np.mean(roi, axis=(0, 1))
        b, g, r = mean_color
        color_diff = max(abs(r - g), abs(g - b), abs(b - r))
        roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mean_hsv = np.mean(roi_hsv, axis=(0, 1))
        saturation = mean_hsv[1]
        print(f"按钮颜色 - RGB: [{b:.1f}, {g:.1f}, {r:.1f}], 差异: {color_diff:.1f}, 饱和度: {saturation:.1f}")
        return color_diff < 10 and saturation < 100

    def pickup_boss_drops(self, frame, x1, y1, x2, y2):
        print("检测到 shifoujixu.png，Boss 已死，开始拾取")
        if self.attacker.current_direction is not None:
            self.utils.release_key(self.attacker.current_direction)
            self.attacker.current_direction = None
            print("检测到 shifoujixu，强制停止奔跑")
        game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
        self.utils.activate_window(game_window)
        self.utils.press_key(86, random.uniform(0.1311, 0.1511))  # V
        print("按下 V 键聚集掉落物品")
        start_time = time.time()
        while time.time() - start_time < 3:
            self.utils.press_key(88, random.uniform(0.1311, 0.1511))  # X
        print("拾取完成")

        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2GRAY)
        retry_locations = self.utils.detect_template(gray_frame, self.retry_button_template)
        retry_button_gray = False
        for rx1, ry1, rx2, ry2 in retry_locations:
            padding = 5
            roi = frame[ry1 + padding:ry2 - padding, rx1 + padding:rx2 - padding]
            if roi.size == 0:
                roi = frame[ry1:ry2, rx1:rx2]
            retry_button_gray = self.is_gray(roi)
            print(f"再次挑战按钮状态: {'灰色（不可用）' if retry_button_gray else '彩色（可用）'}")
            break

        if not retry_button_gray:
            print("再次挑战按钮可用，点击重试")
            self.utils.press_key(121, random.uniform(0.1311, 0.1511))  # F10
            self.qianjin_reached = False
            self.boss_dead = False
            print("已离开 Boss 房间")
        else:
            print("再次挑战按钮为灰色，当前角色刷图完成，退出并切换角色")
            self.utils.press_key(123, random.uniform(0.1311, 0.1511))  # F12
            return True
        time.sleep(random.uniform(0.4011, 0.6011))
        return False

    def process_frame(self, frame, gray_frame):
        start_time = time.time()
        detected_monsters = []
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        if self.attacker.yolo_model is not None:
            results = self.attacker.yolo_model.predict(frame_rgb)
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls)
                    # 安全地获取类别名称，避免KeyError
                    if cls_id in result.names:
                        cls_name = result.names[cls_id]
                        # 处理Intel模型的类别名称映射
                        if cls_name == 'cheng_hao':
                            cls_name = 'chenghao'  # 统一为chenghao
                        
                        if cls_name in ['monster', 'boss', 'chenghao']:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            detected_monsters.append((cls_name, x1, y1, x2, y2))
                    else:
                        print(f"未知类别ID: {cls_id}，跳过此检测")

        for monster_name, monster_data in self.monsters.items():
            if 'template' in monster_data and monster_data['template'] is not None:
                locations = self.utils.detect_template(gray_frame, monster_data['template'], threshold=0.8)
                print(f"检测 {monster_name}，找到 {len(locations)} 个匹配，位置: {locations}")
                for x1, y1, x2, y2 in locations:
                    detected_monsters.append((monster_name, x1, y1, x2, y2))

        print(f"Process frame time: {time.time() - start_time:.3f} seconds")
        return detected_monsters

    def apply_buff(self):
        """施加 buff：按下 Ctrl 键"""
        print("施加 buff：按下 Ctrl 键")
        self.utils.press_key(17, random.uniform(0.1311, 0.1511))  # Ctrl 键（键码 17）
        print("Buff 施加完成")
        self.has_applied_buff = True
        
        # 加buff后立即进行速度识别（每个角色只识别一次）
        if not self.speed_detected:
            print("开始进行速度识别...")
            try:
                game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
                print(f"找到游戏窗口: {game_window.title}")
                
                # 等待一下让buff界面稳定
                time.sleep(0.5)
                
                detected_speed = self.detect_speed(game_window)
                if detected_speed:
                    print(f"✓ Buff后速度识别成功：{detected_speed:.2f}%")
                else:
                    print("✗ Buff后速度识别失败，将使用默认速度100%")
            except Exception as e:
                print(f"✗ Buff后速度识别出错: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"速度已检测过：{self.speed:.2f}%，跳过重复检测")

    def fight_monsters(self, frame, gray_frame):
        start_time = time.time()
        detected_monsters = self.process_frame(frame, gray_frame)
        should_pickup = False
        in_zhongmochongbaizhe = False

        print(f"检测到的所有怪物: {detected_monsters}")

        # 检查是否在ditu1-12地图中，如果是则跳过zhongmochongbaizhe检测
        from scene_navigation import detect_current_map, get_game_window
        try:
            game_window = get_game_window()
            if game_window:
                # 快速检测当前是否在ditu1-12地图
                with mss.mss() as sct:
                    region = {'left': game_window.left, 'top': game_window.top, 'width': game_window.width, 'height': game_window.height}
                    screenshot = sct.grab(region)
                    quick_frame = np.array(screenshot)
                    quick_frame_bgr = cv2.cvtColor(quick_frame, cv2.COLOR_BGRA2BGR)
                    
                    # 简单的ditu检测，避免重复模板加载
                    ditu_patterns = ['ditu1', 'ditu2', 'ditu3', 'ditu4', 'ditu5', 'ditu7', 'ditu9', 'ditu11', 'ditu12']
                    for pattern in ditu_patterns:
                        if cv2.matchTemplate(cv2.cvtColor(quick_frame_bgr, cv2.COLOR_BGR2GRAY), 
                                           cv2.imread(f'image/{pattern}.png', 0) if os.path.exists(f'image/{pattern}.png') else np.zeros((1,1), dtype=np.uint8), 
                                           cv2.TM_CCOEFF_NORMED).max() > 0.7:
                            print(f"检测到{pattern}地图，跳过zhongmochongbaizhe检测，使用minimap系统")
                            return frame, False
        except Exception as e:
            print(f"快速ditu检测失败: {e}")
        
        in_zhongmochongbaizhe = any(
            monster_name == 'zhongmochongbaizhe' for monster_name, _, _, _, _ in detected_monsters)
        if not in_zhongmochongbaizhe:
            print("未检测到 zhongmochongbaizhe 地图，跳过怪物检测")
            return frame, False
        else:
            print("检测到 zhongmochongbaizhe 地图，继续处理怪物逻辑")
            if not self.has_applied_buff:
                self.apply_buff()

        # 优化的怪物处理逻辑 - 设置优先级，shifoujixu > qianjin > monster/boss
        # 首先检查是否有shifoujixu（Boss死亡拾取）- 最高优先级
        shifoujixu_detected = False
        for monster_name, x1, y1, x2, y2 in detected_monsters:
            if monster_name == 'shifoujixu':
                color = (0, 128, 255)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f"{monster_name}: ({x1},{y1})", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                print("检测到 shifoujixu，Boss 已死，开始拾取（优先处理）")
                should_pickup = self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)
                shifoujixu_detected = True
                if should_pickup:
                    return frame, should_pickup  # 拾取完成后立即返回
                break  # 处理完shifoujixu后跳出循环

        # 如果有shifoujixu则不处理其他怪物
        if shifoujixu_detected:
            return frame, False

        # 其他怪物按原逻辑处理
        for monster_name, x1, y1, x2, y2 in detected_monsters:
            if monster_name == 'zhongmochongbaizhe':
                continue

            color = (255, 255, 0) if monster_name == 'monster' else (
                255, 0, 0) if monster_name == 'boss' else (0, 255, 255) if monster_name == 'qianjin' else (0, 0, 255)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f"{monster_name}: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            print(f"检测到 {monster_name}")

            if monster_name == 'qianjin':
                print("检测到 qianjin，开始移动到固定点")
                self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)
            elif monster_name in ['monster', 'boss']:
                if self.qianjin_reached and not any(m[0] == 'qianjin' for m in detected_monsters):
                    print("qianjin 消失，进入打怪模式")
                    self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)
                else:
                    self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)

        current_time = time.time()
        if current_time - self.last_display_time >= 0.033:
            self.last_display_time = current_time

        print(f"Fight monsters time: {time.time() - start_time:.3f} seconds")
        return frame, should_pickup

class DetectionThread(QThread):
    frame_ready = pyqtSignal(np.ndarray)
    
    def __init__(self, model_path):
        super().__init__()
        self.running = False
        self.model_path = model_path
        self.model = None
        
    def run(self):
        # 初始化模型
        try:
            # 直接使用YOLO模型
            self.model = YOLO(self.model_path)
            print("检测线程：YOLO模型加载成功")
        except Exception as e:
            print(f"检测线程：模型加载失败 {e}")
            return
            
        self.running = True
        
        # 开始检测循环
        with mss.mss() as sct:
            while self.running:
                try:
                    # 截取游戏窗口
                    screenshot = sct.grab(region)
                    frame = np.array(screenshot)
                    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
                    
                    # 使用模型检测
                    if self.model is not None:
                        results = self.model.predict(frame_rgb)
                        
                        # 在帧上绘制检测结果
                        annotated_frame = frame_bgr.copy()
                        total_detections = 0
                        
                        for result in results:
                            for box in result.boxes:
                                cls_id = int(box.cls)
                                if cls_id in result.names:
                                    cls_name = result.names[cls_id]
                                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                                    
                                    # 安全地获取置信度
                                    try:
                                        conf = float(box.conf) if hasattr(box, 'conf') and box.conf is not None else 0.0
                                    except:
                                        conf = 0.0
                                    
                                    # 根据类别设置颜色
                                    if cls_name == 'monster':
                                        color = (0, 255, 0)  # 绿色
                                    elif cls_name == 'boss':
                                        color = (0, 0, 255)  # 红色
                                    elif cls_name in ['chenghao', 'cheng_hao']:
                                        color = (255, 0, 0)  # 蓝色
                                    else:
                                        color = (128, 128, 128)  # 灰色
                                    
                                    # 绘制边界框
                                    cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                                    
                                    # 准备标签文本
                                    label = f"{cls_name}: {conf:.2f}"
                                    
                                    # 计算文本尺寸
                                    (label_width, label_height), _ = cv2.getTextSize(
                                        label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
                                    )
                                    
                                    # 绘制标签背景
                                    cv2.rectangle(
                                        annotated_frame, 
                                        (x1, y1 - label_height - 10),
                                        (x1 + label_width, y1),
                                        color,
                                        -1
                                    )
                                    
                                    # 绘制标签文本
                                    cv2.putText(
                                        annotated_frame, label, (x1, y1 - 5),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1
                                    )
                                    
                                    total_detections += 1
                        
                        # 尝试添加小地图检测信息（如果在妖气追踪模式下）
                        try:
                            from scene_navigation import detect_minimap_blinking, MAP_X1, MAP_Y1, MAP_X2, MAP_Y2
                            
                            # 初始化小地图状态（如果还没有）
                            if not hasattr(self, 'door_states'):
                                self.door_states = {f"{row}-{col}": "closed" for row in range(1, 4) for col in range(1, 8)}
                                self.last_door_open_times = {}
                                self.prev_roi = None
                                self.minimap_frame_count = 0
                            
                            self.minimap_frame_count += 1
                            
                            # 执行小地图检测
                            fanpai_detected, current_roi, debug_roi, character_grid, boss_grid, chenghao_box, door_states, last_door_open_times, monsters = detect_minimap_blinking(
                                annotated_frame, self.prev_roi, self.door_states, 
                                self.last_door_open_times, self.model, self.minimap_frame_count
                            )
                            
                            # 更新状态
                            self.prev_roi = current_roi.copy() if current_roi is not None else None
                            self.door_states = door_states
                            self.last_door_open_times = last_door_open_times
                            
                            # 在主帧上绘制小地图边界
                            cv2.rectangle(annotated_frame, (MAP_X1, MAP_Y1), (MAP_X2, MAP_Y2), (255, 255, 0), 2)
                            
                            # 将小地图调试信息覆盖到主帧上
                            if debug_roi is not None:
                                annotated_frame[MAP_Y1:MAP_Y2, MAP_X1:MAP_X2] = debug_roi
                            
                            # 显示小地图状态信息
                            minimap_info = f"小地图: 人物={character_grid or 'N/A'} | Boss={boss_grid or 'N/A'} | 翻牌={'Yes' if fanpai_detected else 'No'}"
                            cv2.putText(
                                annotated_frame, minimap_info, (10, 90),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2
                            )
                            
                            # 显示开启的门
                            open_doors = [grid for grid, state in door_states.items() if state == 'open']
                            if open_doors:
                                doors_info = f"开启的门: {', '.join(open_doors[:5])}{'...' if len(open_doors) > 5 else ''}"
                                cv2.putText(
                                    annotated_frame, doors_info, (10, 120),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1
                                )
                        
                        except Exception as minimap_error:
                            # 小地图检测错误不影响主检测
                            pass
                        
                        # 绘制检测信息
                        info_text = f"检测区域: {region['width']}x{region['height']} | 目标数量: {total_detections}"
                        cv2.putText(
                            annotated_frame, info_text, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2
                        )
                        
                        # 绘制坐标信息
                        coord_text = f"位置: ({region['left']}, {region['top']})"
                        cv2.putText(
                            annotated_frame, coord_text, (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2
                        )
                        
                        # 发送标注后的帧
                        self.frame_ready.emit(annotated_frame)
                    
                    self.msleep(33)  # 约30FPS
                    
                except Exception as e:
                    print(f"检测线程错误: {e}")
                    self.msleep(100)
    
    def stop(self):
        self.running = False
        self.wait()

class DetectionWindow(QWidget):
    def __init__(self, model_path):
        super().__init__()
        self.model_path = model_path
        self.detection_thread = None
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle("实时检测窗口")
        self.setGeometry(100, 100, 711, 400)
        
        layout = QVBoxLayout()
        
        # 图像显示标签
        self.image_label = QLabel()
        self.image_label.setMinimumSize(711, 400)
        self.image_label.setStyleSheet("border: 1px solid black")
        
        # 控制按钮
        button_layout = QHBoxLayout()
        self.start_detect_button = QPushButton("开始检测")
        self.stop_detect_button = QPushButton("停止检测")
        self.stop_detect_button.setEnabled(False)
        
        button_layout.addWidget(self.start_detect_button)
        button_layout.addWidget(self.stop_detect_button)
        
        layout.addWidget(self.image_label)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
        # 连接信号
        self.start_detect_button.clicked.connect(self.start_detection)
        self.stop_detect_button.clicked.connect(self.stop_detection)
        
    def start_detection(self):
        if self.detection_thread is None or not self.detection_thread.isRunning():
            self.detection_thread = DetectionThread(self.model_path)
            self.detection_thread.frame_ready.connect(self.update_image)
            self.detection_thread.start()
            
            self.start_detect_button.setEnabled(False)
            self.stop_detect_button.setEnabled(True)
            
    def stop_detection(self):
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.stop()
            
            self.start_detect_button.setEnabled(True)
            self.stop_detect_button.setEnabled(False)
            
    def update_image(self, frame):
        # 将OpenCV图像转换为Qt图像
        h, w, ch = frame.shape
        bytes_per_line = ch * w
        qt_image = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
        pixmap = QPixmap.fromImage(qt_image)
        
        # 缩放图像以适应标签
        scaled_pixmap = pixmap.scaled(self.image_label.size(), 1, 1)  # 保持宽高比
        self.image_label.setPixmap(scaled_pixmap)
        
    def closeEvent(self, event):
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.stop()
        event.accept()

class GameAutomationWindow(QWidget):
    def __init__(self):
        super().__init__()
        print("初始化GameAutomationWindow...")
        self.stop_event = threading.Event()
        self.thread = None
        self.frame_queue = queue.Queue()
        self.is_verified = False
        self.current_role = 0
        self.total_roles = 1
        self.detection_window = None
        print("开始初始化UI...")
        self.initUI()
        print("UI初始化完成")

    def initUI(self):
        self.setWindowTitle("DNF Automation")
        self.setGeometry(0, 600, 1067, 200)

        main_layout = QHBoxLayout()

        left_layout = QVBoxLayout()
        self.mode_label = QLabel("选择模式:")
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["深渊地图", "妖气追踪"])
        self.mode_combo.setCurrentIndex(0)

        self.input_label = QLabel("键鼠控制:")
        self.input_combo = QComboBox()
        self.input_combo.addItems(["默认", "幽灵键鼠"])
        self.input_combo.setCurrentIndex(0)

        self.role_label = QLabel("角色数量:")
        self.role_combo = QComboBox()
        self.role_combo.addItems([str(i) for i in range(1, 51)])
        self.role_combo.setCurrentIndex(0)

        left_layout.addWidget(self.mode_label)
        left_layout.addWidget(self.mode_combo)
        left_layout.addWidget(self.input_label)
        left_layout.addWidget(self.input_combo)
        left_layout.addWidget(self.role_label)
        left_layout.addWidget(self.role_combo)
        left_layout.addStretch()

        middle_layout = QVBoxLayout()
        self.start_button = QPushButton("开始")
        self.start_button.setEnabled(False)
        self.end_button = QPushButton("结束")
        self.end_button.setEnabled(False)
        self.detect_button = QPushButton("实时检测")
        self.detect_button.setEnabled(True)
        self.status_label = QLabel("状态: 未运行")

        middle_layout.addWidget(self.start_button)
        middle_layout.addWidget(self.end_button)
        middle_layout.addWidget(self.detect_button)
        middle_layout.addWidget(self.status_label)
        middle_layout.addStretch()

        right_layout = QVBoxLayout()
        self.login_label = QLabel("请输入卡密:")
        self.key_input = QLineEdit()
        self.remember_checkbox = QCheckBox("记住密码")
        self.login_button = QPushButton("登录验证")

        config_file = Path.home() / ".game_script_config" / "config.json"
        try:
            with open(config_file, 'r', encoding='utf-8') as f:  # 指定编码为 UTF-8
                content = f.read().strip()  # 读取并去除首尾空白
                if content:  # 检查文件是否为空
                    config = json.loads(content)  # 使用 loads 解析字符串
                    if config.get('remember', False):
                        self.key_input.setText(config.get('key', ''))
                        self.remember_checkbox.setChecked(True)
                else:
                    print(f"配置文件 {config_file} 为空，跳过加载")
        except FileNotFoundError:
            print(f"配置文件 {config_file} 不存在，跳过加载")
        except json.JSONDecodeError as e:
            print(f"配置文件 {config_file} 格式错误: {e}，跳过加载")
        except Exception as e:
            print(f"读取配置文件 {config_file} 时发生未知错误: {e}，跳过加载")

        right_layout.addWidget(self.login_label)
        right_layout.addWidget(self.key_input)
        right_layout.addWidget(self.remember_checkbox)
        right_layout.addWidget(self.login_button)
        right_layout.addStretch()

        main_layout.addLayout(left_layout)
        main_layout.addLayout(middle_layout)
        main_layout.addLayout(right_layout)
        main_layout.setStretch(0, 1)
        main_layout.setStretch(1, 1)
        main_layout.setStretch(2, 1)

        overall_layout = QVBoxLayout()
        overall_layout.addLayout(main_layout)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFixedHeight(80)
        overall_layout.addWidget(self.log_text)

        self.setLayout(overall_layout)

        self.start_button.clicked.connect(self.start_automation)
        self.end_button.clicked.connect(self.stop_automation)
        self.detect_button.clicked.connect(self.start_detection)
        self.login_button.clicked.connect(self.verify_key)

        print("设置定时器...")
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(33)
        print("定时器启动完成")

    def log(self, message):
        self.log_text.append(f"{time.strftime('%H:%M:%S')} - {message}")

    def start_detection(self):
        """启动实时检测窗口"""
        if self.detection_window is None or not self.detection_window.isVisible():
            try:
                # 获取模型路径
                model_path = resource_path('models/best.pt')
                
                # 创建检测窗口
                self.detection_window = DetectionWindow(model_path)
                self.detection_window.show()
                self.log("实时检测窗口已开启")
            except Exception as e:
                self.log(f"启动检测窗口失败: {e}")
                QMessageBox.critical(self, "错误", f"启动检测窗口失败: {e}")
        else:
            self.detection_window.raise_()  # 如果窗口已存在，将其置于前台

    def verify_key(self):
        key = self.key_input.text().strip()
        if not key:
            QMessageBox.warning(self, '错误', '请输入有效卡密')
            return

        machine_code = get_machine_code()
        try:
            response = requests.post(
                'http://139.196.94.227:5000/verify',
                json={'card': key, 'device_id': machine_code},  # 修改为 'card' 和 'device_id' 以匹配 server.py
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                status = data.get('status')
                message = data.get('message')
                expiry_date = data.get('expiry_date')

                config_file = Path.home() / ".game_script_config" / "config.json"
                config_dir = config_file.parent
                if not config_dir.exists():
                    config_dir.mkdir(parents=True)

                if status == "success":
                    with open(config_file, 'w') as f:
                        json.dump({
                            'key': key,
                            'expire': expiry_date,
                            'machine_code': machine_code,
                            'remember': self.remember_checkbox.isChecked()
                        }, f)
                    expire_time = datetime.strptime(expiry_date, "%Y-%m-%d %H:%M:%S")
                    if expire_time > datetime.now():
                        self.is_verified = True
                        self.start_button.setEnabled(True)
                        self.log(f"登录成功！有效期至：{expiry_date}")
                        QMessageBox.information(self, '成功', f'{message}！有效期至：{expiry_date}')
                    else:
                        self.log("卡密已过期，请更换有效卡密")
                        QMessageBox.warning(self, '错误', '卡密已过期，请更换有效卡密')
                else:
                    self.log(f"验证失败: {message}")
                    QMessageBox.warning(self, '错误', message)
            else:
                error_msg = response.json().get('message', '未知错误')
                self.log(f"服务器返回错误: {error_msg}")
                QMessageBox.critical(self, '错误', f'服务器返回错误: {error_msg}')
        except requests.exceptions.RequestException as e:
            self.log(f"连接服务器失败: {str(e)}")
            QMessageBox.critical(self, '错误', f'连接服务器失败: {str(e)}')

    def start_automation(self):
        if not self.is_verified:
            QMessageBox.warning(self, "提示", "请先通过卡密验证！")
            return
        if self.thread and self.thread.is_alive():
            QMessageBox.information(self, "提示", "自动化已在运行中！")
            return

        input_mode = self.input_combo.currentText()
        try:
            if input_mode == "默认":
                input_controller = DefaultInputController()
                self.log("使用默认键鼠控制 (pynput & win32api)")
            else:
                input_controller = GhostInputController()
                self.log("使用幽灵键鼠控制 (gbild64.dll)")
        except Exception as e:
            error_msg = f"初始化键鼠控制失败: {str(e)}"
            print(error_msg)
            self.log(error_msg)
            QMessageBox.critical(self, "错误", error_msg)
            return

        self.navigator = SceneNavigator(input_controller=input_controller)
        self.fighter = MonsterFighterA(input_controller=input_controller)

        self.stop_event.clear()
        self.start_button.setEnabled(False)
        self.end_button.setEnabled(True)
        self.status_label.setText("状态: 运行中")
        self.log("自动化开始")

        mode = self.mode_combo.currentText()
        if mode == "深渊地图":
            self.thread = threading.Thread(target=self.run_shenyuan_map, daemon=True)
        elif mode == "妖气追踪":
            self.thread = threading.Thread(target=self.run_yaoqi_tracking, daemon=True)
        self.thread.start()

    def stop_automation(self):
        if not self.thread or not self.thread.is_alive():
            QMessageBox.information(self, "提示", "自动化未运行！")
            return

        self.stop_event.set()
        self.thread.join(timeout=2)
        if self.thread.is_alive():
            self.log("线程未正常结束，可能需要强制关闭程序")
        self.start_button.setEnabled(True)
        self.end_button.setEnabled(False)
        self.status_label.setText("状态: 已停止")
        self.log("自动化停止")
        cv2.destroyAllWindows()

    def run_shenyuan_map(self):
        game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
        game_window.moveTo(0, 0)
        self.navigator.utils.activate_window(game_window)
        time.sleep(1)

        self.total_roles = int(self.role_combo.currentText())
        self.current_role = 0

        with mss.mss() as sct:
            while not self.stop_event.is_set() and self.current_role < self.total_roles:
                try:
                    screenshot = sct.grab(region)
                    frame = np.array(screenshot)
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

                    in_town = self.navigator.move_to_shenyuan_map(frame, gray_frame)
                    zhongmo_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['zhongmochongbaizhe'], threshold=0.8)
                    self.log(f"检测到 zhongmochongbaizhe: {len(zhongmo_locations)} 个位置")
                    in_monster_map = bool(zhongmo_locations)

                    if in_monster_map:
                        self.log("检测到 zhongmochongbaizhe.png，进入刷怪模式")
                        yincangshangdian_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['yincangshangdian'])
                        if yincangshangdian_locations:
                            self.log("检测到 yincangshangdian.png，暂停刷怪操作")
                            if self.fighter.attacker.current_direction is not None:
                                self.navigator.utils.release_key(self.fighter.attacker.current_direction)
                                self.fighter.attacker.current_direction = None
                                self.log("已释放方向键，暂停移动")
                            self.navigator.utils.activate_window(game_window)
                            self.navigator.utils.click(373, 39, "left")
                            self.log("已点击隐藏商店按钮 (373, 39)")
                            time.sleep(1)
                            self.log("隐藏商店操作完成，继续刷怪")

                        frame, should_pickup = self.fighter.fight_monsters(frame, gray_frame)
                        if should_pickup:
                            self.current_role += 1
                            self.log(f"角色 {self.current_role}/{self.total_roles} 已刷完，开始切换角色")
                            self.switch_role(game_window, sct)
                    elif in_town:
                        self.log("在城镇，继续导航")
                    else:
                        self.log("未检测到明确场景，跳过刷怪逻辑")

                    self.frame_queue.put(frame)
                    time.sleep(0.033)
                except Exception as e:
                    self.log(f"运行中发生错误: {str(e)}")
                    import traceback
                    traceback.print_exc()
                    time.sleep(1)

    def switch_role(self, game_window, sct):
        time.sleep(3)
        screenshot = sct.grab(region)
        gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
        youxicaidan_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['youxicaidan'])
        self.log(f"检测到游戏菜单: {len(youxicaidan_locations)} 个位置")
        for yx1, yy1, yx2, yy2 in youxicaidan_locations:
            click_x = yx1 + (yx2 - yx1) // 2
            click_y = yy1 + (yy2 - yy1) // 2
            self.log(f"检测到 youxicaidan.png，点击坐标 ({click_x}, {click_y})")
            self.navigator.utils.activate_window(game_window)
            self.navigator.utils.click(click_x, click_y, "left")
            time.sleep(1)
            break
        else:
            self.log("未检测到 youxicaidan.png，切换可能失败")

        screenshot = sct.grab(region)
        gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
        xuanzejuese_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['xuanzejuese'])
        self.log(f"检测到选择角色按钮: {len(xuanzejuese_locations)} 个位置")
        for xx1, xy1, xx2, xy2 in xuanzejuese_locations:
            click_x = xx1 + (xx2 - xx1) // 2
            click_y = xy1 + (xy2 - xy1) // 2
            self.log(f"检测到 xuanzejuese.png，点击坐标 ({click_x}, {click_y})")
            self.navigator.utils.activate_window(game_window)
            self.navigator.utils.click(click_x, click_y, "left")
            time.sleep(1)
            break
        else:
            self.log("未检测到 xuanzejuese.png，切换可能失败")

        screenshot = sct.grab(region)
        gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
        xuanzejuese_jiemian_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['xuanzejuese_jiemian'])
        self.log(f"检测到选择角色界面: {len(xuanzejuese_jiemian_locations)} 个位置")
        if xuanzejuese_jiemian_locations:
            self.log("检测到 xuanzejuese_jiemian.png，切换角色")
            self.navigator.utils.press_key(39, random.uniform(0.1311, 0.1511))
            time.sleep(0.1)
            self.navigator.utils.press_key(32, random.uniform(0.1311, 0.1511))
            time.sleep(2)

            screenshot = sct.grab(region)
            gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
            sailiya_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['sailiya'])
            self.log(f"检测到塞利亚: {len(sailiya_locations)} 个位置")
            if sailiya_locations:
                self.log("检测到 sailiya.png，角色切换成功，重置状态")
                self.navigator.clicked_youxicaidan = False
                self.navigator.clicked_shijieditu = False
                self.fighter.qianjin_reached = False
                self.fighter.boss_dead = False
                self.fighter.has_applied_buff = False  # 重置 buff 状态
                self.fighter.reset_speed_detection()  # 重置速度检测状态
            else:
                self.log("未检测到 sailiya.png，切换可能失败")
        else:
            self.log("未检测到 xuanzejuese_jiemian.png，切换失败")

    def run_yaoqi_tracking(self):
        """运行妖气追踪模式"""
        self.log("开始妖气追踪模式")
        
        try:
            # 使用scene_navigation中的导航系统
            from scene_navigation import navigate_to_map, get_game_window
            from ultralytics import YOLO
            import cv2
            import os
            
            # 定义resource_path函数
            def resource_path(relative_path):
                if hasattr(sys, '_MEIPASS'):
                    return os.path.join(sys._MEIPASS, relative_path)
                return os.path.join(os.path.abspath("."), relative_path)
            
            # 初始化YOLO模型
            model_path = resource_path('models/best.pt')
            model = YOLO(model_path)
            self.log("YOLO模型加载成功")
            
            # 获取游戏窗口
            game_window = get_game_window()
            if not game_window:
                self.log("未找到游戏窗口，退出妖气追踪模式")
                return
            
            self.log(f"找到游戏窗口: {game_window.title}")
            
            # 导航到妖气追踪地图
            self.log("开始导航到妖气追踪地图...")
            navigation_result = navigate_to_map(game_window, model, "yaoqi_tracking")
            
            if navigation_result:
                self.log("成功进入妖气追踪地图")
                
                # 重新加载地图识别所需的模板
                
                templates = {}
                template_files = {
                    'yaoqizhuizong': 'image/yaoqizhuizong.png',
                    'ditu1': 'image/ditu1.png', 'ditu2': 'image/ditu2.png',
                    'ditu3': 'image/ditu3.png', 'ditu4': 'image/ditu4.png',
                    'ditu5': 'image/ditu5.png', 'ditu7': 'image/ditu7.png',
                    'ditu9': 'image/ditu9.png', 'ditu11': 'image/ditu11.png',
                    'ditu12': 'image/ditu12.png', 'fanpai': 'image/fanpai.png',
                }
                
                for name, path in template_files.items():
                    try:
                        template_path = resource_path(path)
                        if os.path.exists(template_path):
                            template = cv2.imread(template_path, 0)
                            if template is not None:
                                templates[name] = template
                                self.log(f"地图模板 {name} 加载成功")
                            else:
                                self.log(f"地图模板 {name} 加载失败")
                        else:
                            self.log(f"地图模板文件 {name} 不存在")
                    except Exception as e:
                        self.log(f"加载地图模板 {name} 时出错: {e}")
                
                # 启动完整的妖气追踪地图识别和处理循环
                self.log("启动妖气追踪地图识别循环...")
                try:
                    from scene_navigation import detect_current_map, process_yaoqi_map_logic
                    
                    # 创建战斗实例
                    input_mode = self.input_combo.currentText()
                    if input_mode == "默认":
                        input_controller = DefaultInputController()
                    else:
                        input_controller = GhostInputController()
                    
                    fighter = MonsterFighterA(input_controller=input_controller)
                    
                    # 开始妖气追踪主循环
                    with mss.mss() as sct:
                        region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                        
                        while not self.stop_event.is_set():
                            try:
                                # 检测当前地图，返回地图名称和当前帧
                                current_map, current_frame = detect_current_map(game_window, templates)
                                
                                if current_map and current_map.startswith('ditu'):
                                    self.log(f"检测到地图 {current_map}，开始专注刷图模式")
                                    
                                    # 进入专注刷图模式，直到检测到fanpai或完成拾取继续挑战
                                    farming_result = self.run_map_farming_mode(game_window, current_map, templates, fighter, sct, region, current_frame)
                                    
                                    # 如果farming_result返回False，说明无法继续挑战，退出循环
                                    if farming_result == False:
                                        self.log("无法继续挑战，退出妖气追踪")
                                        break
                                    
                                    # 如果返回True，说明继续挑战成功，继续主循环等待检测新地图
                                    self.log("继续挑战成功，等待检测新地图...")
                                    
                                else:
                                    # 等待棄地图检测到有效地图
                                    self.log("等待检测地图...")
                                    time.sleep(1)
                                
                            except Exception as e:
                                self.log(f"妖气追踪循环中发生错误: {str(e)}")
                                time.sleep(1)
                                
                except Exception as e:
                    self.log(f"启动妖气追踪循环失败: {str(e)}")
                    # 如果启动失败，回退到简单战斗模式
                    fighter = MonsterFighterA(input_controller=input_controller)
                    with mss.mss() as sct:
                        region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                        
                        while not self.stop_event.is_set():
                            try:
                                screenshot = sct.grab(region)
                                frame = np.array(screenshot)
                                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                                gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                                
                                frame, should_exit = fighter.fight_monsters(frame, gray_frame)
                                if should_exit:
                                    self.log("妖气追踪战斗结束")
                                    break
                                
                                self.frame_queue.put(frame)
                                time.sleep(0.033)
                                
                            except Exception as e:
                                self.log(f"妖气追踪战斗中发生错误: {str(e)}")
                                time.sleep(1)
            else:
                self.log("导航到妖气追踪地图失败")
                
        except Exception as e:
            self.log(f"妖气追踪模式发生错误: {str(e)}")
            import traceback
            traceback.print_exc()

    def run_map_farming_mode(self, game_window, current_map, templates, fighter, sct, region, frame=None):
        """专注刷图模式，直到检测到fanpai，集成小地图检测"""
        from scene_navigation import process_yaoqi_map_logic, detect_objects_template
        
        self.log(f"开始专注刷图 {current_map}")
        
        # 首次进行速度检测和地图处理，传入当前帧
        result = process_yaoqi_map_logic(game_window, current_map, templates, frame)
        if not result or result == False:
            self.log("初始地图处理失败")
            return True  # 返回True继续尝试
        elif result == 'fanpai_detected':
            self.log("初始化时检测到fanpai，直接处理")
            completion_result = self.handle_fanpai_completion(game_window, templates, sct, region)
            return completion_result
        
        self.log(f"地图 {current_map} 初始化完成，开始专注刷图循环...")
        
        # 专注刷图循环，直到检测到fanpai
        map_farming_cycles = 0
        while not self.stop_event.is_set():
            try:
                map_farming_cycles += 1
                
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
                
                # 检测fanpai
                detected = detect_objects_template(frame_bgr, templates)
                
                if 'fanpai' in detected:
                    self.log(f"检测到fanpai！地图 {current_map} 完成，共执行了 {map_farming_cycles} 个刷图循环")
                    completion_result = self.handle_fanpai_completion(game_window, templates, sct, region)
                    return completion_result  # 返回拾取和继续挑战的结果
                else:
                    # 每5个循环输出一次进度，避免日志过多
                    if map_farming_cycles % 5 == 0:
                        self.log(f"刷图循环 {map_farming_cycles}: 继续战斗和移动，等待fanpai出现")
                    
                    # 直接使用fighter进行战斗
                    frame_result, combat_result = fighter.fight_monsters(frame_bgr, cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY))
                    
                    # 更新帧队列用于显示
                    self.frame_queue.put(frame_result)
                    
                    # 每20个循环检查一次是否需要重新执行地图逻辑（如角色卡住等）
                    if map_farming_cycles % 20 == 0:
                        self.log(f"第 {map_farming_cycles} 循环，重新检查地图状态避免卡住")
                        try:
                            logic_result = process_yaoqi_map_logic(game_window, current_map, templates, frame_bgr)
                            if logic_result == 'fanpai_detected':
                                self.log(f"在第 {map_farming_cycles} 循环中检测到fanpai")
                                completion_result = self.handle_fanpai_completion(game_window, templates, sct, region)
                                return completion_result
                        except Exception as logic_error:
                            self.log(f"地图逻辑检查失败: {logic_error}")
                    
                    # 检查是否还在正确的地图
                    if map_farming_cycles % 30 == 0:
                        from scene_navigation import detect_current_map
                        detected_map, _ = detect_current_map(game_window, templates)
                        if detected_map != current_map:
                            self.log(f"检测到地图变化: {current_map} -> {detected_map}，可能已切换地图")
                            if detected_map and detected_map.startswith('ditu'):
                                self.log(f"切换到新地图 {detected_map}，更新当前地图")
                                current_map = detected_map
                
                # 刷图间隔
                time.sleep(0.5)
                
            except Exception as e:
                self.log(f"专注刷图模式中发生错误: {str(e)}")
                time.sleep(1)
        
        # 如果循环退出但没有检测到fanpai，返回True继续
        return True

    def handle_fanpai_completion(self, game_window, templates, sct, region):
        """处理fanpai完成后的拾取和继续挑战逻辑"""
        from scene_navigation import detect_objects_template
        import os
        
        # 定义resource_path函数
        def resource_path(relative_path):
            if hasattr(sys, '_MEIPASS'):
                return os.path.join(sys._MEIPASS, relative_path)
            return os.path.join(os.path.abspath("."), relative_path)
        
        # 1. 按下ESC键退出翻牌
        self.log("按下ESC键退出翻牌")
        input_mode = self.input_combo.currentText()
        if input_mode == "默认":
            input_controller = DefaultInputController()
        else:
            input_controller = GhostInputController()
        
        input_controller.press_key(27, 0.1)  # ESC键
        time.sleep(1)
        
        # 2. 按下V键进行拾取
        self.log("按下V键聚集掉落物品")
        input_controller.press_key(86, 0.1)  # V键
        time.sleep(0.5)
        
        # 3. 连续按下X键进行拾取，持续3秒
        self.log("连续按下X键拾取物品，持续3秒")
        start_time = time.time()
        while time.time() - start_time < 3:
            input_controller.press_key(88, 0.1)  # X键
            time.sleep(0.1)
        
        # 4. 检测shifoujixu并判断是否继续挑战
        self.log("检测是否可以继续挑战...")
        time.sleep(1)
        
        for i in range(10):  # 检测10次，每次间隔0.5秒
            try:
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                gray_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                
                detected = detect_objects_template(frame_bgr, templates)
                
                if 'shifoujixu' in detected:
                    self.log("检测到shifoujixu，检查继续挑战按钮状态")
                    
                    # 检查按钮是否可用（类似zhongmochongbaizhe的逻辑）
                    retry_template = cv2.imread(resource_path('image/retry_button.png'), 0)
                    if retry_template is not None:
                        result = cv2.matchTemplate(gray_frame, retry_template, cv2.TM_CCOEFF_NORMED)
                        locations = np.where(result >= 0.8)
                        
                        if len(locations[0]) > 0:
                            # 检查按钮颜色是否可用
                            y, x = locations[0][0], locations[1][0]
                            h, w = retry_template.shape
                            
                            # 提取按钮区域检查颜色
                            padding = 5
                            roi = frame_bgr[y + padding:y + h - padding, x + padding:x + w - padding]
                            if roi.size > 0:
                                # 简单的颜色检查（非灰色表示可用）
                                mean_color = np.mean(roi, axis=(0, 1))
                                b, g, r = mean_color
                                color_diff = max(abs(r - g), abs(g - b), abs(b - r))
                                
                                if color_diff > 10:  # 非灰色，可用
                                    self.log("继续挑战按钮可用，按下F10继续挑战")
                                    input_controller.press_key(121, 0.1)  # F10键
                                    time.sleep(2)
                                    return True  # 继续挑战成功，返回True
                                else:
                                    self.log("继续挑战按钮为灰色，无法继续")
                                    return False  # 无法继续，返回False
                    break
                
                time.sleep(0.5)
            except Exception as e:
                self.log(f"检测shifoujixu时发生错误: {str(e)}")
                time.sleep(0.5)
        
        self.log("未检测到shifoujixu或无法继续挑战")
        return False  # 默认返回False，表示无法继续

    def update_frame(self):
        try:
            if not self.frame_queue.empty():
                frame = self.frame_queue.get_nowait()
                # cv2.imshow('Game Automation', frame)  # 已禁用，使用实时检测窗口代替
                if cv2.waitKey(1) == 27:
                    self.stop_automation()
        except queue.Empty:
            pass
        except Exception as e:
            print(f"更新帧时出错: {e}")

def main():
    try:
        print("开始初始化应用程序...")
        app = QApplication(sys.argv)
        print("QApplication 初始化成功")
        
        print("开始初始化主窗口...")
        main_window = GameAutomationWindow()
        print("主窗口初始化成功")
        
        print("显示主窗口...")
        main_window.show()
        print("应用程序启动完成")
        
        sys.exit(app.exec_())
    except Exception as e:
        print(f"应用程序启动失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()