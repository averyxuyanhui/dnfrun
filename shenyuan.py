"""
shenyuan.py - 深渊地图完整模块（zhongmochongbaizhe）
整合了深渊地图导航和跑图逻辑，包含完整的自动化功能：
- EasyOCR速度检测系统
- buff应用逻辑（Ctrl键 + 速度检测）
- 完整的YOLO怪物检测和攻击系统
- boss掉落拾取和重试按钮检测
- 角色切换逻辑（F10重试，F12切换角色）
- 智能8方向移动系统
- 优先级处理（shifoujixu > qianjin > monster/boss）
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
from input_controllers import create_input_controller
from advanced_movement import AdvancedMovementController
 

def resource_path(relative_path):
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


# 时间变量
random1_time = random.uniform(0.0311, 0.0511)
random2_time = random.uniform(0.1011, 0.1511)
random3_time = random.uniform(0.2011, 0.3011)
random4_time = random.uniform(0.4011, 0.6011)
random5_time = random.uniform(0.5011, 0.7011)
random6_time = random.uniform(0.6011, 0.8011)


class Utils:
    """工具类"""
    def __init__(self, input_controller=None):
        self.input_controller = input_controller or create_input_controller("默认")

    def activate_window(self, game_window):
        try:
            # 🔥 检查是否需要激活窗口（避免频繁激活）
            current_window = win32gui.GetForegroundWindow()
            if current_window == game_window._hWnd:
                return  # 窗口已经是焦点，跳过激活
                
            win32gui.ShowWindow(game_window._hWnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(game_window._hWnd)
            win32gui.SetActiveWindow(game_window._hWnd)
            time.sleep(0.05)  # 🔥 减少等待时间从0.5s到0.05s
        except Exception as e:
            print(f"激活窗口失败: {e}")

    def press_key(self, key, duration=0.1):
        """按键方法"""
        self.input_controller.press_key(key, duration)

    def click(self, x, y, button="left"):
        """点击方法"""
        self.input_controller.click(x, y, button)
    
    def release_key(self, key):
        """释放按键方法"""
        if hasattr(self.input_controller, 'release_key'):
            self.input_controller.release_key(key)
        else:
            # 如果没有release_key方法，就不做任何操作
            pass

    def detect_template(self, gray_frame, template, threshold=0.7):
        """模板匹配检测"""
        if template is None:
            return []
        
        result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)
        
        matches = []
        for pt in zip(*locations[::-1]):
            x1, y1 = pt
            x2, y2 = x1 + template.shape[1], y1 + template.shape[0]
            matches.append((x1, y1, x2, y2))
        
        return matches


class SceneNavigator:
    """场景导航器"""
    def __init__(self, input_controller=None):
        self.game_title = "地下城与勇士：创新世纪"
        self.utils = Utils(input_controller)
        self.templates = {
            'sailiya': cv2.imread(resource_path('image/sailiya.png'), 0),
            'shenyuan': cv2.imread(resource_path('image/shenyuan.png'), 0),
            'diedangqundao_menkou': cv2.imread(resource_path('image/diedangqundao_menkou.png'), 0),
            'shenyuan_xuanze': cv2.imread(resource_path('image/shenyuan_xuanze.png'), 0),
            'zhongmochongbaizhe': cv2.imread(resource_path('image/zhongmochongbaizhe.png'), 0),
            'youxicaidan': cv2.imread(resource_path('image/youxicaidan.png'), 0),
            'shijieditu': cv2.imread(resource_path('image/shijieditu.png'), 0),
            'yincangshangdian': cv2.imread(resource_path('image/yincangshangdian.png'), 0),
            'xuanzejuese': cv2.imread(resource_path('image/xuanzejuese.png'), 0),
            'xuanzejuese_jiemian': cv2.imread(resource_path('image/xuanzejuese_jiemian.png'), 0),
            'yaoqizhuizongxuanze': cv2.imread(resource_path('image/yaoqizhuizongxuanze.png'), 0),
            'yaoqizhuizongpindao': cv2.imread(resource_path('image/yaoqizhuizongpindao.png'), 0),
            'shenmishangdian': cv2.imread(resource_path('image/shenmishangdian.png'), 0),
        }
        
        for key, template in self.templates.items():
            if template is None:
                print(f"模板加载失败: {key}")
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
        """移动到深渊地图"""
        game_window = gw.getWindowsWithTitle(self.game_title)[0]
        current_time = time.time()
        town_detected = False

        # 菜单导航逻辑 - 基于塞利亚房间检测
        if not self.clicked_youxicaidan:
            sailiya_locations = self.utils.detect_template(gray_frame, self.templates['sailiya'])
            if sailiya_locations:
                print(f"检测到塞利亚房间: {len(sailiya_locations)} 个位置，开始检测游戏菜单")
                
                youxicaidan_locations = self.utils.detect_template(gray_frame, self.templates['youxicaidan'])
                print(f"检测到游戏菜单: {len(youxicaidan_locations)} 个位置")
                
                for yx1, yy1, yx2, yy2 in youxicaidan_locations:
                    cv2.rectangle(frame, (yx1, yy1), (yx2, yy2), (255, 255, 0), 2)
                    cv2.putText(frame, f"游戏菜单: ({yx1},{yy1})", (yx1, yy1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 2)
                    click_x = yx1 + (yx2 - yx1) // 2
                    click_y = yy1 + (yy2 - yy1) // 2
                    print(f"在塞利亚房间中检测到 youxicaidan.png，点击坐标 ({click_x}, {click_y})")
                    self.utils.activate_window(game_window)
                    self.utils.click(click_x, click_y, "left")
                    self.clicked_youxicaidan = True
                    time.sleep(1)
                    break
                
        elif self.clicked_youxicaidan and not self.clicked_shijieditu:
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

        # 检测塞利亚房间 - 仅用于可视化标注
        sailiya_locations = self.utils.detect_template(gray_frame, self.templates['sailiya'])
        print(f"检测到塞利亚房间: {len(sailiya_locations)} 个位置")
        
        for x1, y1, x2, y2 in sailiya_locations:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, f"塞丽亚: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            town_detected = True

        # 检测深渊入口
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
                time.sleep(1)
                town_detected = True

        # 检测跌宕群岛门口
        diedang_locations = self.utils.detect_template(gray_frame, self.templates['diedangqundao_menkou'])
        print(f"检测到跌宕群岛门口: {len(diedang_locations)} 个位置")
        
        for x1, y1, x2, y2 in diedang_locations:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
            cv2.putText(frame, f"跌宕群岛门口: ({x1},{y1})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
            print("已经移动到跌宕群岛门口")
            self.utils.activate_window(game_window)
            time.sleep(1)
            
            # 在右击前先按下右方向键0.5秒
            print("按下右方向键0.5秒调整位置")
            if hasattr(self.utils, 'press_key'):
                self.utils.press_key(39, 0.5)  # 39是右方向键
            time.sleep(0.1)  # 短暂等待
            
            self.utils.click(45, 315, "right")
            print("右键点击跌宕群岛门口")
            town_detected = True

        # 检测深渊选择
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


class MonsterFighterA:
    """怪物战斗类 - 使用advanced_movement移动系统"""
    def __init__(self, input_controller, yolo_model=None):
        """初始化MonsterFighterA"""
        self.utils = Utils(input_controller)
        self.game_title = "地下城与勇士：创新世纪"
        self.yolo_model = yolo_model
        
        # 初始化advanced_movement系统
        self.movement_controller = AdvancedMovementController(input_controller)
        
        # 觉醒技能状态管理
        self.awakening_used = False  # 觉醒技能是否已使用
        self.boss_room_entered = False  # 是否进入boss房间
        
        # 模板加载
        self.monsters = {
            'monster': {'action': self.attack_monster_advanced, 'type': 'monster'},
            'boss': {'action': self.attack_boss_advanced, 'type': 'boss'},
            'qianjin': {'template': cv2.imread(resource_path('image/qianjin.png'), 0), 'action': self.run_to_qianjin, 'type': 'qianjin'},
            'chenghao': {'action': None, 'type': 'player'},
            'shifoujixu': {'template': cv2.imread(resource_path('image/shifoujixu.png'), 0), 'action': self.pickup_boss_drops, 'type': 'pickup'},
            'zhongmochongbaizhe': {'template': cv2.imread(resource_path('image/zhongmochongbaizhe.png'), 0), 'type': 'map'},
            'shenmishangdian': {'template': cv2.imread(resource_path('image/shenmishangdian.png'), 0), 'action': self.close_shenmishangdian, 'type': 'ui'}
        }



        # 检查模板加载
        for name, data in self.monsters.items():
            if 'template' in data:
                if data['template'] is None:
                    print(f"加载失败: {name}")
                else:
                    # 处理可能的彩色图像，获取尺寸信息
                    if len(data['template'].shape) == 2:
                        height, width = data['template'].shape
                    else:
                        height, width, channels = data['template'].shape
                    print(f"模板加载成功: {name}, 尺寸: {width}x{height}")

        self.qianjin_reached = False
        self.boss_dead = False
        self.shifoujixu_detected_time = None
        self.has_applied_buff = False  # buff 状态变量

        # 速度识别相关
        self.speed = None  # 存储角色移动速度
        self.speed_detected = False  # 标志位，记录是否已检测速度
        self.character_switched = False  # 角色切换标志

        # 初始化EasyOCR
        try:
            self.ocr_reader = easyocr.Reader(['en'], gpu=False)
            print("EasyOCR 使用 CPU 模式（稳定性优化）")
        except Exception as e:
            print(f"EasyOCR 初始化失败: {e}")
            self.ocr_reader = None

        # 技能键列表 
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
        self.boss_skill = 'y'
        self.current_direction = None  # 当前移动方向
        
        # 初始化技能区域
        self.skill_regions = self._get_skill_key_regions()

        print("MonsterFighterA初始化完成（使用advanced_movement系统）")

        # 速度识别相关
        self.speed = None
        self.speed_detected = False
        self.character_switched = False

        # 添加卡住检测相关变量
        self.last_character_pos = None
        self.last_move_time = time.time()
        self.stuck_threshold = 8.0  # 🔥 增加到8秒，减少误判，避免不必要的随机移动
        self.is_doing_random_move = False
        self.random_move_start_time = None

        # 修改为操作活动检测
        self.last_action_time = time.time()
        self.action_timeout = 5.0   # 5秒无操作判定为需要随机移动
        self.is_doing_random_move = False
        self.random_move_start_time = None
        
        # === YOLO检测优化相关变量 ===
        self.last_yolo_detection_time = 0
        self.yolo_detection_interval = 0.08  # 🔥 80ms检测一次，进一步优化响应速度
        self.cached_detections = []
        self.cached_character_pos = None
        self.character_pos_cache_time = 0
        self.character_pos_cache_duration = 0.1  # 🔥 角色位置缓存100ms，更快响应移动变化
        
        # === 技能优化相关变量 ===
        self.skill_priorities = {
            'boss': ['y', 'r', 't', 'q', 'w', 'e', 'a', 's', 'd', 'f', 'g', 'h'],
            'monster': ['q', 'w', 'e', 'r', 't', 'a', 's', 'd', 'f', 'g', 'h', 'y']
        }
        self.last_skill_used = None
        self.last_skill_time = 0
        
        # === 窗口激活优化 ===
        self.last_window_activate_time = 0
        self.window_activate_cooldown = 1.0  # 1秒内不重复激活窗口
        
        # === 拾取状态锁 ===
        self.is_picking_up = False  # 拾取状态锁
        self.pickup_start_time = 0
        
        # === 地图状态缓存 ===
        self.is_in_zhongmochongbaizhe = False  # 是否在zhongmochongbaizhe地图中
        self.last_map_check_time = 0
        self.map_check_interval = 6.0  # 6秒检测一次地图状态
        
        print("MonsterFighterA初始化完成（包含YOLO优化和操作活动检测）")

    def _get_yolo_detections_cached(self, frame):
        """获取YOLO检测结果 - 带缓存和频率控制"""
        current_time = time.time()
        
        # 检查是否需要重新检测
        if current_time - self.last_yolo_detection_time < self.yolo_detection_interval:
            return self.cached_detections
        
        detected_monsters = []
        
        if self.yolo_model is not None:
            try:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.yolo_model.predict(frame_rgb, verbose=False)
                
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            detected_monsters.append((cls_name, x1, y1, x2, y2))
                            
            except Exception as e:
                print(f"YOLO检测错误: {e}")
        
        # 更新缓存
        self.cached_detections = detected_monsters
        self.last_yolo_detection_time = current_time
        
        return detected_monsters

    def _check_map_status(self, gray_frame):
        """检查地图状态 - 带缓存机制"""
        current_time = time.time()
        
        # 检查是否需要重新检测地图
        if current_time - self.last_map_check_time < self.map_check_interval:
            return self.is_in_zhongmochongbaizhe
        
        # 执行地图检测
        try:
            # 使用模板匹配检测zhongmochongbaizhe地图
            if 'zhongmochongbaizhe' in self.monsters and self.monsters['zhongmochongbaizhe']['template'] is not None:
                template = self.monsters['zhongmochongbaizhe']['template']
                locations = self.utils.detect_template(gray_frame, template, threshold=0.8)
                self.is_in_zhongmochongbaizhe = len(locations) > 0
            else:
                self.is_in_zhongmochongbaizhe = False
            
            # 更新检测时间
            self.last_map_check_time = current_time
            
            if self.is_in_zhongmochongbaizhe:
                print("✅ 确认在zhongmochongbaizhe地图中")
            else:
                print("❌ 不在zhongmochongbaizhe地图中")
                
            return self.is_in_zhongmochongbaizhe
            
        except Exception as e:
            print(f"地图检测错误: {e}")
            return self.is_in_zhongmochongbaizhe

    def _select_best_skill(self, available_skills, target_type='monster'):
        """智能选择最佳技能 - 替代随机选择"""
        if not available_skills:
            return None
            
        # 获取当前目标类型的优先级列表
        priority_list = self.skill_priorities.get(target_type, self.skill_priorities['monster'])
        
        # 按优先级顺序查找可用技能
        for skill in priority_list:
            if skill in available_skills:
                # 避免连续使用同一个技能（除非只有一个可用）
                if len(available_skills) > 1 and skill == self.last_skill_used:
                    continue
                return skill
        
        # 如果优先级都不可用，返回第一个可用技能
        return available_skills[0] if available_skills else None

    def attack_monster_advanced(self, frame, x1, y1, x2, y2):
        """攻击小怪 - 持续攻击版本 - 减少重复计算"""
        try:
            monster_x = x1 + (x2 - x1) // 2
            monster_y = y1 + (y2 - y1) // 2

            # 🔥 使用已有的缓存机制，避免重复检测
            character_x, character_y = self._get_chenghao_position(frame)

            print(f"🗡️ 持续攻击小怪: ({monster_x}, {monster_y})")

            # 距离检查 - 如果很近就持续攻击，不移动
            distance = ((character_x - monster_x)**2 + (character_y - monster_y)**2)**0.5

            if distance < 120:  # 🔥 扩大攻击范围，减少不必要移动，提升流畅度
                self._continuous_attack(frame)
            else:
                # 使用简化移动
                self._simple_move_to_target(frame, character_x, character_y, monster_x, monster_y)

        except Exception as e:
            print(f"攻击小怪错误: {e}")

    def _continuous_attack(self, frame):
        """持续攻击 - 每次检测到怪物释放一个技能"""
        try:
            # 获取当前可用技能
            available_skills = self.get_available_skills(frame)
            
            if available_skills:
                # 🔥 智能选择最佳技能而非随机
                skill_to_use = self._select_best_skill(available_skills, 'monster')
                if skill_to_use:
                    print(f"⚔️ 检测到怪物，智能释放技能: {skill_to_use}")
                    
                    # 释放技能
                    self.utils.press_key(ord(skill_to_use.lower()) - ord('a') + 65, 0.05)
                    self._update_action_time()
                    
                    # 记录使用的技能
                    self.last_skill_used = skill_to_use
                    self.last_skill_time = time.time()
                    
                    print(f"✅ 技能 {skill_to_use} 释放完成")
                else:
                    print("⚔️ 技能选择失败，使用普通攻击")
                    self.utils.press_key(88, 0.05)
                    self._update_action_time()
            else:
                # 没有可用技能时使用普通攻击
                print("⚔️ 无可用技能，使用普通攻击")
                self.utils.press_key(88, 0.05)  # X键普攻
                self._update_action_time()

        except Exception as e:
            print(f"持续攻击错误: {e}")
    
    def _direct_attack(self):
        """直接攻击，不移动（保留兼容性）"""
        try:
            # 随机选择1-3个技能快速释放
            skill_count = random.randint(1, 3)
            skills = ['Q', 'W', 'E', 'R']

            for _ in range(skill_count):
                skill = random.choice(skills)
                self.utils.press_key(ord(skill), 0.05)
                # 移除技能间隔

            # 普通攻击
            self.utils.press_key(88, 0.05)  # X键

        except Exception as e:
            print(f"直接攻击错误: {e}")

    def _simple_move_to_target(self, frame, char_x, char_y, target_x, target_y):
        """简化移动到目标"""
        try:
            # 计算移动方向
            dx = target_x - char_x
            dy = target_y - char_y

            # 🔥 快速响应移动 - 减少移动时间提升流畅度
            move_time = 0.15  # 减少移动时间从0.3s到0.15s
            
            if abs(dx) > abs(dy):
                if dx > 0:
                    self.utils.press_key(39, move_time)  # 右
                    self._update_action_time()
                else:
                    self.utils.press_key(37, move_time)  # 左
                    self._update_action_time()
            else:
                if dy > 0:
                    self.utils.press_key(40, move_time)  # 下
                    self._update_action_time()
                else:
                    self.utils.press_key(38, move_time)  # 上
                    self._update_action_time()

            # 移动后立即持续攻击
            self._continuous_attack(frame)

        except Exception as e:
            print(f"简化移动错误: {e}")

    def attack_boss_advanced(self, frame, x1, y1, x2, y2):
        """攻击Boss - 持续攻击版本 - 减少重复计算"""
        try:
            # 计算Boss中心位置
            boss_x = x1 + (x2 - x1) // 2
            boss_y = y1 + (y2 - y1) // 2

            # 🔥 使用缓存机制获取角色位置
            character_x, character_y = self._get_chenghao_position(frame)

            print(f"👹 持续攻击Boss，位置: ({boss_x}, {boss_y})")

            # 计算距离
            distance = ((character_x - boss_x)**2 + (character_y - boss_y)**2)**0.5

            # 如果距离近就直接持续攻击，否则先移动
            if distance < 150:  # 🔥 扩大Boss攻击范围，减少移动，提升流畅度
                print("🔥 在Boss攻击范围内，开始持续攻击")
                self._continuous_boss_attack(frame)
                return True
            else:
                print("🏃 移动到Boss位置")
                # 同步速度到movement_controller
                if hasattr(self.movement_controller, 'speed'):
                    self.movement_controller.speed = self.speed or 100

                # 使用advanced_movement移动到Boss位置
                move_success = self.movement_controller.move_to_target_with_smart_method(
                    character_x, character_y, boss_x, boss_y,
                    speed_percentage=self.speed or 100, target_type="boss"
                )

                if move_success:
                    print("移动完成，开始持续攻击Boss")
                    self._continuous_boss_attack(frame)
                    return True
                else:
                    print("⚠️ 移动失败，尝试远程攻击")
                    self._continuous_boss_attack(frame)
                    return False

        except Exception as e:
            print(f"❌ 攻击Boss失败: {e}")
            return False

    def _continuous_boss_attack(self, frame):
        """持续攻击Boss - 每次检测到Boss释放一个技能"""
        try:
            # 获取当前可用技能
            available_skills = self.get_available_skills(frame)
            
            if available_skills:
                # 🔥 智能选择Boss最佳技能
                skill_to_use = self._select_best_skill(available_skills, 'boss')
                if skill_to_use:
                    print(f"👹 检测到Boss，智能释放技能: {skill_to_use}")
                    
                    # 释放技能
                    self.utils.press_key(ord(skill_to_use.lower()) - ord('a') + 65, 0.05)
                    self._update_action_time()
                    
                    # 记录使用的技能
                    self.last_skill_used = skill_to_use
                    self.last_skill_time = time.time()
                    
                    print(f"✅ Boss技能 {skill_to_use} 释放完成")
                else:
                    print("👹 技能选择失败，使用普通攻击")
                    self.utils.press_key(88, 0.05)
                    self._update_action_time()
            else:
                # 没有可用技能时使用普通攻击
                print("⚔️ 无可用技能，使用普通攻击")
                self.utils.press_key(88, 0.05)  # X键普攻
                self._update_action_time()

        except Exception as e:
            print(f"Boss持续攻击错误: {e}")
    
    def _perform_attack_combo(self, frame, is_boss=False):
        """执行连续技能攻击 - 快速释放多个可用技能（保留兼容性）"""
        try:
            # 获取当前可用技能
            available_skills = self.get_available_skills(frame)

            if available_skills:
                # Boss战释放更多技能，小怪释放1-2个技能
                skill_count = random.randint(2, 4) if is_boss else random.randint(1, 2)
                skills_to_use = random.sample(available_skills, min(skill_count, len(available_skills)))

                if is_boss:
                    print(f"🎯 连续释放Boss技能: {skills_to_use}")
                else:
                    print(f"⚔️ 连续释放攻击技能: {skills_to_use}")

                # 快速连续释放技能
                for skill in skills_to_use:
                    self.utils.press_key(ord(skill.lower()) - ord('a') + 65, 0.05)
                    # 移除技能间隔，实现快速连击
                
                self._update_action_time()  # 更新操作时间 - 技能释放
                print(f"✅ 连续技能 {skills_to_use} 释放完成")
            else:
                print("⚠️ 暂无可用技能，跳过攻击")

        except Exception as e:
            print(f"技能攻击失败: {e}")

    def _get_skill_key_regions(self):
        """获取技能键位区域"""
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

    def _is_skill_available(self, frame, region, target_color=(0, 255, 255), tolerance=50):
        """检查技能是否可用 - 检测黄色（BGR格式）"""
        try:
            x1, y1, x2, y2 = region

            if x1 < 0 or y1 < 0 or x2 <= x1 or y2 <= y1:
                return False

            if y2 > frame.shape[0] or x2 > frame.shape[1]:
                return False

            skill_patch = frame[y1:y2, x1:x2]

            if skill_patch.size == 0:
                return False

            # 使用黄色检测 - BGR格式中黄色大约是(0, 255, 255)
            # 设置黄色范围：低蓝色，高绿色，高红色
            lower_yellow = np.array([0, 200, 200], dtype=np.uint8)
            upper_yellow = np.array([100, 255, 255], dtype=np.uint8)
            
            # 创建颜色掩码
            mask = cv2.inRange(skill_patch, lower_yellow, upper_yellow)
            
            # 检查是否有匹配的像素（阈值设为5个像素）
            return cv2.countNonZero(mask) > 5
            
        except Exception as e:
            print(f"技能检测错误: {e}")
            return False

    def get_available_skills(self, frame):
        """获取可用技能列表"""
        available_skills = []
        try:
            for skill_key in self.skill_keys:
                if skill_key in self.skill_regions:
                    region = self.skill_regions[skill_key]
                    if self._is_skill_available(frame, region):
                        available_skills.append(skill_key)
            print(f"可用技能: {available_skills}")
        except Exception as e:
            print(f"获取可用技能错误: {e}")
        return available_skills

    def _get_chenghao_position(self, frame):
        """获取chenghao的真实位置 - 带缓存优化"""
        try:
            current_time = time.time()
            
            # 检查缓存是否有效
            if (self.cached_character_pos is not None and 
                current_time - self.character_pos_cache_time < self.character_pos_cache_duration):
                return self.cached_character_pos
            
            # 使用YOLO检测chenghao
            if self.yolo_model is not None:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.yolo_model.predict(frame_rgb, verbose=False)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]

                            if cls_name == 'chenghao':
                                x1, y1, x2, y2 = map(int, box.xyxy[0])
                                # 计算chenghao中心位置
                                center_x = x1 + (x2 - x1) // 2
                                center_y = y1 + (y2 - y1) // 2
                                
                                # 缓存位置和时间
                                self.cached_character_pos = (center_x, center_y)
                                self.character_pos_cache_time = current_time
                                
                                return center_x, center_y

            # 如果没有检测到chenghao，使用屏幕中心作为备用
            fallback_pos = (533, 300)
            self.cached_character_pos = fallback_pos
            self.character_pos_cache_time = current_time
            return fallback_pos

        except Exception as e:
            print(f"获取chenghao位置失败: {e}")
            # 出错时使用屏幕中心作为备用
            fallback_pos = (533, 300)
            self.cached_character_pos = fallback_pos
            self.character_pos_cache_time = time.time()
            return fallback_pos

    # 保留旧方法名以保持兼容性
    def attack_monster(self, frame, x1, y1, x2, y2):
        """攻击小怪 - 兼容性方法"""
        return self.attack_monster_advanced(frame, x1, y1, x2, y2)

    def attack_boss(self, frame, x1, y1, x2, y2):
        """攻击Boss - 兼容性方法（持续攻击版本）"""
        return self.attack_boss_advanced(frame, x1, y1, x2, y2)

    def run_to_qianjin(self, frame, x1, y1, x2, y2):
        """移动到前进点 - 使用advanced_movement智能移动系统"""
        try:
            game_window = gw.getWindowsWithTitle(self.game_title)[0]
            self.utils.activate_window(game_window)

            # 固定目标坐标
            target_x = 1267
            target_y = 300

            # 获取真实的chenghao位置
            character_x, character_y = self._get_chenghao_position(frame)

            print(f"检测到 qianjin，开始使用advanced_movement移动到固定坐标 ({target_x}, {target_y})")
            print(f"📍 角色位置: ({character_x}, {character_y})")

            # 同步速度到movement_controller
            if hasattr(self.movement_controller, 'speed'):
                self.movement_controller.speed = self.speed or 100

            # 使用advanced_movement智能移动到目标点
            move_success = self.movement_controller.move_to_target_with_smart_method(
                character_x, character_y, target_x, target_y,
                speed_percentage=self.speed or 100, target_type="qianjin"
            )

            # 🔥 关键修复：移动完成后立即停止所有移动状态
            self.movement_controller.stop_all_movement()
            
            # 停止当前方向键（如果有的话）
            if self.current_direction is not None:
                self.utils.release_key(self.current_direction)
                self.current_direction = None
                
            print("🛑 qianjin移动完成，已停止所有移动状态")

            self._update_action_time()  # 更新操作时间 - 移动操作

            if move_success:
                self.qianjin_reached = True
                print("✅ 成功移动到qianjin固定坐标，准备攻击下个房间怪物")
            else:
                print("⚠️ 移动到qianjin失败，使用备用方案")
                # 备用方案：简单方向移动
                qianjin_x = x1 + (x2 - x1) // 2
                if qianjin_x < target_x:
                    self.utils.press_key(39, 2.0)  # 向右
                    self._update_action_time()  # 更新操作时间 - 奔跑操作
                else:
                    self.utils.press_key(37, 2.0)  # 向左
                    self._update_action_time()  # 更新操作时间 - 奔跑操作
                self.qianjin_reached = True
                
            # 短暂等待让角色完全停下来，立即准备攻击
            time.sleep(0.05)  # 减少到50ms，快速响应

        except Exception as e:
            print(f"移动到qianjin失败: {e}")
            # 确保即使出错也停止移动状态
            try:
                self.movement_controller.stop_all_movement()
                if self.current_direction is not None:
                    self.utils.release_key(self.current_direction)
                    self.current_direction = None
                print("🛑 异常情况下也已停止移动状态")
            except:
                pass
            self.qianjin_reached = True  # 即使失败也设置为True，避免卡住

    def _release_awakening_skill(self):
        """释放觉醒技能（Alt键）"""
        try:
            # 确保游戏窗口激活
            try:
                game_window = gw.getWindowsWithTitle(self.game_title)[0]
                self.utils.activate_window(game_window)
                time.sleep(0.1)  # 短暂等待窗口激活
            except Exception as e:
                print(f"激活游戏窗口失败: {e}")
            
            # 释放觉醒技能
            print("🌟 释放觉醒技能（Alt键）")
            self.utils.press_key(18, 0.1)  # Alt键，键码18，持续0.3秒
            time.sleep(0.2)  # 等待觉醒技能释放完成
            
            # 标记状态
            self.awakening_used = True
            self.boss_room_entered = True
            print("✅ 觉醒技能已释放，标记为已使用状态")
            
        except Exception as e:
            print(f"释放觉醒技能失败: {e}")

    def close_shenmishangdian(self, frame, x1, y1, x2, y2):
        """关闭神秘商店 - 按ESC键"""
        print("🏪 检测到神秘商店，按ESC键关闭")
        self.utils.press_key(27, 0.1)  # ESC键
        time.sleep(0.5)
        return False  # 返回False表示不需要切换角色

    def pickup_boss_drops(self, frame, x1, y1, x2, y2):
        """拾取Boss掉落物 - 完整版本"""
        print("检测到 shifoujixu.png，Boss 已死，开始拾取")

        # 停止所有移动
        if self.current_direction is not None:
            self.utils.release_key(self.current_direction)
            self.current_direction = None
            print("检测到 shifoujixu，强制停止奔跑")

        # 停止advanced_movement的所有移动
        self.movement_controller.stop_all_movement()

        # 激活游戏窗口
        try:
            game_window = gw.getWindowsWithTitle(self.game_title)[0]
            self.utils.activate_window(game_window)
        except Exception as e:
            print(f"激活游戏窗口失败: {e}")

        # 按V键聚集掉落物品
        self.utils.press_key(86, random.uniform(0.1311, 0.1511))  # V键
        print("按下 V 键聚集掉落物品")

        # 连续按X键拾取，持续3秒
        start_time = time.time()
        while time.time() - start_time < 3:
            self.utils.press_key(88, random.uniform(0.1311, 0.1511))  # X键
        print("拾取完成")

        # 检查再次挑战按钮状态 - 持续检测1秒，有彩色就算彩色
        print("等待按钮界面加载并持续检测1秒...")
        time.sleep(1)  # 先等待界面加载
        
        detection_start_time = time.time()
        has_color_detected = False  # 是否检测到过彩色
        detection_count = 0
        
        # 持续检测1秒
        while time.time() - detection_start_time < 1.0:
            try:
                # 重新截取当前画面，确保获取最新状态
                with mss.mss() as sct:
                    region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                    screenshot = sct.grab(region)
                    current_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                
                # 🔧 修正按钮坐标：左上角(902,80) 右下角(962,95) -> [y1:y2, x1:x2] = [80:95, 902:962]
                retry_button_roi = current_frame[80:95, 902:962]
                
                # 检查按钮区域是否有效（不是全黑或过暗）
                if retry_button_roi.size > 0:
                    mean_brightness = cv2.mean(retry_button_roi)[0]
                    if mean_brightness > 20:  # 确保不是黑屏
                        detection_count += 1
                        is_gray = self.is_gray(retry_button_roi)
                        
                        if not is_gray:  # 检测到彩色
                            has_color_detected = True
                            print(f"第{detection_count}次检测: 发现彩色按钮！")
                            break  # 一旦检测到彩色就停止检测
                        else:
                            print(f"第{detection_count}次检测: 灰色按钮")
                
                time.sleep(0.1)  # 每100ms检测一次
                
            except Exception as e:
                print(f"按钮检测出错: {e}")
                time.sleep(0.1)
        
        # 根据检测结果决定按钮状态
        if has_color_detected:
            retry_button_gray = False  # 检测到过彩色，按钮可用
            print(f"✅ 持续检测结果: 按钮可用 (共检测{detection_count}次，发现彩色)")
        else:
            retry_button_gray = True   # 持续没有彩色，按钮不可用
            print(f"❌ 持续检测结果: 按钮不可用 (共检测{detection_count}次，始终灰色)")

        if not retry_button_gray:
            print("再次挑战按钮可用，点击重试")
            self.utils.press_key(121, random.uniform(0.1311, 0.1511))  # F10
            self.qianjin_reached = False
            self.boss_dead = False
            
            # 🔄 离开boss房间，重置觉醒技能状态
            print("🔄 离开boss房间，重置觉醒技能状态")
            self.awakening_used = False
            self.boss_room_entered = False
            
            # 🔥 延迟1秒后重置拾取状态锁
            print("⏰ F10按下，等待1秒后重置拾取状态锁")
            time.sleep(1.0)
            self.is_picking_up = False
            print("✅ 拾取状态锁已重置")
            
            print("已离开 Boss 房间")
            return False
        else:
            print("再次挑战按钮为灰色，当前角色刷图完成，退出并切换角色")
            self.utils.press_key(123, random.uniform(0.1311, 0.1511))  # F12
            
            # 🔄 角色切换时也重置觉醒技能状态
            print("🔄 角色切换，重置觉醒技能状态")
            self.awakening_used = False
            self.boss_room_entered = False
            
            # 🔥 延迟1秒后重置拾取状态锁
            print("⏰ F12按下，等待1秒后重置拾取状态锁")
            time.sleep(1.0)
            self.is_picking_up = False
            print("✅ 拾取状态锁已重置")
            
            return True

    def is_gray(self, roi):
        """按钮颜色判断 - 使用BGR格式检测黄色（参考技能检测方法）"""
        try:
            if roi.size == 0:
                return False
            
            # 保存截取的按钮区域图片用于调试
            try:
                import os
                debug_dir = "debug_button"
                if not os.path.exists(debug_dir):
                    os.makedirs(debug_dir)
                timestamp = int(time.time())
                button_path = os.path.join(debug_dir, f"retry_button_{timestamp}.png")
                cv2.imwrite(button_path, roi)
                print(f"🖼️  按钮区域已保存: {button_path}")
            except Exception as save_e:
                print(f"保存按钮图片失败: {save_e}")
            
            # 计算平均BGR值用于显示
            mean_color = np.mean(roi, axis=(0, 1))
            b, g, r = mean_color
            print(f"按钮分析 - BGR值: [{b:.1f}, {g:.1f}, {r:.1f}]")
            print(f"按钮区域尺寸: {roi.shape[1]}x{roi.shape[0]} 像素")
            
            # 🔧 使用BGR格式检测黄色/橙色 - 参考技能检测方法
            # 黄色在BGR中大约是 (0-50, 200-255, 200-255) - 低蓝色，高绿色，高红色
            # 橙色在BGR中大约是 (0-100, 100-200, 200-255) - 低蓝色，中等绿色，高红色
            
            # 定义黄色/橙色的BGR范围（宽容一些）
            lower_yellow_bgr = np.array([0, 150, 150], dtype=np.uint8)    # 下限
            upper_yellow_bgr = np.array([100, 255, 255], dtype=np.uint8)  # 上限
            
            # 创建黄色掩码 - 和技能检测相同的方法
            yellow_mask = cv2.inRange(roi, lower_yellow_bgr, upper_yellow_bgr)
            
            # 计算匹配的像素数量
            yellow_pixels = cv2.countNonZero(yellow_mask)
            total_pixels = roi.shape[0] * roi.shape[1]
            yellow_percentage = (yellow_pixels / total_pixels) * 100
            
            print(f"黄色像素数量: {yellow_pixels}/{total_pixels}")
            print(f"黄色像素占比: {yellow_percentage:.1f}%")
            
            # 使用和技能检测相同的阈值逻辑：超过5个像素就认为有颜色
            has_yellow = yellow_pixels > 5
            is_gray_result = not has_yellow
            
            print(f"按钮状态: {'灰色(不可用)' if is_gray_result else '彩色(可用)'}")
            print(f"判断依据: {'黄色像素不足5个' if yellow_pixels <= 5 else f'检测到{yellow_pixels}个黄色像素'}")
            
            return is_gray_result
            
        except Exception as e:
            print(f"颜色判断错误: {e}")
            return False

    def reset_speed_detection(self):
        """重置速度检测状态（角色切换时调用）"""
        self.speed = None
        self.speed_detected = False
        self.character_switched = True
        self.has_applied_buff = False  # 重置buff状态
        
        # 🔄 角色切换时重置觉醒技能状态
        self.awakening_used = False
        self.boss_room_entered = False
        
        # 🔥 角色切换时重置拾取状态锁
        self.is_picking_up = False
        
        print("角色切换，重置速度检测状态、觉醒技能状态和拾取状态")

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
            return None

    def recognize_speed_text_easyocr(self, image):
        """使用EasyOCR识别速度文本"""
        if image is None or self.ocr_reader is None:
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
            print("🚀 开始进行角色速度检测...")

            # 确保游戏窗口激活
            try:
                self.utils.activate_window(game_window)
                print("游戏窗口已激活")
            except Exception as e:
                print(f"激活游戏窗口失败: {e}")

            # 尝试打开角色面板（按M键）
            print("尝试打开角色面板（按M键）...")
            self.utils.press_key(77, 0.1)  # M键，键码77
            time.sleep(0.8)  # 🔥 减少面板等待时间，提升速度检测响应

            speed_panel_image = self.capture_speed_panel_region(game_window)
            if speed_panel_image is not None:
                print(f"成功截取速度面板，图像尺寸: {speed_panel_image.shape}")

                # 保存调试图像
                try:
                    debug_dir = "debug_speed"
                    if not os.path.exists(debug_dir):
                        os.makedirs(debug_dir)
                    debug_path = os.path.join(debug_dir, f"yaoqi_speed_panel_{int(time.time())}.png")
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
                    # 同步速度值到movement_controller
                    if hasattr(self.movement_controller, 'speed'):
                        self.movement_controller.speed = self.speed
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
                game_window = gw.getWindowsWithTitle(self.game_title)[0]
                print(f"找到游戏窗口: {game_window.title}")

                # 等待一下让buff界面稳定
                time.sleep(0.5)

                detected_speed = self.detect_speed(game_window)
                if detected_speed:
                    print(f"✅ 速度检测完成！当前速度: {detected_speed:.1f}%")
                    # 同步速度到movement_controller
                    if hasattr(self.movement_controller, 'speed'):
                        self.movement_controller.speed = detected_speed
                else:
                    print("✗ Buff后速度识别失败，将使用默认速度100%")
            except Exception as e:
                print(f"✗ Buff后速度识别出错: {e}")
        else:
            print(f"速度已检测过：{self.speed:.2f}%，跳过重复检测")

    def _check_character_stuck(self, frame):
        """检测角色是否卡住"""
        try:
            current_time = time.time()
            current_pos = self._get_chenghao_position(frame)

            if self.last_character_pos is None:
                self.last_character_pos = current_pos
                self.last_move_time = current_time
                return False

            # 计算位置变化
            pos_change = ((current_pos[0] - self.last_character_pos[0])**2 +
                         (current_pos[1] - self.last_character_pos[1])**2)**0.5

            # 如果位置变化超过阈值，更新最后移动时间
            if pos_change > 10:  # 位置变化超过10像素认为有移动
                self.last_move_time = current_time
                self.last_character_pos = current_pos
                return False

            # 检查是否超过卡住阈值
            if current_time - self.last_move_time > self.stuck_threshold:
                print(f"⚠️ 检测到角色卡住！位置: {current_pos}, 已卡住 {current_time - self.last_move_time:.1f}秒")
                return True

            return False

        except Exception as e:
            print(f"卡住检测错误: {e}")
            return False

    def _update_action_time(self):
        """更新最后操作时间"""
        self.last_action_time = time.time()

    def _check_action_timeout(self):
        """检测是否超过3秒无操作"""
        try:
            current_time = time.time()

            # 检查是否超过操作超时阈值
            if current_time - self.last_action_time > self.action_timeout:
                print(f"⚠️ 检测到超过{self.action_timeout}秒无奔跑/技能操作！最后操作时间: {current_time - self.last_action_time:.1f}秒前")
                return True

            return False

        except Exception as e:
            print(f"操作超时检测错误: {e}")
            return False

    def _execute_random_movement(self):
        """执行随机移动 - 上下左右各2秒"""
        try:
            if self.is_doing_random_move:
                return  # 已在执行随机移动，避免重复

            print("🎲 开始执行随机移动解除卡住状态...")
            self.is_doing_random_move = True
            self.random_move_start_time = time.time()

            # 停止所有当前移动
            self._stop_all_current_actions()

            # 定义移动方向：上、下、左、右
            directions = [
                (38, "上"),  # 上方向键
                (40, "下"),  # 下方向键
                (37, "左"),  # 左方向键
                (39, "右")   # 右方向键
            ]

            # 随机打乱方向顺序
            import random
            random.shuffle(directions)
            selected_directions = directions[:3]

            # 每个方向移动2秒
            for key_code, direction_name in directions:
                print(f"🏃 随机移动: {direction_name}方向 0.2秒")

                # 按下方向键
                self.utils.press_key(key_code, 0.2)

                # 短暂停顿
                time.sleep(0.2)

                # 检查是否需要停止
                if hasattr(self, 'stop_event') and self.stop_event and self.stop_event.is_set():
                    break

            # 重置卡住检测状态
            self.last_character_pos = None
            self.last_move_time = time.time()
            self.is_doing_random_move = False

            print("✅ 随机移动完成，恢复正常运行")

        except Exception as e:
            print(f"随机移动执行错误: {e}")
            self.is_doing_random_move = False

    def fight_monsters(self, frame, gray_frame):
        """完整的怪物战斗逻辑 - 严格优先级控制"""
        try:
            # 如果正在执行随机移动，跳过正常战斗逻辑
            if self.is_doing_random_move:
                return frame, False

            # 检测角色是否卡住
            if self._check_character_stuck(frame):
                self._execute_random_movement()
                return frame, False

            start_time = time.time()
            detected_monsters = []
            should_pickup = False  # 初始化变量

            # 使用缓存的YOLO检测 - 大幅提升性能
            yolo_detections = self._get_yolo_detections_cached(frame)
            for cls_name, x1, y1, x2, y2 in yolo_detections:
                detected_monsters.append((cls_name, x1, y1, x2, y2))
                
                # 🔥 在zhongmochongbaizhe地图中遇到boss立即释放觉醒技能
                if cls_name == 'boss' and not self.awakening_used:
                    print("🌟 在zhongmochongbaizhe地图检测到Boss，立即释放觉醒技能！")
                    self._release_awakening_skill()

            # 使用模板检测其他对象
            for monster_name, monster_data in self.monsters.items():
                if 'template' in monster_data and monster_data['template'] is not None:
                    locations = self.utils.detect_template(gray_frame, monster_data['template'], threshold=0.8)
                    for x1, y1, x2, y2 in locations:
                        detected_monsters.append((monster_name, x1, y1, x2, y2))

            # 🔥 使用缓存的地图状态检测，避免频繁检测
            in_zhongmochongbaizhe = self._check_map_status(gray_frame)

            if not in_zhongmochongbaizhe:
                # 🔄 离开zhongmochongbaizhe地图时重置觉醒技能状态
                if self.awakening_used or self.boss_room_entered:
                    print("🔄 离开zhongmochongbaizhe地图，重置觉醒技能状态")
                    self.awakening_used = False
                    self.boss_room_entered = False
                return frame, False
            else:
                # 添加颜色检测
                self.detect_color_in_region(frame)
                

            if not self.has_applied_buff:
                self.apply_buff()

            # === 严格优先级控制：神秘商店 > shifoujixu > qianjin > monster/boss ===

            # 优先级1：神秘商店检测 - 绝对最高优先级，立即按ESC关闭
            if 'shenmishangdian' in self.monsters and self.monsters['shenmishangdian']['template'] is not None:
                shenmishangdian_locations = self.utils.detect_template(
                    gray_frame, self.monsters['shenmishangdian']['template'], threshold=0.8
                )
                if shenmishangdian_locations:
                    print("🏪 检测到神秘商店 - 绝对最高优先级！立即按ESC键关闭")
                    # 调用对应的处理方法
                    x1, y1, x2, y2 = shenmishangdian_locations[0]
                    return frame, self.monsters['shenmishangdian']['action'](frame, x1, y1, x2, y2)

            # 🔥 优化的优先级检测 - 使用早期退出和分组检测
            
            # 分组检测，提高效率
            high_priority_items = []
            medium_priority_items = []
            low_priority_items = []
            
            for monster_name, x1, y1, x2, y2 in detected_monsters:
                if monster_name == 'shifoujixu':
                    high_priority_items.append((monster_name, x1, y1, x2, y2))
                elif monster_name == 'qianjin':
                    medium_priority_items.append((monster_name, x1, y1, x2, y2))
                elif monster_name in ['monster', 'boss']:
                    low_priority_items.append((monster_name, x1, y1, x2, y2))
            
            # 优先级2：shifoujixu（Boss死亡拾取）- 最高优先级
            if high_priority_items:
                # 🔥 检查拾取状态锁，避免重复拾取
                current_time = time.time()
                if self.is_picking_up:
                    # 检查拾取是否超时（15秒后强制重置）
                    if current_time - self.pickup_start_time > 15.0:
                        print("⚠️ 拾取超时，强制重置拾取状态锁")
                        self.is_picking_up = False
                    else:
                        print("📦 正在拾取中，跳过重复检测")
                        return frame, False
                
                monster_name, x1, y1, x2, y2 = high_priority_items[0]  # 只处理第一个
                print("🚨 检测到 shifoujixu - 最高优先级！立即停止所有操作并拾取")

                # 设置拾取状态锁
                self.is_picking_up = True
                self.pickup_start_time = time.time()

                # 停止所有移动操作
                self._stop_all_current_actions()

                color = (0, 128, 255)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f"PICKUP: ({x1},{y1})", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                should_pickup = self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)
                return frame, should_pickup  # 立即返回，不处理任何其他对象

            # 优先级3：qianjin - 中等优先级
            if medium_priority_items:
                monster_name, x1, y1, x2, y2 = medium_priority_items[0]  # 只处理第一个
                print("🎯 检测到 qianjin - 中等优先级！立即停止打怪并移动")

                # 停止所有攻击操作
                self._stop_all_attack_actions()

                color = (0, 255, 255)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f"QIANJIN: ({x1},{y1})", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                print("开始移动到 qianjin 固定点")
                self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)
                return frame, False  # 立即返回，不处理monster/boss

            # 优先级4：monster/boss - 最低优先级，使用预分组的数据
            if low_priority_items:
                # 🔥 直接使用预分组数据，避免重复过滤
                regular_monsters = [(name, x1, y1, x2, y2) for name, x1, y1, x2, y2 in low_priority_items if name == 'monster']
                bosses = [(name, x1, y1, x2, y2) for name, x1, y1, x2, y2 in low_priority_items if name == 'boss']

                # 优先攻击Boss，如果没有Boss则攻击monster
                target_monsters = bosses if bosses else regular_monsters

                # 选择最近的怪物作为目标
                character_x, character_y = self._get_chenghao_position(frame)
                
                # 计算所有怪物到角色的距离
                monsters_with_distance = []
                for monster_name, x1, y1, x2, y2 in target_monsters:
                    monster_x = x1 + (x2 - x1) // 2
                    monster_y = y1 + (y2 - y1) // 2
                    distance = ((character_x - monster_x)**2 + (character_y - monster_y)**2)**0.5
                    monsters_with_distance.append((distance, monster_name, x1, y1, x2, y2))
                
                # 按距离排序，选择最近的怪物
                monsters_with_distance.sort(key=lambda x: x[0])
                closest_monster = monsters_with_distance[0]
                distance, monster_name, x1, y1, x2, y2 = closest_monster
                
                # 绘制所有怪物检测框
                for _, name, mx1, my1, mx2, my2 in monsters_with_distance:
                    color = (255, 255, 0) if name == 'monster' else (255, 0, 0)
                    cv2.rectangle(frame, (mx1, my1), (mx2, my2), color, 2)
                    cv2.putText(frame, f"{name.upper()}", (mx1, my1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                
                # 绘制最近怪物的特殊标识
                monster_x = x1 + (x2 - x1) // 2
                monster_y = y1 + (y2 - y1) // 2
                cv2.circle(frame, (monster_x, monster_y), 8, (0, 255, 255), -1)  # 黄色实心圆
                cv2.putText(frame, f"TARGET({distance:.0f})", (monster_x - 30, monster_y - 15),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 2)
                
                print(f"🎯 攻击最近的{monster_name}，距离: {distance:.1f}像素")
                
                # 只攻击最近的怪物
                self.monsters[monster_name]['action'](frame, x1, y1, x2, y2)

            print(f"Fight monsters time: {time.time() - start_time:.3f} seconds")
            return frame, should_pickup

        except Exception as e:
            print(f"战斗循环错误: {e}")
            return frame, False

    def _stop_all_current_actions(self):
        """停止所有当前操作"""
        try:
            # 停止当前移动
            if hasattr(self, 'current_direction') and self.current_direction is not None:
                self.utils.release_key(self.current_direction)
                self.current_direction = None

            # 停止advanced_movement的所有移动
            if hasattr(self, 'movement_controller'):
                self.movement_controller.stop_all_movement()

            print("🛑 已停止所有当前操作")

        except Exception as e:
            print(f"停止操作错误: {e}")

    def _stop_all_attack_actions(self):
        """停止所有攻击操作"""
        try:
            print("⚔️ 停止所有攻击操作")

            # 停止移动到怪物的操作
            if self.current_direction is not None:
                self.utils.release_key(self.current_direction)
                self.current_direction = None
                print("已停止移动到怪物")

            # 停止advanced_movement的所有移动
            self.movement_controller.stop_all_movement()

        except Exception as e:
            print(f"停止攻击操作失败: {e}")

    def detect_color_in_region(self, frame):
        """检测指定区域的颜色并判断是否按1键 - 检测黑色范围"""
        try:
            # 定义检测区域 (366,562) 到 (400,581)
            roi = frame[562:570, 366:375]

            if roi.size > 0:
                # 定义黑色范围 - RGB(0,0,0) 到 RGB(50,50,50)
                lower_black = np.array([0, 0, 0], dtype=np.uint8)      # 纯黑色
                upper_black = np.array([50, 50, 50], dtype=np.uint8)   # 深灰色

                # 创建黑色掩码
                mask = cv2.inRange(roi, lower_black, upper_black)

                # 计算黑色像素数量
                black_pixels = cv2.countNonZero(mask)
                total_pixels = roi.shape[0] * roi.shape[1]
                black_percentage = (black_pixels / total_pixels) * 100

                print(f"🔍 黑色像素占比: {black_percentage:.1f}%")

                # 只要检测到黑色像素就按1键
                if black_pixels > 0:
                    print(f"🎯 检测到黑色像素 {black_pixels}个 ({black_percentage:.1f}%)，按下1键")
                    self.utils.press_key(49, 0.1)  # 使用键码49
                    time.sleep(0.2)

        except Exception as e:
            print(f"❌ 颜色检测失败: {e}")


class ShenyuanAutomator:
    """深渊地图自动化器"""

    def __init__(self, input_controller=None):
        self.game_title = "地下城与勇士：创新世纪"
        self.input_controller = input_controller or create_input_controller("默认")

        # 角色管理相关
        self.current_role = 0
        self.total_roles = 1
        self.characters_completed = 0

        # 自动加血设置
        self.auto_heal_enabled = True  # 默认开启

        # 初始化YOLO模型（共享给战斗系统使用）
        try:
            self.yolo_model = YOLO('models/best.pt')
            print("ShenyuanAutomator YOLO模型加载成功")
        except Exception as e:
            print(f"ShenyuanAutomator YOLO模型加载失败: {e}")
            self.yolo_model = None

        self.navigator = SceneNavigator(input_controller=self.input_controller)
        self.fighter = MonsterFighterA(input_controller=self.input_controller, yolo_model=self.yolo_model)
        self.stop_event = None
        self.log = print
        print("ShenyuanAutomator初始化完成（集成复杂攻击系统）")

    def set_auto_heal(self, enabled):
        """设置自动加血功能"""
        self.auto_heal_enabled = enabled
        if hasattr(self.fighter, 'set_auto_heal'):
            self.fighter.set_auto_heal(enabled)
        print(f"自动加血功能: {'开启' if enabled else '关闭'}")

    def get_game_window(self):
        """获取游戏窗口"""
        try:
            return gw.getWindowsWithTitle(self.game_title)[0]
        except IndexError:
            print(f"未找到窗口: {self.game_title}")
            return None

    def switch_role(self, game_window):
        """角色切换完整流程"""
        try:
            self.log("开始角色切换流程...")
            region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
            
            # 等待界面稳定
            time.sleep(3)
            
            with mss.mss() as sct:
                # 1. 检测和点击游戏菜单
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
                    return False

                # 2. 检测和点击选择角色按钮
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
                    return False

                # 3. 在角色选择界面切换角色
                screenshot = sct.grab(region)
                gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
                xuanzejuese_jiemian_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['xuanzejuese_jiemian'])
                self.log(f"检测到选择角色界面: {len(xuanzejuese_jiemian_locations)} 个位置")
                
                if xuanzejuese_jiemian_locations:
                    self.log("检测到 xuanzejuese_jiemian.png，切换角色")
                    # 按右方向键选择下一个角色
                    self.navigator.utils.press_key(39, random.uniform(0.1311, 0.1511))  # 右方向键
                    time.sleep(0.1)
                    # 按空格键确认选择
                    self.navigator.utils.press_key(32, random.uniform(0.1311, 0.1511))  # 空格键
                    time.sleep(2)

                    # 4. 验证切换成功
                    screenshot = sct.grab(region)
                    gray_frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2GRAY)
                    sailiya_locations = self.navigator.utils.detect_template(gray_frame, self.navigator.templates['sailiya'])
                    self.log(f"检测到塞利亚: {len(sailiya_locations)} 个位置")
                    
                    if sailiya_locations:
                        self.log("检测到 sailiya.png，角色切换成功，重置状态")
                        # 重置导航器状态
                        self.navigator.clicked_youxicaidan = False
                        self.navigator.clicked_shijieditu = False
                        # 重置战斗器状态
                        self.fighter.qianjin_reached = False
                        self.fighter.boss_dead = False
                        self.fighter.has_applied_buff = False
                        self.fighter.reset_speed_detection()
                        return True
                    else:
                        self.log("未检测到 sailiya.png，切换可能失败")
                        return False
                else:
                    self.log("未检测到 xuanzejuese_jiemian.png，切换失败")
                    return False
                    
        except Exception as e:
            self.log(f"角色切换过程中出错: {e}")
            return False

    def _check_zhongmochongbaizhe_map(self, gray_frame):
        """检查是否在zhongmochongbaizhe地图中"""
        try:
            # 使用模板匹配检测zhongmochongbaizhe地图
            if hasattr(self.fighter, 'monsters') and 'zhongmochongbaizhe' in self.fighter.monsters:
                template = self.fighter.monsters['zhongmochongbaizhe']['template']
                if template is not None:
                    locations = self.fighter.utils.detect_template(gray_frame, template, threshold=0.8)
                    return len(locations) > 0

            # 如果没有模板，使用YOLO检测
            if self.yolo_model is not None:
                frame_rgb = cv2.cvtColor(cv2.cvtColor(gray_frame, cv2.COLOR_GRAY2BGR), cv2.COLOR_BGR2RGB)
                results = self.yolo_model.predict(frame_rgb)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name == 'zhongmochongbaizhe':
                                return True

            return False

        except Exception as e:
            print(f"检测zhongmochongbaizhe地图时出错: {e}")
            return False

    def run_automation(self, stop_event, total_roles, log_func):
        """运行深渊地图自动化 - 完整的zhongmochongbaizhe实现"""
        self.stop_event = stop_event
        self.log = log_func
        self.total_roles = total_roles
        self.current_role = 0
        self.characters_completed = 0

        self.log(f"开始深渊地图自动化（zhongmochongbaizhe），总角色数: {total_roles}")

        game_window = self.get_game_window()
        if not game_window:
            self.log("无法找到游戏窗口")
            return

        region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
        character_switch_requested = False

        while not stop_event.is_set():
            try:
                with mss.mss() as sct:
                    screenshot = sct.grab(region)
                    frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

                # 首先检查是否在zhongmochongbaizhe地图中
                zhongmo_detected = self._check_zhongmochongbaizhe_map(gray_frame)

                if zhongmo_detected:
                    # 在zhongmochongbaizhe地图中，直接进行战斗逻辑，跳过城镇检测
                    self.log("在zhongmochongbaizhe地图中，执行战斗逻辑")
                    frame_with_detections, should_switch_character = self.fighter.fight_monsters(frame, gray_frame)

                    if should_switch_character:
                        self.log("检测到角色切换请求，检查角色数量设置")
                        
                        # 增加已完成角色数
                        self.characters_completed += 1
                        self.current_role += 1
                        
                        self.log(f"当前角色刷图完成 ({self.characters_completed}/{self.total_roles})")
                        
                        # 检查是否还有更多角色需要切换
                        if self.characters_completed < self.total_roles:
                            self.log(f"还有 {self.total_roles - self.characters_completed} 个角色，开始角色切换")
                            character_switch_requested = True

                            # 调用完整的角色切换流程
                            switch_success = self.switch_role(game_window)
                            
                            if switch_success:
                                self.log(f"角色切换成功，继续下个角色 ({self.characters_completed + 1}/{self.total_roles})")
                            else:
                                self.log("角色切换失败，将在下次循环重试")
                            
                            character_switch_requested = False
                        else:
                            self.log(f"所有 {self.total_roles} 个角色已刷图完成，停止自动化")
                            break  # 退出主循环
                else:
                    # 不在zhongmochongbaizhe地图中，进行导航逻辑
                    in_town = self.navigator.move_to_shenyuan_map(frame, gray_frame)
                    if in_town:
                        self.log("在城镇中，继续导航...")

                time.sleep(0.05)  # 🔥 主循环大幅优化：从1秒减到50ms，提升20倍响应速度

            except Exception as e:
                self.log(f"深渊地图自动化错误: {e}")
                import traceback
                self.log(f"详细错误信息: {traceback.format_exc()}")
                time.sleep(2)

        self.log("深渊地图自动化结束")

    def fight_monsters_with_yolo(self, frame):
        """使用YOLO检测并攻击怪物"""
        try:
            if self.yolo_model is None:
                return

            # 转换为RGB格式供YOLO使用
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # 检测怪物
            monsters = self.fighter.attacker.detect_monsters(frame_rgb)

            if monsters:
                # 优先攻击Boss
                bosses = [m for m in monsters if m['type'] == 'boss']
                regular_monsters = [m for m in monsters if m['type'] == 'monster']

                if bosses:
                    for boss in bosses:
                        self.log(f"检测到Boss，位置: ({boss['x']}, {boss['y']})")
                        x1, y1, x2, y2 = boss['bbox']
                        self.fighter.attack_boss_advanced(frame, x1, y1, x2, y2)
                        break  # 一次只攻击一个Boss

                elif regular_monsters:
                    # 选择最近的怪物
                    closest_monster = min(regular_monsters,
                                        key=lambda m: (m['x'] - 533)**2 + (m['y'] - 300)**2)  # 屏幕中心大约是(533, 300)

                    self.log(f"检测到小怪，位置: ({closest_monster['x']}, {closest_monster['y']})")
                    x1, y1, x2, y2 = closest_monster['bbox']
                    self.fighter.attack_monster_advanced(frame, x1, y1, x2, y2)

        except Exception as e:
            self.log(f"YOLO战斗检测错误: {e}")


if __name__ == "__main__":
    # 测试代码
    automator = ShenyuanAutomator()
    print("深渊地图模块测试完成")
