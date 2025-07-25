import cv2
import numpy as np
import time
import math
import mss
import random
from ultralytics import YOLO
from input_controller import DefaultInputController
from yaoqi_attack import YaoqiAttacker
from singletons import get_action_controller, get_yaoqi_attacker
from speed_calculator import SpeedCalculator
from advanced_movement import AdvancedMovementController


class ActionController:
    """动作控制器，处理移动、攻击等基本动作"""
    
    def __init__(self, input_controller=None, yolo_model_path='models/best.pt', yolo_model=None):
        """初始化动作控制器"""
        self.input_controller = input_controller or DefaultInputController()
        
        # 优先使用传入的YOLO模型，避免重复加载
        if yolo_model is not None:
            self.yolo_model = yolo_model
            print("ActionController使用共享YOLO模型")
        else:
            # 只有在没有传入模型时才加载新模型
            try:
                self.yolo_model = YOLO(yolo_model_path)
                print("ActionController独立加载YOLO模型")
            except Exception as e:
                print(f"ActionController YOLO模型加载失败: {e}")
                self.yolo_model = None
        
        # 创建攻击器时传入已加载的模型，避免重复加载
        self.attacker = YaoqiAttacker(input_controller, yolo_model=self.yolo_model)
        
        # 游戏区域配置
        self.region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
        
        # 移动相关
        self.current_direction = None
        self.speed = 100  # 默认移动速度
        
        # 初始化速度计算器
        self.speed_calculator = SpeedCalculator()
        
        # 初始化高级移动控制器
        self.movement_controller = AdvancedMovementController(self.input_controller)
        
        print("ActionController初始化完成")
    
    def get_chenghao_position(self, frame_rgb):
        """获取角色位置"""
        return self.attacker.get_positions(frame_rgb)
    
    def calculate_distance(self, pos1, pos2):
        """计算两点之间的距离"""
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
    
    def calculate_move_time(self, distance):
        """根据距离计算移动时间"""
        raw_move_time = distance / self.speed / 10.0 if self.speed > 0 else distance / 100.0 / 10.0
        move_time = max(0.05, raw_move_time)
        return move_time
    
    def move_to_position(self, target_x, target_y, current_x, current_y, use_run=True):
        """移动到指定位置 - 使用增强的8方向精确移动（参考zhongmochongbaizhe）"""
        try:
            # 优先使用智能方案选择的移动
            success = self.movement_controller.move_to_target_with_smart_method(
                current_x, current_y, target_x, target_y, self.speed, "fixed"
            )
            
            if success:
                print("✅ 智能移动到目标位置成功")
                return True
            else:
                print("❌ 智能移动失败，尝试传统移动")
                # 使用传统8方向移动作为后备
                success = self.movement_controller.move_to_fixed_point(
                    current_x, current_y, target_x, target_y, self.speed
                )
                
                if success:
                    print("✅ 传统8方向移动成功")
                    return True
                else:
                    print("❌ 传统移动失败，使用简单移动")
                
        except Exception as e:
            print(f"增强移动失败，使用简单移动: {e}")
        
        # 后备方案：原有的简单移动逻辑
        dx = target_x - current_x
        dy = target_y - current_y
        distance = math.sqrt(dx*dx + dy*dy)
        
        if distance < 30:
            print(f"已接近目标位置，距离: {distance:.1f}像素")
            return True
        
        # 确定主要移动方向
        if abs(dx) > abs(dy):
            # 水平移动为主
            direction = 39 if dx > 0 else 37  # 右或左
        else:
            # 垂直移动为主
            direction = 40 if dy > 0 else 38  # 下或上
        
        move_time = self.calculate_move_time(distance)
        move_time = min(move_time, 0.8)  # 限制最大移动时间
        
        print(f"后备移动到位置 ({target_x}, {target_y}), 距离: {distance:.1f}像素, 时间: {move_time:.3f}秒, 奔跑: {use_run}")
        
        # 根据距离决定是否使用奔跑
        if use_run and distance > 100:  # 距离大于100像素时使用奔跑
            self.run_to_direction(direction, move_time)
        else:
            # 普通移动
            self.input_controller.press_key(direction, move_time)
        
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
    
    def double_tap_run(self, direction, duration):
        """双击奔跑方法"""
        try:
            # 双击启动奔跑
            self.input_controller.press_key(direction, 0.01)  # 第一次点击
            time.sleep(0.05)  # 短暂间隔
            self.input_controller.press_key(direction, duration)  # 第二次长按
            return True
        except Exception as e:
            print(f"双击奔跑失败: {e}")
            return False
    
    def detect_monsters_in_frame(self, frame_rgb):
        """检测当前帧中的怪物"""
        return self.attacker.detect_monsters(frame_rgb)
    
    def check_for_combat(self, frame_rgb):
        """检查是否有战斗"""
        monsters = self.detect_monsters_in_frame(frame_rgb)
        return len(monsters) > 0, monsters


def move_chenghao_to_target(game_window, chenghao_box, monsters, target_x=None, target_y=None, skill_availability=None):
    """
    移动角色到目标位置或攻击怪物
    
    Args:
        game_window: 游戏窗口对象
        chenghao_box: 角色位置信息
        monsters: 怪物列表
        target_x: 目标X坐标
        target_y: 目标Y坐标
        skill_availability: 技能可用性
    
    Returns:
        bool: 是否完成动作（True表示进行了战斗或移动）
    """
    # 使用全局单例管理器
    action_controller = get_action_controller()
    if action_controller is None:
        # 如果单例未启用，跳过操作避免创建重型实例
        print("⚠️  ActionController单例未启用，跳过移动操作")
        return False
    
    # 获取当前屏幕截图
    with mss.mss() as sct:
        screenshot = sct.grab(action_controller.region)
        frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
        frame_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2BGR)
    
    # 检查是否有怪物需要攻击
    has_combat, detected_monsters = action_controller.check_for_combat(frame_rgb)
    
    if has_combat and detected_monsters:
        print(f"检测到 {len(detected_monsters)} 个怪物，开始战斗")
        
        # 选择攻击目标（优先Boss）
        target_monster = None
        for monster in detected_monsters:
            if monster['type'] == 'boss':
                target_monster = monster
                break
        
        if not target_monster:
            target_monster = detected_monsters[0]
        
        # 执行攻击
        is_boss = target_monster['type'] == 'boss'
        result = action_controller.attacker.attack_monster(
            frame_bgr, target_monster['x'], target_monster['y'], is_boss
        )
        
        return True  # 表示进行了战斗
    
    # 如果没有怪物且有目标位置，移动到目标位置
    if target_x is not None and target_y is not None:
        # 获取角色当前位置
        current_x, current_y = action_controller.get_chenghao_position(frame_rgb)
        
        if current_x is not None and current_y is not None:
            print(f"移动角色从 ({current_x}, {current_y}) 到 ({target_x}, {target_y})")
            action_controller.move_to_position(target_x, target_y, current_x, current_y, use_run=True)
            return True
        else:
            print("⚠️  未检测到角色位置，使用预估移动")
            # 使用屏幕中心作为估计位置
            estimated_x, estimated_y = 533, 300  # 游戏屏幕大致中心
            print(f"📍 使用估计位置 ({estimated_x}, {estimated_y}) 移动到 ({target_x}, {target_y})")
            action_controller.move_to_position(target_x, target_y, estimated_x, estimated_y, use_run=True)
            return True
    
    return False


def move_chenghao_to_target_simple(target_x, target_y, chenghao_box, game_window):
    """
    简化版移动函数，用于兼容原有代码
    
    Args:
        target_x: 目标X坐标
        target_y: 目标Y坐标
        chenghao_box: 角色位置信息
        game_window: 游戏穗口对象
    """
    # 使用全局单例管理器
    action_controller = get_action_controller()
    if action_controller is None:
        # 如果单例未启用，跳过操作避免创建重型实例
        print("⚠️  ActionController单例未启用，跳过简化移动操作")
        return
    
    # 获取当前屏幕截图
    with mss.mss() as sct:
        screenshot = sct.grab(action_controller.region)
        frame_rgb = cv2.cvtColor(np.array(screenshot), cv2.COLOR_BGRA2RGB)
    
    # 获取角色当前位置
    current_x, current_y = action_controller.get_chenghao_position(frame_rgb)
    
    if current_x is not None and current_y is not None:
        print(f"简化移动: 从 ({current_x}, {current_y}) 到 ({target_x}, {target_y})")
        action_controller.move_to_position(target_x, target_y, current_x, current_y, use_run=True)
    else:
        print("未检测到角色位置，使用默认移动")
        # 使用默认的移动方向
        direction = 39 if target_x > 500 else 37  # 假设屏幕中心为500
        action_controller.input_controller.press_key(direction, 0.5)


def main():
    """测试函数"""
    print("Actions 测试模式")
    
    action_controller = ActionController()
    
    # 这里可以添加测试代码
    print("动作控制器初始化完成")


if __name__ == "__main__":
    main()