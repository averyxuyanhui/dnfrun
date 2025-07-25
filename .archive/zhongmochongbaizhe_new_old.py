"""
zhongmochongbaizhe_new.py - 深渊地图自动化模块
完全参考main_run_backup.py的SceneNavigator, MonsterAttack, MonsterFighterA实现
"""

import sys
import os
import time
import cv2
import numpy as np
import mss
import pygetwindow as gw
import random
import math
import re
import win32gui
import win32con
import win32api
import easyocr
from ultralytics import YOLO
from input_controller import DefaultInputController, KeyMapper
from yaoqi_attack import YaoqiAttacker


def resource_path(relative_path):
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


# 时间变量（参考备份文件）
random1_time = random.uniform(0.0311, 0.0511)
random2_time = random.uniform(0.1011, 0.1511)
random3_time = random.uniform(0.2011, 0.3011)
random4_time = random.uniform(0.4011, 0.6011)
random5_time = random.uniform(0.5011, 0.7011)
random6_time = random.uniform(0.6011, 0.8011)


class Utils:
    """工具类（参考备份文件）"""
    def __init__(self, input_controller=None):
        self.input_controller = input_controller or DefaultInputController()

    def activate_window(self, game_window):
        try:
            win32gui.ShowWindow(game_window._hWnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(game_window._hWnd)
            win32gui.SetActiveWindow(game_window._hWnd)
            time.sleep(0.5)
        except Exception as e:
            print(f"激活窗口失败: {e}")

    def click(self, x, y, button="left"):
        self.input_controller.click(x, y, button)

    def press_key(self, key_code, duration):
        self.input_controller.press_key(key_code, duration)

    def release_key(self, key_code):
        self.input_controller.release_key(key_code)

    def detect_template(self, gray_frame, template, threshold=0.8):
        """模板检测（参考备份文件的实现）"""
        if template is None:
            return []
        
        try:
            result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
            locations = np.where(result >= threshold)
            
            matches = []
            for pt in zip(*locations[::-1]):
                x, y = pt
                h, w = template.shape
                matches.append((x, y, x + w, y + h))
            
            return matches
        except Exception as e:
            print(f"模板检测时发生错误: {e}")
            return []


class SceneNavigator:
    """场景导航器（完全参考main_run_backup.py）"""
    def __init__(self, game_title="地下城与勇士：创新世纪", input_controller=None):
        self.game_title = game_title
        self.utils = Utils(input_controller)
        self.templates = {
            'sailiya': cv2.imread(resource_path('image/sailiya.png'), 0),
            'youxicaidan': cv2.imread(resource_path('image/youxicaidan.png'), 0),
            'shijieditu': cv2.imread(resource_path('image/shijieditu.png'), 0),
            'yincangshangdian': cv2.imread(resource_path('image/yincangshangdian.png'), 0),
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
        
        # 初始化状态变量
        self.last_right_press_time = 0
        self.right_key_duration = 5
        self.right_key_active = False
        self.last_shenyuan_click_time = 0
        self.shenyuan_click_cooldown = 3
        self.in_town = True
        self.clicked_youxicaidan = False
        self.clicked_shijieditu = False

    def move_to_shenyuan_map(self, frame, gray_frame):
        """移动到深渊地图（完全参考备份文件的实现）"""
        game_window = gw.getWindowsWithTitle(self.game_title)[0]
        current_time = time.time()
        town_detected = False

        # 检测塞利亚房间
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

        # 点击世界地图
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

        # 检测深渊图标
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

        # 检测跌宕群岛门口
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

        # 检测深渊选择界面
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


class ZhongmochongbaizheAutomator:
    """深渊地图自动化器（参考备份文件）"""
    
    def __init__(self, input_controller=None):
        self.game_title = "地下城与勇士：创新世纪"
        self.input_controller = input_controller or DefaultInputController()
        self.navigator = SceneNavigator(input_controller=self.input_controller)
        self.fighter = MonsterFighterA(input_controller=self.input_controller)
        self.stop_event = None
        self.log = print
        print("ZhongmochongbaizheAutomator初始化完成")
        
    def get_game_window(self):
        """获取游戏窗口"""
        try:
            windows = gw.getWindowsWithTitle(self.game_title)
            if not windows:
                raise ValueError(f"未找到标题为 '{self.game_title}' 的窗口")
            return windows[0]
        except Exception as e:
            print(f"获取游戏窗口失败: {e}")
            return None
    
    def run_automation(self, stop_event, log_callback=None):
        """运行深渊地图自动化（参考备份文件的run_shenyuan_map）"""
        self.stop_event = stop_event
        self.log = log_callback if log_callback else print
        
        self.log("开始深渊地图自动化")
        
        # 获取游戏窗口
        game_window = self.get_game_window()
        if not game_window:
            self.log("无法获取游戏窗口，停止自动化")
            return
        
        # 移动窗口到 (0,0)
        game_window.moveTo(0, 0)
        self.navigator.utils.activate_window(game_window)
        time.sleep(1)
        
        self.log("开始导航和刷图循环")
        
        # 主循环（参考备份文件）
        with mss.mss() as sct:
            region = {
                'left': game_window.left,
                'top': game_window.top,
                'width': game_window.width,
                'height': game_window.height
            }
            
            while not self.stop_event.is_set():
                try:
                    screenshot = sct.grab(region)
                    frame = np.array(screenshot)
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

                    # 导航到深渊地图
                    in_town = self.navigator.move_to_shenyuan_map(frame, gray_frame)
                    
                    # 检测是否在zhongmochongbaizhe地图
                    zhongmo_locations = self.navigator.utils.detect_template(
                        gray_frame, self.navigator.templates['zhongmochongbaizhe'], threshold=0.8
                    )
                    self.log(f"检测到 zhongmochongbaizhe: {len(zhongmo_locations)} 个位置")
                    in_monster_map = bool(zhongmo_locations)

                    if in_monster_map:
                        self.log("检测到 zhongmochongbaizhe.png，进入刷怪模式")
                        
                        # 检测隐藏商店
                        yincangshangdian_locations = self.navigator.utils.detect_template(
                            gray_frame, self.navigator.templates['yincangshangdian']
                        )
                        if yincangshangdian_locations:
                            self.log("检测到 yincangshangdian.png，暂停刷怪操作")
                            self.navigator.utils.activate_window(game_window)
                            self.navigator.utils.click(373, 39, "left")
                        else:
                            # 执行战斗逻辑
                            if self.fighter:
                                try:
                                    processed_frame, should_pickup = self.fighter.fight_monsters(frame, gray_frame)
                                    if should_pickup:
                                        self.log("拾取完成，角色刷图结束")
                                        break
                                except Exception as e:
                                    self.log(f"战斗过程中发生错误: {e}")
                            else:
                                self.log("战斗系统未初始化")
                    
                    time.sleep(0.1)  # 控制帧率
                    
                except Exception as e:
                    self.log(f"主循环中发生错误: {e}")
                    time.sleep(1)
        
        self.log("深渊地图自动化结束")


# 原来的简化MonsterAttack类已被YaoqiAttacker替换，提供更复杂的打怪系统


class MonsterFighterA:
    """怪物战斗类（完全参考备份文件）"""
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
        
        # 检查模板加载
        for name, data in self.monsters.items():
            if 'template' in data:
                if data['template'] is None:
                    print(f"加载失败: {name} (路径: image/{name}.png)")
                else:
                    height, width = data['template'].shape
                    print(f"模板加载成功: {name}, 尺寸: {width}x{height}")
        
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
        self.boss_skill = 'y'
        self.qianjin_reached = False
        self.boss_dead = False
        self.shifoujixu_detected_time = None
        
        # 初始化YaoqiAttacker（使用妖气追踪的复杂打怪系统）
        print("正在初始化YaoqiAttacker...")
        self.attacker = YaoqiAttacker(
            input_controller=self.utils.input_controller,
            yolo_model_path=resource_path('models/best.pt')
        )
        print("YaoqiAttacker初始化完成")
        
        self.last_display_time = 0
        self.has_applied_buff = False  # buff状态变量
        
        # 速度识别相关
        self.speed = None
        self.speed_detected = False
        self.character_switched = False
        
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
        self.has_applied_buff = False
        print("角色切换，重置速度检测状态")

    def capture_speed_panel_region(self, game_window):
        """截取速度面板区域"""
        try:
            # 尝试多个可能的速度面板位置
            positions = [
                {"x_offset": 330, "y_offset": 465, "width": 46, "height": 14},
                {"x_offset": 320, "y_offset": 460, "width": 80, "height": 25},
                {"x_offset": 340, "y_offset": 470, "width": 60, "height": 20},
            ]
            
            print(f"游戏窗口信息: 位置({game_window.left}, {game_window.top}), 尺寸({game_window.width}x{game_window.height})")
            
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
                
                if frame_bgr.size == 0:
                    print("警告: 截取的图像为空")
                    return None
                
                gray_check = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                mean_brightness = np.mean(gray_check)
                print(f"截取图像平均亮度: {mean_brightness:.2f}")
                
                if mean_brightness < 10:
                    print("警告: 图像过暗，可能角色面板未打开或坐标不正确")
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
            
            try:
                self.utils.activate_window(game_window)
                print("游戏窗口已激活")
            except Exception as e:
                print(f"激活游戏窗口失败: {e}")
            
            print("尝试打开角色面板（按M键）...")
            self.utils.press_key(77, 0.1)  # M键，键码77
            time.sleep(0.8)
            
            speed_panel_image = self.capture_speed_panel_region(game_window)
            if speed_panel_image is not None:
                print(f"成功截取速度面板，图像尺寸: {speed_panel_image.shape}")
                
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
                    self.attacker.speed = self.speed
                    self.attacker.speed_detected = self.speed_detected
                    print(f"检测到角色移动速度：{self.speed:.2f}%")
                    
                    print("关闭角色面板...")
                    self.utils.press_key(77, 0.1)
                    return self.speed
                else:
                    print("未能提取到有效速度数值")
            else:
                print("无法截取速度面板图像")
            
            print("速度识别失败，关闭可能打开的面板...")
            self.utils.press_key(77, 0.1)
                
        else:
            print(f"已缓存移速: {self.speed:.2f}%，跳过速度检测")
        
        return self.speed

    def apply_buff(self):
        """施加buff：按下Ctrl键"""
        print("施加 buff：按下 Ctrl 键")
        self.utils.press_key(17, random.uniform(0.1311, 0.1511))  # Ctrl键（键码17）
        print("Buff 施加完成")
        self.has_applied_buff = True
        
        if not self.speed_detected:
            print("开始进行速度识别...")
            try:
                game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
                print(f"找到游戏窗口: {game_window.title}")
                
                time.sleep(0.5)
                
                detected_speed = self.detect_speed(game_window)
                if detected_speed:
                    print(f"✓ Buff后速度识别成功：{detected_speed:.2f}%")
                else:
                    print("✗ Buff后速度识别失败，将使用默认速度100%")
            except Exception as e:
                print(f"✗ Buff后速度识别出错: {e}")
        else:
            print(f"速度已检测过：{self.speed:.2f}%，跳过重复检测")

    def run_to_qianjin(self, frame, x1, y1, x2, y2):
        """移动到前进点"""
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

        print(f"检测到 qianjin，开始奔向固定坐标 (1060, 369)，方向: {'right' if direction == 39 else 'left'}")
        # 直接使用utils进行移动，不依赖attacker
        self.utils.press_key(direction, 1.0)  # 移动1秒
        print(f"移动到固定点 ({target_x}, {target_y})")
        self.qianjin_reached = True
        print("到达固定坐标或检测到小怪/Boss，停止奔跑")

    def attack_monster(self, frame, x1, y1, x2, y2):
        """攻击小怪 - 使用妖气追踪的复杂打怪系统"""
        try:
            # 同步速度信息到攻击器
            self.attacker.speed = self.speed if self.speed else 100
            self.attacker.speed_detected = self.speed_detected
            
            # 计算怪物中心位置
            monster_x = x1 + (x2 - x1) // 2
            monster_y = y1 + (y2 - y1) // 2
            
            print(f"🎯 使用妖气追踪打怪系统攻击小怪，位置: ({monster_x}, {monster_y})")
            
            # 使用YaoqiAttacker的复杂攻击系统
            attack_result = self.attacker.attack_monster(frame, monster_x, monster_y, is_boss=False)
            
            print(f"⚔️ 小怪攻击完成，结果: {attack_result}")
            
        except Exception as e:
            print(f"攻击小怪时发生错误: {e}")

    def attack_boss(self, frame, x1, y1, x2, y2):
        """攻击Boss - 使用妖气追踪的复杂打怪系统"""
        try:
            # 同步速度信息到攻击器
            self.attacker.speed = self.speed if self.speed else 100
            self.attacker.speed_detected = self.speed_detected
            
            # 计算Boss中心位置
            boss_x = x1 + (x2 - x1) // 2
            boss_y = y1 + (y2 - y1) // 2
            
            print(f"🎯 使用妖气追踪打怪系统攻击Boss，位置: ({boss_x}, {boss_y})")
            
            # 使用YaoqiAttacker的复杂攻击系统
            attack_result = self.attacker.attack_monster(frame, boss_x, boss_y, is_boss=True)
            
            print(f"⚔️ Boss攻击完成，结果: {attack_result}")
            
        except Exception as e:
            print(f"攻击Boss时发生错误: {e}")

    def is_gray(self, roi):
        """检查按钮是否为灰色"""
        mean_color = np.mean(roi, axis=(0, 1))
        b, g, r = mean_color
        color_diff = max(abs(r - g), abs(g - b), abs(b - r))
        roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mean_hsv = np.mean(roi_hsv, axis=(0, 1))
        saturation = mean_hsv[1]
        print(f"按钮颜色 - RGB: [{b:.1f}, {g:.1f}, {r:.1f}], 差异: {color_diff:.1f}, 饱和度: {saturation:.1f}")
        return color_diff < 10 and saturation < 100

    def pickup_boss_drops(self, frame, x1, y1, x2, y2):
        """拾取Boss掉落物品"""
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

        # 检查再次挑战按钮状态
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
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
        """处理帧，检测怪物"""
        start_time = time.time()
        detected_monsters = []
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # YOLO检测
        if self.attacker.yolo_model is not None:
            results = self.attacker.yolo_model.predict(frame_rgb)
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls)
                    if cls_id in result.names:
                        cls_name = result.names[cls_id]
                        if cls_name == 'cheng_hao':
                            cls_name = 'chenghao'  # 统一为chenghao
                        
                        if cls_name in ['monster', 'boss', 'chenghao']:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            detected_monsters.append((cls_name, x1, y1, x2, y2))
                    else:
                        print(f"未知类别ID: {cls_id}，跳过此检测")

        # 模板检测
        for monster_name, monster_data in self.monsters.items():
            if 'template' in monster_data and monster_data['template'] is not None:
                locations = self.utils.detect_template(gray_frame, monster_data['template'], threshold=0.8)
                print(f"检测 {monster_name}，找到 {len(locations)} 个匹配，位置: {locations}")
                for x1, y1, x2, y2 in locations:
                    detected_monsters.append((monster_name, x1, y1, x2, y2))

        print(f"Process frame time: {time.time() - start_time:.3f} seconds")
        return detected_monsters

    def fight_monsters(self, frame, gray_frame):
        """主要的战斗循环方法"""
        start_time = time.time()
        detected_monsters = self.process_frame(frame, gray_frame)
        should_pickup = False
        in_zhongmochongbaizhe = False

        print(f"检测到的所有怪物: {detected_monsters}")

        # 检查是否在zhongmochongbaizhe地图中
        in_zhongmochongbaizhe = any(
            monster_name == 'zhongmochongbaizhe' for monster_name, _, _, _, _ in detected_monsters)
        
        if not in_zhongmochongbaizhe:
            print("未检测到 zhongmochongbaizhe 地图，跳过怪物检测")
            return frame, False
        else:
            print("检测到 zhongmochongbaizhe 地图，继续处理怪物逻辑")
            if not self.has_applied_buff:
                self.apply_buff()

        # 优先处理shifoujixu（Boss死亡拾取）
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
                    return frame, should_pickup
                break

        # 如果有shifoujixu则不处理其他怪物
        if shifoujixu_detected:
            return frame, False

        # 处理其他怪物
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


if __name__ == "__main__":
    # 测试代码
    automator = ZhongmochongbaizheAutomator()
    
    import threading
    stop_event = threading.Event()
    
    try:
        automator.run_automation(stop_event)
    except KeyboardInterrupt:
        print("用户中断")
        stop_event.set()