"""
monster_attack.py - 怪物攻击模块
处理怪物检测和攻击逻辑
"""

import cv2
import numpy as np
import time
import random
import math
from ultralytics import YOLO
from input_controller import DefaultInputController

class MonsterAttack:
    """怪物攻击类"""
    
    def __init__(self, input_controller=None, yolo_model=None):
        """初始化怪物攻击器"""
        self.input_controller = input_controller or DefaultInputController()
        self.yolo_model = yolo_model
        
        # 技能键位配置
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
        self.skill_key_map = {
            'a': 65, 's': 83, 'd': 68, 'f': 70, 'g': 71, 'h': 72,
            'q': 81, 'w': 87, 'e': 69, 'r': 82, 't': 84, 'x': 88, 'y': 89
        }
        
        # 游戏区域配置
        self.game_region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
        
        print("MonsterAttack初始化完成")
    
    def detect_monsters(self, frame_rgb):
        """检测怪物"""
        monsters = []
        
        if self.yolo_model is not None:
            try:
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
                                confidence = float(box.conf)
                                
                                monsters.append({
                                    'type': cls_name,
                                    'x': monster_x,
                                    'y': monster_y,
                                    'bbox': (x1, y1, x2, y2),
                                    'confidence': confidence
                                })
            except Exception as e:
                print(f"YOLO检测怪物时发生错误: {e}")
        
        return monsters
    
    def get_player_position(self, frame_rgb):
        """获取玩家位置"""
        if self.yolo_model is not None:
            try:
                results = self.yolo_model.predict(frame_rgb)
                for result in results:
                    for box in result.boxes:
                        cls_id = int(box.cls)
                        if cls_id in result.names:
                            cls_name = result.names[cls_id]
                            # 兼容不同的角色检测名称
                            if cls_name in ['chenghao', 'cheng_hao', 'player']:
                                x1, y1, x2, y2 = map(int, box.xyxy[0])
                                player_x = x1 + (x2 - x1) // 2
                                player_y = y1 + (y2 - y1) // 2 + 80  # 脚部位置
                                return player_x, player_y
            except Exception as e:
                print(f"检测玩家位置时发生错误: {e}")
        
        return None, None
    
    def calculate_distance(self, pos1, pos2):
        """计算两点间距离"""
        try:
            dx = pos1[0] - pos2[0]
            dy = pos1[1] - pos2[1]
            return math.sqrt(dx * dx + dy * dy)
        except Exception:
            return float('inf')
    
    def face_target(self, player_x, target_x):
        """面向目标"""
        try:
            if player_x is None or target_x is None:
                return
            
            direction = 39 if target_x > player_x else 37  # 右键或左键
            direction_name = 'right' if direction == 39 else 'left'
            
            print(f"🎯 面向目标方向: {direction_name}")
            self.input_controller.press_key(direction, 0.1)
            
        except Exception as e:
            print(f"面向目标时发生错误: {e}")
    
    def move_to_target(self, player_pos, target_pos, max_distance=150):
        """移动到目标位置"""
        try:
            if not player_pos or not target_pos:
                return False
            
            player_x, player_y = player_pos
            target_x, target_y = target_pos
            
            distance = self.calculate_distance(player_pos, target_pos)
            
            if distance < 50:  # 已经足够接近
                return True
            
            # 确定主要移动方向
            dx = target_x - player_x
            dy = target_y - player_y
            
            if abs(dx) > abs(dy):
                # 水平移动为主
                direction = 39 if dx > 0 else 37  # 右或左
            else:
                # 垂直移动为主
                direction = 40 if dy > 0 else 38  # 下或上
            
            # 计算移动时间
            move_time = min(distance / 200, 0.5)  # 最大0.5秒
            
            print(f"🚀 移动到目标位置: 距离{distance:.1f}像素, 时间{move_time:.2f}秒")
            self.input_controller.press_key(direction, move_time)
            
            return True
            
        except Exception as e:
            print(f"移动到目标时发生错误: {e}")
            return False
    
    def attack_with_skills(self, num_skills=None):
        """使用技能攻击"""
        try:
            if num_skills is None:
                num_skills = random.randint(2, 4)
            
            print(f"⚔️ 释放 {num_skills} 个技能")
            
            for i in range(num_skills):
                # 随机选择技能
                skill_key = random.choice(self.skill_keys)
                key_code = self.skill_key_map[skill_key]
                
                # 随机按键时间
                press_duration = random.uniform(0.1, 0.2)
                sleep_duration = random.uniform(0.1, 0.3)
                
                print(f"  技能 {skill_key} (第{i+1}/{num_skills})")
                self.input_controller.press_key(key_code, press_duration)
                time.sleep(sleep_duration)
            
            # 普通攻击
            print("🗡️ 普通攻击")
            self.input_controller.press_key(88, 0.1)  # X键
            
        except Exception as e:
            print(f"技能攻击时发生错误: {e}")
    
    def attack_monster(self, frame_rgb, monster):
        """攻击单个怪物"""
        try:
            # 获取玩家位置
            player_x, player_y = self.get_player_position(frame_rgb)
            
            if player_x is not None and player_y is not None:
                # 面向怪物
                self.face_target(player_x, monster['x'])
                
                # 移动到合适距离
                player_pos = (player_x, player_y)
                monster_pos = (monster['x'], monster['y'])
                distance = self.calculate_distance(player_pos, monster_pos)
                
                print(f"🤖 玩家位置: ({player_x}, {player_y})")
                print(f"👹 怪物位置: ({monster['x']}, {monster['y']})")
                print(f"📏 距离: {distance:.1f}像素")
                
                # 如果距离太远，先移动
                if distance > 100:
                    self.move_to_target(player_pos, monster_pos)
                    time.sleep(0.2)
            
            # 执行攻击
            is_boss = monster['type'] == 'boss'
            skill_count = random.randint(3, 5) if is_boss else random.randint(2, 3)
            
            self.attack_with_skills(skill_count)
            
            return True
            
        except Exception as e:
            print(f"攻击怪物时发生错误: {e}")
            return False
    
    def check_monster_exists(self, frame_rgb, target_monster):
        """检查怪物是否还存在"""
        try:
            current_monsters = self.detect_monsters(frame_rgb)
            
            for monster in current_monsters:
                # 检查是否是同一个怪物（位置相近）
                distance = self.calculate_distance(
                    (target_monster['x'], target_monster['y']),
                    (monster['x'], monster['y'])
                )
                
                if distance < 100 and monster['type'] == target_monster['type']:
                    return True
            
            return False
            
        except Exception as e:
            print(f"检查怪物存在时发生错误: {e}")
            return False
    
    def select_attack_target(self, monsters):
        """选择攻击目标"""
        if not monsters:
            return None
        
        # 优先攻击Boss
        for monster in monsters:
            if monster['type'] == 'boss':
                return monster
        
        # 如果没有Boss，选择第一个怪物
        return monsters[0]
    
    def combat_loop(self, frame_rgb, max_rounds=10):
        """战斗循环"""
        try:
            attack_rounds = 0
            
            while attack_rounds < max_rounds:
                attack_rounds += 1
                print(f"🔄 战斗轮次 {attack_rounds}/{max_rounds}")
                
                # 检测怪物
                monsters = self.detect_monsters(frame_rgb)
                
                if not monsters:
                    print("✅ 没有发现怪物，战斗结束")
                    return True
                
                # 选择攻击目标
                target = self.select_attack_target(monsters)
                if target:
                    print(f"🎯 攻击目标: {target['type']} at ({target['x']}, {target['y']})")
                    
                    # 攻击怪物
                    success = self.attack_monster(frame_rgb, target)
                    
                    if success:
                        # 短暂等待，然后检查怪物是否还存在
                        time.sleep(0.5)
                        
                        if not self.check_monster_exists(frame_rgb, target):
                            print("👹 怪物已被消灭")
                    
                # 短暂休息
                time.sleep(0.3)
            
            print(f"⚠️ 战斗轮次达到上限({max_rounds})，结束战斗")
            return False
            
        except Exception as e:
            print(f"战斗循环时发生错误: {e}")
            return False


def test_monster_attack():
    """测试怪物攻击"""
    print("=== 测试怪物攻击模块 ===")
    
    try:
        # 加载YOLO模型
        from ultralytics import YOLO
        model = YOLO('models/best.pt')
        
        # 创建攻击器
        attacker = MonsterAttack(yolo_model=model)
        print("攻击器初始化成功")
        
        print("=== 测试完成 ===")
        
    except Exception as e:
        print(f"测试失败: {e}")


if __name__ == "__main__":
    test_monster_attack()