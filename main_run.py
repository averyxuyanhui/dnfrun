"""
main_run.py - 主UI界面和控制器
专注于UI界面和模块调用，不包含具体的检测逻辑
"""

import warnings
# 忽略依赖库的弃用警告
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)

import sys
import threading
import time
import os
import subprocess
import hashlib
import json
import requests
from datetime import datetime
from pathlib import Path
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit, QPushButton,
                             QVBoxLayout, QHBoxLayout, QMessageBox, QComboBox, QTextEdit, QCheckBox, QGroupBox, QFrame)
from PyQt5.QtCore import QTimer, QThread, pyqtSignal, Qt
from PyQt5.QtGui import QPixmap, QImage
import cv2
import numpy as np
import mss
from window_manager import WindowManager
from input_controllers import get_available_controllers, create_input_controller

# 启用单例管理器 - 这是关键！
from singletons import enable_singletons, get_yolo_model
enable_singletons()


def get_machine_code():
    """获取机器码 - 使用注册表MachineGuid"""
    try:
        print("使用注册表获取机器码...")
        import winreg
        
        # 打开注册表键
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, 
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ
        )
        
        # 读取MachineGuid值
        machine_guid, _ = winreg.QueryValueEx(key, "MachineGuid")
        winreg.CloseKey(key)
        
        # 生成哈希
        machine_code = hashlib.sha256(machine_guid.encode('utf-8')).hexdigest()
        print(f"注册表方法成功获取机器码: {machine_guid[:8]}...")
        return machine_code
        
    except Exception as e:
        print(f"注册表方法失败: {e}")
        # 如果注册表失败，使用简单的系统信息备用
        import platform
        import os
        fallback_info = f"{platform.node()}-{platform.machine()}-{os.environ.get('USERNAME', 'unknown')}"
        machine_code = hashlib.sha256(fallback_info.encode('utf-8')).hexdigest()
        print(f"使用备用方法生成机器码")
        return machine_code


class GameAutomationWindow(QWidget):
    """游戏自动化主窗口"""
    
    def __init__(self):
        super().__init__()
        print("初始化GameAutomationWindow...")
        
        # 自动化模块（延迟导入）
        self.zhongmo_automator = None
        self.yaoqi_automator = None
        
        # 线程管理
        self.automation_thread = None
        self.detection_thread = None
        self.stop_event = threading.Event()
        
        # 验证状态
        self.is_verified = False
        
        # 窗口管理器
        self.window_manager = WindowManager()
        
        # 初始化UI
        print("开始初始化UI...")
        self.init_ui()
        print("UI初始化完成")
        
        # 初始化时检查游戏窗口
        self.check_game_window_on_startup()
        
        # 设置定时器用于UI更新 - 降低频率避免崩溃
        print("设置定时器...")
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_status)
        self.timer.start(5000)  # 改为每5秒更新一次，降低崩溃风险
        print("定时器启动完成")
    
    def init_ui(self):
        """初始化用户界面"""
        self.setWindowTitle("DNF自动化工具")
        self.setGeometry(100, 100, 900, 700)
        self.setStyleSheet("""
            QWidget {
                background-color: #f5f5f5;
                font-family: 'Microsoft YaHei', Arial, sans-serif;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #ddd;
                border-radius: 8px;
                margin-top: 1ex;
                padding-top: 15px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 10px 0 10px;
                color: #333;
            }
        """)
        
        # 主布局
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # 标题
        title_label = QLabel("DNF自动化工具")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 24px;
                font-weight: bold;
                color: #2c3e50;
                padding: 15px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #3498db, stop:1 #2980b9);
                color: white;
                border-radius: 10px;
                text-align: center;
            }
        """)
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # 卡密验证区域
        auth_layout = QHBoxLayout()
        
        self.login_label = QLabel("请输入卡密:")
        auth_layout.addWidget(self.login_label)
        
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("请输入您的卡密")
        auth_layout.addWidget(self.key_input)
        
        self.remember_checkbox = QCheckBox("记住密码")
        auth_layout.addWidget(self.remember_checkbox)
        
        self.login_button = QPushButton("登录验证")
        self.login_button.clicked.connect(self.verify_key)
        self.login_button.setStyleSheet("QPushButton { background-color: #FF9800; color: white; font-size: 12px; padding: 8px; }")
        auth_layout.addWidget(self.login_button)
        
        main_layout.addLayout(auth_layout)
        
        # 加载保存的配置
        self.load_saved_config()
        
        # 配置选择和控制按钮区域（合并布局）
        config_and_control_layout = QHBoxLayout()
        config_and_control_layout.setContentsMargins(0, 0, 0, 0)
        
        # 左侧配置选择区域
        config_container = QVBoxLayout()
        config_container.setSpacing(10)
        
        # 模式选择区域
        mode_layout = QHBoxLayout()
        mode_layout.setContentsMargins(0, 0, 0, 0)
        
        mode_label = QLabel("选择模式:")
        mode_label.setMinimumWidth(80)
        mode_label.setAlignment(Qt.AlignLeft)
        mode_layout.addWidget(mode_label)
        
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["妖气追踪", "深渊地图"])
        self.mode_combo.setCurrentText("深渊地图")  # 默认选择深渊地图
        self.mode_combo.setMinimumWidth(120)
        mode_layout.addWidget(self.mode_combo)
        
        # 添加说明标签
        mode_layout.addStretch()
        config_container.addLayout(mode_layout)
        
        # 角色数量设置
        role_layout = QHBoxLayout()
        role_layout.setContentsMargins(0, 0, 0, 0)
        
        role_label = QLabel("角色数量:")
        role_label.setMinimumWidth(80)
        role_label.setAlignment(Qt.AlignLeft)
        role_layout.addWidget(role_label)
        
        self.role_combo = QComboBox()
        self.role_combo.addItems([str(i) for i in range(1, 11)])
        self.role_combo.setMinimumWidth(120)
        role_layout.addWidget(self.role_combo)
        
        role_layout.addStretch()
        config_container.addLayout(role_layout)
        
        # 键鼠控制方法选择
        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(0, 0, 0, 0)
        
        input_label = QLabel("键鼠控制:")
        input_label.setMinimumWidth(80)
        input_label.setAlignment(Qt.AlignLeft)
        input_layout.addWidget(input_label)
        
        self.input_combo = QComboBox()
        available_controllers = get_available_controllers()
        self.input_combo.addItems(available_controllers)
        self.input_combo.setCurrentIndex(0)  # 默认选择第一个（通常是"默认"）
        self.input_combo.setMinimumWidth(120)
        input_layout.addWidget(self.input_combo)
        
        # 添加说明标签
        info_label = QLabel("(幽灵键鼠需要gbild64.dll)")
        info_label.setStyleSheet("font-size: 10px; color: #666; margin-left: 10px;")
        input_layout.addWidget(info_label)
        
        input_layout.addStretch()
        config_container.addLayout(input_layout)
        
        # 将配置区域添加到主水平布局的左侧
        config_and_control_layout.addLayout(config_container)
        
        # 添加间隔
        config_and_control_layout.addSpacing(50)
        
        # 右侧控制按钮区域（垂直排列）
        button_container = QVBoxLayout()
        button_container.setSpacing(8)
        
        # 开始自动化按钮
        self.start_button = QPushButton("开始自动化")
        self.start_button.clicked.connect(self.start_automation)
        self.start_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-size: 13px;
                padding: 8px 15px;
                border-radius: 5px;
                font-weight: bold;
                min-width: 120px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.start_button.setEnabled(False)  # 默认禁用，需要验证后启用
        button_container.addWidget(self.start_button)
        
        # 停止自动化按钮
        self.stop_button = QPushButton("停止自动化")
        self.stop_button.clicked.connect(self.stop_automation)
        self.stop_button.setEnabled(False)
        self.stop_button.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                font-size: 13px;
                padding: 8px 15px;
                border-radius: 5px;
                font-weight: bold;
                min-width: 120px;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        button_container.addWidget(self.stop_button)
        
        # 实时检测按钮
        self.detection_button = QPushButton("开始实时检测")
        self.detection_button.clicked.connect(self.toggle_detection)
        self.detection_button.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                font-size: 13px;
                padding: 8px 15px;
                border-radius: 5px;
                font-weight: bold;
                min-width: 120px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        button_container.addWidget(self.detection_button)
        
        # 自动加血选项
        self.auto_heal_checkbox = QCheckBox("自动回血（药品放快捷键1，低于60%自动加血）")
        self.auto_heal_checkbox.setStyleSheet("""
            QCheckBox {
                font-size: 13px;
                font-weight: bold;
                color: #333;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QCheckBox::indicator:unchecked {
                border: 2px solid #ccc;
                background-color: white;
                border-radius: 3px;
            }
            QCheckBox::indicator:checked {
                border: 2px solid #4CAF50;
                background-color: #4CAF50;
                border-radius: 3px;
            }
        """)
        self.auto_heal_checkbox.setChecked(True)  # 默认开启
        button_container.addWidget(self.auto_heal_checkbox)
        
        # 将按钮区域添加到主水平布局的右侧
        config_and_control_layout.addLayout(button_container)
        
        # 添加弹性空间，使整个区域左对齐
        config_and_control_layout.addStretch()
        
        main_layout.addLayout(config_and_control_layout)
        
        # 窗口管理按钮
        window_layout = QHBoxLayout()
        
        self.window_check_button = QPushButton("检查游戏窗口")
        self.window_check_button.clicked.connect(self.check_and_move_window)
        self.window_check_button.setStyleSheet("""
            QPushButton {
                background-color: #9C27B0;
                color: white;
                font-size: 12px;
                padding: 8px 12px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7B1FA2;
            }
        """)
        window_layout.addWidget(self.window_check_button)
        
        self.window_status_label = QLabel("窗口状态: 未检查")
        self.window_status_label.setStyleSheet("font-size: 12px; color: #666; margin-left: 15px;")
        window_layout.addWidget(self.window_status_label)
        
        window_layout.addStretch()
        main_layout.addLayout(window_layout)
        
        
        # 日志区域
        log_label = QLabel("运行日志:")
        log_label.setStyleSheet("font-weight: bold; margin-top: 20px;")
        main_layout.addWidget(log_label)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(200)
        main_layout.addWidget(self.log_text)
        
        # 状态显示区域
        status_layout = QHBoxLayout()
        
        self.status_label = QLabel("状态: 就绪")
        self.status_label.setStyleSheet("font-weight: bold; color: green;")
        status_layout.addWidget(self.status_label)
        
        self.current_role_label = QLabel("当前角色: 0/1")
        status_layout.addWidget(self.current_role_label)
        
        main_layout.addLayout(status_layout)
        
        # 实时检测显示区域
        self.detection_label = QLabel("实时检测窗口")
        self.detection_label.setMinimumHeight(300)
        self.detection_label.setStyleSheet("border: 1px solid gray; background-color: black;")
        main_layout.addWidget(self.detection_label)
        
        self.setLayout(main_layout)
    
    def log(self, message):
        """添加日志信息"""
        timestamp = time.strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {message}"
        self.log_text.append(log_message)
        print(log_message)  # 同时输出到控制台
        
        # 自动滚动到底部
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def load_saved_config(self):
        """加载保存的配置"""
        try:
            config_file = Path.home() / ".game_script_config" / "config.json"
            print(f"🔍 尝试加载配置文件: {config_file}")
            
            if config_file.exists():
                print("✅ 配置文件存在，开始加载")
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    print(f"📋 配置内容: remember={config.get('remember', False)}, key存在={bool(config.get('key', ''))}")
                    
                    # 先设置记住密码复选框的状态
                    remember = config.get('remember', False)
                    self.remember_checkbox.setChecked(remember)
                    print(f"🔘 设置记住密码复选框: {remember}")
                    
                    # 如果选择了记住密码，则加载卡密
                    if remember:
                        saved_key = config.get('key', '')
                        if saved_key:
                            self.key_input.setText(saved_key)
                            # 隐藏显示卡密
                            display_key = saved_key[:4] + "*" * (len(saved_key) - 4) if len(saved_key) > 4 else "*" * len(saved_key)
                            print(f"🔑 已加载保存的卡密: {display_key}")
                        else:
                            print("⚠️  记住密码已勾选，但没有保存的卡密")
                    else:
                        print("📝 记住密码未勾选，不加载卡密")
            else:
                print("📋 配置文件不存在，使用默认设置")
        except Exception as e:
            print(f"❌ 加载配置失败: {e}")
            import traceback
            traceback.print_exc()
    
    def save_config(self):
        """保存配置"""
        try:
            config_dir = Path.home() / ".game_script_config"
            config_dir.mkdir(exist_ok=True)
            config_file = config_dir / "config.json"
            
            remember = self.remember_checkbox.isChecked()
            key_text = self.key_input.text()
            
            config = {
                'key': key_text if remember else '',
                'remember': remember
            }
            
            print(f"💾 保存配置到: {config_file}")
            print(f"📋 保存内容: remember={remember}, key存在={bool(key_text)}")
            
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
            if remember and key_text:
                display_key = key_text[:4] + "*" * (len(key_text) - 4) if len(key_text) > 4 else "*" * len(key_text)
                print(f"✅ 配置保存成功，卡密: {display_key}")
            else:
                print("✅ 配置保存成功，未保存卡密")
                
        except Exception as e:
            print(f"❌ 保存配置失败: {e}")
            import traceback
            traceback.print_exc()
    
    def verify_key(self):
        """验证卡密 - 添加安全处理"""
        try:
            key = self.key_input.text().strip()
            if not key:
                QMessageBox.warning(self, '错误', '请输入有效卡密')
                return

            machine_code = get_machine_code()
            self.login_button.setEnabled(False)
            self.login_button.setText("验证中...")
            
            # 强制刷新UI
            QApplication.processEvents()
            
            try:
                response = requests.post(
                    'http://139.196.94.227:5000/verify',
                    json={'card': key, 'device_id': machine_code},
                    timeout=5
                )

                if response.status_code == 200:
                    data = response.json()
                    status = data.get('status')
                    message = data.get('message', '')
                    
                    if status == 'success':
                        expiry_date = data.get('expiry_date', '')
                        try:
                            expire_time = datetime.strptime(expiry_date, '%Y-%m-%d %H:%M:%S')
                            if expire_time > datetime.now():
                                self.is_verified = True
                                
                                # 安全地更新UI
                                try:
                                    self.start_button.setEnabled(True)
                                    self.log(f"登录成功！有效期至：{expiry_date}")
                                    
                                    # 保存配置
                                    self.save_config()
                                    
                                    # 更新UI - 分步进行，避免一次性操作过多
                                    self.login_button.setText("已验证")
                                    QApplication.processEvents()
                                    
                                    self.login_button.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-size: 12px; padding: 8px; }")
                                    QApplication.processEvents()
                                    
                                    self.key_input.setEnabled(False)
                                    QApplication.processEvents()
                                    
                                    # 显示成功消息
                                    QMessageBox.information(self, '成功', f'{message}！有效期至：{expiry_date}')
                                    
                                except Exception as ui_error:
                                    print(f"UI更新错误: {ui_error}")
                                    # 即使UI更新失败，验证状态仍然有效
                                
                            else:
                                self.log("卡密已过期，请更换有效卡密")
                                QMessageBox.warning(self, '错误', '卡密已过期，请更换有效卡密')
                        except ValueError:
                            # 处理日期解析失败的情况
                            self.log(f"验证成功: {message}")
                            self.is_verified = True
                            self.start_button.setEnabled(True)
                            self.save_config()
                            
                            self.login_button.setText("已验证")
                            self.login_button.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-size: 12px; padding: 8px; }")
                            self.key_input.setEnabled(False)
                            
                            QMessageBox.information(self, '成功', message)
                    else:
                        self.log(f"验证失败: {message}")
                        QMessageBox.warning(self, '错误', message)
                else:
                    error_msg = f"服务器返回错误: HTTP {response.status_code}"
                    self.log(error_msg)
                    QMessageBox.critical(self, '错误', error_msg)
                    
            except requests.exceptions.RequestException as e:
                error_msg = f"连接服务器失败: {str(e)}"
                self.log(error_msg)
                QMessageBox.critical(self, '错误', error_msg)
            except Exception as e:
                error_msg = f"验证过程发生错误: {str(e)}"
                self.log(error_msg)
                QMessageBox.critical(self, '错误', error_msg)
                
        except Exception as e:
            print(f"verify_key 发生严重错误: {e}")
            import traceback
            traceback.print_exc()
        finally:
            # 确保按钮状态恢复
            try:
                if not self.is_verified:
                    self.login_button.setEnabled(True)
                    self.login_button.setText("登录验证")
            except:
                pass

    def start_automation(self):
        """开始自动化"""
        if not self.is_verified:
            QMessageBox.warning(self, "提示", "请先通过卡密验证！")
            return
            
        if self.automation_thread and self.automation_thread.is_alive():
            self.log("自动化已在运行中")
            return
        
        # 开始自动化前检查游戏窗口
        self.log("🔍 检查游戏窗口位置...")
        success, message = self.window_manager.ensure_window_ready()
        if not success:
            if "请先登陆游戏" in message or "游戏窗口未找到" in message:
                QMessageBox.warning(self, "提示", "请先登陆游戏")
            else:
                QMessageBox.warning(self, "错误", f"游戏窗口准备失败: {message}")
            return
        else:
            self.log(f"✅ {message}")
            self.window_status_label.setText(f"窗口状态: 已就绪")
            self.window_status_label.setStyleSheet("font-size: 12px; color: green;")
            
        try:
            # 重置停止事件
            self.stop_event.clear()
            
            # 获取选择的模式、角色数量和键鼠控制方法
            selected_mode = self.mode_combo.currentText()
            total_roles = int(self.role_combo.currentText())
            input_method = self.input_combo.currentText()
            
            self.log(f"开始 {selected_mode} 自动化，角色数量: {total_roles}，键鼠控制: {input_method}")
            
            # 创建选择的输入控制器
            try:
                input_controller = create_input_controller(input_method)
                self.log(f"✅ {input_method} 键鼠控制器初始化成功")
            except Exception as e:
                self.log(f"❌ {input_method} 键鼠控制器初始化失败: {e}")
                QMessageBox.critical(self, "错误", f"键鼠控制器初始化失败: {e}")
                return
            
            # 根据模式启动相应的自动化
            if selected_mode == "妖气追踪":
                self.start_yaoqi_automation(total_roles, input_controller)
            elif selected_mode == "深渊地图":
                self.start_shenyuan_automation(total_roles, input_controller)
            
            # 更新UI状态
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
            self.status_label.setText("状态: 运行中")
            self.status_label.setStyleSheet("font-weight: bold; color: blue;")
            
        except Exception as e:
            self.log(f"启动自动化失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"启动自动化失败: {str(e)}")
    
    def start_yaoqi_automation(self, total_roles, input_controller):
        """启动妖气追踪自动化 - 使用单例模式"""
        try:
            self.log("正在导入妖气追踪模块...")
            from yaoqi import YaoqiAutomator
            self.log("妖气追踪模块导入成功")
            
            self.log("正在初始化妖气追踪自动化器...")
            # 不传入YOLO模型，让YaoqiAutomator使用全局单例
            self.yaoqi_automator = YaoqiAutomator(input_controller=input_controller)
            self.log("妖气追踪自动化器初始化成功")
            
            self.log("正在启动妖气追踪线程...")
            self.automation_thread = threading.Thread(
                target=self.yaoqi_automator.run_automation,
                args=(self.stop_event, total_roles, self.log),
                daemon=True
            )
            self.automation_thread.start()
            self.log("妖气追踪线程启动成功")
        
        except Exception as e:
            self.log(f"启动妖气追踪自动化失败: {str(e)}")
            import traceback
            self.log(f"详细错误: {traceback.format_exc()}")
            raise

    def start_shenyuan_automation(self, total_roles, input_controller):
        """启动深渊地图自动化 - 使用单例模式"""
        try:
            self.log("正在导入深渊地图模块...")
            from shenyuan import ShenyuanAutomator
            self.log("深渊地图模块导入成功")
            
            self.log("正在初始化深渊地图自动化器...")
            # 不传入YOLO模型，让ShenyuanAutomator使用全局单例
            self.shenyuan_automator = ShenyuanAutomator(input_controller=input_controller)
            
            # 设置自动加血选项
            auto_heal_enabled = self.auto_heal_checkbox.isChecked()
            self.shenyuan_automator.set_auto_heal(auto_heal_enabled)
            self.log(f"自动加血设置: {'开启' if auto_heal_enabled else '关闭'}")
            
            self.log("深渊地图自动化器初始化成功")
            
            self.log("正在启动深渊地图线程...")
            self.automation_thread = threading.Thread(
                target=self.shenyuan_automator.run_automation,
                args=(self.stop_event, total_roles, self.log),
                daemon=True
            )
            self.automation_thread.start()
            self.log("深渊地图线程启动成功")
        
        except Exception as e:
            self.log(f"启动深渊地图自动化失败: {str(e)}")
            import traceback
            self.log(f"详细错误: {traceback.format_exc()}")
            raise

    def stop_automation(self):
        """停止自动化 - 改进版本"""
        try:
            self.log("正在停止自动化...")
            
            # 设置停止事件
            if hasattr(self, 'stop_event'):
                self.stop_event.set()
            
            # 等待线程结束
            if self.automation_thread and self.automation_thread.is_alive():
                self.automation_thread.join(timeout=5)
            
            # 清理单例实例，释放内存
            try:
                from singletons import disable_singletons, reset_all
                disable_singletons()
                reset_all()
                self.log("单例实例已清理")
            except ImportError:
                pass  # 如果没有单例管理器，继续正常运行
            except Exception as e:
                self.log(f"清理单例实例时出错: {e}")
                
            self.log("自动化已停止")
            
            # 更新UI状态
            self.start_button.setEnabled(True)
            self.stop_button.setEnabled(False)
            self.status_label.setText("状态: 已停止")
            self.status_label.setStyleSheet("font-weight: bold; color: red;")
            
        except Exception as e:
            self.log(f"停止自动化时出错: {str(e)}")
    
    def toggle_detection(self):
        """切换实时检测"""
        if self.detection_thread and self.detection_thread.isRunning():
            self.stop_detection()
        else:
            self.start_detection()
    
    def start_detection(self):
        """开始实时检测 - 重新启用功能"""
        try:
            if self.detection_thread and self.detection_thread.isRunning():
                self.stop_detection()
            else:
                self.detection_thread = DetectionThread()
                self.detection_thread.frame_ready.connect(self.update_detection_display)
                self.detection_thread.start()
                
                self.detection_button.setText("停止实时检测")
                self.detection_button.setStyleSheet("QPushButton { background-color: #ff9800; color: white; font-size: 14px; padding: 10px; }")
                self.log("实时检测已开始")
                
        except Exception as e:
            self.log(f"启动实时检测失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"启动实时检测失败: {str(e)}")
    
    def stop_detection(self):
        """停止实时检测"""
        try:
            if self.detection_thread:
                self.detection_thread.stop()
                self.detection_thread.wait()
                
            self.detection_button.setText("开始实时检测")
            self.detection_button.setStyleSheet("QPushButton { background-color: #2196F3; color: white; font-size: 14px; padding: 10px; }")
            self.log("实时检测已停止")
            
        except Exception as e:
            self.log(f"停止实时检测时出错: {str(e)}")
    
    def update_detection_display(self, frame):
        """更新检测显示"""
        try:
            # 将OpenCV图像转换为Qt图像
            height, width, channel = frame.shape
            bytes_per_line = 3 * width
            q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
            
            # 缩放图像以适应标签
            pixmap = QPixmap.fromImage(q_image)
            scaled_pixmap = pixmap.scaled(self.detection_label.size(), aspectRatioMode=1)
            self.detection_label.setPixmap(scaled_pixmap)
            
        except Exception as e:
            print(f"更新检测显示时出错: {e}")
    
    def update_status(self):
        """更新状态 - 修复崩溃问题"""
        try:
            # 暂时禁用窗口状态检查，避免崩溃
            # TODO: 修复 window_manager 的内存访问问题
            pass
        
        except Exception as e:
            print(f"update_status 错误: {e}")
            # 不要让定时器错误导致程序崩溃
    
    def check_game_window_on_startup(self):
        """启动时检查游戏窗口"""
        try:
            success, message = self.window_manager.check_and_move_game_window()
            if success:
                self.window_status_label.setText(f"窗口状态: {message}")
                self.window_status_label.setStyleSheet("font-size: 12px; color: green;")
                self.log(f"✅ {message}")
            else:
                self.window_status_label.setText(f"窗口状态: {message}")
                self.window_status_label.setStyleSheet("font-size: 12px; color: red;")
                if "请先登陆游戏" in message:
                    self.log(f"⚠️ {message}")
                else:
                    self.log(f"❌ {message}")
        except Exception as e:
            error_msg = f"检查游戏窗口失败: {e}"
            self.window_status_label.setText(f"窗口状态: {error_msg}")
            self.window_status_label.setStyleSheet("font-size: 12px; color: red;")
            self.log(f"❌ {error_msg}")
    
    def check_and_move_window(self):
        """检查并移动游戏窗口"""
        try:
            self.window_check_button.setEnabled(False)
            self.window_check_button.setText("检查中...")
            
            success, message = self.window_manager.check_and_move_game_window()
            
            if success:
                self.window_status_label.setText(f"窗口状态: {message}")
                self.window_status_label.setStyleSheet("font-size: 12px; color: green;")
                self.log(f"✅ {message}")
                
                # 显示窗口信息
                window_info = self.window_manager.get_game_window_info()
                if window_info:
                    self.log(f"📋 窗口信息: 位置({window_info['left']}, {window_info['top']}), 大小{window_info['width']}x{window_info['height']}")
            else:
                self.window_status_label.setText(f"窗口状态: {message}")
                self.window_status_label.setStyleSheet("font-size: 12px; color: red;")
                if "请先登陆游戏" in message:
                    self.log(f"⚠️ {message}")
                    QMessageBox.warning(self, "提示", message)
                else:
                    self.log(f"❌ {message}")
                    
        except Exception as e:
            error_msg = f"检查游戏窗口失败: {e}"
            self.window_status_label.setText(f"窗口状态: {error_msg}")
            self.window_status_label.setStyleSheet("font-size: 12px; color: red;")
            self.log(f"❌ {error_msg}")
        finally:
            self.window_check_button.setEnabled(True)
            self.window_check_button.setText("检查游戏窗口")
    
    def closeEvent(self, event):
        """窗口关闭事件 - 改进版本"""
        try:
            print("开始关闭程序...")
            
            # 停止定时器
            if hasattr(self, 'timer'):
                self.timer.stop()
                print("定时器已停止")
            
            # 停止所有运行中的线程
            self.stop_automation()
            self.stop_detection()
            
            # 等待线程结束，设置超时
            if self.automation_thread and self.automation_thread.is_alive():
                print("等待自动化线程结束...")
                self.automation_thread.join(timeout=3)
                if self.automation_thread.is_alive():
                    print("自动化线程未能正常结束")
                    
            if self.detection_thread and self.detection_thread.isRunning():
                print("等待检测线程结束...")
                self.detection_thread.wait(3000)
                if self.detection_thread.isRunning():
                    print("检测线程未能正常结束")
            
            # 清理资源
            try:
                import gc
                gc.collect()
                print("垃圾回收完成")
            except:
                pass
            
            print("程序关闭完成")
            event.accept()
        
        except Exception as e:
            print(f"关闭窗口时出错: {e}")
            event.accept()



class DetectionThread(QThread):
    """实时检测线程 - 优化版本"""
    
    frame_ready = pyqtSignal(np.ndarray)
    
    def __init__(self):
        super().__init__()
        self.running = False
        self.show_connections = True
        # 小地图检测参数
        self.MAP_X1, self.MAP_Y1, self.MAP_X2, self.MAP_Y2 = 929, 53, 1059, 108
        
        # 技能检测参数 - 从shenyuan.py移植
        self.SKILL_AREA_X1, self.SKILL_AREA_Y1 = 434, 534  # 技能栏左上角
        self.SKILL_AREA_X2, self.SKILL_AREA_Y2 = 619, 593  # 技能栏右下角
        self.skill_keys = ['a', 's', 'd', 'f', 'g', 'h', 'q', 'w', 'e', 'r', 't', 'y']
    
    def detect_minimap_realtime(self, frame):
        """实时小地图检测和可视化 - 使用精确的BGR颜色检测"""
        try:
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
            
            # 遍历每个网格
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
                            character_grid = grid_name
                            break
                    
                    # Boss检测 - 查找特定尺寸的橙色区域
                    grid_patch = roi[detect_y_start:detect_y_end, detect_x_start:detect_x_end]
                    boss_mask = cv2.inRange(grid_patch, lower_boss_bgr, upper_boss_bgr)
                    contours, _ = cv2.findContours(boss_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for contour in contours:
                        bx, by, bw, bh = cv2.boundingRect(contour)
                        if 8 <= bw <= 12 and 8 <= bh <= 12:  # Boss尺寸范围
                            boss_grid = grid_name
                            break
                    
                    # 门状态检测 - 使用精确的BGR颜色
                    door_mask = cv2.inRange(grid_patch, lower_bgr, upper_bgr)
                    door_open = np.sum(door_mask) > 100  # 门开启的像素阈值
                    
                    if door_open:
                        door_states[grid_name] = 'open'
                    else:
                        door_states[grid_name] = 'closed'
            
            # 绘制可视化
            frame = self.draw_minimap_viz_advanced(frame, character_grid, door_states, boss_grid)
            
            return frame, character_grid, door_states, boss_grid
            
        except Exception as e:
            print(f"实时小地图检测错误: {e}")
            return frame, None, {}, None
    
    def draw_minimap_viz(self, frame, character_grid, door_states, boss_grid):
        """绘制小地图可视化到实时检测窗口"""
        try:
            # 提取小地图区域
            minimap_roi = frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2].copy()
            
            # 网格划分参数
            grid_height = (self.MAP_Y2 - self.MAP_Y1) // 3
            grid_width = (self.MAP_X2 - self.MAP_X1) // 7
            
            # 绘制网格线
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
                        center_x = (col - 1) * grid_width + grid_width // 2
                        center_y = (row - 1) * grid_height + grid_height // 2
                        
                        if state == "open":
                            color = (0, 255, 0)  # 绿色表示开启
                            cv2.circle(minimap_roi, (center_x, center_y), 6, color, 2)
                            cv2.putText(minimap_roi, "O", (center_x-3, center_y+3), 
                                      cv2.FONT_HERSHEY_SIMPLEX, 0.3, color, 1)
                        else:
                            color = (0, 0, 255)  # 红色表示关闭
                            cv2.circle(minimap_roi, (center_x, center_y), 6, color, 2)
                            cv2.putText(minimap_roi, "X", (center_x-3, center_y+3), 
                                      cv2.FONT_HERSHEY_SIMPLEX, 0.3, color, 1)
                except:
                    continue
            
            # 绘制角色位置
            if character_grid:
                try:
                    row, col = map(int, character_grid.split('-'))
                    if 1 <= row <= 3 and 1 <= col <= 7:
                        center_x = (col - 1) * grid_width + grid_width // 2
                        center_y = (row - 1) * grid_height + grid_height // 2
                        cv2.circle(minimap_roi, (center_x, center_y), 4, (255, 0, 0), -1)  # 蓝色实心圆
                        cv2.putText(minimap_roi, "P", (center_x-3, center_y+3), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
                except:
                    pass
            
            # 绘制Boss位置
            if boss_grid:
                try:
                    row, col = map(int, boss_grid.split('-'))
                    if 1 <= row <= 3 and 1 <= col <= 7:
                        center_x = (col - 1) * grid_width + grid_width // 2
                        center_y = (row - 1) * grid_height + grid_height // 2
                        cv2.circle(minimap_roi, (center_x, center_y), 8, (0, 0, 255), 2)  # 红色大圆
                        cv2.putText(minimap_roi, "B", (center_x-3, center_y+3), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 0, 255), 1)
                except:
                    pass
            
            # 将绘制好的小地图放回原图
            frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2] = minimap_roi
            
            # 绘制小地图边框
            cv2.rectangle(frame, (self.MAP_X1, self.MAP_Y1), (self.MAP_X2, self.MAP_Y2), (0, 255, 255), 2)
            
            # 添加标题和状态信息
            cv2.putText(frame, "Minimap Analysis", (self.MAP_X1, self.MAP_Y1-5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
            
            # 显示检测状态信息
            info_y = self.MAP_Y2 + 20
            if character_grid:
                cv2.putText(frame, f"Player: {character_grid}", (self.MAP_X1, info_y), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)
                info_y += 15
            
            if boss_grid:
                cv2.putText(frame, f"Boss: {boss_grid}", (self.MAP_X1, info_y), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
                info_y += 15
            
            open_doors = [k for k, v in door_states.items() if v == "open"]
            if open_doors:
                door_text = f"Open doors: {', '.join(open_doors[:3])}"  # 只显示前3个
                cv2.putText(frame, door_text, (self.MAP_X1, info_y), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
            
            return frame
            
        except Exception as e:
            print(f"小地图可视化绘制错误: {e}")
            return frame
    
    def draw_minimap_viz_advanced(self, frame, character_grid, door_states, boss_grid):
        """高级小地图可视化 - 完全按照你的绘制风格"""
        try:
            # 提取小地图区域并创建调试版本
            roi = frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2]
            debug_roi = roi.copy()
            
            # 网格划分参数
            grid_height = (self.MAP_Y2 - self.MAP_Y1) // 3
            grid_width = (self.MAP_X2 - self.MAP_X1) // 7
            
            # 绘制每个网格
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
                    
                    # 根据状态填充网格背景色
                    if grid_name == character_grid:
                        # 角色位置 - 蓝色填充
                        cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), 
                                    (detect_x_end, detect_y_end), (255, 0, 0), -1)
                        cv2.putText(debug_roi, "Player", (detect_x_start, detect_y_start - 5), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
                    elif grid_name == boss_grid:
                        # Boss位置 - 黄色填充
                        cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), 
                                    (detect_x_end, detect_y_end), (0, 255, 255), -1)
                        cv2.putText(debug_roi, "Boss", (detect_x_start, detect_y_start - 5), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
                    elif door_states.get(grid_name) == 'open':
                        # 门开启 - 绿色填充
                        cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), 
                                    (detect_x_end, detect_y_end), (0, 255, 0), -1)
                        cv2.putText(debug_roi, "Open", (detect_x_start, detect_y_start - 5), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
                    else:
                        # 门关闭 - 红色填充
                        cv2.rectangle(debug_roi, (detect_x_start, detect_y_start), 
                                    (detect_x_end, detect_y_end), (0, 0, 255), -1)
                    
                    # 绘制网格边框 - 黄色线条
                    cv2.rectangle(debug_roi, (x, y), (x + grid_width, y + grid_height), 
                                (255, 255, 0), 1)
                    
                    # 绘制网格标签
                    cv2.putText(debug_roi, grid_name, (x + 5, y + 15), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
            
            # 将调试绘制的小地图放回原图
            frame[self.MAP_Y1:self.MAP_Y2, self.MAP_X1:self.MAP_X2] = debug_roi
            
            # 绘制小地图外边框
            cv2.rectangle(frame, (self.MAP_X1, self.MAP_Y1), (self.MAP_X2, self.MAP_Y2), 
                         (0, 255, 255), 2)
            
            # 添加标题
            cv2.putText(frame, "Minimap Debug View", (self.MAP_X1, self.MAP_Y1-5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
            
            # 在小地图下方显示详细状态信息
            info_y = self.MAP_Y2 + 15
            if character_grid:
                cv2.putText(frame, f"Player Grid: {character_grid}", 
                           (self.MAP_X1, info_y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)
                info_y += 15
            
            if boss_grid:
                cv2.putText(frame, f"Boss Grid: {boss_grid}", 
                           (self.MAP_X1, info_y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
                info_y += 15
            
            # 显示开启的门
            open_doors = [k for k, v in door_states.items() if v == "open"]
            if open_doors:
                door_text = f"Open Doors: {', '.join(open_doors)}"
                cv2.putText(frame, door_text, (self.MAP_X1, info_y), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
                info_y += 15
            
            # 显示关闭的门数量
            closed_doors = [k for k, v in door_states.items() if v == "closed"]
            if closed_doors:
                cv2.putText(frame, f"Closed Doors: {len(closed_doors)}", 
                           (self.MAP_X1, info_y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
            
            return frame
            
        except Exception as e:
            print(f"高级小地图可视化绘制错误: {e}")
            return frame
    
    def _get_skill_key_regions(self):
        """获取技能键位区域坐标 - 从shenyuan.py移植"""
        regions = {}
        
        skill_width = (self.SKILL_AREA_X2 - self.SKILL_AREA_X1) // 6
        skill_height = (self.SKILL_AREA_Y2 - self.SKILL_AREA_Y1) // 2
        
        # 第一行: q, w, e, r, t, y
        first_row_keys = ['q', 'w', 'e', 'r', 't', 'y']
        for i, key in enumerate(first_row_keys):
            x1 = self.SKILL_AREA_X1 + i * skill_width + 1
            y1 = self.SKILL_AREA_Y1 + 1
            x2 = x1 + skill_width - 2
            y2 = y1 + skill_height - 2
            regions[key] = (x1, y1, x2, y2)
        
        # 第二行: a, s, d, f, g, h
        second_row_keys = ['a', 's', 'd', 'f', 'g', 'h']
        for i, key in enumerate(second_row_keys):
            x1 = self.SKILL_AREA_X1 + i * skill_width + 1
            y1 = self.SKILL_AREA_Y1 + skill_height + 1
            x2 = x1 + skill_width - 2
            y2 = y1 + skill_height - 2
            regions[key] = (x1, y1, x2, y2)
        
        return regions
    
    def _is_skill_available(self, frame, region, target_color=(0, 255, 255), tolerance=50):
        """检查技能是否可用 - 检测黄色（BGR格式）"""
        try:
            x1, y1, x2, y2 = region
            if x1 >= x2 or y1 >= y2 or x1 < 0 or y1 < 0:
                return False
            
            skill_patch = frame[y1:y2, x1:x2]
            if skill_patch.size == 0:
                return False
            
            # 使用黄色检测 - BGR格式中黄色大约是(0, 255, 255)
            # 设置黄色范围：低蓝色，高绿色，高红色
            lower_yellow = np.array([0, 200, 200], dtype=np.uint8)
            upper_yellow = np.array([100, 255, 255], dtype=np.uint8)
            
            mask = cv2.inRange(skill_patch, lower_yellow, upper_yellow)
            return cv2.countNonZero(mask) > 5
        except Exception:
            return False
    
    def get_available_skills(self, frame):
        """获取当前可用技能列表 - 从shenyuan.py移植"""
        try:
            regions = self._get_skill_key_regions()
            available_skills = []
            
            for key in self.skill_keys:
                if key in regions and self._is_skill_available(frame, regions[key]):
                    available_skills.append(key)
            
            return available_skills
        except Exception:
            return []
    
    def draw_skill_status_overlay(self, frame):
        """在帧上绘制技能状态标注"""
        try:
            # 获取可用技能
            available_skills = self.get_available_skills(frame)
            regions = self._get_skill_key_regions()
            
            # 绘制技能框和状态
            for key in self.skill_keys:
                if key in regions:
                    x1, y1, x2, y2 = regions[key]
                    
                    # 根据技能可用性设置颜色
                    if key in available_skills:
                        color = (0, 255, 0)  # 绿色可用
                        thickness = 2
                        status = "可用"
                    else:
                        color = (0, 0, 255)  # 红色冷却
                        thickness = 1
                        status = "冷却"
                    
                    # 绘制技能框
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)
                    
                    # 在技能框中心显示键位和状态
                    center_x = (x1 + x2) // 2
                    center_y = (y1 + y2) // 2
                    
                    # 显示键位字母
                    cv2.putText(frame, key.upper(), (center_x - 5, center_y - 5), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
                    
                    # 显示状态（小字）
                    cv2.putText(frame, status, (center_x - 8, center_y + 8), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.25, color, 1)
            
            # 在左上角显示技能统计
            total_skills = len(self.skill_keys)
            available_count = len(available_skills)
            
            cv2.putText(frame, f"技能状态: {available_count}/{total_skills} 可用", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            
            # 显示可用技能列表
            if available_skills:
                skills_text = "可用: " + ", ".join([k.upper() for k in available_skills])
                cv2.putText(frame, skills_text, (10, 55), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            
        except Exception as e:
            print(f"技能状态绘制错误: {e}")
    
    def stop(self):
        """停止检测线程"""
        self.running = False
        
    def run(self):
        """运行检测线程 - 稳定版本"""
        self.running = True
        error_count = 0
        max_errors = 3
        
        try:
            # 使用全局单例YOLO模型
            from singletons import get_yolo_model
            model = get_yolo_model()
            
            if model is None:
                print("无法获取YOLO模型，实时检测停止")
                return
            
            with mss.mss() as sct:
                region = {'left': 0, 'top': 0, 'width': 1067, 'height': 600}
                
                while self.running:
                    try:
                        screenshot = sct.grab(region)
                        frame = np.array(screenshot)
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        
                        # 使用YOLO检测
                        results = model.predict(frame_rgb, verbose=False)
                        
                        # 在帧上绘制检测结果
                        for result in results:
                            for box in result.boxes:
                                cls_id = int(box.cls)
                                if cls_id in result.names:
                                    cls_name = result.names[cls_id]
                                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                                    confidence = float(box.conf)
                                    
                                    # 设置不同类别的颜色
                                    if cls_name == 'monster':
                                        color = (255, 255, 0)  # 黄色
                                    elif cls_name == 'boss':
                                        color = (255, 0, 0)    # 红色
                                    elif cls_name == 'chenghao':
                                        color = (0, 255, 0)    # 绿色
                                    else:
                                        color = (255, 255, 255) # 白色
                                    
                                    # 绘制边界框
                                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                                    cv2.putText(frame, f"{cls_name}: {confidence:.2f}", 
                                              (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 
                                              0.5, color, 2)
                        
                        # 添加小地图检测和可视化
                        try:
                            frame, char_grid, door_states, boss_grid = self.detect_minimap_realtime(frame)
                        except Exception as minimap_e:
                            print(f"小地图检测错误: {minimap_e}")
                        
                        # 添加技能状态标注
                        try:
                            self.draw_skill_status_overlay(frame)
                        except Exception as skill_e:
                            print(f"技能状态绘制错误: {skill_e}")
                        
                        # 发送帧信号
                        self.frame_ready.emit(frame)
                        
                        # 控制帧率
                        self.msleep(33)  # 约30FPS
                        
                    except Exception as e:
                        error_count += 1
                        print(f"检测线程错误 ({error_count}/{max_errors}): {e}")
                        
                        if error_count >= max_errors:
                            print("检测线程错误过多，停止运行")
                            break
                        
                        self.msleep(100)
                        
        except Exception as e:
            print(f"检测线程启动失败: {e}")
        finally:
            self.running = False


def main():
    """主程序入口"""
    try:
        print("开始初始化应用程序...")
        
        # 创建QApplication
        app = QApplication(sys.argv)
        print("QApplication 初始化成功")
        
        print("开始初始化主窗口...")
        # 创建主窗口
        window = GameAutomationWindow()
        print("主窗口初始化成功")
        
        print("显示主窗口...")
        # 显示窗口
        window.show()
        print("应用程序启动完成")
        
        # 运行应用程序
        sys.exit(app.exec_())
        
    except Exception as e:
        print(f"应用程序启动失败: {e}")
        return 1


if __name__ == "__main__":
    main()
