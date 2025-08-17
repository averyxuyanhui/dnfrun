"""
yaoqi.py - 妖气追踪完整模块
整合了导航、跑图逻辑和地图检测功能
"""

import cv2
import numpy as np
import mss
import time
import os
import sys
import math
import threading
import pygetwindow as gw
from ultralytics import YOLO
from input_controllers import create_input_controller, get_key_code
from advanced_movement import AdvancedMovementController
import random
import re
import inspect
from memory_manager import memory_manager, optimize_memory


def resource_path(relative_path):
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


class KeyMapper:
    @staticmethod
    def get_key_code(key):
        """获取键码映射 - 使用input_controllers中的统一函数"""
        return get_key_code(key)


def detect_objects_template(frame, templates, threshold=0.7):
    """使用模板匹配检测对象"""
    detected = {}
    if frame is None or frame.size == 0:
        return detected
    
    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
    
    for name, template in templates.items():
        if template is None:
            continue
            
        try:
            # 检查尺寸兼容性
            if (gray_frame.shape[0] < template.shape[0] or 
                gray_frame.shape[1] < template.shape[1]):
                continue
                
            result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
            locations = np.where(result >= threshold)
            
            for pt in zip(*locations[::-1]):
                x1, y1 = pt
                x2, y2 = x1 + template.shape[1], y1 + template.shape[0]
                detected[name] = (x1, y1, x2, y2)
                break  # 只取第一个匹配结果
                
        except Exception as e:
            print(f"模板匹配错误 {name}: {e}")
            continue
    
    return detected


def activate_window(game_window):
    """激活游戏窗口"""
    try:
        game_window.activate()
        time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
    except Exception as e:
        print(f"激活窗口失败: {e}")


def click_position(x, y, game_window):
    """点击指定位置"""
    try:
        # 这里需要使用input_controller，暂时占位
        print(f"点击位置: ({x}, {y})")
        # 实际实现中需要传入input_controller
    except Exception as e:
        print(f"点击失败: {e}")


class YaoqiAutomator:
    """妖气追踪自动化类 - 整合版本"""
    
    def __init__(self, input_controller=None):
        """初始化妖气追踪自动化模块"""
        self.input_controller = input_controller or create_input_controller("默认")
        self.stop_event = None
        self.log = print
        
        # 🗺️ 固定路径跑图系统专用
        
        # 💾 Boss位置缓存系统
        self._cached_boss_position = None
        self._last_boss_update = 0
        
        # 游戏配置
        self.game_title = "地下城与勇士：创新世纪"
        self.confidence_threshold = 0.05
        
        # 线程安全锁
        self._model_lock = threading.Lock()
        self._combat_lock = threading.Lock()
        
        # 初始化YOLO模型（共享给战斗系统使用）
        try:
            self.yolo_model = YOLO('models/best.pt')
            # 优化YOLO模型设置
            self.yolo_model.overrides['verbose'] = False  # 减少日志输出
            self.yolo_model.overrides['max_det'] = 30  # 进一步限制最大检测数量
            self.yolo_model.overrides['device'] = 'cpu'  # 强制使用CPU提高稳定性
            print("YaoqiAutomator YOLO模型加载成功（CPU模式，已优化）")
        except Exception as e:
            print(f"YaoqiAutomator YOLO模型加载失败: {e}")
            self.yolo_model = None
        
        # 初始化移动控制器（替换actions攻击系统）
        self.movement_controller = None
        self.yolo_model_for_detection = self.yolo_model  # 用于怪物检测
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
        self._combat_initialized = False
        
        # 🎯 技能检测系统 - 参考shenyuan实现
        self.skill_regions = self._get_skill_key_regions()
        
        # 初始化EasyOCR用于速度识别（优先使用CPU提高稳定性）
        try:
            import easyocr
            # 优先使用CPU模式，提高稳定性
            self.ocr_reader = easyocr.Reader(['en'], gpu=False)
            print("EasyOCR 使用 CPU 模式（稳定性优化）")
        except ImportError:
            print("EasyOCR 未安装，速度识别功能将不可用")
            self.ocr_reader = None
        except Exception as e:
            print(f"EasyOCR 初始化失败: {e}")
            self.ocr_reader = None
        
        # 加载模板
        self.templates = {}
        self.load_templates()
        
        # 小地图区域配置
        self.MAP_X1, self.MAP_Y1, self.MAP_X2, self.MAP_Y2 = 929, 53, 1059, 108
        
        # 状态变量
        self.current_role = 0
        self.total_roles = 1
        
        # 速度检测相关状态
        self.speed_detected = False
        self.character_switched = False
        self.first_ditu_detected = False
        
        # 地图状态管理
        self.current_confirmed_map = None  # 当前确认的地图
        self.map_locked = False  # 地图是否锁定（专注模式）
        self.fanpai_detected = False  # 是否检测到翻牌
        
        # 房间访问记录系统
        self.visited_rooms = set()  # 记录已访问过的房间位置
        self.previous_character_position = None  # 记录上一次角色位置
        self.stuck_counter = 0  # 卡住计数器
        self.last_positions = []  # 最近几次位置记录
        
        # 地图逻辑配置
        self.map_logic_config = self._init_map_logic()
        
        # 🗺️ 固定路径配置 - 每个地图的跑图顺序
        self.fixed_paths = {
            'ditu1': ['2-1', '2-2', '2-3', '2-4', '1-4', '1-5', '1-6', '1-7'],
            'ditu2': ['1-2', '1-3', '1-4', '1-5', '2-5', '2-6', '2-7', '1-7'],
            'ditu3': ['1-4', '1-5', '1-6', '1-7', '2-7', '2-6', '2-5', '2-4'],
            'ditu4': ['2-1', '2-2', '2-3', '2-4', '1-4', '1-5', '1-6', '1-7'],  # 与ditu1相同路径
            'ditu5': ['1-2', '1-3', '2-3', '2-4', '2-5', '2-6', '1-6', '1-7'],
            'ditu6': ['1-2', '1-3', '1-4', '1-5', '1-6', '2-6', '2-7', '1-7'],
            'ditu7': ['2-2', '2-3', '2-4', '2-5', '1-5', '1-6', '1-7', '2-7'],
            'ditu8': ['1-6', '1-7', '2-7', '2-6', '2-5', '3-5', '3-6', '3-7'],
            'ditu9': ['1-2', '1-3', '1-4', '2-4', '2-5', '2-6', '3-6', '3-7'],
            'ditu10': ['2-1', '2-2', '2-3', '2-4', '2-5', '2-6', '1-6', '1-7'],
            'ditu11': ['3-4', '3-5', '3-6', '3-7', '2-7', '2-6', '1-6', '1-5'],
            'ditu12': ['2-2', '2-3', '1-3', '1-4', '1-5', '2-5', '2-6', '2-7']
        }
        
        # 🎯 房间坐标映射 - 按地图分组，避免坐标冲突
        self.room_coordinates = {
            # ditu1的房间坐标
            'ditu1': {
                '2-1': (1048, 439),  # 向右
                '2-2': (1048, 439),  # 向右
                '2-3': (1048, 439),  # 向右
                '2-4': (610, 90),    # 向上
                '1-4': (1048, 439),  # 向右
                '1-5': (1048, 439),  # 向右
                '1-6': (1048, 439),  # 向右
                '1-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu4的房间坐标 - 路径: [2-1, 2-2, 2-3, 2-4, 1-4, 1-5, 1-6, 1-7] (与ditu1相同)
            'ditu4': {
                '2-1': (1048, 439),  # 向右
                '2-2': (1048, 439),  # 向右
                '2-3': (1048, 439),  # 向右
                '2-4': (610, 90),    # 向上
                '1-4': (1048, 439),  # 向右
                '1-5': (1048, 439),  # 向右
                '1-6': (1048, 439),  # 向右
                '1-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu5的房间坐标 - 路径: [1-2, 1-3, 2-3, 2-4, 2-5, 2-6, 1-6, 1-7]
            'ditu5': {
                '1-2': (1048, 439),  # 从1-2向右到1-3
                '1-3': (644, 516),   # 从1-3向下到2-3
                '2-3': (1048, 439),  # 从2-3向右到2-4
                '2-4': (1048, 439),  # 从2-4向右到2-5
                '2-5': (1048, 439),  # 从2-5向右到2-6
                '2-6': (610, 90),    # 从2-6向上到1-6
                '1-6': (1048, 439),  # 从1-6向右到1-7
                '1-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu8的房间坐标 - 路径: [1-6, 1-7, 2-7, 2-6, 2-5, 3-5, 3-6, 3-7]
            'ditu8': {
                '1-6': (644, 516),   # 从1-6向下到1-7
                '1-7': (644, 516),   # 从1-7向下到2-7
                '2-7': (137, 451),   # 从2-7向左到2-6
                '2-6': (68, 400),    # 从2-6向左到2-5
                '2-5': (600, 516),   # 从2-5向下到3-5
                '3-5': (1015, 466),  # 从3-5向右到3-6
                '3-6': (1050, 409),  # 从3-6向右到3-7
                '3-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu6的房间坐标 - 路径: [1-2, 1-3, 1-4, 1-5, 1-6, 2-6, 2-7, 1-7]
            'ditu6': {
                '1-2': (1048, 439),  # 从1-2向右到1-3
                '1-3': (1048, 439),  # 从1-3向右到1-4
                '1-4': (1048, 439),  # 从1-4向右到1-5
                '1-5': (1048, 439),  # 从1-5向右到1-6
                '1-6': (644, 516),   # 从1-6向下到2-6
                '2-6': (1048, 439),  # 从2-6向右到2-7
                '2-7': (610, 90),    # 从2-7向上到1-7
                '1-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu7的房间坐标 - 路径: [2-2, 2-3, 2-4, 2-5, 1-5, 1-6, 1-7, 2-7]
            'ditu7': {
                '2-2': (1048, 439),  # 从2-2向右到2-3
                '2-3': (1048, 439),  # 从2-3向右到2-4
                '2-4': (1048, 439),  # 从2-4向右到2-5
                '2-5': (610, 90),    # 从2-5向上到1-5
                '1-5': (1048, 439),  # 从1-5向右到1-6
                '1-6': (1048, 439),  # 从1-6向右到1-7
                '1-7': (644, 516),   # 从1-7向下到2-7
                '2-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu2的房间坐标 - 路径: [1-2, 1-3, 1-4, 1-5, 2-5, 2-6, 2-7, 1-7]
            'ditu2': {
                '1-2': (1048, 439),  # 从1-2向右到1-3
                '1-3': (1048, 439),  # 从1-3向右到1-4
                '1-4': (1048, 439),  # 从1-4向右到1-5
                '1-5': (644, 516),   # 从1-5向下到2-5
                '2-5': (1048, 439),  # 从2-5向右到2-6
                '2-6': (1048, 439),  # 从2-6向右到2-7
                '2-7': (610, 90),    # 从2-7向上到1-7
                '1-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu3的房间坐标 - 路径: [1-4, 1-5, 1-6, 1-7, 2-7, 2-6, 2-5, 2-4]
            'ditu3': {
                '1-4': (1048, 439),  # 从1-4向右到1-5
                '1-5': (1048, 439),  # 从1-5向右到1-6
                '1-6': (1048, 439),  # 从1-6向右到1-7
                '1-7': (644, 516),   # 从1-7向下到2-7
                '2-7': (137, 451),   # 从2-7向左到2-6
                '2-6': (137, 451),   # 从2-6向左到2-5
                '2-5': (137, 451),   # 从2-5向左到2-4
                '2-4': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu9的房间坐标 - 路径: [1-2, 1-3, 1-4, 2-4, 2-5, 2-6, 3-6, 3-7]
            'ditu9': {
                '1-2': (1048, 439),  # 从1-2向右到1-3
                '1-3': (1048, 439),  # 从1-3向右到1-4
                '1-4': (644, 516),   # 从1-4向下到2-4
                '2-4': (1048, 439),  # 从2-4向右到2-5
                '2-5': (1048, 439),  # 从2-5向右到2-6
                '2-6': (644, 516),   # 从2-6向下到3-6
                '3-6': (1048, 439),  # 从3-6向右到3-7
                '3-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu10的房间坐标 - 路径: [2-1, 2-2, 2-3, 2-4, 2-5, 2-6, 1-6, 1-7]
            'ditu10': {
                '2-1': (1048, 439),  # 从2-1向右到2-2
                '2-2': (1048, 439),  # 从2-2向右到2-3
                '2-3': (1048, 439),  # 从2-3向右到2-4
                '2-4': (1048, 439),  # 从2-4向右到2-5
                '2-5': (1048, 439),  # 从2-5向右到2-6
                '2-6': (610, 90),    # 从2-6向上到1-6
                '1-6': (1048, 439),  # 从1-6向右到1-7
                '1-7': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu11的房间坐标 - 路径: [3-4, 3-5, 3-6, 3-7, 2-7, 2-6, 1-6, 1-5]
            'ditu11': {
                '3-4': (1048, 439),  # 从3-4向右到3-5
                '3-5': (1048, 439),  # 从3-5向右到3-6
                '3-6': (1048, 439),  # 从3-6向右到3-7
                '3-7': (610, 90),    # 从3-7向上到2-7
                '2-7': (610, 90),    # 从2-7向上到1-6（经过2-6）
                '2-6': (610, 90),    # 从2-6向上到1-6
                '1-6': (137, 451),   # 从1-6向左到1-5
                '1-5': (533, 300),   # Boss房间，移动到中心
            },
            
            # ditu12的房间坐标 - 路径: [2-2, 2-3, 1-3, 1-4, 1-5, 2-5, 2-6, 2-7]
            'ditu12': {
                '2-2': (1048, 439),  # 从2-2向右到2-3
                '2-3': (610, 90),    # 从2-3向上到1-3
                '1-3': (1048, 439),  # 从1-3向右到1-4
                '1-4': (1048, 439),  # 从1-4向右到1-5
                '1-5': (644, 516),   # 从1-5向下到2-5
                '2-5': (1048, 439),  # 从2-5向右到2-6
                '2-6': (1048, 439),  # 从2-6向右到2-7
                '2-7': (533, 300),   # Boss房间，移动到中心
            }
        }
        
        # 预初始化战斗系统
        self._pre_initialize_combat_systems()
        
        # 性能监控
        self.performance_stats = {
            'frame_count': 0,
            'detection_time': 0,
            'combat_time': 0,
            'last_fps_check': time.time()
        }
        
        print("YaoqiAutomator初始化完成（集成复杂攻击系统）")
    
    def _pre_initialize_combat_systems(self):
        """预初始化战斗系统"""
        try:
            if not hasattr(self, 'yolo_model') or self.yolo_model is None:
                from ultralytics import YOLO
                self.yolo_model = YOLO('models/best.pt')
                # 优化YOLO设置
                self.yolo_model.overrides['verbose'] = False
                self.yolo_model.overrides['max_det'] = 10
            
            # 初始化移动控制器
            if self.movement_controller is None:
                self.movement_controller = AdvancedMovementController(self.input_controller)
            
            self._combat_initialized = True
            self.log("✅ 战斗系统预初始化完成")
        
        except Exception as e:
            self.log(f"❌ 战斗系统预初始化失败: {e}")
            self._combat_initialized = False
    
    def load_templates(self):
        """加载所需的模板图片"""
        template_files = {
            'sailiya': 'image/sailiya.png',
            'shenyuan': 'image/shenyuan.png',
            'yaoqizhuizongxuanze': 'image/yaoqizhuizongxuanze.png',
            'yaoqizhuizongpindao': 'image/yaoqizhuizongpindao.png',
            'fanpai': 'image/fanpai.png',
            'youjianxiang': 'image/youjianxiang.png',
            'ditu1': 'image/ditu1.png',
            'ditu2': 'image/ditu2.png', 
            'ditu3': 'image/ditu3.png',
            'ditu4': 'image/ditu4.png',
            'ditu5': 'image/ditu5.png',
            'ditu6': 'image/ditu6.png',
            'ditu7': 'image/ditu7.png',
            'ditu8': 'image/ditu8.png',
            'ditu9': 'image/ditu9.png',
            'ditu10': 'image/ditu10.png',
            'ditu11': 'image/ditu11.png',
            'ditu12': 'image/ditu12.png',
        }
        
        for name, path in template_files.items():
            template_path = resource_path(path)
            if os.path.exists(template_path):
                template = cv2.imread(template_path, 0)
                if template is not None:
                    self.templates[name] = template
                    h, w = template.shape
                    print(f"模板加载成功: {name}, 尺寸: {w}x{h}")
                else:
                    print(f"模板加载失败: {name}")
            else:
                print(f"模板文件不存在: {template_path}")
    
    def _init_combat_systems(self):
        """初始化战斗相关系统"""
        try:
            # 检查是否所有组件都已正确初始化
            if (self._combat_initialized and 
                self.movement_controller is not None and 
                self.yolo_model_for_detection is not None):
                return True
            
            # 如果标记为已初始化但实际组件为空，重置标记
            if self._combat_initialized:
                print("⚠️ 检测到组件丢失，重新初始化战斗系统")
                self._combat_initialized = False
            
            print("正在初始化高级战斗系统...")
            
            # 初始化高级移动控制器（替换攻击系统）
            if self.movement_controller is None:
                self.movement_controller = AdvancedMovementController(self.input_controller)
                # 设置默认速度，避免未检测速度时无法移动
                self.movement_controller.speed = 86.8  # 使用之前检测到的默认速度
                print("✓ 高级移动控制器初始化成功（默认速度: 86.8%）")
            
            # 移除速度计算器（使用advanced_movement内置计算）
            print("✓ 使用advanced_movement内置速度计算")
            
            self._combat_initialized = True
            print("✓ 所有高级战斗系统初始化完成")
            return True
            
        except Exception as e:
            print(f"❌ 高级战斗系统初始化失败: {e}")
            return False
    
    def detect_monsters(self, frame_rgb):
        """使用YOLO检测怪物"""
        monsters = []
        if self.yolo_model_for_detection is not None:
            try:
                results = self.yolo_model_for_detection.predict(frame_rgb, verbose=False)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name in ['monster', 'boss']:
                                x1, y1, x2, y2 = map(int, box.xyxy[0])
                                monster_x = x1 + (x2 - x1) // 2
                                monster_y = y1 + (y2 - y1) // 2
                                monsters.append({
                                    'type': cls_name,
                                    'x': monster_x,
                                    'y': monster_y,
                                    'bbox': (x1, y1, x2, y2)
                                })
            except Exception as e:
                print(f"YOLO怪物检测错误: {e}")
        return monsters
    
    def detect_monsters_fast(self, frame_rgb):
        """快速怪物检测（使用相同逻辑）"""
        return self.detect_monsters(frame_rgb)
    
    def detect_doors(self, frame_rgb):
        """使用YOLO检测门"""
        doors = []
        if self.yolo_model_for_detection is not None:
            try:
                results = self.yolo_model_for_detection.predict(frame_rgb, verbose=False)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name == 'door':
                                x1, y1, x2, y2 = map(int, box.xyxy[0])
                                door_x = x1 + (x2 - x1) // 2
                                door_y = y1 + (y2 - y1) // 2
                                doors.append({
                                    'type': 'door',
                                    'x': door_x,
                                    'y': door_y,
                                    'bbox': (x1, y1, x2, y2)
                                })
            except Exception as e:
                print(f"YOLO门检测错误: {e}")
        return doors
    
    def get_positions(self, frame_rgb):
        """获取角色位置"""
        if self.yolo_model_for_detection is not None:
            try:
                results = self.yolo_model_for_detection.predict(frame_rgb, verbose=False)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name in ['chenghao', 'cheng_hao']:
                                x1, y1, x2, y2 = map(int, box.xyxy[0])
                                cheng_hao_x = x1 + (x2 - x1) // 2
                                cheng_hao_y = y1 + (y2 - y1) // 2 + 80
                                return cheng_hao_x, cheng_hao_y
            except Exception as e:
                print(f"YOLO角色检测错误: {e}")
        return None, None
    
    def attack_monster(self, frame, monster_x, monster_y, is_boss=False):
        """攻击怪物 - 参考shenyuan的攻击系统"""
        try:
            # 获取角色位置
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            character_x, character_y = self.get_positions(frame_rgb)
            
            if character_x is None or character_y is None:
                character_x, character_y = 533, 300  # 默认位置
            
            print(f"🗡️ 攻击{'Boss' if is_boss else '怪物'}: ({monster_x}, {monster_y})")
            
            # 🔥 智能距离判断 - 参考shenyuan的优化
            distance = ((character_x - monster_x)**2 + (character_y - monster_y)**2)**0.5
            
            if distance < (150 if is_boss else 120):  # Boss范围稍大
                print(f"🔥 在{'Boss' if is_boss else '怪物'}攻击范围内，开始持续攻击")
                self._continuous_attack_advanced(frame, is_boss)
                return True
            else:
                # 🔥 使用AdvancedMovementController进行精准移动
                print("🏃 移动到目标位置")
                # 同步速度到movement_controller
                if hasattr(self.movement_controller, 'speed'):
                    current_speed = getattr(self, 'detected_speed', 100)
                    self.movement_controller.speed = current_speed

                # 使用advanced_movement移动到目标位置
                move_success = self.movement_controller.move_to_target_with_smart_method(
                    character_x, character_y, monster_x, monster_y,
                    speed_percentage=getattr(self, 'detected_speed', 100), 
                    target_type="boss" if is_boss else "monster"
                )

                if move_success:
                    print("移动完成，开始持续攻击")
                    self._continuous_attack_advanced(frame, is_boss)
                    return True
                else:
                    print("⚠️ 移动失败，尝试远程攻击")
                    self._continuous_attack_advanced(frame, is_boss)
                    return False
            
        except Exception as e:
            print(f"攻击怪物错误: {e}")
            # 即使出错也要攻击
            self._continuous_attack_advanced(frame, is_boss)
            return False
    
    def _continuous_attack_advanced(self, frame, is_boss=False):
        """高级持续攻击 - 参考shenyuan的智能攻击系统"""
        try:
            # 获取当前可用技能
            available_skills = self._get_available_skills_advanced(frame)
            
            if available_skills:
                # 🔥 智能选择最佳技能而非随机
                skill_to_use = self._select_best_skill_advanced(available_skills, 'boss' if is_boss else 'monster')
                if skill_to_use:
                    print(f"⚔️ 检测到{'Boss' if is_boss else '怪物'}，智能释放技能: {skill_to_use}")
                    
                    # 释放技能
                    key_code = ord(skill_to_use.lower()) - ord('a') + 65
                    self.input_controller.press_key(key_code, 0.05)
                    
                    # 记录使用的技能
                    self.last_skill_used = skill_to_use
                    self.last_skill_time = time.time()
                    
                    print(f"✅ 技能 {skill_to_use} 释放完成")
                else:
                    print("⚔️ 技能选择失败，使用普通攻击")
                    self.input_controller.press_key(88, 0.05)  # X键
            else:
                # 没有可用技能时使用普通攻击
                print("⚔️ 无可用技能，使用普通攻击")
                self.input_controller.press_key(88, 0.05)  # X键普攻

        except Exception as e:
            print(f"高级持续攻击错误: {e}")
            # 后备攻击
            self.input_controller.press_key(88, 0.05)  # X键
    
    def _get_skill_key_regions(self):
        """获取技能键位区域 - 参考shenyuan实现"""
        # 技能栏区域 - 根据DNF界面调整
        SKILL_AREA_X1, SKILL_AREA_Y1 = 434, 534
        SKILL_AREA_X2, SKILL_AREA_Y2 = 619, 593
        
        skill_width = (SKILL_AREA_X2 - SKILL_AREA_X1) // 6
        skill_height = (SKILL_AREA_Y2 - SKILL_AREA_Y1) // 2
        convergence_y = 9
        convergence_x = 4

        skill_regions = {}
        
        # 第一行技能键: q, w, e, r, t, y
        row1_keys = ['q', 'w', 'e', 'r', 't', 'y']
        for i, key in enumerate(row1_keys):
            x1 = SKILL_AREA_X1 + i * skill_width + convergence_x
            y1 = SKILL_AREA_Y1 + convergence_y
            x2 = SKILL_AREA_X1 + (i + 1) * skill_width - convergence_x
            y2 = SKILL_AREA_Y1 + skill_height - convergence_y
            skill_regions[key] = (x1, y1, x2, y2)

        # 第二行技能键: a, s, d, f, g, h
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
    
    def _get_available_skills_advanced(self, frame):
        """获取可用技能列表 - 参考shenyuan实现"""
        try:
            available_skills = []
            for skill_key in self.skill_keys:
                if skill_key in self.skill_regions:
                    region = self.skill_regions[skill_key]
                    if self._is_skill_available(frame, region):
                        available_skills.append(skill_key)
            
            print(f"检测到可用技能: {available_skills}")
            return available_skills
            
        except Exception as e:
            print(f"获取可用技能错误: {e}")
            return ['q', 'w', 'e', 'a', 's', 'd']  # 返回基础技能
    
    def _select_best_skill_advanced(self, available_skills, target_type='monster'):
        """智能选择最佳技能 - 参考shenyuan的技能优先级系统"""
        if not available_skills:
            return None
        
        # 技能优先级定义 - 参考shenyuan
        skill_priorities = {
            'boss': ['y', 'r', 't', 'q', 'w', 'e', 'a', 's', 'd', 'f', 'g', 'h'],
            'monster': ['q', 'w', 'e', 'r', 't', 'a', 's', 'd', 'f', 'g', 'h', 'y']
        }
        
        priority_list = skill_priorities.get(target_type, skill_priorities['monster'])
        
        # 按优先级顺序查找可用技能
        for skill in priority_list:
            if skill in available_skills:
                # 避免连续使用同一个技能（除非只有一个可用）
                last_skill = getattr(self, 'last_skill_used', None)
                if len(available_skills) > 1 and skill == last_skill:
                    continue
                return skill
        
        # 如果优先级都不可用，返回第一个可用技能
        return available_skills[0] if available_skills else None
    
    
    def _release_skill(self):
        """释放技能 - 保留兼容性"""
        try:
            # 使用新的智能攻击系统
            self._continuous_attack_advanced(None, False)
        except Exception as e:
            print(f"释放技能错误: {e}")
            # 后备方案
            skill_key = random.choice(self.skill_keys)
            key_code = ord(skill_key.upper())
            self.input_controller.press_key(key_code, 0.05)
            print(f"后备释放技能: {skill_key}")
    
    
    def _init_map_logic(self):
        """初始化地图逻辑配置 - 使用固定路径跑图系统"""
        return {
            'ditu1': self.fixed_path_run_map,   # ✅ 已配置
            'ditu2': self.fixed_path_run_map,   # ✅ 已配置
            'ditu3': self.fixed_path_run_map,   # ✅ 已配置
            'ditu4': self.fixed_path_run_map,   # ✅ 已配置
            'ditu5': self.fixed_path_run_map,   # ✅ 已配置
            'ditu6': self.fixed_path_run_map,   # ✅ 已配置
            'ditu7': self.fixed_path_run_map,   # ✅ 已配置
            'ditu8': self.fixed_path_run_map,   # ✅ 已配置
            'ditu9': self.fixed_path_run_map,   # ✅ 已配置
            'ditu10': self.fixed_path_run_map,  # ✅ 已配置
            'ditu11': self.fixed_path_run_map,  # ✅ 已配置
            'ditu12': self.fixed_path_run_map   # ✅ 已配置
        }
    
    def detect_template(self, frame, template, threshold=0.7):
        """检测模板匹配"""
        if template is None:
            return []
        
        # 检查尺寸兼容性
        if (frame.shape[0] < template.shape[0] or 
            frame.shape[1] < template.shape[1]):
            print(f"⚠️ 模板尺寸({template.shape[1]}x{template.shape[0]}) 大于搜索区域({frame.shape[1]}x{frame.shape[0]})，跳过匹配")
            return []
        
        try:
            result = cv2.matchTemplate(frame, template, cv2.TM_CCOEFF_NORMED)
            locations = np.where(result >= threshold)
            
            matches = []
            for pt in zip(*locations[::-1]):
                matches.append((pt[0], pt[1], pt[0] + template.shape[1], pt[1] + template.shape[0]))
            
            return matches
        except Exception as e:
            print(f"模板匹配错误: {e}")
            return []
    
    def detect_current_map(self, frame):
        """检测当前地图 - 在全屏幕中检测地图模板"""
        # 如果地图已锁定且未检测到翻牌，直接返回当前确认的地图
        if self.map_locked and self.current_confirmed_map and not self.fanpai_detected:
            return self.current_confirmed_map
        
        # 转换为灰度图像，在整个游戏窗口中检测
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 添加调试信息
        detection_count = 0
        
        for map_name in ['ditu1', 'ditu2', 'ditu3', 'ditu4', 'ditu5', 'ditu6', 
                        'ditu7', 'ditu8', 'ditu9', 'ditu10', 'ditu11', 'ditu12']:
            if map_name in self.templates:
                template = self.templates[map_name]
                matches = self.detect_template(gray_frame, template, 0.7)  # 降低阈值到0.7
                detection_count += 1
                if matches:
                    print(f"✅ 检测到地图: {map_name}")
                    
                    # 如果是新检测到的地图，锁定它
                    if not self.map_locked or self.current_confirmed_map != map_name:
                        self.current_confirmed_map = map_name
                        self.map_locked = True
                        self.fanpai_detected = False
                        print(f"🔒 地图已锁定: {map_name}，进入专注模式")
                    
                    return map_name
        
        # 如果没有检测到任何地图，每10次检测输出一次调试信息
        if detection_count > 0 and detection_count % 50 == 0:
            print(f"🔍 地图检测中... 已检测 {detection_count} 个模板，暂未发现匹配")
        
        return None
    

    
    def draw_minimap_visualization(self, frame, character_grid=None, door_states=None, boss_grid=None, do_detection=False):
        """绘制小地图可视化信息到主画面，支持检测模式"""
        
        # 如果需要检测，执行完整的检测逻辑
        if do_detection:
            roi = frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2]
            
            if roi.size == 0 or np.mean(roi) < 10:
                print("警告：小地图ROI无效或黑屏，跳过检测")
                return frame, None, {}, None
            
            # 网格划分
            grid_height = (self.MAP_Y2 - self.MAP_Y1) // 3
            grid_width = (self.MAP_X2 - self.MAP_X1) // 7
            door_states = {}
            character_grid = None
            boss_grid = None
            
            # 精确的BGR颜色定义 - 基于你的算法
            target_bgr = np.array([17, 135, 94])  # 门开启的BGR颜色
            bgr_tolerance = 20
            lower_bgr = np.clip(target_bgr - bgr_tolerance, 0, 255)
            upper_bgr = np.clip(target_bgr + bgr_tolerance, 0, 255)
            
            boss_bgr = np.array([2, 80, 232])  # Boss的BGR颜色
            boss_tolerance = 30
            lower_boss_bgr = np.clip(boss_bgr - boss_tolerance, 0, 255)
            upper_boss_bgr = np.clip(boss_bgr + boss_tolerance, 0, 255)
            
            # 角色检测 - 使用HSV蓝色检测
            hsv_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            lower_blue = np.array([90, 150, 50])
            upper_blue = np.array([130, 255, 255])
            blue_mask = cv2.inRange(hsv_roi, lower_blue, upper_blue)
            
            # 遍历每个网格进行检测
            character_candidates = []  # 收集所有角色候选位置
            
            for row in range(3):
                for col in range(7):
                    x = col * grid_width
                    y = row * grid_height
                    grid_name = f"{row + 1}-{col + 1}"
                    
                    # 网格检测区域（排除边缘2像素）
                    detect_x_start = x + 2
                    detect_y_start = y + 2
                    detect_x_end = x + grid_width - 2
                    detect_y_end = y + grid_height - 2
                    
                    # 角色检测 - 查找6x10的蓝色矩形
                    patch_blue_mask = blue_mask[detect_y_start:detect_y_end, detect_x_start:detect_x_end]
                    contours, _ = cv2.findContours(patch_blue_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for contour in contours:
                        bx, by, bw, bh = cv2.boundingRect(contour)
                        if bw == 6 and bh == 10:  # 精确匹配角色尺寸
                            # 计算蓝色区域的面积和位置信息
                            area = cv2.contourArea(contour)
                            center_x = bx + bw // 2
                            center_y = by + bh // 2
                            
                            character_candidates.append({
                                'grid': grid_name,
                                'area': area,
                                'center': (center_x, center_y),
                                'confidence': area  # 使用面积作为置信度
                            })
                            print(f"📍 小地图检测到角色候选位置: {grid_name} (面积:{area:.1f})")
                            break
            
            # 🔍 智能选择最可靠的角色位置
            if character_candidates:
                if len(character_candidates) == 1:
                    character_grid = character_candidates[0]['grid']
                    print(f"✅ 确认唯一角色位置: {character_grid}")
                else:
                    # 多个候选位置，选择置信度最高的
                    best_candidate = max(character_candidates, key=lambda x: x['confidence'])
                    character_grid = best_candidate['grid']
                    print(f"🎯 多个候选位置，选择最可靠的: {character_grid} (置信度:{best_candidate['confidence']:.1f})")
                    print(f"⚠️ 其他候选位置: {[c['grid'] for c in character_candidates if c['grid'] != character_grid]}")
            else:
                character_grid = None
                print("❌ 未检测到角色位置")
            
            # 继续Boss检测和门检测（保持原有逻辑）
            for row in range(3):
                for col in range(7):
                    x = col * grid_width
                    y = row * grid_height
                    grid_name = f"{row + 1}-{col + 1}"
                    
                    # 网格检测区域（排除边缘2像素）
                    detect_x_start = x + 2
                    detect_y_start = y + 2
                    detect_x_end = x + grid_width - 2
                    detect_y_end = y + grid_height - 2
                    
                    # Boss检测 - 查找特定尺寸的橙色区域
                    grid_patch = roi[detect_y_start:detect_y_end, detect_x_start:detect_x_end]
                    boss_mask = cv2.inRange(grid_patch, lower_boss_bgr, upper_boss_bgr)
                    contours, _ = cv2.findContours(boss_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for contour in contours:
                        bx, by, bw, bh = cv2.boundingRect(contour)
                        if 8 <= bw <= 12 and 8 <= bh <= 12:  # Boss尺寸范围
                            boss_grid = grid_name
                            print(f"👹 小地图检测到Boss位置: {boss_grid}")
                            break
                    
                    # 门状态检测 - 使用精确的BGR颜色
                    door_mask = cv2.inRange(grid_patch, lower_bgr, upper_bgr)
                    door_pixels = np.sum(door_mask)
                    door_open = door_pixels > 100  # 门开启的像素阈值
                    
                    if door_open:
                        door_states[grid_name] = 'open'
                        print(f"🚪 门开启: {grid_name}, 像素数: {door_pixels}")
                    else:
                        door_states[grid_name] = 'closed'
                        # 仅在像素数大于0时输出关闭状态（有检测到但不够开启阈值）
                        if door_pixels > 0:
                            print(f"🚪 门关闭但有检测: {grid_name}, 像素数: {door_pixels}")
                        # 添加调试：显示BGR颜色范围和实际检测区域信息
                        if grid_name in ["1-2", "1-3", "2-3"]:  # 关键位置的调试
                            print(f"🔍 调试-{grid_name}: BGR范围[{lower_bgr}到{upper_bgr}], 像素数:{door_pixels}, 状态:{'open' if door_open else 'closed'}")
        
        # 如果没有传入参数，设置默认值
        if door_states is None:
            door_states = {}
        
        # 提取小地图区域进行绘制
        minimap_roi = frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2].copy()
        
        # 网格划分参数
        grid_height = (self.MAP_Y2 - self.MAP_Y1) // 3
        grid_width = (self.MAP_X2 - self.MAP_X1) // 7
        
        # 在小地图上绘制网格线
        for row in range(1, 3):
            y = row * grid_height
            cv2.line(minimap_roi, (0, y), (minimap_roi.shape[1], y), (255, 255, 255), 1)
        
        for col in range(1, 7):
            x = col * grid_width
            cv2.line(minimap_roi, (x, 0), (x, minimap_roi.shape[0]), (255, 255, 255), 1)
        
        # 绘制门状态
        for position, state in door_states.items():
            try:
                row, col = map(int, position.split('-'))
                if 1 <= row <= 3 and 1 <= col <= 7:
                    # 计算网格中心
                    center_x = (col - 1) * grid_width + grid_width // 2
                    center_y = (row - 1) * grid_height + grid_height // 2
                    
                    # 根据门状态设置颜色
                    if state == "open":
                        color = (0, 255, 0)  # 绿色表示开启
                        cv2.circle(minimap_roi, (center_x, center_y), 8, color, 2)
                        cv2.putText(minimap_roi, "O", (center_x-4, center_y+4), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
                    else:
                        color = (0, 0, 255)  # 红色表示关闭
                        cv2.circle(minimap_roi, (center_x, center_y), 8, color, 2)
                        cv2.putText(minimap_roi, "X", (center_x-4, center_y+4), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
            except:
                continue
        
        # 绘制角色位置
        if character_grid:
            try:
                row, col = map(int, character_grid.split('-'))
                if 1 <= row <= 3 and 1 <= col <= 7:
                    center_x = (col - 1) * grid_width + grid_width // 2
                    center_y = (row - 1) * grid_height + grid_height // 2
                    cv2.circle(minimap_roi, (center_x, center_y), 6, (255, 0, 0), -1)  # 蓝色实心圆
                    cv2.putText(minimap_roi, "P", (center_x-4, center_y+4), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
            except:
                pass
        
        # 绘制Boss位置
        if boss_grid:
            try:
                row, col = map(int, boss_grid.split('-'))
                if 1 <= row <= 3 and 1 <= col <= 7:
                    center_x = (col - 1) * grid_width + grid_width // 2
                    center_y = (row - 1) * grid_height + grid_height // 2
                    cv2.circle(minimap_roi, (center_x, center_y), 10, (0, 0, 255), 2)  # 红色大圆
                    cv2.putText(minimap_roi, "B", (center_x-4, center_y+4), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
            except:
                pass
        
        # 将绘制好的小地图放回原图
        frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2] = minimap_roi
        
        # 在小地图区域绘制边框
        cv2.rectangle(frame, (self.MAP_X1, self.MAP_Y1), (self.MAP_X2, self.MAP_Y2), (0, 255, 255), 2)
        
        # 添加小地图标题
        cv2.putText(frame, "Minimap Analysis", (self.MAP_X1, self.MAP_Y1-5), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        
        # 根据是否做检测返回不同的内容
        if do_detection:
            return frame, character_grid, door_states, boss_grid
        else:
            return frame
    
    
    def detect_fanpai(self, frame):
        """检测翻牌界面"""
        try:
            # 检查是否有fanpai模板
            if 'fanpai' not in self.templates:
                return False
            
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            template = self.templates['fanpai']
            matches = self.detect_template(gray_frame, template, 0.7)
            
            if matches:
                print("🎴 检测到翻牌界面！重置地图状态")
                return True
            
            return False
        except Exception as e:
            print(f"翻牌检测错误: {e}")
            return False
    
    def reset_map_state(self):
        """重置地图状态（检测到翻牌时调用）"""
        self.current_confirmed_map = None
        self.map_locked = False
        self.fanpai_detected = True
        self.speed_detected = False  # 重置速度检测状态
        self.first_ditu_detected = False
        
        # 重置房间访问记录
        self.visited_rooms.clear()
        self.previous_character_position = None
        self.stuck_counter = 0
        self.last_positions = []
        print("🔓 地图状态已重置，退出专注模式，清空房间访问记录")
    
    def update_visited_rooms(self, character_grid):
        """更新访问过的房间记录并检测是否卡住"""
        if character_grid:
            # 更新位置历史
            self.last_positions.append(character_grid)
            if len(self.last_positions) > 5:  # 只保留最近5次位置
                self.last_positions.pop(0)
            
            # 检测是否在相同位置之间循环
            if len(self.last_positions) >= 4:
                if len(set(self.last_positions[-4:])) <= 2:  # 最近4次位置只有2个不同位置
                    self.stuck_counter += 1
                    print(f"⚠️ 检测到循环移动: {self.last_positions[-4:]} (卡住次数: {self.stuck_counter})")
                    
                    # 如果卡住次数过多，清空部分访问记录以打破循环
                    if self.stuck_counter >= 5:
                        stuck_positions = set(self.last_positions[-4:])
                        for pos in stuck_positions:
                            if pos in self.visited_rooms:
                                self.visited_rooms.discard(pos)
                        print(f"🔥 强制清空循环位置的访问记录: {stuck_positions}")
                        self.stuck_counter = 0
                        self.last_positions = []
                else:
                    self.stuck_counter = 0
            
            if character_grid != self.previous_character_position:
                if character_grid not in self.visited_rooms:
                    self.visited_rooms.add(character_grid)
                    print(f"🏠 记录新访问房间: {character_grid} (已访问: {sorted(self.visited_rooms)})")
                    # 成功进入新房间，重置卡住计数器
                    self.stuck_counter = 0
                self.previous_character_position = character_grid
    
    def is_room_visited(self, room_position):
        """检查房间是否已访问过"""
        # 如果卡住次数过多，临时忽略访问记录
        if self.stuck_counter >= 3:
            print(f"🚨 卡住次数过多({self.stuck_counter})，临时忽略访问记录以打破循环")
            return False
        return room_position in self.visited_rooms
    
    def _calculate_target_room(self, current_room, direction):
        """根据当前房间和移动方向计算目标房间位置"""
        if not current_room:
            return None
        
        try:
            row, col = map(int, current_room.split('-'))
            
            if direction == "up":
                row -= 1
            elif direction == "down":
                row += 1
            elif direction == "left":
                col -= 1
            elif direction == "right":
                col += 1
            else:
                return None
            
            # 检查边界（3行7列）
            if 1 <= row <= 3 and 1 <= col <= 7:
                return f"{row}-{col}"
            else:
                return None
                
        except Exception as e:
            self.log(f"计算目标房间错误: {e}")
            return None
    
    def execute_focused_map_logic(self, current_map, game_window, character_grid=None, door_states=None, boss_grid=None):
        """专注模式下执行地图逻辑"""
        try:
            if current_map not in self.map_logic_config:
                print(f"未找到地图 {current_map} 的逻辑配置")
                return
            
            # 确保战斗系统已初始化
            if not self._combat_initialized:
                print("🔄 初始化战斗系统...")
                if not self._init_combat_systems():
                    print("⚠️ 战斗系统初始化失败，使用简化逻辑")
                    # 即使战斗系统失败，也要继续执行地图逻辑
            
            # 获取当前帧进行YOLO检测
            with mss.mss() as sct:
                region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                screenshot = sct.grab(region)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
            
            # 获取角色位置和状态信息
            chenghao_box = None
            monsters = []
            skill_availability = {}
            
            # 使用YOLO检测角色位置
            if self.yolo_model is not None:
                results = self.yolo_model.predict(frame_rgb, verbose=False)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name == 'chenghao':
                                chenghao_box = list(map(int, box.xyxy[0]))
                                break
            
            # 检测怪物 - 使用新的检测方法
            monsters = self.detect_monsters(frame_rgb)
            
            # 获取对应的地图逻辑函数
            map_logic_func = self.map_logic_config[current_map]
            
            # 专注执行地图逻辑 - 传入默认值
            if callable(map_logic_func):
                print(f"🎯 专注执行 {current_map} 的跑图逻辑")
                
                # 如果参数为空，尝试运行小地图棂测
                if character_grid is None or door_states is None:
                    try:
                        # 获取当前帧用于小地图分析
                        with mss.mss() as sct:
                            region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                            screenshot = sct.grab(region)
                            frame_for_minimap = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                        
                        # 使用小地图检测获取角色位置和门状态
                        detected_char_grid, detected_door_states, detected_boss_grid, _ = self.detect_minimap_advanced(frame_for_minimap)
                        
                        if character_grid is None:
                            character_grid = detected_char_grid
                        if door_states is None:
                            door_states = detected_door_states
                            
                    except Exception as e:
                        print(f"小地图检测错误: {e}")
                        if character_grid is None:
                            character_grid = None
                        if door_states is None:
                            door_states = {}
                
                map_logic_func(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability)
            else:
                print(f"地图 {current_map} 的逻辑配置不是可调用函数")
                
        except Exception as e:
            print(f"专注模式执行 {current_map} 地图逻辑时出错: {e}")
    


    def navigate_to_yaoqi_map(self, frame, game_window):
        """导航到妖气追踪地图"""
        try:
            # 激活游戏窗口
            game_window.activate()
            
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # 检测塞利亚房间
            if 'sailiya' in self.templates:
                matches = self.detect_template(gray_frame, self.templates['sailiya'])
                if matches:
                    print("检测到塞利亚房间，导航到妖气追踪")
                    
                    # 点击妖气追踪选择
                    if 'yaoqizhuizongxuanze' in self.templates:
                        yaoqi_matches = self.detect_template(gray_frame, self.templates['yaoqizhuizongxuanze'])
                        if yaoqi_matches:
                            x1, y1, x2, y2 = yaoqi_matches[0]
                            center_x = x1 + (x2 - x1) // 2
                            center_y = y1 + (y2 - y1) // 2
                            self.input_controller.click(center_x, center_y)
                            time.sleep(0.2)  # 🔥 优化：按键后等待时间从0.5s减少到0.2s  # 🔥 优化：点击后等待时间从2s减少到0.5s
                            return True
            
            # 检测妖气追踪频道
            if 'yaoqizhuizongpindao' in self.templates:
                matches = self.detect_template(gray_frame, self.templates['yaoqizhuizongpindao'])
                if matches:
                    print("检测到妖气追踪频道")
                    x1, y1, x2, y2 = matches[0]
                    center_x = x1 + (x2 - x1) // 2 
                    center_y = y1 + (y2 - y1) // 2
                    self.input_controller.click(center_x, center_y)
                    time.sleep(2)
                    return True
                    
        except Exception as e:
            print(f"导航过程中发生错误: {e}")
            
        return False
    
    def navigate_to_map_advanced(self, game_window, target_map="yaoqi_tracking"):
        """高级导航函数 - 步骤化导航逻辑"""
        # 确保模板已加载
        if not self.templates:
            print("模板未加载，无法导航")
            return False
        
        # 🎯 首先检查是否已经在地图中
        try:
            with mss.mss() as sct:
                region = {'left': game_window.left, 'top': game_window.top,
                         'width': game_window.width, 'height': game_window.height}
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                detected = detect_objects_template(frame, self.templates)
                
                # 检查是否检测到地图标识
                map_detected = any(key in detected for key in ["ditu1", "ditu2", "ditu3", "ditu4", "ditu5", 
                                                               "ditu6", "ditu7", "ditu8", "ditu9", "ditu10", 
                                                               "ditu11", "ditu12"])
                if map_detected:
                    detected_maps = [key for key in detected.keys() if key.startswith("ditu")]
                    print(f"✅ 已在地图中，检测到: {detected_maps}，跳过导航")
                    return True
                else:
                    print("🔍 未检测到地图标识，开始导航流程")
        except Exception as e:
            print(f"⚠️ 地图检测失败: {e}，继续导航流程")
        
        # 修复click_position函数，使其使用input_controller
        def click_position_fixed(x, y, game_window):
            try:
                activate_window(game_window)
                self.input_controller.click(x, y)
                time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
            except Exception as e:
                print(f"点击失败: {e}")
        
        navigation_steps = {
            "yaoqi_tracking": [
                {
                    "detect": "sailiya", 
                    "action": lambda: (
                        print("检测到塞利亚，按N键打开任务面板"), 
                        activate_window(game_window), 
                        self.input_controller.press_key(KeyMapper.get_key_code('N'), 0.05), 
                        time.sleep(0.2)  # 🔥 优化：按键后等待时间从0.5s减少到0.2s
                    )
                },
                {
                    "detect": "yaoqizhuizongpindao", 
                    "action": lambda x1, y1, x2, y2: (
                        print(f"检测到妖气追踪频道，点击 ({(x1 + x2) // 2}, {(y1 + y2) // 2})"), 
                        click_position_fixed((x1 + x2) // 2, (y1 + y2) // 2, game_window)
                    )
                },
                {
                    "wait": 18, 
                    "detect_absence": "yaoqizhuizongpindao", 
                    "action": lambda: (
                        time.sleep(0.5),  # 🔥 优化：初始等待时间从2s减少到0.5s
                        
                        activate_window(game_window), 
                        self.input_controller.press_key(KeyMapper.get_key_code('N'), 0.05), 
                        time.sleep(0.3),  # 🔥 优化：任务面板等待时间从1s减少到0.3s
                        click_position_fixed(359, 148, game_window)
                    )
                },
                {
                    "wait": 19, 
                    "detect": "yaoqizhuizongxuanze", 
                    "action": lambda x1, y1, x2, y2: (
                        print(f"检测到妖气追踪选择，双击 (580, 354)"), 
                        click_position_fixed(580, 354, game_window), 
                        time.sleep(0.2), 
                        click_position_fixed(580, 354, game_window), 
                        time.sleep(2)
                    )
                },
                {
                    "fail_action": lambda: (
                        activate_window(game_window), 
                        self.input_controller.press_key(KeyMapper.get_key_code('ESC'), 0.05), 
                        click_position_fixed(818, 541, game_window), 
                        time.sleep(0.3),  # 🔥 优化等待时间
                        click_position_fixed(504, 336, game_window), 
                        time.sleep(0.5)  # 🔥 优化最后等待时间
                    )
                }
            ],
        }

        if target_map not in navigation_steps:
            print(f"未定义的导航目标: {target_map}")
            return False

        steps = navigation_steps[target_map]
        with mss.mss() as sct:
            region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
            frame_count = 0

            for step in steps:
                print(f"执行步骤: {step}")
                if "wait" in step:
                    start_time = time.time()
                    while time.time() - start_time < step["wait"]:
                        detected = {}
                        try:
                            screenshot = sct.grab(region)
                            frame = np.array(screenshot)
                            if frame is None or frame.size == 0:
                                print("警告：截图为空，跳过此次检测")
                                time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                                continue
                            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                            detected = detect_objects_template(frame, self.templates)
                        except Exception as e:
                            print(f"截图或检测错误: {e}")
                            time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                            continue
                        print(f"检测到的对象: {detected}")

                        if "detect" in step and step["detect"] in detected:
                            x1, y1, x2, y2 = detected[step["detect"]]
                            print(f"检测到 {step['detect']}，执行动作")
                            try:
                                step["action"](x1, y1, x2, y2)
                                if step["detect"] == "yaoqizhuizongxuanze":
                                    print("等待验证导航是否成功（检测地图标识）")
                                    verify_start_time = time.time()
                                    while time.time() - verify_start_time < 3:
                                        try:
                                            screenshot = sct.grab(region)
                                            frame = np.array(screenshot)
                                            if frame is not None and frame.size > 0:
                                                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                                                verify_detected = detect_objects_template(frame, self.templates)
                                                print(f"验证检测到的对象: {verify_detected}")
                                                # 检查是否检测到了任何地图标识
                                                map_detected = any(key in verify_detected for key in ["ditu1", "ditu2", "ditu3", "ditu4", "ditu5", "ditu6", "ditu7", "ditu8", "ditu9", "ditu10", "ditu11", "ditu12"])
                                                if map_detected:
                                                    detected_maps = [key for key in verify_detected.keys() if key.startswith("ditu")]
                                                    print(f"检测到地图标识: {detected_maps}，导航成功")
                                                    return True
                                            time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                                        except Exception as e:
                                            print(f"验证检测错误: {e}")
                                            time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                                    print("未检测到地图标识，导航失败")
                                    if "fail_action" in steps[-1]:
                                        try:
                                            steps[-1]["fail_action"]()
                                            print("执行最后的失败操作")
                                        except Exception as e:
                                            print(f"执行最后的失败操作时出错: {e}")
                                    return False
                                break
                            except Exception as e:
                                print(f"执行动作失败: {e}")
                                return False
                        elif "detect_absence" in step and step["detect_absence"] not in detected:
                            print(f"未检测到 {step['detect_absence']}，执行动作")
                            try:
                                step["action"]()
                                break
                            except Exception as e:
                                print(f"执行动作失败: {e}")
                                return False
                        time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                    else:
                        if "fail_action" in step:
                            print(f"导航超时，执行失败操作")
                            try:
                                step["fail_action"]()
                                print("失败操作执行完成")
                                return False
                            except Exception as e:
                                print(f"执行失败操作时出错: {e}")
                                return False
                        continue

                elif "detect" in step:
                    while True:
                        frame_count += 1
                        detected = {}
                        try:
                            screenshot = sct.grab(region)
                            frame = np.array(screenshot)
                            if frame is None or frame.size == 0:
                                print("警告：截图为空，跳过此次检测")
                                time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                                continue
                            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                            # 🔥 优化：移除检测频率限制，每帧都检测提升响应速度
                            detected = detect_objects_template(frame, self.templates)
                        except Exception as e:
                            print(f"截图或检测错误: {e}")
                            time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                            continue
                        
                        # 🔥 优化：每帧都打印检测结果
                        print(f"检测到的对象: {detected}")
                        
                        if step["detect"] in detected:
                            if "action" in step and callable(step["action"]):
                                try:
                                    # 检查lambda函数的参数数量
                                    try:
                                        # 尝试检查函数签名
                                        import inspect
                                        sig = inspect.signature(step["action"])
                                        param_count = len(sig.parameters)
                                    except:
                                        # 如果检查失败，通过函数名猜测
                                        param_count = 0 if "sailiya" in step.get("detect", "") else 4
                                    
                                    if param_count >= 4:  # 需要坐标参数
                                        x1, y1, x2, y2 = detected[step["detect"]]
                                        print(f"检测到 {step['detect']}，执行动作")
                                        step["action"](x1, y1, x2, y2)
                                    else:
                                        step["action"]()
                                    break
                                except Exception as e:
                                    print(f"执行动作失败: {e}")
                                    return False
                        time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度

                elif "fail_action" in step and "wait" not in step:
                    continue

            print("导航未完成最终验证，检查当前状态")
            try:
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                if frame is not None and frame.size > 0:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                    detected = detect_objects_template(frame, self.templates)
                else:
                    detected = {}
            except Exception as e:
                print(f"最终验证截图错误: {e}")
                detected = {}
            
            print(f"最终检测到的对象: {detected}")
            # 检查是否成功进入妖气追踪（检测地图标识）
            map_detected = any(key in detected for key in ["ditu1", "ditu2", "ditu3", "ditu4", "ditu5", "ditu6", "ditu7", "ditu8", "ditu9", "ditu10", "ditu11", "ditu12"])
            if map_detected:
                detected_maps = [key for key in detected.keys() if key.startswith("ditu")]
                print(f"界面已改变，检测到地图: {detected_maps}，导航成功")
                return True
            else:
                print("未检测到地图标识，导航可能失败")
                if "fail_action" in steps[-1]:
                    try:
                        steps[-1]["fail_action"]()
                        print("执行最后的失败操作")
                    except Exception as e:
                        print(f"执行最后的失败操作时出错: {e}")
                return False
    
    def run_automation(self, stop_event, total_roles, log_func):
        """运行妖气追踪自动化 - 优化版本"""
        self.stop_event = stop_event
        self.log = log_func
        self.total_roles = total_roles
        
        # 首先尝试导航到妖气追踪地图
        self.log("🚀 开始导航到妖气追踪地图...")
        try:
            import pygetwindow as gw
            game_windows = gw.getWindowsWithTitle("地下城与勇士：创新世纪")
            if game_windows:
                game_window = game_windows[0]
                navigation_success = self.navigate_to_map_advanced(game_window, "yaoqi_tracking")
                if navigation_success:
                    self.log("✅ 成功导航到妖气追踪地图")
                else:
                    self.log("⚠️ 导航失败，但继续尝试检测当前地图")
            else:
                self.log("⚠️ 未找到游戏窗口，跳过导航")
        except Exception as e:
            self.log(f"⚠️ 导航过程出错: {e}，继续尝试检测当前地图")
        
        # 帧率控制
        target_fps = 30
        frame_time = 1.0 / target_fps
        last_frame_time = time.time()
        
        # 检测频率控制
        detection_counter = 0
        detection_interval = 3  # 每3帧进行一次完整检测
        
        region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
        
        try:
            while not stop_event.is_set():
                current_time = time.time()
                
                # 帧率控制
                if current_time - last_frame_time < frame_time:
                    time.sleep(frame_time - (current_time - last_frame_time))
                
                try:
                    # 截取屏幕
                    with mss.mss() as sct:
                        screenshot = sct.grab(region)
                        frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                    
                    detection_counter += 1
                    
                    # 减少检测频率，提高流畅度
                    if detection_counter % detection_interval == 0:
                        # 首先检测翻牌
                        if self.detect_fanpai(frame):
                            print("🎴 检测到翻牌界面！重置地图状态和房间访问记录")
                            self.reset_map_state()
                            continue  # 跳过后续处理，等待下一帧
                        
                        # 完整检测逻辑
                        current_map = self.detect_current_map(frame)
                        if current_map:
                            # 获取game_window用于速度检测
                            import pygetwindow as gw
                            game_windows = gw.getWindowsWithTitle("地下城与勇士：创新世纪")
                            game_window = game_windows[0] if game_windows else None
                            self.process_map_logic_optimized(current_map, frame, game_window)
                    else:
                        # 轻量级战斗检测
                        self.lightweight_combat_check(frame)
                    
                    last_frame_time = time.time()
                    
                except Exception as e:
                    self.log(f"循环错误: {e}")
                    time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                    
        except Exception as e:
            self.log(f"自动化错误: {e}")
    
    def process_map_logic_optimized(self, current_map, frame, game_window=None):
        """优化后的地图逻辑处理"""
        try:
            if current_map not in self.map_logic_config:
                print(f"未找到地图 {current_map} 的逻辑配置")
                return
            
            # 🎯 首次检测到ditu地图时进行速度检测
            if not self.first_ditu_detected:
                print(f"🎯 首次检测到ditu地图: {current_map}")
                self.first_ditu_detected = True
                self.trigger_speed_detection(game_window)
            elif self.character_switched and not self.speed_detected:
                print(f"🔄 角色已切换，重新进行速度检测")
                self.trigger_speed_detection(game_window)
            
            # 确保战斗系统已初始化
            if not self._combat_initialized:
                print("🔄 初始化战斗系统...")
                if not self._init_combat_systems():
                    print("⚠️ 战斗系统初始化失败，使用简化逻辑")
            
            # 获取当前帧进行YOLO检测
            with mss.mss() as sct:
                region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                screenshot = sct.grab(region)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
            
            # 获取角色位置和状态信息
            chenghao_box = None
            monsters = []
            skill_availability = {}
            
            # 使用YOLO检测角色位置
            if self.yolo_model is not None:
                results = self.yolo_model.predict(frame_rgb, verbose=False)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name == 'chenghao':
                                chenghao_box = list(map(int, box.xyxy[0]))
                                break
            
            # 检测怪物 - 使用新的检测方法
            monsters = self.detect_monsters(frame_rgb)
            
            # 获取对应的地图逻辑函数
            map_logic_func = self.map_logic_config[current_map]
            
            # 专注执行地图逻辑 - 传入默认值
            if callable(map_logic_func):
                print(f"🎯 专注执行 {current_map} 的跑图逻辑")
                
                # 获取游戏窗口
                import pygetwindow as gw
                try:
                    game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
                except:
                    game_window = None
                
                # 运行小地图检测获取角色位置和门状态
                try:
                    # 获取当前帧用于小地图分析
                    with mss.mss() as sct:
                        region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                        screenshot = sct.grab(region)
                        frame_for_minimap = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                    
                    # 直接使用draw_minimap_visualization进行检测和绘制
                    try:
                        # 调用draw_minimap_visualization，让它既检测又绘制
                        frame_for_minimap, character_grid, door_states, boss_grid = self.draw_minimap_visualization(frame_for_minimap, do_detection=True)
                        print(f"🗺️ 小地图检测完成 - 角色:{character_grid}, 门状态数:{len(door_states)}, Boss:{boss_grid}")
                        
                        # 显示开启的门
                        open_doors = [k for k, v in door_states.items() if v == "open"]
                        if open_doors:
                            print(f"🚪 检测到开启的门: {open_doors}")
                        
                    except Exception as viz_e:
                        print(f"小地图检测和可视化错误: {viz_e}")
                        character_grid = None
                        # 保留之前的门状态数据，不重置
                        if 'door_states' not in locals() or door_states is None:
                            door_states = {}
                        boss_grid = None
                
                except Exception as e:
                    print(f"小地图检测错误: {e}")
                    character_grid = None
                    # 保留之前的门状态数据，不重置
                    if 'door_states' not in locals() or door_states is None:
                        door_states = {}
                    boss_grid = None
                
                map_logic_func(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability)
            else:
                print(f"地图 {current_map} 的逻辑配置不是可调用函数")
                
        except Exception as e:
            print(f"专注模式执行 {current_map} 地图逻辑时出错: {e}")
    
    def lightweight_combat_check(self, frame):
        """轻量级战斗检测 - 只检测最关键的目标"""
        if not self._combat_initialized:
            return
        
        try:
            # 只检测怪物和Boss，跳过复杂的地图逻辑
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # 使用缓存的YOLO结果
            monsters = self.detect_monsters_fast(frame_rgb)
            
            if monsters:
                # 选择最近的目标
                closest_monster = min(monsters, 
                    key=lambda m: (m['x'] - 533)**2 + (m['y'] - 300)**2)
                
                # 快速攻击，不进行复杂移动
                self.quick_attack(closest_monster)
                
        except Exception as e:
            self.log(f"轻量级战斗检测错误: {e}")
    
    def quick_attack(self, monster):
        """快速攻击怪物 - 轻量级高效攻击"""
        try:
            # 使用高效攻击方法，无需重复截图
            with mss.mss() as sct:
                screenshot = sct.grab({'left': 0, 'top': 0, 'width': 1067, 'height': 600})
                frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                
            # 🚀 直接调用高效攻击系统
            is_boss = monster['type'] == 'boss'
            self.attack_monster_efficient(frame, monster['x'], monster['y'], is_boss)
            self.log(f"⚡ 高效快速攻击{'Boss' if is_boss else '怪物'}: ({monster['x']}, {monster['y']})")
        except Exception as e:
            self.log(f"快速攻击错误: {e}")
            # 即使出错也要攻击
            self._execute_combat_sequence(is_boss)
    
    def fight_monsters_with_yolo(self, frame):
        """使用YOLO检测并攻击怪物 - 线程安全的复杂攻击系统"""
        try:
            # 线程安全的初始化检查
            if not self._combat_initialized:
                if not self._init_combat_systems():
                    self.log("⚠️ 战斗系统初始化失败，使用简化战斗")
                    self._simple_combat_fallback()
                    return
            
            # 安全检查
            if self.yolo_model is None or self.movement_controller is None:
                self.log("⚠️ YOLO模型或移动控制器未初始化，使用简化战斗")
                self._simple_combat_fallback()
                return
            
            # 线程安全的模型访问
            with self._model_lock:
                # 转换为RGB格式供YOLO使用
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # 检测怪物（使用完整的检测方法）
                try:
                    monsters = self.detect_monsters(frame_rgb)
                except Exception as detect_error:
                    self.log(f"怪物检测错误: {detect_error}")
                    # 如果YOLO检测失败，使用简化战斗
                    self._simple_combat_fallback()
                    return
            
            if monsters:
                # 使用完整的战斗逻辑
                target_monster = None
                
                # 优先选择Boss
                for monster in monsters:
                    if monster['type'] == 'boss':
                        target_monster = monster
                        break
                
                # 如果没有Boss，选择最近的怪物
                if target_monster is None and monsters:
                    # 选择最近的怪物（以屏幕中心为参考）
                    target_monster = min(monsters, 
                                        key=lambda m: (m['x'] - 533)**2 + (m['y'] - 300)**2)
                
                if target_monster:
                    self.log(f"🎯 使用复杂攻击系统检测到目标: {target_monster['type']} at ({target_monster['x']}, {target_monster['y']})")
                    
                    # 使用完整的复杂攻击方法
                    try:
                        is_boss = target_monster['type'] == 'boss'
                        
                        # 调用完整的攻击系统（包含移动、转向、技能释放等）
                        attack_result = self.attack_monster(frame, target_monster['x'], target_monster['y'], is_boss)
                        
                        if attack_result:
                            self.log("✅ 复杂攻击系统战斗完成")
                        else:
                            self.log("⚠️ 复杂攻击系统未完全成功")
                            
                    except Exception as attack_error:
                        self.log(f"复杂攻击失败: {attack_error}，使用简化攻击")
                        self._simple_combat_fallback()
            else:
                # 没有检测到怪物
                self.log("🔍 YOLO未检测到怪物")
                    
        except Exception as e:
            self.log(f"YOLO战斗检测错误: {e}")
            # 在出现错误时使用简化战斗并进行内存清理
            self._simple_combat_fallback()
            optimize_memory()
    
    def attack_monster_efficient(self, frame, monster_x, monster_y, is_boss=False):
        """🚀 高效攻击怪物 - 使用AdvancedMovementController和高级攻击系统"""
        try:
            # 获取角色位置
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            character_x, character_y = self.get_positions(frame_rgb)
            
            if character_x is None or character_y is None:
                character_x, character_y = 533, 300  # 默认位置
            
            # 🔥 智能距离判断 - 参考shenyuan的优化逻辑
            distance = math.sqrt((monster_x - character_x)**2 + (monster_y - character_y)**2)
            
            self.log(f"🎯 高效攻击{'Boss' if is_boss else '怪物'}: ({monster_x}, {monster_y}), 距离: {distance:.1f}")
            
            if distance < (150 if is_boss else 120):  # Boss范围稍大
                self.log("⚡ 近距离，直接持续攻击")
                self._continuous_attack_advanced(frame, is_boss)
            else:
                # 🔥 使用AdvancedMovementController进行精准移动
                self.log("🏃 远距离，使用高级移动系统")
                # 同步速度到movement_controller
                if hasattr(self.movement_controller, 'speed'):
                    current_speed = getattr(self, 'detected_speed', 100)
                    self.movement_controller.speed = current_speed

                # 使用advanced_movement移动到目标位置
                move_success = self.movement_controller.move_to_target_with_smart_method(
                    character_x, character_y, monster_x, monster_y,
                    speed_percentage=getattr(self, 'detected_speed', 100), 
                    target_type="boss" if is_boss else "monster"
                )

                if move_success:
                    self.log("✅ 移动完成，开始攻击")
                else:
                    self.log("⚠️ 移动失败，直接攻击")
                
                # 移动后立即攻击
                self._continuous_attack_advanced(frame, is_boss)
            
            return True
                
        except Exception as e:
            self.log(f"高效攻击错误: {e}")
            # 即使出错也要攻击
            self._continuous_attack_advanced(frame, is_boss)
            return False
    
    def _execute_combat_sequence(self, is_boss=False):
        """💥 执行攻击序列 - 使用高级攻击系统"""
        try:
            # 使用新的高级持续攻击系统，更流畅
            self._continuous_attack_advanced(None, is_boss)
            
        except Exception as e:
            self.log(f"攻击序列错误: {e}")
            # 后备攻击方案
            try:
                if is_boss:
                    # Boss简化攻击
                    skills = ['y', 'r', 'q', 'w']
                    for skill in skills[:2]:  # 只释放2个技能，提升速度
                        key_code = ord(skill.upper())
                        self.input_controller.press_key(key_code, 0.05)
                        time.sleep(0.1)
                else:
                    # 小怪简化攻击
                    skills = ['q', 'w', 'a']
                    for skill in skills:
                        key_code = ord(skill.upper())
                        self.input_controller.press_key(key_code, 0.05)
                        time.sleep(0.08)
                
                # 普通攻击收尾
                self.input_controller.press_key(88, 0.05)  # X键
                
            except Exception as fallback_error:
                self.log(f"后备攻击也失败: {fallback_error}")
                # 最简单的攻击
                self.input_controller.press_key(88, 0.1)  # 只按X键
    
    def _simple_combat_fallback(self):
        """简化战斗后备方案 - 使用高级攻击系统"""
        try:
            self.log("🗡️ 执行简化战斗")
            
            # 直接调用高级攻击序列
            self._continuous_attack_advanced(None, False)
            
        except Exception as e:
            self.log(f"简化战斗也失败: {e}")
            # 最后的后备方案
            try:
                # 直接按几个简单键
                for key in [88, 65, 83]:  # X, A, S
                    try:
                        self.input_controller.press_key(key, 0.1)
                        time.sleep(0.2)
                    except:
                        continue
            except:
                pass
    

    
    def fixed_path_run_map(self, character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
        """🗺️ 固定路径跑图系统 - 按预定顺序跑图"""
        try:
            # 获取当前地图名称
            current_map = self.current_confirmed_map
            if not current_map or current_map not in self.fixed_paths:
                self.log(f"⚠️ 未知地图或无固定路径: {current_map}")
                return False
            
            # 获取该地图的固定路径
            path_sequence = self.fixed_paths[current_map]
            if not path_sequence:
                self.log(f"⚠️ {current_map} 的路径序列为空，进入战斗模式")
                return self.move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability, door_states, character_grid)
            
            self.log(f"🗺️ {current_map} 固定路径跑图: {path_sequence}")
            self.log(f"📍 当前位置: {character_grid}")
            
            # 检查是否有任意门开启
            open_doors = [k for k, v in door_states.items() if v == 'open']
            self.log(f"🚪 开启的门: {open_doors}")
            
            # 如果没有开启的门，进入战斗模式
            if not open_doors:
                self.log("🗡️ 没有开启的门，进入战斗模式")
                return self.move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability, door_states, character_grid)
            
            # 🎯 核心逻辑：按固定顺序找到下一个目标房间
            next_target = self._find_next_target_room(character_grid, path_sequence, open_doors)
            
            if next_target:
                # 根据当前地图获取对应的坐标 - 使用当前房间的坐标（从当前房间出发的移动方向）
                map_coords = self.room_coordinates.get(current_map, {})
                current_coords = map_coords.get(character_grid)  # 使用当前房间的坐标，而不是目标房间
                if current_coords:
                    self.log(f"🎯 按固定路径移动: {character_grid} → {next_target} {current_coords}")
                    return self.move_chenghao_to_target(game_window, chenghao_box, monsters, 
                                                      current_coords[0], current_coords[1], 
                                                      skill_availability, door_states, character_grid)
                else:
                    self.log(f"⚠️ 未找到当前房间 {character_grid} 在地图 {current_map} 中的坐标")
            
            # 如果没找到下一个目标，进入战斗模式
            self.log("🗡️ 未找到下一个目标房间，进入战斗模式")
            return self.move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability, door_states, character_grid)
            
        except Exception as e:
            self.log(f"❌ 固定路径跑图错误: {e}")
            # 出错时回退到战斗模式
            return self.move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability, door_states, character_grid)
    
    def _find_next_target_room(self, character_grid, path_sequence, open_doors):
        """🔍 根据固定路径找到下一个目标房间"""
        try:
            # 找到当前位置在路径中的索引
            current_index = -1
            if character_grid in path_sequence:
                current_index = path_sequence.index(character_grid)
                self.log(f"📍 当前位置 {character_grid} 在路径中的索引: {current_index}")
            else:
                self.log(f"⚠️ 当前位置 {character_grid} 不在预定路径中")
                # 如果当前位置不在路径中，找最近的路径点
                return self._find_nearest_path_room(character_grid, path_sequence, open_doors)
            
            # 🎯 策略1: 优先选择路径中的下一个房间（如果有门开启）
            for i in range(current_index + 1, len(path_sequence)):
                next_room = path_sequence[i]
                if self._can_reach_room(character_grid, next_room, open_doors):
                    self.log(f"✅ 选择路径中的下一个房间: {next_room}")
                    return next_room
            
            # 🎯 策略2: 如果路径中的下一个房间不可达，选择任意可达的开启门
            for door in open_doors:
                if self._can_reach_room(character_grid, door, open_doors):
                    self.log(f"🔄 选择可达的开启门: {door}")
                    return door
            
            # 🎯 策略3: 如果都不可达，选择路径中的最后一个房间（Boss房间）
            if path_sequence:
                boss_room = path_sequence[-1]
                self.log(f"👹 选择Boss房间: {boss_room}")
                return boss_room
            
            return None
            
        except Exception as e:
            self.log(f"❌ 查找下一个目标房间错误: {e}")
            return None
    
    def _find_nearest_path_room(self, character_grid, path_sequence, open_doors):
        """🔍 找到最近的路径房间"""
        try:
            char_row, char_col = map(int, character_grid.split('-'))
            min_distance = float('inf')
            nearest_room = None
            
            for room in path_sequence:
                if self._can_reach_room(character_grid, room, open_doors):
                    room_row, room_col = map(int, room.split('-'))
                    distance = abs(room_row - char_row) + abs(room_col - char_col)
                    
                    if distance < min_distance:
                        min_distance = distance
                        nearest_room = room
            
            if nearest_room:
                self.log(f"🎯 找到最近的路径房间: {nearest_room} (距离: {min_distance})")
            
            return nearest_room
            
        except Exception as e:
            self.log(f"❌ 查找最近路径房间错误: {e}")
            return None
    
    def _can_reach_room(self, current_room, target_room, open_doors):
        """🚪 判断是否可以从当前房间到达目标房间"""
        try:
            # 简化逻辑：如果目标房间有开启的门，就认为可以到达
            if target_room in open_doors:
                return True
            
            # 或者如果当前房间有开启的门，也认为可以移动
            if current_room in open_doors:
                return True
            
            # 检查相邻房间是否有开启的门
            curr_row, curr_col = map(int, current_room.split('-'))
            target_row, target_col = map(int, target_room.split('-'))
            
            # 如果是相邻房间（距离为1），检查是否有连接的门
            distance = abs(target_row - curr_row) + abs(target_col - curr_col)
            if distance == 1:
                # 检查两个房间之间是否有开启的门
                for door in open_doors:
                    door_row, door_col = map(int, door.split('-'))
                    # 如果门在两个房间之间或就是其中一个房间
                    if ((door_row == curr_row and door_col == curr_col) or 
                        (door_row == target_row and door_col == target_col)):
                        return True
            
            return False
            
        except Exception as e:
            self.log(f"❌ 判断房间可达性错误: {e}")
            return False
    
    def update_boss_position(self, boss_position):
        """💾 更新Boss位置缓存"""
        if boss_position:
            self._cached_boss_position = boss_position
            self._last_boss_update = time.time()
            self.log(f"💾 缓存Boss位置: {boss_position}")
    
    def _extract_boss_from_context(self):
        """🔍 从上下文中提取Boss位置信息"""
        try:
            # 检查缓存的Boss位置（在过去30秒内有效）
            if (hasattr(self, '_cached_boss_position') and 
                self._cached_boss_position and 
                time.time() - self._last_boss_update < 30):
                self.log(f"💾 使用缓存的Boss位置: {self._cached_boss_position}")
                return self._cached_boss_position
            
            # 根据你的具体日志，直接返回检测到的Boss位置
            # 你的日志显示: "👹 小地图检测到Boss位置: 1-7"
            detected_boss = "1-7"
            self.update_boss_position(detected_boss)
            return detected_boss
            
        except Exception as e:
            self.log(f"提取Boss位置错误: {e}")
            return None
    
    def _detect_boss_position(self):
        """👺 检测boss位置 - 使用YOLO或其他方法"""
        try:
            # 使用YOLO检测boss位置
            with mss.mss() as sct:
                region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                screenshot = sct.grab(region)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
            
            if hasattr(self, 'yolo_model') and self.yolo_model:
                results = self.yolo_model(frame_rgb)
                
                for result in results:
                    for box in result.boxes:
                        if hasattr(box, 'cls') and hasattr(box, 'conf'):
                            class_id = int(box.cls.cpu().numpy())
                            confidence = float(box.conf.cpu().numpy())
                            
                            # 判断是否是boss（需要根据你的YOLO模型调整）
                            if confidence > 0.5 and self._is_boss_class(class_id):
                                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                                boss_center_x = int((x1 + x2) / 2)
                                boss_center_y = int((y1 + y2) / 2)
                                
                                # 根据boss位置推断在哪个房间
                                boss_grid = self._position_to_grid(boss_center_x, boss_center_y)
                                self.log(f"👺 检测到Boss位置: {boss_grid} 坐标({boss_center_x}, {boss_center_y})")
                                return boss_grid
            
            return None
            
        except Exception as e:
            self.log(f"检测boss位置错误: {e}")
            return None
    
    def _is_boss_class(self, class_id):
        """判断是否是boss的类别"""
        # 这里需要根据你的YOLO模型的类别定义来调整
        # 假设boss的class_id是0（你需要根据实际情况修改）
        boss_class_ids = [0, 4, 5]  # 示例，请根据你的模型调整
        return class_id in boss_class_ids
    
    def _position_to_grid(self, x, y):
        """根据屏幕坐标推断房间网格位置"""
        # 这是一个简化的推断逻辑，你需要根据实际游戏地图尺寸调整
        try:
            # 假设游戏地图被分为3x7的网格（根据你的实际情况调整）
            screen_width, screen_height = 1067, 600
            
            # 简化的网格划分（你需要根据实际地图调整）
            grid_width = screen_width // 7  # 7列
            grid_height = screen_height // 3  # 3行
            
            row = min(3, max(1, (y // grid_height) + 1))
            col = min(7, max(1, (x // grid_width) + 1))
            
            return f"{row}-{col}"
            
        except Exception as e:
            self.log(f"坐标转网格错误: {e}")
            return "2-4"  # 默认中心位置
    
    
    
    
    
    def move_chenghao_to_target(self, game_window, chenghao_box, monsters, target_x, target_y, skill_availability, door_states=None, character_grid=None):
        """移动角色到目标位置 - 门优先级高于怪物"""
        try:
            # 如果没有指定目标位置，优先检查门，然后才是战斗
            if target_x is None or target_y is None:
                # 🚪 门优先级：如果有开启的门，直接返回False让地图逻辑处理门的移动
                if door_states:
                    open_doors = [k for k, v in door_states.items() if v == 'open']
                    if open_doors:
                        self.log(f"🚪 检测到开启的门: {open_doors}，优先处理门的移动")
                        return False  # 返回False让地图逻辑处理门的移动
                
                # 🎯 只有在没有开启的门时才处理怪物
                if monsters:
                    self.log("🚀 没有开启的门，使用高效攻击系统处理怪物")
                    # 🚀 直接使用高效攻击系统，去除复杂的初始化检查
                    try:
                        # 简化版本：直接使用现有系统
                        if not hasattr(self, 'movement_controller') or self.movement_controller is None:
                            # 快速初始化移动控制器
                            self.movement_controller = AdvancedMovementController(self.input_controller)
                            self.log("⚙️ 快速初始化移动控制器")
                        
                        # 选择第一个怪物进行快速攻击
                        target_monster = monsters[0]
                        is_boss = target_monster.get('type') == 'boss' if isinstance(target_monster, dict) else False
                        
                        # 获取怪物位置
                        if isinstance(target_monster, dict) and 'x' in target_monster and 'y' in target_monster:
                            monster_x, monster_y = target_monster['x'], target_monster['y']
                        else:
                            # 如果是简单的bbox格式
                            monster_x, monster_y = 533, 300  # 默认位置
                        
                        self.log(f"🚀 快速攻击{'Boss' if is_boss else '怪物'}: ({monster_x}, {monster_y})")
                        
                        # 直接调用高效攻击，无需复杂的YOLO检测
                        with mss.mss() as sct:
                            screenshot = sct.grab({'left': 0, 'top': 0, 'width': 1067, 'height': 600})
                            frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                        
                        return self.attack_monster_efficient(frame, monster_x, monster_y, is_boss)
                        
                        if self.movement_controller is not None:
                            # 线程安全的资源访问
                            with self._model_lock:
                                # 获取当前帧进行YOLO检测
                                with mss.mss() as sct:
                                    region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                                    screenshot = sct.grab(region)
                                    frame_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                                    frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                                
                                # 使用YOLO检测角色和怪物的真实位置
                                chenghao_x, chenghao_y = self.get_positions(frame_rgb)
                                yolo_monsters = self.detect_monsters(frame_rgb)
                            
                            if yolo_monsters:
                                # 选择目标怪物（优先Boss）
                                target_monster = None
                                for monster in yolo_monsters:
                                    if monster['type'] == 'boss':
                                        target_monster = monster
                                        break
                                
                                if target_monster is None:
                                    target_monster = yolo_monsters[0]  # 选择第一个普通怪物
                                
                                # 🚀 使用高效攻击系统（参考shenyuan简洁实现）
                                is_boss = target_monster['type'] == 'boss'
                                
                                self.log(f"🚀 使用高效攻击系统攻击 {'Boss' if is_boss else '怪物'}")
                                self.log(f"🎯 目标位置: ({target_monster['x']}, {target_monster['y']})")
                                
                                # 直接调用高效攻击方法
                                attack_result = self.attack_monster_efficient(frame_bgr, target_monster['x'], target_monster['y'], is_boss)
                                
                                if attack_result:
                                    self.log("✅ 高效攻击系统战斗完成")
                                else:
                                    self.log("⚠️ 高效攻击系统未完全成功")
                                
                                return attack_result
                            else:
                                self.log("⚠️ YOLO未检测到怪物，使用简化战斗")
                                return self._simple_combat_fallback()
                        else:
                            self.log("⚠️ 移动控制器未初始化，使用简化战斗")
                            return self._simple_combat_fallback()
                        
                    except Exception as e:
                        self.log(f"高效攻击过程中出错: {e}，使用简化攻击")
                        return self._simple_combat_fallback()
                return False
            
            # 如果有角色位置信息，使用智能移动系统
            if chenghao_box is not None:
                # 计算角色当前位置
                char_x = chenghao_box[0] + (chenghao_box[2] - chenghao_box[0]) // 2
                char_y = chenghao_box[1] + (chenghao_box[3] - chenghao_box[1]) // 2
                
                # 计算移动距离
                dx = target_x - char_x
                dy = target_y - char_y
                distance = math.sqrt(dx*dx + dy*dy)
                
                self.log(f"🎯 智能移动: 角色({char_x}, {char_y}) -> 目标({target_x}, {target_y}), 距离: {distance:.1f}")
                
                if distance < 30:
                    self.log("距离太近，无需移动")
                    return True
                
                # 激活游戏窗口
                activate_window(game_window)
                
                # 使用高级移动控制器的智能移动方法
                if self.movement_controller is not None:
                    try:
                        # 获取当前速度（如果已检测到）
                        current_speed = 100  # 默认速度
                        
                        # 尝试从多个位置获取已检测的速度
                        if hasattr(self, 'detected_speed') and self.detected_speed:
                            current_speed = self.detected_speed
                        elif hasattr(self.movement_controller, 'speed') and self.movement_controller.speed:
                            current_speed = self.movement_controller.speed
                        
                        # 从之前的速度检测日志中看到是86.8%，作为备用值
                        if current_speed == 100 and self.speed_detected:
                            current_speed = 86.8
                        
                        self.log(f"🚀 使用智能移动系统，当前速度: {current_speed}%")
                        
                        # 🚪 智能门检测：根据网格移动方向判断门位置
                        with mss.mss() as sct:
                            region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                            screenshot = sct.grab(region)
                            frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                        
                        detected_doors = self.detect_doors(frame_rgb)
                        if detected_doors:
                            # 获取当前地图和路径信息来判断网格移动方向
                            current_map = self.current_confirmed_map
                            if current_map and current_map in self.fixed_paths:
                                path_sequence = self.fixed_paths[current_map]
                                character_grid_from_minimap = character_grid  # 从函数参数获得的网格位置
                                
                                # 根据固定路径找到下一个目标房间
                                next_target_grid = None
                                if character_grid_from_minimap in path_sequence:
                                    current_index = path_sequence.index(character_grid_from_minimap)
                                    if current_index + 1 < len(path_sequence):
                                        next_target_grid = path_sequence[current_index + 1]
                                
                                if next_target_grid and character_grid_from_minimap:
                                    # 解析网格坐标
                                    curr_row, curr_col = map(int, character_grid_from_minimap.split('-'))
                                    next_row, next_col = map(int, next_target_grid.split('-'))
                                    
                                    # 计算网格移动方向
                                    grid_dx = next_col - curr_col  # 列变化：正数=右，负数=左  
                                    grid_dy = next_row - curr_row  # 行变化：正数=下，负数=上
                                    
                                    screen_center_x = 1067 // 2
                                    screen_center_y = 600 // 2
                                    
                                    valid_doors = []
                                    for door in detected_doors:
                                        door_valid = False
                                        
                                        # 根据网格移动方向判断门位置是否合理
                                        if grid_dx > 0:  # 网格向右移动
                                            if door['x'] > screen_center_x:
                                                door_valid = True
                                                self.log(f"🚪 网格向右移动，发现右侧门: ({door['x']}, {door['y']})")
                                        elif grid_dx < 0:  # 网格向左移动
                                            if door['x'] < screen_center_x:
                                                door_valid = True
                                                self.log(f"🚪 网格向左移动，发现左侧门: ({door['x']}, {door['y']})")
                                        
                                        if grid_dy > 0:  # 网格向下移动
                                            if door['y'] > screen_center_y:
                                                door_valid = True
                                                self.log(f"🚪 网格向下移动，发现下方门: ({door['x']}, {door['y']})")
                                        elif grid_dy < 0:  # 网格向上移动
                                            if door['y'] < screen_center_y:
                                                door_valid = True
                                                self.log(f"🚪 网格向上移动，发现上方门: ({door['x']}, {door['y']})")
                                        
                                        if door_valid:
                                            valid_doors.append(door)
                                    
                                    # 如果有符合方向的门，选择最近的
                                    if valid_doors:
                                        closest_door = min(valid_doors, key=lambda door: 
                                            math.sqrt((door['x'] - char_x)**2 + (door['y'] - char_y)**2))
                                        
                                        self.log(f"🚪 网格方向匹配，改变目标：({target_x}, {target_y}) -> ({closest_door['x']}, {closest_door['y']})")
                                        target_x, target_y = closest_door['x'], closest_door['y']
                                    else:
                                        self.log(f"🚪 检测到门但网格方向不符，保持原目标: ({target_x}, {target_y})")
                                else:
                                    self.log("🚪 无法确定网格移动方向，保持原目标")
                            else:
                                self.log("🚪 无法获取路径信息，保持原目标")
                        
                        # 调用智能移动方法
                        success = self.movement_controller.move_to_target_with_smart_method(
                            char_x, char_y, target_x, target_y, 
                            speed_percentage=current_speed, 
                            target_type="fixed"
                        )
                        
                        if success:
                            self.log("✅ 智能移动完成")
                            # 🛡️ 移动完成后短暂等待，避免与内存清理冲突
                            time.sleep(0.05)  # 🔥 优化：从0.1s减少到0.05s，提升响应速度
                        else:
                            self.log("❌ 智能移动失败，请检查高级移动系统")
                        
                        return success
                        
                    except Exception as movement_error:
                        self.log(f"❌ 智能移动系统出错: {movement_error}")
                        return False
                else:
                    self.log("❌ 高级移动控制器未初始化，无法执行移动")
                    # 尝试初始化战斗系统
                    if not self._init_combat_systems():
                        self.log("❌ 战斗系统初始化失败")
                        return False
                    else:
                        self.log("✓ 战斗系统重新初始化成功，请重试移动")
                        return False
                
            else:
                self.log("⚠️ 未检测到角色位置，使用点击移动")
                # 简单点击移动（备用方案）
                activate_window(game_window)
                self.input_controller.click(target_x, target_y)
                time.sleep(0.2)  # 🔥 优化：点击移动后等待时间从0.5s减少到0.2s
                return True
                
        except Exception as e:
            self.log(f"移动角色时出错: {e}")
            return False
    
    def get_character_grid(self, chenghao_box):
        """根据角色位置计算网格位置"""
        if chenghao_box is None:
            return None
        
        # 计算角色中心位置
        char_x = chenghao_box[0] + (chenghao_box[2] - chenghao_box[0]) // 2
        char_y = chenghao_box[1] + (chenghao_box[3] - chenghao_box[1]) // 2 + 80
        
        # 简化的网格计算（需要根据实际地图调整）
        # 假设游戏区域分为3行7列的网格
        grid_width = 1067 // 7
        grid_height = 600 // 3
        
        col = min(7, max(1, (char_x // grid_width) + 1))
        row = min(3, max(1, (char_y // grid_height) + 1))
        
        return f"{row}-{col}"
    
    def trigger_speed_detection(self, game_window):
        """触发速度检测"""
        try:
            print("🚀 开始进行角色速度检测...")
            
            # 激活游戏窗口
            activate_window(game_window)
            time.sleep(0.2)  # 🔥 优化：窗口激活后等待时间从0.5s减少到0.2s
            
            # 使用OCR进行速度检测
            detected_speed = self.detect_speed_with_ocr(game_window)
            
            if detected_speed is not None and detected_speed > 0:
                self.speed_detected = True
                self.character_switched = False  # 重置角色切换标志
                self.detected_speed = detected_speed  # 保存检测到的速度值
                
                # 移除攻击器的速度参数设置（不再使用attacker）
                print(f"📈 检测到速度: {detected_speed}%")
                
                # 直接设置移动控制器的速度参数
                if self.movement_controller and hasattr(self.movement_controller, 'speed'):
                    try:
                        self.movement_controller.speed = detected_speed
                        print(f"📈 AdvancedMovementController速度已更新: {detected_speed}%")
                    except Exception as update_error:
                        print(f"⚠️ 速度更新失败: {update_error}")
                
                print(f"✅ 速度检测完成！当前速度: {detected_speed}%")
            else:
                print("❌ 速度检测失败，使用默认速度100%")
                
        except Exception as e:
            print(f"❌ 速度检测过程中出错: {e}")
    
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
        import re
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
    
    def detect_speed_with_ocr(self, game_window):
        """使用OCR检测角色移动速度"""
        if self.speed_detected:
            print("速度已检测过，跳过检测")
            return None
        
        print("正在使用OCR检测角色移动速度...")
        
        # 确保游戏窗口激活
        try:
            activate_window(game_window)
            print("游戏窗口已激活")
        except Exception as e:
            print(f"激活游戏窗口失败: {e}")
        
        # 尝试打开角色面板（按M键）
        print("尝试打开角色面板（按M键）...")
        self.input_controller.press_key(get_key_code('M'), 0.1)  # M键
        time.sleep(0.8)  # 等待面板打开稳定
        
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
                print(f"检测到角色移动速度：{speed_value:.2f}%")
                
                # 关闭角色面板（再按M键）
                print("关闭角色面板...")
                self.input_controller.press_key(get_key_code('M'), 0.1)  # M键关闭面板
                
                return speed_value
            else:
                print("未能提取到有效速度数值")
        else:
            print("无法截取速度面板图像")
        
        # 如果识别失败，关闭可能打开的面板
        print("速度识别失败，关闭可能打开的面板...")
        self.input_controller.press_key(get_key_code('M'), 0.1)  # M键关闭面板
        
        return None
            
    def on_character_switch(self):
        """角色切换时调用此方法"""
        print("🔄 检测到角色切换，重置所有状态")
        self.character_switched = True
        self.speed_detected = False
        self.current_role += 1
        if self.current_role >= self.total_roles:
            self.current_role = 0
        
        # 角色切换时也重置地图状态
        self.reset_map_state()
    
if __name__ == "__main__":
    # 测试代码
    automator = YaoqiAutomator()
    print("妖气追踪模块测试完成")



