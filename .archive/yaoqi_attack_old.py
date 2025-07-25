import cv2
import numpy as np
import mss
import time
import random
import math
import os
import re
from ultralytics import YOLO
import pygetwindow as gw
from input_controller import DefaultInputController
import easyocr
from speed_calculator import SpeedCalculator
from advanced_movement import AdvancedMovementController


class YaoqiAttacker:
    """妖气追踪攻击类，参考深渊地图的打怪方式"""
    
    def __init__(self, input_controller=None, yolo_model_path='models/best.pt', yolo_model=None):
        """初始化攻击器"""
        self.input_controller = input_controller or DefaultInputController()
        
        # 优先使用传入的YOLO模型，避免重复加载
        if yolo_model is not None:
            self.yolo_model = yolo_model
            print("YaoqiAttacker使用共享YOLO模型")
        else:
            # 只有在没有传入模型时才加载新模型
            try:
                self.yolo_model = YOLO(yolo_model_path)
                print("YaoqiAttacker独立加载YOLO模型")
            except Exception as e:
                print(f"YaoqiAttacker YOLO模型加载失败: {e}")
                self.yolo_model = None
        
        # 技能键位配置
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
        self.skill_key_map = {
            'a': 65, 's': 83, 'd': 68, 'f': 70, 'g': 71, 'h': 72,
            'q': 81, 'w': 87, 'e': 69, 'r': 82, 't': 84, 'x': 88, 'y': 89
        }
        
        # 游戏区域配置
        self.region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
        
        # 移动相关
        self.current_direction = None
        self.speed = 100  # 默认移动速度
        self.speed_detected = False
        self.current_map = None  # 当前地图
        self.map_confirmed = False  # 地图是否已确认
        
        # 技能区域配置
        self.skill_regions = self._get_skill_key_regions()
        
        # 初始化速度计算器
        self.speed_calculator = SpeedCalculator()
        
        # 初始化高级移动控制器
        self.movement_controller = AdvancedMovementController(self.input_controller)
        
        # 初始化EasyOCR
        try:
            self.ocr_reader = easyocr.Reader(['en'], gpu=True)
            print("EasyOCR 使用 GPU 加速")
        except Exception:
            self.ocr_reader = easyocr.Reader(['en'], gpu=False)
            print("EasyOCR 使用 CPU")
        
        print("YaoqiAttacker初始化完成")
    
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
    
    def reset_speed_detection(self):
        """重置速度检测状态（检测到fanpai或角色切换时调用）"""
        self.speed = 100
        self.speed_detected = False
        self.map_confirmed = False
        self.current_map = None
        print("速度检测状态已重置")
    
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
        if self.speed_detected:
            print(f"速度已检测过：{self.speed:.2f}%，跳过检测")
            return self.speed
        
        print("正在检测角色移动速度...")
        
        # 确保游戏窗口激活
        try:
            game_window.activate()
            print("游戏窗口已激活")
        except Exception as e:
            print(f"激活游戏窗口失败: {e}")
        
        # 尝试打开角色面板（按M键）
        print("尝试打开角色面板（按M键）...")
        self.input_controller.press_key(77, 0.1)  # M键，键码77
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
                self.speed = speed_value
                self.speed_detected = True
                print(f"检测到角色移动速度：{self.speed:.2f}%")
                
                # 关闭角色面板（再按M键）
                print("关闭角色面板...")
                self.input_controller.press_key(77, 0.1)  # M键关闭面板
                
                return self.speed
            else:
                print("未能提取到有效速度数值")
        else:
            print("无法截取速度面板图像")
        
        # 如果识别失败，关闭可能打开的面板
        print("速度识别失败，关闭可能打开的面板...")
        self.input_controller.press_key(77, 0.1)  # M键关闭面板
        
        return self.speed
    
    def confirm_map_and_detect_speed(self, detected_map, game_window):
        """确认地图并检测速度（仅在首次检测到地图时执行）- 优化版本"""
        if self.map_confirmed and self.current_map == detected_map:
            # 已确认的地图，直接跳过，不打印日志
            return
        
        # 首次检测到地图或地图发生变化
        if not self.map_confirmed or self.current_map != detected_map:
            print(f"⚡ 首次检测到地图: {detected_map}，开始速度检测")
            self.current_map = detected_map
            self.map_confirmed = True
            
            # 执行速度检测
            detected_speed = self.detect_speed(game_window)
            if detected_speed:
                print(f"✓ 地图 {detected_map} 速度检测成功：{detected_speed:.2f}%")
            else:
                print(f"✗ 地图 {detected_map} 速度检测失败，使用默认速度100%")
    
    def check_for_fanpai(self, frame_rgb):
        """检查是否检测到fanpai图像"""
        try:
            # 如果有fanpai模板，使用模板匹配检测
            if hasattr(self, 'fanpai_template') and self.fanpai_template is not None:
                # 转换为灰度图
                gray_frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)
                
                # 模板匹配
                result = cv2.matchTemplate(gray_frame, self.fanpai_template, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(result)
                
                if max_val >= 0.8:  # 阈值0.8
                    print(f"检测到fanpai图像，置信度: {max_val:.3f}")
                    return True
            
            # 使用YOLO模型检测fanpai（如果模型支持）
            if self.yolo_model is not None:
                results = self.yolo_model.predict(frame_rgb)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            if cls_name == 'fanpai':
                                print("YOLO检测到fanpai")
                                return True
            
            return False
            
        except Exception as e:
            print(f"检测fanpai时发生错误: {e}")
            return False
    
    def load_fanpai_template(self, template_path):
        """加载fanpai模板"""
        try:
            if os.path.exists(template_path):
                self.fanpai_template = cv2.imread(template_path, 0)
                if self.fanpai_template is not None:
                    print(f"fanpai模板加载成功: {template_path}")
                    return True
                else:
                    print(f"fanpai模板加载失败: {template_path}")
            else:
                print(f"fanpai模板文件不存在: {template_path}")
            return False
        except Exception as e:
            print(f"加载fanpai模板时发生错误: {e}")
            return False
    
    def _is_skill_available(self, frame, region, target_color=(106, 230, 248), tolerance=20):
        """检查技能是否可用"""
        try:
            x1, y1, x2, y2 = region
            
            if x1 < 0 or y1 < 0 or x2 <= x1 or y2 <= y1:
                return False
                
            if y2 > frame.shape[0] or x2 > frame.shape[1]:
                return False
                
            skill_patch = frame[y1:y2, x1:x2]
            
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
    
    def get_positions(self, frame_rgb):
        """获取角色位置"""
        if self.yolo_model is not None:
            results = self.yolo_model.predict(frame_rgb)
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls)
                    if cls_id in result.names:
                        cls_name = result.names[cls_id]
                        # 兼容Intel模型和YOLO模型的chenghao检测
                        if cls_name in ['chenghao', 'cheng_hao']:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            cheng_hao_x = x1 + (x2 - x1) // 2
                            cheng_hao_y = y1 + (y2 - y1) // 2 + 80
                            return cheng_hao_x, cheng_hao_y
        return None, None
    
    def calculate_distance(self, pos1, pos2):
        """计算两点之间的距离"""
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
    
    def calculate_move_time(self, distance, target_type="monster"):
        """根据距离计算移动时间 - 使用优化的速度计算器"""
        speed_value = self.speed if self.speed_detected else 100
        
        # 使用新的速度计算器
        move_time, use_run = self.speed_calculator.calculate_optimal_move_time(
            distance, speed_value, target_type
        )
        
        move_type = "奔跑" if use_run else "行走"
        print(f"📏 距离: {distance:.1f}像素, 移速: {speed_value}%, 移动时间: {move_time:.3f}秒 ({move_type})")
        
        return move_time, use_run
    
    def face_monster(self, cheng_hao_x, monster_x):
        """面向怪物方向"""
        direction = 39 if monster_x > cheng_hao_x else 37
        direction_name = 'right' if direction == 39 else 'left'
        face_duration = 0.1
        
        print(f"🎯 面向怪物方向: {direction_name}")
        self.input_controller.press_key(direction, face_duration)
    
    def move_to_monster(self, monster_x, monster_y, cheng_hao_x, cheng_hao_y):
        """移动到怪物位置 - 使用增强的8方向精确移动（参考zhongmochongbaizhe）"""
        try:
            # 使用增强的智能移动控制器
            speed_value = self.speed if self.speed_detected else 100
            
            # 优先使用智能方案选择的移动
            success = self.movement_controller.move_to_target_with_smart_method(
                cheng_hao_x, cheng_hao_y, monster_x, monster_y, speed_value, "monster"
            )
            
            if success:
                print("✅ 智能移动到怪物位置成功")
            else:
                print("❌ 智能移动失败，尝试传统移动")
                # 后备方案：使用传统移动
                success = self.movement_controller.move_to_monster(
                    cheng_hao_x, cheng_hao_y, monster_x, monster_y, speed_value
                )
                
                if success:
                    print("✅ 传统移动成功")
                else:
                    print("❌ 传统移动失败，使用简单移动")
                    # 最后的后备方案：简单的左右移动
                    dx = monster_x - cheng_hao_x
                    move_direction = 39 if dx > 0 else 37
                    move_time, _ = self.calculate_move_time(abs(dx), "monster")
                    self.input_controller.press_key(move_direction, min(move_time, 1.0))
            
            return success
            
        except Exception as e:
            print(f"增强移动失败，使用简单移动: {e}")
            # 后备方案
            dx = monster_x - cheng_hao_x
            dy = monster_y - cheng_hao_y
            distance = math.sqrt(dx*dx + dy*dy)
            
            if distance < 30:
                return True
            
            move_direction = 39 if dx > 0 else 37
            move_time, use_run = self.calculate_move_time(distance, "monster")
            
            if use_run and distance > 80:
                self.run_to_direction(move_direction, min(move_time, 1.0))
            else:
                self.input_controller.press_key(move_direction, min(move_time, 1.0))
            
            return True
    
    def run_to_direction(self, direction, duration):
        """奔跑到指定方向 - 使用增强移动控制器的优化双击奔跑"""
        try:
            print(f"🏃‍♂️ 启动增强奔跑移动，方向键: {direction}, 持续时间: {duration:.3f}秒")
            
            # 将方向键码转换为方向名称
            direction_name = None
            for name, code in self.movement_controller.key_map.items():
                if code == direction:
                    direction_name = name
                    break
            
            if direction_name:
                # 使用增强移动控制器的优化双击奔跑
                success = self.movement_controller.execute_single_direction_movement(
                    direction_name, duration, use_run=True
                )
                if success:
                    print(f"✅ 增强奔跑移动完成")
                    return True
            
            # 后备方案：原始的双击奔跑
            print(f"使用后备奔跑方案")
            # 第一次极短按键 - 初始化移动
            self.input_controller.press_key(direction, 0.01)
            time.sleep(0.03)  # 等待游戏识别第一次按键
            
            # 第二次长按 - 触发奔跑并持续移动
            self.input_controller.press_key(direction, duration)
            
            print(f"✅ 后备奔跑移动完成")
            return True
            
        except Exception as e:
            print(f"奔跑移动失败: {e}")
            # 失败时回退到普通移动
            self.input_controller.press_key(direction, duration)
            return False
    
    def attack_monster(self, frame, monster_x, monster_y, is_boss=False):
        """攻击怪物"""
        try:
            # 激活游戏窗口
            game_window = gw.getWindowsWithTitle("地下城与勇士：创新世纪")[0]
            game_window.activate()
            print("游戏窗口已激活")
        except Exception as e:
            print(f"激活窗口失败: {e}")
        
        # 获取角色位置
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        cheng_hao_x, cheng_hao_y = self.get_positions(frame_rgb)
        
        if cheng_hao_x is not None and cheng_hao_y is not None:
            # 移动到怪物位置
            print(f"🤖 角色位置: ({cheng_hao_x}, {cheng_hao_y})")
            print(f"📍 怪物位置: ({monster_x}, {monster_y})")
            
            distance = self.calculate_distance((cheng_hao_x, cheng_hao_y), (monster_x, monster_y))
            print(f"📏 距离: {distance:.1f}像素")
            
            if distance > 50:
                self.move_to_monster(monster_x, monster_y, cheng_hao_x, cheng_hao_y)
        else:
            print("⚠️ 未检测到角色位置，但继续攻击")
        
        return self._execute_attack(frame, monster_x, monster_y, is_boss)
    
    def _execute_attack(self, frame, monster_x, monster_y, is_boss=False):
        """执行攻击循环"""
        with mss.mss() as sct:
            attack_rounds = 0
            max_attack_rounds = 10  # 最大攻击轮数
            
            while attack_rounds < max_attack_rounds:
                attack_rounds += 1
                
                # 获取当前截图
                screenshot = sct.grab(self.region)
                frame_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
                frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
                
                # 检查角色位置
                cheng_hao_x, cheng_hao_y = self.get_positions(frame_rgb)
                if cheng_hao_x is not None and cheng_hao_y is not None:
                    current_distance = self.calculate_distance((cheng_hao_x, cheng_hao_y), (monster_x, monster_y))
                    self.face_monster(cheng_hao_x, monster_x)
                    print(f"🤖 角色位置: ({cheng_hao_x}, {cheng_hao_y}), 距离: {current_distance:.1f}像素")
                else:
                    print("未检测到角色位置，默认攻击")
                
                # 获取可用技能
                available_skills = self.get_available_skills(frame_bgr)
                
                # 释放技能
                skill_count = random.randint(2, 3)
                print(f"计划释放 {skill_count} 个技能")
                used_skills = []
                
                for i in range(skill_count):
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
                    self.input_controller.press_key(key_code, press_duration)
                    time.sleep(sleep_duration)
                
                # 普通攻击
                x_press_duration = random.uniform(0.01011, 0.03011)
                x_sleep_duration = random.uniform(0.01011, 0.03011)
                print("🗡️ 执行普通攻击 X")
                self.input_controller.press_key(88, x_press_duration)  # X键
                time.sleep(x_sleep_duration)
                
                # 检查怪物是否还存在
                current_frame_rgb = cv2.cvtColor(np.array(sct.grab(self.region)), cv2.COLOR_BGRA2RGB)
                monster_still_exists = self._check_monster_exists(current_frame_rgb, monster_x, monster_y, is_boss)
                
                if not monster_still_exists:
                    print("怪物已消失，停止攻击")
                    return True
                
                # 短暂休息
                time.sleep(0.5)
            
            print(f"攻击轮数达到上限({max_attack_rounds})，停止攻击")
            return False
    
    def _check_monster_exists(self, frame_rgb, monster_x, monster_y, is_boss=False):
        """检查怪物是否还存在"""
        if self.yolo_model is not None:
            results = self.yolo_model.predict(frame_rgb)
            monster_type = 'boss' if is_boss else 'monster'
            
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls)
                    if cls_id in result.names and result.names[cls_id] == monster_type:
                        mx1, my1, mx2, my2 = map(int, box.xyxy[0])
                        detected_x = mx1 + (mx2 - mx1) // 2
                        detected_y = my1 + (my2 - my1) // 2
                        
                        # 检查是否是同一个怪物（位置相近）
                        if abs(monster_x - detected_x) < 100 and abs(monster_y - detected_y) < 100:
                            return True
        
        return False
    
    def detect_monsters(self, frame_rgb):
        """检测怪物"""
        monsters = []
        
        if self.yolo_model is not None:
            results = self.yolo_model.predict(frame_rgb)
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
        
        return monsters
    
    def process_yaoqi_combat(self, frame):
        """处理妖气追踪战斗"""
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        monsters = self.detect_monsters(frame_rgb)
        
        if not monsters:
            return frame, False
        
        print(f"检测到 {len(monsters)} 个怪物")
        
        # 优先攻击Boss，其次是普通怪物
        target_monster = None
        for monster in monsters:
            if monster['type'] == 'boss':
                target_monster = monster
                break
        
        if not target_monster and monsters:
            target_monster = monsters[0]
        
        if target_monster:
            print(f"攻击目标: {target_monster['type']} at ({target_monster['x']}, {target_monster['y']})")
            
            # 在帧上绘制怪物框
            x1, y1, x2, y2 = target_monster['bbox']
            color = (0, 0, 255) if target_monster['type'] == 'boss' else (0, 255, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f"{target_monster['type']}", (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # 执行攻击
            is_boss = target_monster['type'] == 'boss'
            attack_result = self.attack_monster(frame, target_monster['x'], target_monster['y'], is_boss)
            
            return frame, attack_result
        
        return frame, False


def main():
    """测试函数"""
    print("YaoqiAttacker 测试模式")
    
    attacker = YaoqiAttacker()
    
    # 这里可以添加测试代码
    print("攻击器初始化完成")


if __name__ == "__main__":
    main()