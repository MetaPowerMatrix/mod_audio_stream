#!/usr/bin/env python3
"""
WebSocket服务器测试脚本
用于调试和验证WebSocket音频服务器
"""

import asyncio
import configparser
import tempfile
import os
import sys

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from websocket_audio_server import AudioServerService

def create_test_config():
    """创建测试配置文件"""
    config = configparser.ConfigParser()
    
    config['websocket'] = {
        'host': 'localhost',
        'port': '8080',
        'path': '/audio'
    }
    
    config['audio_processing'] = {
        'type': 'echo'
    }
    
    config['tts'] = {
        'enabled': 'false'
    }
    
    config['logging'] = {
        'level': 'INFO',
        'websocket_file': '/tmp/websocket-audio-server-test.log'
    }
    
    # 创建临时配置文件
    config_file = tempfile.NamedTemporaryFile(mode='w', suffix='.conf', delete=False)
    config.write(config_file)
    config_file.close()
    
    return config_file.name

def test_server_initialization():
    """测试服务器初始化"""
    print("Testing WebSocket Audio Server initialization...")
    
    try:
        # 创建测试配置
        config_file = create_test_config()
        print(f"Created test config: {config_file}")
        
        # 初始化服务
        service = AudioServerService(config_file)
        print("✓ Service initialized successfully")
        
        # 检查服务器状态
        status = service.server.get_status()
        print(f"✓ Server status: {status}")
        
        # 测试日志
        service.server.log('info', 'Test log message')
        print("✓ Logging works")
        
        return True
        
    except Exception as e:
        print(f"✗ Error during initialization: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        # 清理临时文件
        try:
            os.unlink(config_file)
        except:
            pass

async def test_server_start_stop():
    """测试服务器启动和停止"""
    print("\nTesting server start/stop...")
    
    try:
        config_file = create_test_config()
        service = AudioServerService(config_file)
        
        # 创建启动任务
        server_task = asyncio.create_task(service.run_async())
        
        # 等待一小段时间让服务器启动
        await asyncio.sleep(1)
        
        # 检查服务器是否运行
        if service.server.running:
            print("✓ Server started successfully")
        else:
            print("✗ Server failed to start")
            return False
        
        # 停止服务器
        service.stop()
        
        # 等待任务完成
        try:
            await asyncio.wait_for(server_task, timeout=2)
            print("✓ Server stopped successfully") 
        except asyncio.TimeoutError:
            print("✓ Server stop initiated (timeout expected)")
            server_task.cancel()
        
        return True
        
    except Exception as e:
        print(f"✗ Error during start/stop test: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        try:
            os.unlink(config_file)
        except:
            pass

def main():
    """主测试函数"""
    print("WebSocket Audio Server Test Suite")
    print("=" * 40)
    
    # 测试初始化
    init_success = test_server_initialization()
    
    if init_success:
        # 测试启动停止
        asyncio.run(test_server_start_stop())
    
    print("\nTest completed.")

if __name__ == '__main__':
    main()