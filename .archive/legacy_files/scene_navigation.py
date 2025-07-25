import cv2
import numpy as np
import mss
import pygetwindow as gw
import time
import win32gui
import win32con
import win32api  # 添加缺少的导入
import sys
import os
from ultralytics import YOLO  # 添加YOLO模型导入
from input_controller import DefaultInputController, KeyMapper
import math

input_controller = DefaultInputController()
CONFIDENCE_THRESHOLD = 0.05
GAME_TITLE = "地下城与勇士：创新世纪"

# 小地图区域配置（参考main3.py）
MAP_X1, MAP_Y1, MAP_X2, MAP_Y2 = 929, 53, 1059, 108  # 小地图坐标

def get_game_window():
    try:
        windows = gw.getWindowsWithTitle(GAME_TITLE)
        if not windows:
            raise ValueError(f"未找到标题为 '{GAME_TITLE}' 的窗口")
        return windows[0]
    except Exception as e:
        print(f"获取游戏窗口失败: {e}")
        return None

def activate_window(game_window):
    try:
        win32gui.ShowWindow(game_window._hWnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(game_window._hWnd)
        win32gui.SetActiveWindow(game_window._hWnd)
        time.sleep(1)
        current_foreground = win32gui.GetWindowText(win32gui.GetForegroundWindow())
        if GAME_TITLE in current_foreground:
            print("窗口已激活")
        else:
            print("窗口激活可能失败")
    except Exception as e:
        print(f"激活窗口失败: {e}")

def click_position(x, y, game_window):
    try:
        activate_window(game_window)
        game_window = get_game_window()
        if not game_window:
            print("未找到游戏窗口，停止点击")
            return

        abs_x = game_window.left + x
        abs_y = game_window.top + y

        screen_width = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
        screen_height = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
        if not (0 <= abs_x < screen_width and 0 <= abs_y < screen_height):

            print(f"坐标超出屏幕范围: ({abs_x}, {abs_y})，屏幕: ({screen_width}, {screen_height})")
            return

        input_controller.click(abs_x, abs_y, button="left")
        print(f"点击位置: ({abs_x}, {abs_y})")
    except Exception as e:
        print(f"点击失败: {e}, 尝试位置: ({abs_x}, {abs_y})")

def detect_objects_template(frame, templates):
    """使用模板匹配检测界面元素"""
    detected = {}
    
    try:
        if frame is None or frame.size == 0:
            print("警告：输入帧为空")
            return detected
            
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        for template_name, template in templates.items():
            if template is not None and template.size > 0:
                try:
                    # 检查模板和图像尺寸
                    if template.shape[0] > gray_frame.shape[0] or template.shape[1] > gray_frame.shape[1]:
                        print(f"警告：模板 {template_name} 尺寸过大，跳过")
                        continue
                        
                    result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
                    locations = np.where(result >= 0.8)  # 阈值0.8
                    
                    if len(locations[0]) > 0:
                        # 取第一个匹配位置
                        y, x = locations[0][0], locations[1][0]
                        h, w = template.shape
                        detected[template_name] = (x, y, x + w, y + h)
                        print(f"模板检测到: {template_name} at ({x}, {y}, {x + w}, {y + h})")
                except Exception as e:
                    print(f"模板 {template_name} 检测错误: {e}")
                    continue
            else:
                print(f"警告：模板 {template_name} 为空或无效")
    except Exception as e:
        print(f"模板检测整体错误: {e}")
    
    return detected

def detect_objects(frame, model):
    """保留YOLO检测作为备用"""
    results = model(frame, conf=CONFIDENCE_THRESHOLD)
    detected = {}
    for result in results:
        for box in result.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cls = int(box.cls[0])
            label = model.names[cls]
            detected[label] = (x1, y1, x2, y2)
    return detected

def navigate_to_map(game_window, model, target_map="yaoqi_tracking"):
    # 加载图片模板
    import os
    
    def resource_path(relative_path):
        if hasattr(sys, '_MEIPASS'):
            return os.path.join(sys._MEIPASS, relative_path)
        return os.path.join(os.path.abspath("."), relative_path)
    
    # 安全加载导航所需的模板
    templates = {}
    template_files = {
        'sailiya': 'image/sailiya.png',
        'youjianxiang': 'image/youjianxiang.png',
        'yaoqizhuizongpindao': 'image/yaoqizhuizongpindao.png',
        'yaoqizhuizongxuanze': 'image/yaoqizhuizongxuanze.png',
        'yaoqizhuizong': 'image/yaoqizhuizong.png',
        # 添加12种地图模板
        'ditu1': 'image/ditu1.png',
        'ditu2': 'image/ditu2.png',
        'ditu3': 'image/ditu3.png',
        'ditu4': 'image/ditu4.png',
        'ditu5': 'image/ditu5.png',
        'ditu7': 'image/ditu7.png',
        'ditu9': 'image/ditu9.png',
        'ditu11': 'image/ditu11.png',
        'ditu12': 'image/ditu12.png',
        # 添加fanpai模板（如果存在）
        'fanpai': 'image/fanpai.png',
    }
    
    for name, path in template_files.items():
        try:
            template_path = resource_path(path)
            if os.path.exists(template_path):
                template = cv2.imread(template_path, 0)
                if template is not None and template.size > 0:
                    templates[name] = template
                    print(f"模板 {name} 加载成功，尺寸: {template.shape}")
                else:
                    print(f"警告：模板 {name} 读取失败或为空")
                    templates[name] = None
            else:
                print(f"警告：模板文件 {name} 不存在: {template_path}")
                templates[name] = None
        except Exception as e:
            print(f"警告：加载模板 {name} 时出错: {e}")
            templates[name] = None
    
    navigation_steps = {
        "yaoqi_tracking": [
            {"detect": "sailiya", "action": lambda: (print("检测到塞利亚，按N键打开任务面板"), activate_window(game_window), input_controller.press_key(KeyMapper.get_key_code('N'), duration=0.05), time.sleep(0.5))},
            {"detect": "yaoqizhuizongpindao", "action": lambda x1, y1, x2, y2: (print(f"检测到妖气追踪频道，点击 ({(x1 + x2) // 2}, {(y1 + y2) // 2})"), click_position((x1 + x2) // 2, (y1 + y2) // 2, game_window))},
            {"wait": 18, "detect_absence": "yaoqizhuizongpindao", "action": lambda: (time.sleep(2), activate_window(game_window), input_controller.press_key(KeyMapper.get_key_code('N'), duration=0.05), time.sleep(1), click_position(359, 148, game_window))},
            {"wait": 19, "detect": "yaoqizhuizongxuanze", "action": lambda x1, y1, x2, y2: (print(f"检测到妖气追踪选择，双击 (580, 354)"), click_position(580, 354, game_window), time.sleep(0.2), click_position(580, 354, game_window), time.sleep(2))},
            {"fail_action": lambda: (activate_window(game_window), input_controller.press_key(KeyMapper.get_key_code('ESC'), duration=0.05), click_position(818, 541, game_window), time.sleep(1), click_position(504, 336, game_window), time.sleep(2))}
        ],
    }

    if target_map not in navigation_steps:
        print(f"未定义的导航目标: {target_map}")
        return False

    steps = navigation_steps[target_map]
    with mss.mss() as sct:
        region = {'left': game_window.left, 'top': game_window.top,
                  'width': game_window.width, 'height': game_window.height}
        frame_count = 0

        for step in steps:
            print(f"执行步骤: {step}")
            if "wait" in step:
                start_time = time.time()
                while time.time() - start_time < step["wait"]:
                    detected = {}  # 初始化detected变量
                    try:
                        screenshot = sct.grab(region)
                        frame = np.array(screenshot)
                        if frame is None or frame.size == 0:
                            print("警告：截图为空，跳过此次检测")
                            time.sleep(0.1)
                            continue
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                        detected = detect_objects_template(frame, templates)
                    except Exception as e:
                        print(f"截图或检测错误: {e}")
                        time.sleep(0.1)
                        continue
                    print(f"检测到的对象: {detected}")

                    if "detect" in step and step["detect"] in detected:
                        x1, y1, x2, y2 = detected[step["detect"]]
                        print(f"检测到 {step['detect']}，执行动作")
                        try:
                            step["action"](x1, y1, x2, y2)
                            if step["detect"] == "yaoqizhuizongxuanze":
                                print("等待验证导航是否成功（检测 yaoqizhuizong）")
                                verify_start_time = time.time()
                                while time.time() - verify_start_time < 3:  # 增加验证时间到3秒
                                    try:
                                        screenshot = sct.grab(region)
                                        frame = np.array(screenshot)
                                        if frame is not None and frame.size > 0:
                                            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                                            verify_detected = detect_objects_template(frame, templates)
                                            print(f"验证检测到的对象: {verify_detected}")
                                            # 检查是否检测到了yaoqizhuizong（表示进入了妖气追踪地图）
                                            if "yaoqizhuizong" in verify_detected:
                                                print("检测到 yaoqizhuizong，导航成功")
                                                return True
                                            # 检查是否检测到了任何地图标识
                                            map_detected = any(key in verify_detected for key in ["ditu1", "ditu2", "ditu3", "ditu4", "ditu5", "ditu7", "ditu9", "ditu11", "ditu12"])
                                            if map_detected:
                                                detected_maps = [key for key in verify_detected.keys() if key.startswith("ditu")]
                                                print(f"检测到地图标识: {detected_maps}，导航成功")
                                                return True
                                        time.sleep(0.1)
                                    except Exception as e:
                                        print(f"验证检测错误: {e}")
                                        time.sleep(0.1)
                                print("未检测到 yaoqizhuizong 或地图标识，导航失败")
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
                    time.sleep(0.1)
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
                    detected = {}  # 初始化detected变量
                    try:
                        screenshot = sct.grab(region)
                        frame = np.array(screenshot)
                        if frame is None or frame.size == 0:
                            print("警告：截图为空，跳过此次检测")
                            time.sleep(0.1)
                            continue
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                        if frame_count % 3 == 0:
                            detected = detect_objects_template(frame, templates)
                    except Exception as e:
                        print(f"截图或检测错误: {e}")
                        time.sleep(0.1)
                        continue
                    
                    if frame_count % 3 == 0:  # 只在实际检测时打印
                        print(f"检测到的对象: {detected}")
                    
                    if step["detect"] in detected:
                        if "action" in step and callable(step["action"]):
                            try:
                                if "x1" in step["action"].__code__.co_varnames:
                                    x1, y1, x2, y2 = detected[step["detect"]]
                                    print(f"检测到 {step['detect']}，执行动作")
                                    step["action"](x1, y1, x2, y2)
                                else:
                                    step["action"]()
                                break
                            except Exception as e:
                                print(f"执行动作失败: {e}")
                                return False
                    time.sleep(0.1)

            elif "fail_action" in step and "wait" not in step:
                continue

        print("导航未完成最终验证，检查当前状态")
        try:
            screenshot = sct.grab(region)
            frame = np.array(screenshot)
            if frame is not None and frame.size > 0:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                detected = detect_objects_template(frame, templates)
            else:
                detected = {}
        except Exception as e:
            print(f"最终验证截图错误: {e}")
            detected = {}
        
        print(f"最终检测到的对象: {detected}")
        # 检查是否成功进入妖气追踪（可以检测特定界面元素）
        if detected:  # 如果有任何检测结果，说明界面已经改变
            print("界面已改变，可能导航成功")
            return True
        else:
            print("未检测到界面变化，导航可能失败")
            if "fail_action" in steps[-1]:
                try:
                    steps[-1]["fail_action"]()
                    print("执行最后的失败操作")
                except Exception as e:
                    print(f"执行最后的失败操作时出错: {e}")
            return False

def enter_yaoqi_tracking(game_window, model):
    """兼容旧接口，调用通用导航函数"""
    return navigate_to_map(game_window, model, "yaoqi_tracking")


def detect_current_map(game_window, templates):
    """检测当前处于哪个地图，返回概率最高的地图"""
    with mss.mss() as sct:
        region = {'left': game_window.left, 'top': game_window.top,
                  'width': game_window.width, 'height': game_window.height}
        
        try:
            screenshot = sct.grab(region)
            frame = np.array(screenshot)
            if frame is None or frame.size == 0:
                print("无法获取屏幕截图")
                return None, None
            
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # 检查是否检测到任何地图标识，并计算匹配度
            map_keys = ["ditu1", "ditu2", "ditu3", "ditu4", "ditu5", "ditu7", "ditu9", "ditu11", "ditu12"]
            map_confidences = {}
            all_confidences = {}  # 记录所有置信度，包括低于阈值的
            
            for map_key in map_keys:
                if map_key in templates and templates[map_key] is not None:
                    try:
                        # 使用模板匹配计算置信度
                        template = templates[map_key]
                        if template.shape[0] <= gray_frame.shape[0] and template.shape[1] <= gray_frame.shape[1]:
                            result = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
                            _, max_val, _, max_loc = cv2.minMaxLoc(result)
                            
                            # 记录所有置信度
                            all_confidences[map_key] = max_val
                            
                            if max_val >= 0.8:  # 阈值0.8
                                map_confidences[map_key] = max_val
                                print(f"检测到地图 {map_key}，置信度: {max_val:.3f}")
                    except Exception as e:
                        print(f"检测地图 {map_key} 时出错: {e}")
            
            # 返回置信度最高的地图（优先返回符合阈值的）
            if map_confidences:
                best_map = max(map_confidences, key=map_confidences.get)
                best_confidence = map_confidences[best_map]
                print(f"选择置信度最高的地图: {best_map} (置信度: {best_confidence:.3f})")
                return best_map, frame
            
            # 如果没有符合阈值的地图，但检测到了yaoqizhuizong，尝试选择相似度最高的地图
            detected = detect_objects_template(frame, templates)
            if "yaoqizhuizong" in detected and all_confidences:
                # 输出所有置信度用于调试
                print("所有地图置信度:")
                for map_name, confidence in sorted(all_confidences.items(), key=lambda x: x[1], reverse=True):
                    print(f"  {map_name}: {confidence:.3f}")
                
                best_map = max(all_confidences, key=all_confidences.get)
                best_confidence = all_confidences[best_map]
                
                # 只有当最高置信度大于0.5时才选择，避免完全错误的匹配
                if best_confidence > 0.5:
                    print(f"检测到妖气追踪界面，选择相似度最高的地图: {best_map} (置信度: {best_confidence:.3f}，低于阈值但为最佳匹配)")
                    return best_map, frame
                else:
                    print(f"检测到妖气追踪界面，但最高置信度 {best_confidence:.3f} 过低，无法确定地图")
                    return "yaoqizhuizong", frame
            elif "yaoqizhuizong" in detected:
                print("检测到妖气追踪界面，但无法确定具体地图")
                return "yaoqizhuizong", frame
            
            print("未检测到任何地图标识")
            return None, frame
            
        except Exception as e:
            print(f"检测地图时发生错误: {e}")
            return None, None


def detect_minimap_blinking(frame, prev_roi, door_states, last_door_open_times, model, frame_count, templates=None):
    """
    小地图检测函数，参考main3.py中的detect_blinking函数
    返回: (fanpai_detected, current_roi, debug_roi, character_grid, boss_grid, chenghao_box, door_states, last_door_open_times, monsters)
    """
    roi = frame[MAP_Y1:MAP_Y2, MAP_X1:MAP_X2]
    if roi.size == 0 or np.mean(roi) < 10:
        print("警告：小地图 ROI 无效或黑屏，跳过检测")
        return False, roi, roi, None, None, None, door_states, last_door_open_times, []
    
    # 3x7 网格划分
    grid_height = (MAP_Y2 - MAP_Y1) // 3
    grid_width = (MAP_X2 - MAP_X1) // 7
    debug_roi = roi.copy()
    
    last_character_grid = None
    boss_grid = None
    chenghao_box = None
    monsters = []
    current_time = time.time()
    
    # 颜色检测阈值设置
    target_bgr = np.array([17, 135, 94])  # 门的颜色
    bgr_tolerance = 20
    lower_bgr = np.clip(target_bgr - bgr_tolerance, 0, 255)
    upper_bgr = np.clip(target_bgr + bgr_tolerance, 0, 255)
    
    boss_bgr = np.array([2, 80, 232])  # Boss的颜色
    boss_tolerance = 30
    lower_boss_bgr = np.clip(boss_bgr - boss_tolerance, 0, 255)
    upper_boss_bgr = np.clip(boss_bgr + boss_tolerance, 0, 255)
    
    # 人物检测（蓝色区域）
    hsv_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    lower_blue = np.array([90, 150, 50])
    upper_blue = np.array([130, 255, 255])
    blue_mask = cv2.inRange(hsv_roi, lower_blue, upper_blue)
    
    # 遍历每个网格
    for row in range(3):
        for col in range(7):
            x = col * grid_width
            y = row * grid_height
            grid_name = f"{row + 1}-{col + 1}"
            
            detect_x_start = x + 2
            detect_y_start = y + 2
            detect_x_end = x + grid_width - 2
            detect_y_end = y + grid_height - 2
            
            # 检测人物位置（蓝色小点）6x10大小）
            patch_blue_mask = blue_mask[detect_y_start:detect_y_end, detect_x_start:detect_x_end]
            contours, _ = cv2.findContours(patch_blue_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                bx, by, bw, bh = cv2.boundingRect(contour)
                if bw == 6 and bh == 10:
                    last_character_grid = grid_name
                    cv2.rectangle(debug_roi, (detect_x_start + bx, detect_y_start + by),
                                  (detect_x_start + bx + bw, detect_y_start + by + bh), (255, 0, 0), 1)
                    break
            
            # 检测 Boss位置（红色区域）8-12x8-12大小）
            grid_patch = roi[detect_y_start:detect_y_end, detect_x_start:detect_x_end]
            boss_mask = cv2.inRange(grid_patch, lower_boss_bgr, upper_boss_bgr)
            contours, _ = cv2.findContours(boss_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                bx, by, bw, bh = cv2.boundingRect(contour)
                if 8 <= bw <= 12 and 8 <= bh <= 12:
                    boss_grid = grid_name
                    cv2.rectangle(debug_roi, (detect_x_start + bx, detect_y_start + by),
                                  (detect_x_start + bx + bw, detect_y_start + by + bh), (0, 255, 255), 1)
                    break
            
            # 检测门的状态（绿色区域）
            door_mask = cv2.inRange(grid_patch, lower_bgr, upper_bgr)
            door_open = np.sum(door_mask) > 100
            
            if door_open:
                door_states[grid_name] = 'open'
                last_door_open_times[grid_name] = current_time
            else:
                door_states[grid_name] = 'closed'
                if grid_name in last_door_open_times:
                    del last_door_open_times[grid_name]
            
            # 绘制网格状态
            if grid_name == last_character_grid:
                cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), (detect_x_end, detect_y_end), (255, 0, 0), -1)
                cv2.putText(debug_roi, "Player", (detect_x_start, detect_y_start - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
            elif grid_name == boss_grid:
                cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), (detect_x_end, detect_y_end), (0, 255, 255), -1)
                cv2.putText(debug_roi, "Boss", (detect_x_start, detect_y_start - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
            elif door_states[grid_name] == 'open':
                cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), (detect_x_end, detect_y_end), (0, 255, 0), -1)
                cv2.putText(debug_roi, "Open", (detect_x_start, detect_y_start - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
            else:
                cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), (detect_x_end, detect_y_end), (0, 0, 255), -1)
            
            # 绘制网格边界和编号
            cv2.rectangle(debug_roi, (x, y), (x + grid_width, y + grid_height), (255, 255, 0), 1)
            cv2.putText(debug_roi, grid_name, (x + 5, y + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
    
    # YOLO 检测（优化版本，保存上次检测结果）
    fanpai_detected = False
    
    # 模板匹配检测fanpai（优先使用模板匹配）
    if templates and 'fanpai' in templates and templates['fanpai'] is not None:
        try:
            gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            fanpai_template = templates['fanpai']
            
            # 检查模板尺寸
            if fanpai_template.shape[0] <= gray_frame.shape[0] and fanpai_template.shape[1] <= gray_frame.shape[1]:
                result = cv2.matchTemplate(gray_frame, fanpai_template, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(result)
                
                if max_val >= 0.7:  # 降低阈值到0.7提高检测敏感度
                    fanpai_detected = True
                    print(f"🎯 模板匹配检测到fanpai，置信度: {max_val:.3f}")
                    
                    # 在帧上绘制检测结果
                    h, w = fanpai_template.shape
                    top_left = max_loc
                    bottom_right = (top_left[0] + w, top_left[1] + h)
                    cv2.rectangle(frame, top_left, bottom_right, (0, 255, 0), 2)
                    cv2.putText(frame, f"fanpai {max_val:.2f}", (top_left[0], top_left[1] - 10), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        except Exception as e:
            print(f"模板匹配检测fanpai时发生错误: {e}")
    
    # 使用静态变量保存上次检测的chenghao_box
    if not hasattr(detect_minimap_blinking, 'last_chenghao_box'):
        detect_minimap_blinking.last_chenghao_box = None
        detect_minimap_blinking.last_detection_frame = 0
    
    # 每3帧检测一次YOLO（提高检测频率）
    if model and frame_count % 3 == 0:
        try:
            results = model(frame, conf=CONFIDENCE_THRESHOLD, verbose=False)
            current_chenghao_box = None
            
            for result in results:
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = box.conf[0]
                    cls = int(box.cls[0])
                    label = f"{model.names[cls]} {conf:.2f}"
                    
                    if model.names[cls] == "chenghao":
                        current_chenghao_box = [x1, y1, x2, y2]
                        chenghao_box = current_chenghao_box
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
                    elif model.names[cls] == "boss":
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
                        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
                    # fanpai检测已移至模板匹配部分
                    elif model.names[cls] == "monster":
                        monsters.append([x1, y1, x2, y2])
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 255), 2)
                        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 2)
                    else:
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)
                        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
            # 更新缓存的chenghao_box
            if current_chenghao_box is not None:
                detect_minimap_blinking.last_chenghao_box = current_chenghao_box
                detect_minimap_blinking.last_detection_frame = frame_count
                
        except Exception as e:
            print(f"YOLO检测出错: {e}")
    else:
        # 非检测帧，使用缓存的chenghao_box（如果不超过10帧）
        if (detect_minimap_blinking.last_chenghao_box is not None and 
            frame_count - detect_minimap_blinking.last_detection_frame <= 10):
            chenghao_box = detect_minimap_blinking.last_chenghao_box
            # 用虚线框显示缓存的位置
            x1, y1, x2, y2 = chenghao_box
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 128), 1)  # 暗红色虚线
    
    # 调试信息
    if chenghao_box is None:
        print(f"⚠️  未检测到chenghao位置 (帧{frame_count})")
    
    return fanpai_detected, roi, debug_roi, last_character_grid, boss_grid, chenghao_box, door_states, last_door_open_times, monsters


def process_yaoqi_map_logic(game_window, current_map, templates, frame=None):
    """处理妖气追踪地图逻辑，集成小地图检测"""
    print(f"开始处理妖气追踪地图逻辑: {current_map}")
    
    # 导入地图逻辑和攻击模块
    try:
        from map_logic import (run_ditu1, run_ditu2, run_ditu3, run_ditu4, run_ditu5,
                              run_ditu7, run_ditu9, run_ditu11, run_ditu12)
        
        # 使用全局单例管理器，避免重复创建实例
        from singletons import get_action_controller, get_yaoqi_attacker, get_yolo_model, enable_singletons
        
        # 确保单例管理器已启用
        enable_singletons()
        
        # 使用全局单例
        action_controller = get_action_controller()
        attacker = get_yaoqi_attacker()
        
        # 检查单例是否成功创建
        if action_controller is None or attacker is None:
            print("❌ 单例创建失败，可能存在导入或初始化问题")
            print(f"   ActionController: {action_controller}")
            print(f"   YaoqiAttacker: {attacker}")
            return False
        
        # 初始化小地图相关状态（只在第一次调用时初始化）
        if not hasattr(process_yaoqi_map_logic, 'initialized'):
            print("⚡ 首次初始化小地图相关状态")
            process_yaoqi_map_logic.door_states = {f"{row}-{col}": "closed" for row in range(1, 4) for col in range(1, 8)}
            process_yaoqi_map_logic.last_door_open_times = {}
            process_yaoqi_map_logic.prev_roi = None
            process_yaoqi_map_logic.frame_count = 0
            process_yaoqi_map_logic.initialized = True
            
            # 加载fanpai模板（如果存在）
            if 'fanpai' in templates and templates['fanpai'] is not None:
                attacker.fanpai_template = templates['fanpai']
                print("✓ fanpai模板已加载")
            print("✅ 小地图状态初始化完成")
        
        # 更新fanpai模板（如果需要）
        if 'fanpai' in templates and templates['fanpai'] is not None and not hasattr(attacker, 'fanpai_template'):
            attacker.fanpai_template = templates['fanpai']
            print("fanpai模板已更新到攻击器")
        
        # 获取当前屏幕状态 - 添加安全检查
        try:
            with mss.mss() as sct:
                region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                screenshot = sct.grab(region)
                
                # 检查截图是否有效
                if screenshot is None or screenshot.size == 0:
                    print("❌ 屏幕截图失败或为空")
                    return False
                
                screenshot_array = np.array(screenshot)
                if screenshot_array.size == 0:
                    print("❌ 屏幕截图数组为空")
                    return False
                
                frame_rgb = cv2.cvtColor(screenshot_array, cv2.COLOR_BGRA2RGB)
                frame_bgr = cv2.cvtColor(screenshot_array, cv2.COLOR_BGRA2BGR)
                current_frame = frame_bgr.copy() if frame is None else frame
                
                print(f"✅ 屏幕截图成功，尺寸: {screenshot_array.shape}")
                
        except Exception as screenshot_error:
            print(f"❌ 屏幕截图过程中发生错误: {screenshot_error}")
            return False
        
        # 进行小地图检测（参考main3.py的detect_blinking函数）
        process_yaoqi_map_logic.frame_count += 1
        frame_count = process_yaoqi_map_logic.frame_count
        
        # 使用全局YOLO模型单例
        yolo_model = get_yolo_model()
        if yolo_model is None:
            # 如果单例未启用，不创建临时模型避免内存冲突
            print("⚠️  YOLO模型单例未启用，跳过YOLO检测")
            yolo_model = None
        
        # 执行小地图检测
        fanpai_detected, current_roi, debug_roi, character_grid, boss_grid, chenghao_box, door_states, last_door_open_times, monsters = detect_minimap_blinking(
            current_frame, 
            process_yaoqi_map_logic.prev_roi, 
            process_yaoqi_map_logic.door_states, 
            process_yaoqi_map_logic.last_door_open_times, 
            yolo_model, 
            frame_count,
            templates
        )
        
        # 更新状态
        process_yaoqi_map_logic.prev_roi = current_roi.copy() if current_roi is not None else None
        process_yaoqi_map_logic.door_states = door_states
        process_yaoqi_map_logic.last_door_open_times = last_door_open_times
        
        # 输出小地图检测结果
        print(f"=== 小地图检测结果 ===")
        print(f"帧号: {frame_count}")
        print(f"当前地图: {current_map}")
        print(f"人物位置: {character_grid if character_grid else '未检测到'}")
        print(f"Boss位置: {boss_grid if boss_grid else '未检测到'}")
        print(f"怪物数量: {len(monsters)}")
        open_doors = [grid for grid, state in door_states.items() if state == 'open']
        print(f"开启的门: {', '.join(open_doors) if open_doors else '无'}")
        print(f"翻牌检测: {'是' if fanpai_detected else '否'}")
        
        # 如果检测到fanpai，返回特殊状态
        if fanpai_detected:
            print("检测到fanpai，地图刷完")
            return 'fanpai_detected'
        
        # 如果当前地图是ditu1-ditu12之一，进行速度检测
        valid_maps = ["ditu1", "ditu2", "ditu3", "ditu4", "ditu5", "ditu7", "ditu9", "ditu11", "ditu12"]
        if current_map in valid_maps and attacker is not None:
            print(f"确认地图: {current_map}，检查是否需要速度检测")
            attacker.confirm_map_and_detect_speed(current_map, game_window)
        
        # 获取技能可用性
        skill_availability = attacker.get_available_skills(frame_bgr) if attacker is not None else []
        
        # 根据地图类型执行对应的逻辑
        map_functions = {
            "ditu1": run_ditu1,
            "ditu2": run_ditu2,
            "ditu3": run_ditu3,
            "ditu4": run_ditu4,
            "ditu5": run_ditu5,
            "ditu7": run_ditu7,
            "ditu9": run_ditu9,
            "ditu11": run_ditu11,
            "ditu12": run_ditu12,
        }
        
        # 如果检测到人物位置且有地图函数，执行相应逻辑
        if current_map in map_functions and character_grid:
            print(f"执行 {current_map} 的地图逻辑，人物位置: {character_grid}")
            try:
                map_functions[current_map](
                    character_grid, door_states, game_window, 
                    chenghao_box, monsters, skill_availability
                )
            except Exception as e:
                print(f"执行地图逻辑失败: {e}")
        else:
            print(f"执行通用战斗逻辑")
            # 执行通用的战斗逻辑
            if monsters and attacker is not None:
                print("检测到怪物，执行攻击")
                result_frame, combat_result = attacker.process_yaoqi_combat(frame_bgr)
                return combat_result
            elif monsters and attacker is None:
                print("检测到怪物，但攻击器未初始化，跳过攻击")
        
        # 返回小地图调试信息供实时显示使用
        return {
            'status': 'success',
            'debug_roi': debug_roi,
            'character_grid': character_grid,
            'boss_grid': boss_grid,
            'door_states': door_states,
            'fanpai_detected': fanpai_detected
        }
        
    except Exception as e:
        print(f"❌ 处理妖气追踪地图逻辑时发生错误: {e}")
        import traceback
        print("📋 详细错误信息:")
        traceback.print_exc()
        
        # 尝试清理可能的问题资源
        try:
            from singletons import reset_all, disable_singletons
            print("🧹 尝试清理单例资源...")
            disable_singletons()
            reset_all()
            print("✅ 资源清理完成")
        except Exception as cleanup_error:
            print(f"⚠️  资源清理失败: {cleanup_error}")
        
        return False


def run_yaoqi_tracking_loop(game_window, templates):
    """运行妖气追踪主循环"""
    print("开始妖气追踪主循环")
    
    try:
        from singletons import get_yaoqi_attacker
        attacker = get_yaoqi_attacker()
        if attacker is None:
            # 如果单例未启用，创建临时实例
            from yaoqi_attack import YaoqiAttacker
            attacker = YaoqiAttacker()
        
        # 主循环
        while True:
            try:
                # 检测当前地图
                current_map = detect_current_map(game_window, templates)
                
                if current_map:
                    print(f"当前地图: {current_map}")
                    
                    # 处理地图逻辑
                    result = process_yaoqi_map_logic(game_window, current_map, templates)
                    
                    if not result:
                        print("地图处理失败，继续循环")
                else:
                    print("未检测到地图，等待...")
                
                # 短暂休息
                time.sleep(0.5)
                
            except KeyboardInterrupt:
                print("接收到中断信号，退出妖气追踪")
                break
            except Exception as e:
                print(f"妖气追踪循环中发生错误: {e}")
                time.sleep(1)
                
    except Exception as e:
        print(f"妖气追踪主循环发生错误: {e}")
        import traceback
        traceback.print_exc()

def main():
    """主程序入口"""
    print("开始导航程序...")

    # 1. 加载模型
    try:
        model = YOLO("models/best.pt")  # 使用项目中的模型路径
        print("模型加载成功")
    except Exception as e:
        print(f"模型加载失败: {e}")
        return

    # 2. 获取游戏窗口
    game_window = get_game_window()
    if not game_window:
        print("无法获取游戏窗口，程序退出")
        return

    print(f"找到游戏窗口: {game_window.title}")

    # 3. 开始导航
    try:
        result = enter_yaoqi_tracking(game_window, model)
        if result:
            print("导航执行成功")
            
            # 4. 重新加载模板用于地图检测
            import os
            def resource_path(relative_path):
                if hasattr(sys, '_MEIPASS'):
                    return os.path.join(sys._MEIPASS, relative_path)
                return os.path.join(os.path.abspath("."), relative_path)
            
            templates = {}
            template_files = {
                'yaoqizhuizong': 'image/yaoqizhuizong.png',
                'ditu1': 'image/ditu1.png',
                'ditu2': 'image/ditu2.png',
                'ditu3': 'image/ditu3.png',
                'ditu4': 'image/ditu4.png',
                'ditu5': 'image/ditu5.png',
                'ditu7': 'image/ditu7.png',
                'ditu9': 'image/ditu9.png',
                'ditu11': 'image/ditu11.png',
                'ditu12': 'image/ditu12.png',
                'fanpai': 'image/fanpai.png',
            }
            
            for name, path in template_files.items():
                try:
                    template_path = resource_path(path)
                    if os.path.exists(template_path):
                        template = cv2.imread(template_path, 0)
                        if template is not None:
                            templates[name] = template
                            print(f"模板 {name} 加载成功")
                        else:
                            print(f"模板 {name} 加载失败")
                    else:
                        print(f"模板文件 {name} 不存在")
                except Exception as e:
                    print(f"加载模板 {name} 时出错: {e}")
            
            # 5. 启动妖气追踪主循环
            print("启动妖气追踪主循环...")
            run_yaoqi_tracking_loop(game_window, templates)
        else:
            print("导航执行失败")
    except Exception as e:
        print(f"导航过程中发生错误: {e}")

if __name__ == "__main__":
    main()

