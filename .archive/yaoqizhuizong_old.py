"""
yaoqizhuizong.py - 妖气追踪模块
负责妖气追踪地图的完整自动化逻辑，包括导航、minimap检测、地图逻辑执行等
"""

import cv2
import numpy as np
import mss
import time
import os
import sys
import pygetwindow as gw
from ultralytics import YOLO
from input_controller import DefaultInputController, KeyMapper
from scene_navigation import (
    navigate_to_map, detect_current_map, detect_minimap_blinking, 
    process_yaoqi_map_logic, detect_objects_template
)


class YaoqizhuizongAutomator:
    """妖气追踪自动化类"""
    
    def __init__(self, input_controller=None):
        """初始化妖气追踪自动化模块"""
        self.input_controller = input_controller or DefaultInputController()
        self.stop_event = None
        self.log = print
        
        # 游戏配置
        self.game_title = "地下城与勇士：创新世纪"
        self.confidence_threshold = 0.05
        
        # 加载模板
        self.templates = {}
        self.load_templates()
        
        # 小地图区域配置
        self.MAP_X1, self.MAP_Y1, self.MAP_X2, self.MAP_Y2 = 929, 53, 1059, 108
        
        # 状态变量
        self.current_role = 0
        self.total_roles = 1
        
        print("YaoqizhuizongAutomator初始化完成")
    
    def load_templates(self):
        """加载所需的模板图片"""
        template_files = {
            'sailiya': 'image/sailiya.png',
            'youjianxiang': 'image/youjianxiang.png',
            'yaoqizhuizongpindao': 'image/yaoqizhuizongpindao.png',
            'yaoqizhuizongxuanze': 'image/yaoqizhuizongxuanze.png',
            'yaoqizhuizong': 'image/yaoqizhuizong.png',
            # 12种地图模板
            'ditu1': 'image/ditu1.png',
            'ditu2': 'image/ditu2.png',
            'ditu3': 'image/ditu3.png',
            'ditu4': 'image/ditu4.png',
            'ditu5': 'image/ditu5.png',
            'ditu7': 'image/ditu7.png',
            'ditu9': 'image/ditu9.png',
            'ditu11': 'image/ditu11.png',
            'ditu12': 'image/ditu12.png',
            # 其他模板
            'fanpai': 'image/fanpai.png',
            'shifoujixu': 'image/shifoujixu.png',
            'retry_button': 'image/retry_button.png',
            'youxicaidan': 'image/youxicaidan.png',
            'shijieditu': 'image/shijieditu.png',
            'xuanzejuese': 'image/xuanzejuese.png',
            'xuanzejuese_jiemian': 'image/xuanzejuese_jiemian.png'
        }
        
        for name, path in template_files.items():
            try:
                if os.path.exists(path):
                    template = cv2.imread(path, 0)  # 灰度加载
                    if template is not None:
                        self.templates[name] = template
                        print(f"模板加载成功: {name}, 尺寸: {template.shape}")
                    else:
                        print(f"警告: 模板 {name} 读取失败")
                        self.templates[name] = None
                else:
                    print(f"警告: 模板文件 {name} 不存在: {path}")
                    self.templates[name] = None
            except Exception as e:
                print(f"加载模板 {name} 时出错: {e}")
                self.templates[name] = None
    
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
    
    def navigate_to_yaoqi_tracking(self, game_window):
        """导航到妖气追踪地图"""
        self.log("开始导航到妖气追踪")
        
        try:
            # 使用scene_navigation模块的导航功能
            result = navigate_to_map(game_window, None, "yaoqi_tracking")
            if result:
                self.log("妖气追踪导航成功")
                return True
            else:
                self.log("妖气追踪导航失败")
                return False
        except Exception as e:
            self.log(f"导航过程中发生错误: {e}")
            return False
    
    def run_map_farming_mode(self, game_window, current_map, sct, region, frame=None):
        """专注刷图模式，直到检测到fanpai"""
        self.log(f"开始专注刷图 {current_map}")
        
        try:
            # 首次进行速度检测和地图处理
            result = process_yaoqi_map_logic(game_window, current_map, self.templates, frame)
            if not result or result == False:
                self.log("初始地图处理失败")
                return True  # 返回True继续尝试
            elif result == 'fanpai_detected':
                self.log("初始化时检测到fanpai，直接处理")
                completion_result = self.handle_fanpai_completion(game_window, sct, region)
                return completion_result
            
            self.log(f"地图 {current_map} 初始化完成，开始专注刷图循环...")
            
            # 专注刷图循环，直到检测到fanpai
            map_farming_cycles = 0
            while not self.stop_event.is_set():
                map_farming_cycles += 1
                self.log(f"=== 刷图循环 #{map_farming_cycles} ===")
                
                try:
                    screenshot = sct.grab(region)
                    current_frame = np.array(screenshot)
                    current_frame = cv2.cvtColor(current_frame, cv2.COLOR_BGRA2BGR)
                    
                    # 进行地图逻辑处理
                    result = process_yaoqi_map_logic(game_window, current_map, self.templates, current_frame)
                    
                    if result == 'fanpai_detected':
                        self.log("检测到fanpai，地图刷完，开始处理拾取和继续挑战")
                        completion_result = self.handle_fanpai_completion(game_window, sct, region)
                        return completion_result
                    elif result and isinstance(result, dict) and result.get('status') == 'success':
                        # 正常的地图处理，继续循环
                        pass
                    else:
                        self.log("地图处理返回异常结果，继续尝试")
                    
                    # 控制循环频率
                    time.sleep(0.2)
                    
                except Exception as e:
                    self.log(f"刷图循环中发生错误: {e}")
                    time.sleep(1)
                    
            return False  # stop_event被设置
            
        except Exception as e:
            self.log(f"专注刷图模式发生错误: {e}")
            return False
    
    def handle_fanpai_completion(self, game_window, sct, region):
        """处理fanpai完成后的拾取和再次挑战判断逻辑"""
        self.log("开始处理fanpai完成后的拾取")
        
        try:
            # 按ESC键关闭可能的界面
            time.sleep(1)
            self.log("按ESC键关闭界面")
            self.input_controller.press_key(27, duration=0.1)  # ESC键码直接使用27
            time.sleep(0.3)

            # 按V键打开拾取界面
            self.log("按V键打开拾取界面")
            self.input_controller.press_key(ord('V'), duration=0.1)  # V键使用ord('V')
            time.sleep(0.2)
            
            # 立即连续按X键拾取物品（拾取10次，每次间隔0.1秒）
            self.log("立即开始连续按X键拾取物品")
            for i in range(10):
                self.input_controller.press_key(ord('X'), duration=0.05)  # X键使用ord('X')
                time.sleep(0.1)
            
            self.log("物品拾取完成")
            time.sleep(1)
            
            # 拾取完成后，等待并处理shifoujixu，进行再次挑战判断
            shifoujixu_result = self.wait_and_handle_shifoujixu(game_window, sct, region, timeout=10)
            return shifoujixu_result
                
        except Exception as e:
            self.log(f"处理fanpai完成逻辑时发生错误: {e}")
            return False
    
    def wait_and_handle_shifoujixu(self, game_window, sct, region, timeout=10):
        """等待并处理shifoujixu，检查再次挑战按钮状态"""
        self.log("等待shifoujixu出现...")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                
                detected = detect_objects_template(frame, self.templates)
                
                if 'shifoujixu' in detected:
                    self.log("检测到shifoujixu，开始处理再次挑战判断")
                    
                    # 检查再次挑战按钮状态
                    retry_button_available = self.check_retry_button_status(frame)
                    
                    if retry_button_available:
                        self.log("再次挑战按钮可用，按F10继续挑战")
                        self.input_controller.press_key(121, duration=0.15)  # F10键
                        time.sleep(1)
                        return True
                    else:
                        self.log("再次挑战按钮为灰色（不可用），当前角色刷图完成，按F12退出")
                        self.input_controller.press_key(123, duration=0.15)  # F12键
                        time.sleep(1)
                        return False
                    
                time.sleep(0.5)
                
            except Exception as e:
                self.log(f"处理shifoujixu时发生错误: {e}")
                time.sleep(0.5)
                
        self.log("shifoujixu等待超时")
        return False
    
    def check_retry_button_status(self, frame):
        """检查再次挑战按钮状态，返回True表示可用（彩色），False表示不可用（灰色）"""
        try:
            # 加载再次挑战按钮模板（如果还没加载）
            if not hasattr(self, 'retry_button_template'):
                import os
                retry_button_path = 'image/retry_button.png'
                if os.path.exists(retry_button_path):
                    self.retry_button_template = cv2.imread(retry_button_path, 0)
                    if self.retry_button_template is not None:
                        self.log("✅ 再次挑战按钮模板加载成功")
                    else:
                        self.log("❌ 再次挑战按钮模板加载失败")
                        return True  # 默认返回可用
                else:
                    self.log("⚠️ 再次挑战按钮模板文件不存在")
                    return True  # 默认返回可用
            
            if not hasattr(self, 'retry_button_template') or self.retry_button_template is None:
                return True  # 如果没有模板，默认返回可用
            
            # 使用模板匹配找到再次挑战按钮
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            result = cv2.matchTemplate(gray_frame, self.retry_button_template, cv2.TM_CCOEFF_NORMED)
            locations = np.where(result >= 0.8)
            
            if len(locations[0]) > 0:
                # 找到按钮，检查颜色状态
                y, x = locations[0][0], locations[1][0]
                h, w = self.retry_button_template.shape
                
                # 提取按钮区域（添加padding避免边框影响）
                padding = 5
                roi = frame[y + padding:y + h - padding, x + padding:x + w - padding]
                
                if roi.size == 0:
                    roi = frame[y:y + h, x:x + w]
                
                # 检查是否为灰色（参考zhongmochongbaizhe的is_gray函数）
                is_gray = self.is_button_gray(roi)
                
                status = "灰色（不可用）" if is_gray else "彩色（可用）"
                self.log(f"再次挑战按钮状态: {status}")
                
                return not is_gray  # 不是灰色就是可用的
            else:
                self.log("未找到再次挑战按钮，默认为可用")
                return True
                
        except Exception as e:
            self.log(f"检查再次挑战按钮状态时发生错误: {e}")
            return True  # 出错时默认返回可用
    
    def is_button_gray(self, roi):
        """检查按钮是否为灰色（不可用状态）"""
        try:
            # 计算平均颜色
            mean_color = np.mean(roi, axis=(0, 1))
            b, g, r = mean_color
            
            # 计算RGB颜色差异
            color_diff = max(abs(r - g), abs(g - b), abs(b - r))
            
            # 转换为HSV并计算饱和度
            roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            mean_hsv = np.mean(roi_hsv, axis=(0, 1))
            saturation = mean_hsv[1]
            
            self.log(f"按钮颜色分析 - RGB: [{b:.1f}, {g:.1f}, {r:.1f}], 差异: {color_diff:.1f}, 饱和度: {saturation:.1f}")
            
            # 灰色判断标准：颜色差异小且饱和度低
            is_gray = color_diff < 10 and saturation < 100
            
            return is_gray
            
        except Exception as e:
            self.log(f"颜色分析时发生错误: {e}")
            return False
    
    def check_continue_challenge(self, game_window, sct, region, timeout=5):
        """检查是否可以继续挑战"""
        self.log("检查是否可以继续挑战...")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                
                detected = detect_objects_template(frame, self.templates)
                
                # 检查各种可能的继续挑战界面元素
                continue_indicators = ['yaoqizhuizong', 'xuanzejuese', 'youxicaidan']
                
                for indicator in continue_indicators:
                    if indicator in detected:
                        self.log(f"检测到 {indicator}，可以继续挑战")
                        return True
                        
                time.sleep(0.5)
                
            except Exception as e:
                self.log(f"检查继续挑战时发生错误: {e}")
                time.sleep(0.5)
                
        self.log("继续挑战检查超时")
        return False
    
    def handle_role_switching(self, game_window):
        """处理角色切换逻辑"""
        self.log("开始角色切换逻辑")
        
        try:
            # 实现角色切换的具体逻辑
            # 例如点击选择角色、确认等操作
            
            # 按ESC键打开菜单
            self.input_controller.press_key(KeyMapper.get_key_code('ESC'), duration=0.1)
            time.sleep(1)
            
            # 后续的角色切换逻辑...
            
            self.current_role += 1
            self.log(f"角色切换完成，当前角色: {self.current_role}/{self.total_roles}")
            
        except Exception as e:
            self.log(f"角色切换失败: {e}")
    
    def run_automation(self, stop_event, total_roles=1, log_callback=None):
        """运行妖气追踪自动化主循环"""
        self.stop_event = stop_event
        self.log = log_callback if log_callback else print
        self.total_roles = total_roles
        self.current_role = 0
        
        # 启用单例管理器
        from singletons import enable_singletons
        enable_singletons()
        
        self.log("开始妖气追踪自动化")
        
        # 获取游戏窗口
        game_window = self.get_game_window()
        if not game_window:
            self.log("无法获取游戏窗口，停止自动化")
            return
            
        # 导航到妖气追踪
        if not self.navigate_to_yaoqi_tracking(game_window):
            self.log("导航到妖气追踪失败")
            return
        
        # 主循环 - 处理多角色
        with mss.mss() as sct:
            region = {
                'left': game_window.left,
                'top': game_window.top,
                'width': game_window.width, 
                'height': game_window.height
            }
            
            while not self.stop_event.is_set() and self.current_role < self.total_roles:
                try:
                    self.log(f"=== 开始处理角色 {self.current_role + 1}/{self.total_roles} ===")
                    
                    # 妖气追踪主循环
                    self.run_yaoqi_main_loop(game_window, sct, region)
                    
                    # 角色完成后的处理
                    if self.current_role < self.total_roles - 1:
                        self.log("当前角色完成，准备切换下一个角色")
                        self.handle_role_switching(game_window)
                    else:
                        self.log("所有角色完成")
                        break
                        
                except Exception as e:
                    self.log(f"角色处理过程中发生错误: {e}")
                    self.current_role += 1  # 跳过当前角色
                    
        self.log("妖气追踪自动化结束")
    
    def run_yaoqi_main_loop(self, game_window, sct, region):
        """妖气追踪主循环"""
        self.log("开始妖气追踪主循环")
        
        while not self.stop_event.is_set():
            try:
                # 检测当前地图
                current_map, current_frame = detect_current_map(game_window, self.templates)
                
                if current_map and current_map.startswith('ditu'):
                    self.log(f"检测到地图 {current_map}，开始专注刷图模式")
                    
                    # 进入专注刷图模式，直到检测到fanpai或完成拾取继续挑战
                    farming_result = self.run_map_farming_mode(
                        game_window, current_map, sct, region, current_frame
                    )
                    
                    # 如果farming_result返回False，说明无法继续挑战，退出循环
                    if farming_result == False:
                        self.log("无法继续挑战，退出妖气追踪")
                        break
                    
                    # 如果返回True，说明继续挑战成功，继续主循环等待检测新地图
                    self.log("继续挑战成功，等待检测新地图...")
                    
                else:
                    # 等待检测到有效地图
                    self.log("等待检测地图...")
                    time.sleep(1)
                
            except Exception as e:
                self.log(f"妖气追踪循环中发生错误: {str(e)}")
                time.sleep(1)


def main():
    """测试函数"""
    print("妖气追踪自动化测试")
    
    automator = YaoqizhuizongAutomator()
    
    # 创建一个简单的停止事件用于测试
    import threading
    stop_event = threading.Event()
    
    try:
        automator.run_automation(stop_event, total_roles=1)
    except KeyboardInterrupt:
        print("接收到中断信号，停止自动化")
        stop_event.set()


if __name__ == "__main__":
    main()