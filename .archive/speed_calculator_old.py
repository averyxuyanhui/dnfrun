"""
speed_calculator.py - 移动速度计算模块
基于实际测试数据优化移动时间计算
"""

import math

class SpeedCalculator:
    """移动速度计算器"""
    
    def __init__(self):
        """初始化速度计算器"""
        # 基于实际测试数据的移动速度常数
        # 测试数据：移速91%，1067像素，2.26秒奔跑
        # 实际移动速度 = 1067 / 2.26 ≈ 472.12 像素/秒
        # 基础移动速度（100%移速） = 472.12 / 0.91 ≈ 518.8 像素/秒
        
        self.BASE_RUNNING_SPEED = 518.8  # 100%移速时的奔跑速度（像素/秒）
        self.BASE_WALKING_SPEED = 259.4  # 假设行走速度是奔跑速度的50%
        
        # 移动相关参数
        self.ACCELERATION_TIME = 0.1  # 加速时间
        self.MIN_MOVE_TIME = 0.05     # 最小移动时间
        self.MAX_MOVE_TIME = 3.0      # 最大移动时间
        
        print(f"SpeedCalculator初始化完成")
        print(f"基础奔跑速度: {self.BASE_RUNNING_SPEED:.1f} 像素/秒")
        print(f"基础行走速度: {self.BASE_WALKING_SPEED:.1f} 像素/秒")
    
    def calculate_actual_speed(self, speed_percentage, is_running=True):
        """计算实际移动速度"""
        base_speed = self.BASE_RUNNING_SPEED if is_running else self.BASE_WALKING_SPEED
        actual_speed = base_speed * (speed_percentage / 100.0)
        return actual_speed
    
    def calculate_move_time(self, distance, speed_percentage, is_running=True):
        """
        计算移动时间
        
        Args:
            distance: 移动距离（像素）
            speed_percentage: 角色移速百分比（如91%传入91）
            is_running: 是否奔跑
            
        Returns:
            float: 移动时间（秒）
        """
        if distance <= 0:
            return 0
        
        # 计算实际移动速度
        actual_speed = self.calculate_actual_speed(speed_percentage, is_running)
        
        # 基础移动时间
        base_time = distance / actual_speed
        
        # 考虑加速时间（短距离移动影响更明显）
        if distance < 100:
            # 短距离移动需要额外的加速时间
            acceleration_factor = 1.0 + (100 - distance) / 200.0
            move_time = base_time * acceleration_factor
        else:
            # 长距离移动加速时间影响较小
            move_time = base_time + self.ACCELERATION_TIME
        
        # 限制移动时间范围
        move_time = max(self.MIN_MOVE_TIME, min(move_time, self.MAX_MOVE_TIME))
        
        return move_time
    
    def calculate_optimal_move_time(self, distance, speed_percentage, target_type="fixed"):
        """
        计算最优移动时间
        
        Args:
            distance: 移动距离
            speed_percentage: 角色移速百分比
            target_type: 目标类型 ("fixed"=固定目标, "monster"=怪物)
            
        Returns:
            tuple: (移动时间, 是否使用奔跑)
        """
        # 根据距离和目标类型决定移动策略
        if target_type == "monster":
            # 追怪物：距离较近用行走，距离远用奔跑
            if distance < 80:
                # 近距离用行走，更精确
                use_run = False
                move_time = self.calculate_move_time(distance, speed_percentage, False)
            else:
                # 远距离用奔跑，更快
                use_run = True
                move_time = self.calculate_move_time(distance, speed_percentage, True)
        else:
            # 固定目标：距离超过100像素就用奔跑
            if distance < 100:
                use_run = False
                move_time = self.calculate_move_time(distance, speed_percentage, False)
            else:
                use_run = True
                move_time = self.calculate_move_time(distance, speed_percentage, True)
        
        return move_time, use_run
    
    def validate_with_test_data(self):
        """使用测试数据验证速度计算准确性"""
        print("\n=== 速度计算验证 ===")
        
        # 测试数据：移速91%，1067像素，2.26秒奔跑
        test_speed = 91
        test_distance = 1067
        expected_time = 2.26
        
        calculated_time = self.calculate_move_time(test_distance, test_speed, True)
        error = abs(calculated_time - expected_time)
        error_percentage = (error / expected_time) * 100
        
        print(f"测试数据验证:")
        print(f"  距离: {test_distance}像素")
        print(f"  移速: {test_speed}%")
        print(f"  预期时间: {expected_time:.2f}秒")
        print(f"  计算时间: {calculated_time:.2f}秒")
        print(f"  误差: {error:.2f}秒 ({error_percentage:.1f}%)")
        
        if error_percentage < 10:
            print("  ✅ 验证通过，误差在可接受范围内")
        else:
            print("  ⚠️ 验证未通过，需要调整参数")
        
        return error_percentage < 10
    
    def get_speed_info(self, speed_percentage):
        """获取速度信息"""
        walking_speed = self.calculate_actual_speed(speed_percentage, False)
        running_speed = self.calculate_actual_speed(speed_percentage, True)
        
        return {
            'speed_percentage': speed_percentage,
            'walking_speed': walking_speed,
            'running_speed': running_speed,
            'walking_speed_description': f"{walking_speed:.1f} 像素/秒",
            'running_speed_description': f"{running_speed:.1f} 像素/秒"
        }


def test_speed_calculator():
    """测试速度计算器"""
    print("=== 测试速度计算器 ===")
    
    calc = SpeedCalculator()
    
    # 验证计算准确性
    calc.validate_with_test_data()
    
    # 测试不同距离的移动时间
    print("\n=== 移动时间测试 ===")
    test_cases = [
        (50, 91, "monster"),    # 近距离追怪
        (150, 91, "monster"),   # 远距离追怪
        (200, 91, "fixed"),     # 中等距离固定目标
        (500, 91, "fixed"),     # 远距离固定目标
        (1067, 91, "fixed"),    # 测试数据距离
    ]
    
    for distance, speed, target_type in test_cases:
        move_time, use_run = calc.calculate_optimal_move_time(distance, speed, target_type)
        move_type = "奔跑" if use_run else "行走"
        print(f"  {distance}像素 -> {target_type}: {move_time:.2f}秒 ({move_type})")
    
    # 显示速度信息
    print("\n=== 速度信息 ===")
    speed_info = calc.get_speed_info(91)
    for key, value in speed_info.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    test_speed_calculator()