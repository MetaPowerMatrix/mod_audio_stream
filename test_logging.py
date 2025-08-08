#!/usr/bin/env python3
"""
测试日志权限问题修复
"""

import configparser
import tempfile
import os
import sys
import logging

def test_logging_fix():
    """测试日志权限修复"""
    print("Testing logging permission fix...")
    
    # 创建测试配置
    config = configparser.ConfigParser()
    config['logging'] = {
        'level': 'INFO',
        'file': '/tmp/test-freeswitch-audio-monitor.log'
    }
    
    # 模拟 AudioMonitorService 的日志设置
    log_level = config.get('logging', 'level', fallback='INFO')
    log_file = config.get('logging', 'file', fallback='/tmp/freeswitch-audio-monitor.log')
    
    # 确保日志目录存在且有写权限
    log_dir = os.path.dirname(log_file)
    if not os.path.exists(log_dir):
        try:
            os.makedirs(log_dir, exist_ok=True)
        except PermissionError:
            # 如果无法创建目录，使用当前目录
            log_file = './freeswitch-audio-monitor.log'
            print(f"Warning: Cannot create log directory, using: {log_file}")
    
    handlers = []
    
    # 尝试创建文件处理器
    try:
        file_handler = logging.FileHandler(log_file)
        handlers.append(file_handler)
        print(f"✓ Successfully created log file: {log_file}")
    except PermissionError:
        # 如果无法写入指定位置，尝试当前目录
        try:
            log_file = './freeswitch-audio-monitor.log'  
            file_handler = logging.FileHandler(log_file)
            handlers.append(file_handler)
            print(f"Warning: Using log file in current directory: {log_file}")
        except Exception as e:
            print(f"Warning: Cannot create log file, using console only: {e}")
            return False
    
    # 始终添加控制台处理器
    handlers.append(logging.StreamHandler())
    
    # 配置日志
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=handlers,
        force=True  # 重新配置logging
    )
    
    # 测试日志记录
    logging.info("Test log message - this should work!")
    logging.warning("Test warning message")
    
    # 检查日志文件是否创建
    if os.path.exists(log_file):
        print(f"✓ Log file created successfully: {log_file}")
        
        # 读取并显示日志内容
        try:
            with open(log_file, 'r') as f:
                content = f.read()
                if content:
                    print("✓ Log file contains data")
                    print("Sample log content:")
                    print(content[-200:])  # 显示最后200个字符
                else:
                    print("⚠ Log file is empty")
        except Exception as e:
            print(f"✗ Cannot read log file: {e}")
            return False
    else:
        print("✗ Log file was not created")
        return False
    
    return True

def main():
    """主测试函数"""
    print("FreeSWITCH Audio Monitor - Logging Permission Test")
    print("=" * 50)
    
    success = test_logging_fix()
    
    if success:
        print("\n✓ Logging test passed!")
        print("The permission fix is working correctly.")
    else:
        print("\n✗ Logging test failed!")
        sys.exit(1)

if __name__ == '__main__':
    main()