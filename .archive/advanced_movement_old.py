"""
advanced_movement.py - 高级移动控制器
基于深渊地图的8方向移动逻辑，优化妖气追踪的移动精度
"""

import math
import time
from speed_calculator import SpeedCalculator
from input_controller import DefaultInputController

class AdvancedMovementController:
    """高级移动控制器 - 支持8方向精确移动"""
    
    def __init__(self, input_controller=None):
        """初始化高级移动控制器"""
        self.input_controller = input_controller or DefaultInputController()
        self.speed_calculator = SpeedCalculator()
        
        # 方向键映射
        self.key_map = {
            'right': 39, 'left': 37, 'up': 38, 'down': 40
        }
        
        # 移动参数
        self.min_move_distance = 30  # 最小移动距离
        self.diagonal_threshold = 45  # 斜向移动阈值角度
        
        print("AdvancedMovementController初始化完成")
    
    def calculate_angle(self, dx, dy):
        """计算移动角度"""
        if dx == 0 and dy == 0:
            return 0
        
        angle = math.degrees(math.atan2(dy, dx))
        # 标准化到0-360度范围
        if angle < 0:
            angle += 360
        return angle
    
    def get_movement_for_angle(self, angle):
        """根据角度返回移动方向键组合 - 8方向精确控制"""
        # 将角度标准化到0-360范围
        angle = angle % 360
        
        # 8方向映射
        if -22.5 <= angle <= 22.5 or 337.5 <= angle <= 360:
            return ['right']          # 正右
        elif 22.5 < angle <= 67.5:
            return ['right', 'down']  # 右下
        elif 67.5 < angle <= 112.5:
            return ['down']           # 正下
        elif 112.5 < angle <= 157.5:
            return ['left', 'down']   # 左下
        elif 157.5 < angle <= 202.5:
            return ['left']           # 正左
        elif 202.5 < angle <= 247.5:
            return ['left', 'up']     # 左上
        elif 247.5 < angle <= 292.5:
            return ['up']             # 正上
        elif 292.5 < angle <= 337.5:
            return ['right', 'up']    # 右上
        else:
            return ['right']          # 默认向右
    
    def execute_single_direction_movement(self, direction_key, duration, use_run=False):
        """执行单方向移动 - 参考zhongmochongbaizhe的优化双击奔跑"""
        try:
            key_code = self.key_map[direction_key]
            
            if use_run:
                # 优化的双击奔跑效果
                print(f"🏃‍♂️ 奔跑移动: {direction_key}, 时间: {duration:.3f}秒")
                return self._optimized_double_tap_movement(key_code, duration)
            else:
                # 普通移动
                print(f"🚶‍♂️ 行走移动: {direction_key}, 时间: {duration:.3f}秒")
                self.input_controller.press_key(key_code, duration)
            
            return True
        except Exception as e:
            print(f"单方向移动失败: {e}")
            return False
    
    def _optimized_double_tap_movement(self, key_code, duration):
        """优化的双击奔跑效果 - 参考zhongmochongbaizhe的实现"""
        try:
            # 第一次按键（极短按）- 初始化移动
            self.input_controller.press_key(key_code, 0.01)
            print(f"第一次按下方向键 {key_code} 0.01秒")
            
            # 极短间隔
            time.sleep(0.02)
            
            # 第二次按键（按住）- 触发奔跑并持续移动
            self.input_controller.hold_key(key_code)
            print(f"第二次按下并按住方向键 {key_code}")
            
            # 保持移动指定时间
            time.sleep(duration)
            
            # 释放按键
            self.input_controller.release_key(key_code)
            print(f"释放方向键 {key_code}")
            
            return True
        except Exception as e:
            print(f"优化双击奔跑失败: {e}")
            return False
    
    def execute_diagonal_movement(self, movement_keys, duration, use_run=False, method="v2"):
        """执行斜向移动 - 参考zhongmochongbaizhe的多种流畅斜向移动方案"""
        try:
            if len(movement_keys) != 2:
                print("斜向移动需要两个方向键")
                return False
            
            key1, key2 = movement_keys[0], movement_keys[1]
            key_code1, key_code2 = self.key_map[key1], self.key_map[key2]
            
            if use_run:
                print(f"🏃‍♂️ 斜向奔跑: {key1}+{key2}, 时间: {duration:.3f}秒, 方案: {method}")
                return self._execute_smooth_diagonal_run(key_code1, key_code2, duration, method)
            else:
                print(f"🚶‍♂️ 斜向行走: {key1}+{key2}, 时间: {duration:.3f}秒")
                return self._execute_smooth_diagonal_walk(key_code1, key_code2, duration)
            
        except Exception as e:
            print(f"斜向移动失败: {e}")
            return False
    
    def _execute_smooth_diagonal_run(self, key_code1, key_code2, duration, method="v2"):
        """执行流畅的斜向奔跑 - 参考zhongmochongbaizhe的流畅移动方案"""
        try:
            if method == "v1":
                # 方案1: 快速连续双击 - 几乎同时启动两个方向
                self.input_controller.press_key(key_code1, 0.01)
                time.sleep(0.01)
                self.input_controller.hold_key(key_code1)
                
                time.sleep(0.005)  # 只有5毫秒间隔
                self.input_controller.press_key(key_code2, 0.01)
                time.sleep(0.01)
                self.input_controller.hold_key(key_code2)
                
            elif method == "v2":
                # 方案2: 预启动奔跑 - 先启动奔跑状态再转斜向（推荐）
                # 阶段1: 主方向双击启动奔跑
                self.input_controller.press_key(key_code1, 0.01)
                time.sleep(0.02)
                self.input_controller.hold_key(key_code1)
                
                # 阶段2: 短暂单向奔跑(让奔跑状态稳定)
                time.sleep(0.05)
                
                # 阶段3: 添加第二个方向键，形成斜向
                self.input_controller.hold_key(key_code2)
                
            elif method == "v3":
                # 方案3: 微妙错位双击 - 两个方向键微妙的时间差
                self.input_controller.press_key(key_code1, 0.01)
                time.sleep(0.003)  # 3毫秒错位
                self.input_controller.press_key(key_code2, 0.01)
                
                time.sleep(0.02)
                self.input_controller.hold_key(key_code1)
                time.sleep(0.001)  # 1毫秒错位
                self.input_controller.hold_key(key_code2)
                
            else:  # v4 - 传统同时按下
                # 方案4: 传统游戏风格 - 真正的同时按下
                self.input_controller.press_key(key_code1, 0.01)
                self.input_controller.press_key(key_code2, 0.01)
                
                time.sleep(0.02)
                self.input_controller.hold_key(key_code1)
                self.input_controller.hold_key(key_code2)
            
            # 保持移动指定时间
            time.sleep(duration)
            
            # 释放所有按键
            self._stop_all_movement()
            
            return True
            
        except Exception as e:
            print(f"流畅斜向奔跑失败: {e}")
            return False
    
    def _execute_smooth_diagonal_walk(self, key_code1, key_code2, duration):
        """执行流畅的斜向行走"""
        try:
            # 行走比较简单，直接同时按下即可
            self.input_controller.hold_key(key_code1)
            time.sleep(0.01)
            self.input_controller.hold_key(key_code2)
            
            # 保持移动指定时间
            time.sleep(duration)
            
            # 释放按键
            self.input_controller.release_key(key_code1)
            self.input_controller.release_key(key_code2)
            
            return True
            
        except Exception as e:
            print(f"斜向行走失败: {e}")
            return False
    
    def _stop_all_movement(self):
        """停止所有移动 - 释放所有方向键"""
        try:
            # 释放所有可能的方向键
            all_direction_keys = [37, 38, 39, 40]  # left, up, right, down
            for key_code in all_direction_keys:
                self.input_controller.release_key(key_code)
            
            print("✅ 已停止所有移动")
            
        except Exception as e:
            print(f"停止移动失败: {e}")
    
    def move_to_target(self, current_x, current_y, target_x, target_y, speed_percentage=100, target_type="monster"):
        """
        移动到目标位置 - 使用8方向精确移动和精确时间计算
        
        Args:
            current_x, current_y: 当前位置
            target_x, target_y: 目标位置
            speed_percentage: 角色移速百分比（如91%传入91）
            target_type: 目标类型 ("monster" 或 "fixed")
        
        Returns:
            bool: 移动是否成功
        """
        try:
            # 计算移动向量
            dx = target_x - current_x
            dy = target_y - current_y
            distance = math.sqrt(dx * dx + dy * dy)
            
            # 检查是否需要移动
            if distance < self.min_move_distance:
                print(f"目标距离太近 ({distance:.1f}像素)，无需移动")
                return True
            
            # 计算移动角度
            angle = self.calculate_angle(dx, dy)
            
            # 获取移动方向
            movement_keys = self.get_movement_for_angle(angle)
            
            # 使用精确的移动时间计算（和yaoqi_attack.py一样的方法）
            move_time, use_run = self.speed_calculator.calculate_optimal_move_time(
                distance, speed_percentage, target_type
            )
            
            move_type = "奔跑" if use_run else "行走"
            print(f"📍 移动目标: ({current_x}, {current_y}) -> ({target_x}, {target_y})")
            print(f"📏 距离: {distance:.1f}像素, 移速: {speed_percentage}%, 角度: {angle:.1f}°")
            print(f"🎯 移动方向: {movement_keys}, 时间: {move_time:.3f}秒 ({move_type})")
            
            # 执行移动
            if len(movement_keys) == 1:
                # 单方向移动
                success = self.execute_single_direction_movement(
                    movement_keys[0], move_time, use_run
                )
            else:
                # 斜向移动
                success = self.execute_diagonal_movement(
                    movement_keys, move_time, use_run
                )
            
            return success
            
        except Exception as e:
            print(f"移动到目标失败: {e}")
            return False
    
    def move_to_monster(self, current_x, current_y, monster_x, monster_y, speed_percentage=100):
        """移动到怪物位置 - 专门的怪物追击移动"""
        return self.move_to_target(
            current_x, current_y, monster_x, monster_y, 
            speed_percentage, "monster"
        )
    
    def move_to_fixed_point(self, current_x, current_y, target_x, target_y, speed_percentage=100):
        """移动到固定目标 - 专门的固定点移动"""
        return self.move_to_target(
            current_x, current_y, target_x, target_y, 
            speed_percentage, "fixed"
        )
    
    def get_movement_info(self, current_x, current_y, target_x, target_y):
        """获取移动信息（不执行移动）"""
        dx = target_x - current_x
        dy = target_y - current_y
        distance = math.sqrt(dx * dx + dy * dy)
        angle = self.calculate_angle(dx, dy)
        movement_keys = self.get_movement_for_angle(angle)
        
        return {
            'distance': distance,
            'angle': angle,
            'movement_keys': movement_keys,
            'dx': dx,
            'dy': dy
        }
    
    def select_optimal_diagonal_method(self, dx, dy, distance):
        """
        智能选择最佳斜向移动方案 - 参考zhongmochongbaizhe的性能优化
        
        Args:
            dx, dy: 移动向量
            distance: 移动距离
            
        Returns:
            str: 推荐的移动方案 ("v1", "v2", "v3", "v4")
        """
        # 快速距离检查（避免开方运算）
        if distance < 50:  # 距离太近，使用默认方案
            return "v2"
        
        # 快速角度判断（避免复杂计算）
        abs_dx, abs_dy = abs(dx), abs(dy)
        
        if abs_dx > abs_dy:
            # 主要是水平移动
            if abs_dy < abs_dx * 0.5:
                return "v2"  # 接近水平，使用预启动奔跑
            else:
                return "v1"  # 需要快速响应
        else:
            # 主要是垂直移动
            if abs_dx < abs_dy * 0.5:
                return "v2"  # 接近垂直，使用预启动奔跑
            else:
                return "v3"  # 需要精确控制
    
    def move_to_target_with_smart_method(self, current_x, current_y, target_x, target_y, speed_percentage=100, target_type="monster"):
        """
        使用智能方案选择的移动到目标位置 - 精确时间计算版本
        """
        try:
            # 计算移动向量
            dx = target_x - current_x
            dy = target_y - current_y
            distance = math.sqrt(dx * dx + dy * dy)
            
            # 检查是否需要移动
            if distance < self.min_move_distance:
                print(f"目标距离太近 ({distance:.1f}像素)，无需移动")
                return True
            
            # 计算移动角度
            angle = self.calculate_angle(dx, dy)
            
            # 获取移动方向
            movement_keys = self.get_movement_for_angle(angle)
            
            # 使用精确的移动时间计算（和yaoqi_attack.py一样的方法）
            move_time, use_run = self.speed_calculator.calculate_optimal_move_time(
                distance, speed_percentage, target_type
            )
            
            move_type = "奔跑" if use_run else "行走"
            print(f"📍 智能移动: ({current_x}, {current_y}) -> ({target_x}, {target_y})")
            print(f"📏 距离: {distance:.1f}像素, 移速: {speed_percentage}%, 角度: {angle:.1f}°")
            print(f"🎯 移动方向: {movement_keys}, 时间: {move_time:.3f}秒 ({move_type})")
            
            # 执行移动
            if len(movement_keys) == 1:
                # 单方向移动
                success = self.execute_single_direction_movement(
                    movement_keys[0], move_time, use_run
                )
            else:
                # 斜向移动 - 使用智能方案选择
                optimal_method = self.select_optimal_diagonal_method(dx, dy, distance)
                print(f"🧠 选择斜向移动方案: {optimal_method}")
                
                success = self.execute_diagonal_movement(
                    movement_keys, move_time, use_run, optimal_method
                )
            
            return success
            
        except Exception as e:
            print(f"智能移动失败: {e}")
            return False


def test_advanced_movement():
    """测试高级移动控制器"""
    print("=== 测试高级移动控制器 ===")
    
    controller = AdvancedMovementController()
    
    # 测试不同角度的移动方向映射
    test_cases = [
        (0, "正右"),
        (45, "右下"),
        (90, "正下"),
        (135, "左下"),
        (180, "正左"),
        (225, "左上"),
        (270, "正上"),
        (315, "右上"),
    ]
    
    print("\n=== 方向映射测试 ===")
    for angle, description in test_cases:
        movement_keys = controller.get_movement_for_angle(angle)
        print(f"  {angle:3d}° ({description:2s}): {movement_keys}")
    
    # 测试移动信息计算
    print("\n=== 移动信息测试 ===")
    test_movements = [
        (500, 300, 600, 300, "水平向右"),
        (500, 300, 400, 300, "水平向左"),
        (500, 300, 500, 200, "垂直向上"),
        (500, 300, 600, 400, "斜向右下"),
        (500, 300, 400, 200, "斜向左上"),
    ]
    
    for cx, cy, tx, ty, desc in test_movements:
        info = controller.get_movement_info(cx, cy, tx, ty)
        print(f"  {desc}: 距离{info['distance']:.1f}px, 角度{info['angle']:.1f}°, 方向{info['movement_keys']}")


if __name__ == "__main__":
    test_advanced_movement()