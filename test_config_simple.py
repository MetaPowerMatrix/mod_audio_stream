#!/usr/bin/env python3
"""
简单的配置和日志测试
"""

import configparser
import tempfile
import os
import sys
import logging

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
    
    config['logging'] = {
        'level': 'INFO',
        'websocket_file': '/tmp/websocket-audio-server-test.log'
    }
    
    # 创建临时配置文件
    config_file = tempfile.NamedTemporaryFile(mode='w', suffix='.conf', delete=False)
    config.write(config_file)
    config_file.close()
    
    return config_file.name

class TestWebSocketAudioServer:
    """简化的WebSocket服务器类用于测试"""
    
    def __init__(self, config):
        self.config = config
        self.host = config.get('websocket', 'host', fallback='localhost')
        self.port = config.getint('websocket', 'port', fallback=8080)
        self.path = config.get('websocket', 'path', fallback='/audio')
        
        self.active_sessions = {}
        self.running = False
        
        # 初始化logger为None
        self.logger = None
        
        # 设置日志
        self.setup_logging()
        
        # 模拟音频处理器设置
        self.setup_audio_processor()
    
    def setup_logging(self):
        """设置日志"""
        try:
            log_level = self.config.get('logging', 'level', fallback='INFO')
            log_file = self.config.get('logging', 'websocket_file', 
                                       fallback='/var/log/websocket-audio-server.log')
            
            # 确保日志目录存在
            log_dir = os.path.dirname(log_file)
            if not os.path.exists(log_dir):
                os.makedirs(log_dir, exist_ok=True)
            
            # 为WebSocket服务器创建单独的logger
            self.logger = logging.getLogger('websocket_server')
            self.logger.setLevel(getattr(logging, log_level))
            
            if not self.logger.handlers:
                try:
                    handler = logging.FileHandler(log_file)
                    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
                    handler.setFormatter(formatter)
                    self.logger.addHandler(handler)
                except Exception as e:
                    print(f"Warning: Cannot create log file {log_file}: {e}")
                
                # 同时输出到控制台
                console_handler = logging.StreamHandler()
                formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
                console_handler.setFormatter(formatter)
                self.logger.addHandler(console_handler)
                
        except Exception as e:
            print(f"Error setting up logging: {e}")
            self.logger = logging.getLogger('websocket_server_fallback')
            self.logger.addHandler(logging.StreamHandler())
    
    def log(self, level, message):
        """安全的日志记录方法"""
        if self.logger:
            getattr(self.logger, level)(message)
        else:
            getattr(logging, level)(f"WebSocketServer: {message}")
    
    def setup_audio_processor(self):
        """设置音频处理器"""
        processor_type = self.config.get('audio_processing', 'type', fallback='echo')
        self.log('info', f"Using audio processor: {processor_type}")
    
    def get_status(self):
        """获取服务器状态"""
        return {
            'running': self.running,
            'active_sessions': len(self.active_sessions),
            'host': self.host,
            'port': self.port,
            'path': self.path
        }

def test_server_initialization():
    """测试服务器初始化"""
    print("Testing WebSocket Audio Server initialization...")
    
    try:
        # 创建测试配置
        config_file = create_test_config()
        print(f"Created test config: {config_file}")
        
        # 读取配置
        config = configparser.ConfigParser()
        config.read(config_file)
        
        # 初始化服务器
        server = TestWebSocketAudioServer(config)
        print("✓ Server initialized successfully")
        
        # 检查logger是否正常工作
        if server.logger:
            print("✓ Logger initialized successfully")
        else:
            print("✗ Logger initialization failed")
            return False
        
        # 测试日志记录
        server.log('info', 'Test log message')
        print("✓ Logging works")
        
        # 检查服务器状态
        status = server.get_status()
        print(f"✓ Server status: {status}")
        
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

def main():
    """主测试函数"""
    print("WebSocket Audio Server Configuration Test")
    print("=" * 45)
    
    success = test_server_initialization()
    
    if success:
        print("\n✓ All tests passed!")
    else:
        print("\n✗ Some tests failed!")
        sys.exit(1)

if __name__ == '__main__':
    main()