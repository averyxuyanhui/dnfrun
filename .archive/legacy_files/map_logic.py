
from actions import move_chenghao_to_target
from singletons import get_action_controller, get_yaoqi_attacker
#from fight_monster import move_chenghao_to_target

def run_ditu1(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu1 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu1 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu1: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-7" and door_states.get("2-7") == "open":
        print("ditu1: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-1" and (door_states.get("2-1") == "open" or door_states.get("2-2") == "open"):
        print("ditu1: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu1: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu1: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu1: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu1: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu1: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu2(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu2 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu2 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu2: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-3" and (door_states.get("1-2") == "open" or door_states.get("1-4") == "open"):
        print("ditu2: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-4" and (door_states.get("1-3") == "open" or door_states.get("1-5") == "open"):
        print("ditu2: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-5" and (door_states.get("1-4") == "open" or door_states.get("2-5") == "open"):
        print("ditu2: 触发移动到 (674, 500)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 674, 500, skill_availability)
    elif character_grid == "2-5" and (door_states.get("1-5") == "open" or door_states.get("2-6") == "open"):
        print("ditu2: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-6" and (door_states.get("2-5") == "open" or door_states.get("2-7") == "open"):
        print("ditu2: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu2: 触发移动到 (713, 260)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 713, 260, skill_availability)

def run_ditu3(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu3 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu3 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu3: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-4" and (door_states.get("1-4") == "open" or door_states.get("1-5") == "open"):
        print("ditu3: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-7" and door_states.get("2-7") == "open":
        print("ditu3: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu3: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu3: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu3: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu3: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu3: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu4(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu4 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu4 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu4: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-7" and door_states.get("2-7") == "open":
        print("ditu4: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu4: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu4: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu4: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "2-1" and (door_states.get("2-1") == "open" or door_states.get("2-2") == "open"):
        print("ditu4: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu4: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu4: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu5(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu5 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu5 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu5: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-3" and (door_states.get("1-2") == "open" or door_states.get("2-3") == "open"):
        print("ditu5: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-3" and door_states.get("1-3") == "open":
        print("ditu5: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu5: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu5: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu5: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu5: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu6(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu6 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu6 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu6: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-3" and (door_states.get("1-2") == "open" or door_states.get("1-4") == "open"):
        print("ditu6: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-4" and (door_states.get("1-3") == "open" or door_states.get("1-5") == "open"):
        print("ditu6: 触发移动到 (1011, 197)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1011, 197, skill_availability)
    elif character_grid == "1-5" and (door_states.get("1-4") == "open" or door_states.get("1-6") == "open"):
        print("ditu6: 触发移动到 (1028, 326)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1028, 326, skill_availability)
    elif character_grid == "1-6" and (door_states.get("1-5") == "open" or door_states.get("2-6") == "open"):
        print("ditu6: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "2-6" and (door_states.get("1-6") == "open" or door_states.get("2-7") == "open"):
        print("ditu6: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu6: 触发移动到 (500, 264)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 500, 264, skill_availability)

def run_ditu7(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu7 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu7 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu7: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-7" and door_states.get("2-7") == "open":
        print("ditu7: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu7: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu7: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu7: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu7: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu7: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu8(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu8 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu8 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu8: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-6" and (door_states.get("1-6") == "open" or door_states.get("1-7") == "open"):
        print("ditu8: 741移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "1-7" and door_states.get("2-7") == "open":
        print("ditu8: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu8: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu8: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu8: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu8: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu8: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu9(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu9 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu9 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "1-2" and (door_states.get("1-2") == "open" or door_states.get("1-3") == "open"):
        print("ditu9: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-7" and door_states.get("2-7") == "open":
        print("ditu9: 触发移动到 (644, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 644, 516, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu9: 触发移动到 (137, 451)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 137, 451, skill_availability)
    elif character_grid == "2-6" and door_states.get("2-5") == "open":
        print("ditu9: 触发移动到 (68, 400)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 68, 400, skill_availability)
    elif character_grid == "2-5" and door_states.get("3-5") == "open":
        print("ditu9: 触发移动到 (600, 516)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 600, 516, skill_availability)
    elif character_grid == "3-5" and door_states.get("3-6") == "open":
        print("ditu9: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "3-6" and door_states.get("3-5") == "open":
        print("ditu9: 触发移动到 (1050, 409)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1050, 409, skill_availability)

def run_ditu10(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu10 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu10 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if game_window is None or chenghao_box is None:
        print("错误：游戏窗口或角色位置未检测到")
        return
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "2-1" and door_states.get("2-2") == "open":
        print("ditu10: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-3" and (door_states.get("1-2") == "open" or door_states.get("1-4") == "open"):
        print("ditu10: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-1" and (door_states.get("2-1") == "open" or door_states.get("2-2") == "open"):
        print("ditu10: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-4" and (door_states.get("1-3") == "open" or door_states.get("1-5") == "open"):
        print("ditu10: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-5" and (door_states.get("1-4") == "open" or door_states.get("2-5") == "open"):
        print("ditu10: 触发移动到 (674, 500)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 674, 500, skill_availability)
    elif character_grid == "2-2" and (door_states.get("2-1") == "open" or door_states.get("2-3") == "open"):
        print("ditu10: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-5" and (door_states.get("1-5") == "open" or door_states.get("2-6") == "open"):
        print("ditu10: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-6" and (door_states.get("2-5") == "open" or door_states.get("2-7") == "open"):
        print("ditu10: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu10: 触发移动到 (769, 318)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 769, 318, skill_availability)

def run_ditu11(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu11 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu11 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    
    # 如果chenghao_box为None，添加调试信息
    if chenghao_box is None:
        print("⚠️  chenghao_box为None，可能是YOLO检测间隔导致的，继续执行移动逻辑")
    
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "3-4" and (door_states.get("3-4") == "open" or door_states.get("3-5") == "open"):
        print("ditu11: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-3" and (door_states.get("1-2") == "open" or door_states.get("1-4") == "open"):
        print("ditu11: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-4" and (door_states.get("1-3") == "open" or door_states.get("1-5") == "open"):
        print("ditu11: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-5" and (door_states.get("1-4") == "open" or door_states.get("2-5") == "open"):
        print("ditu11: 触发移动到 (674, 500)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 674, 500, skill_availability)
    elif character_grid == "2-5" and (door_states.get("1-5") == "open" or door_states.get("2-6") == "open"):
        print("ditu11: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-6" and (door_states.get("2-5") == "open" or door_states.get("2-7") == "open"):
        print("ditu11: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu11: 触发移动到 (769, 318)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 769, 318, skill_availability)

def run_ditu12(character_grid, door_states, game_window, chenghao_box, monsters, skill_availability):
    """执行 ditu12 的跑图逻辑，移动 chenghao"""
    print(f"执行 ditu12 逻辑，人物位置: {character_grid}, chenghao_box: {chenghao_box}")
    if move_chenghao_to_target(game_window, chenghao_box, monsters, None, None, skill_availability):
        return
    if character_grid == "3-4" and (door_states.get("3-4") == "open" or door_states.get("3-5") == "open"):
        print("ditu12: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-3" and (door_states.get("1-2") == "open" or door_states.get("1-4") == "open"):
        print("ditu12: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-4" and (door_states.get("1-3") == "open" or door_states.get("1-5") == "open"):
        print("ditu12: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "1-5" and (door_states.get("1-4") == "open" or door_states.get("2-5") == "open"):
        print("ditu12: 触发移动到 (674, 500)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 674, 500, skill_availability)
    elif character_grid == "2-5" and (door_states.get("1-5") == "open" or door_states.get("2-6") == "open"):
        print("ditu12: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-2" and (door_states.get("2-2") == "open" or door_states.get("2-3") == "open"):
        print("ditu12: 触发移动到 (1048, 439)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1048, 439, skill_availability)
    elif character_grid == "2-3" and (door_states.get("1-3") == "open" or door_states.get("2-2") == "open"):
        print("ditu12: 触发移动到 (666, 174)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 666, 174, skill_availability)
    elif character_grid == "2-6" and (door_states.get("2-5") == "open" or door_states.get("2-7") == "open"):
        print("ditu12: 触发移动到 (1015, 466)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 1015, 466, skill_availability)
    elif character_grid == "2-7" and door_states.get("2-6") == "open":
        print("ditu12: 触发移动到 (769, 318)")
        move_chenghao_to_target(game_window, chenghao_box, monsters, 769, 318, skill_availability)