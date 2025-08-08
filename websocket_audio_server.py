#!/usr/bin/env python3
"""
WebSocket Audio Processing Server
处理来自FreeSWITCH的音频流并返回语音回复
"""

import asyncio
import websockets
import json
import base64
import logging
import configparser
import signal
import sys
import wave
import tempfile
import os
from datetime import datetime
from typing import Dict, Optional, Callable
import threading
import queue

class AudioProcessor:
    """音频处理器基类"""
    
    def __init__(self, config):
        self.config = config
    
    async def process_audio(self, audio_data: bytes, session_info: Dict) -> Optional[bytes]:
        """处理音频数据，返回响应音频"""
        raise NotImplementedError

class EchoAudioProcessor(AudioProcessor):
    """回声处理器 - 用于测试"""
    
    async def process_audio(self, audio_data: bytes, session_info: Dict) -> Optional[bytes]:
        """简单回声处理"""
        # 延迟500ms后返回相同的音频
        await asyncio.sleep(0.5)
        return audio_data

class TTSAudioProcessor(AudioProcessor):
    """文本转语音处理器"""
    
    def __init__(self, config):
        super().__init__(config)
        self.tts_enabled = config.getboolean('tts', 'enabled', fallback=False)
        if self.tts_enabled:
            self.setup_tts()
    
    def setup_tts(self):
        """设置TTS引擎（这里使用示例，实际应该集成真实的TTS服务）"""
        self.tts_responses = [
            "您好，我是智能语音助手。",
            "请问有什么可以帮助您的吗？",
            "感谢您的来电，祝您愉快！",
            "正在为您转接，请稍候。"
        ]
        self.response_index = 0
    
    async def process_audio(self, audio_data: bytes, session_info: Dict) -> Optional[bytes]:
        """处理音频并返回TTS响应"""
        if not self.tts_enabled:
            return None
        
        # 模拟ASR处理延迟
        await asyncio.sleep(0.5)
        
        # 获取响应文本
        response_text = self.tts_responses[self.response_index % len(self.tts_responses)]
        self.response_index += 1
        
        logging.info(f"TTS Response: {response_text}")
        
        # 生成TTS音频（这里使用预录制的音频文件作为示例）
        return await self.generate_tts_audio(response_text, session_info)
    
    async def generate_tts_audio(self, text: str, session_info: Dict) -> Optional[bytes]:
        """生成TTS音频"""
        try:
            # 这里应该调用真实的TTS服务
            # 示例：返回一个静音音频段
            sample_rate = 8000
            duration = 2.0  # 2秒
            samples = int(sample_rate * duration)
            
            # 生成简单的正弦波作为示例
            import math
            frequency = 440  # A4音符
            audio_data = bytearray()
            
            for i in range(samples):
                # 16位PCM音频
                sample = int(16000 * math.sin(2 * math.pi * frequency * i / sample_rate))
                audio_data.extend(sample.to_bytes(2, byteorder='little', signed=True))
            
            return bytes(audio_data)
            
        except Exception as e:
            logging.error(f"Error generating TTS audio: {e}")
            return None

class WebSocketAudioServer:
    """WebSocket音频服务器"""
    
    def __init__(self, config):
        self.config = config
        self.host = config.get('websocket', 'host', fallback='localhost')
        self.port = config.getint('websocket', 'port', fallback=8080)
        self.path = config.get('websocket', 'path', fallback='/audio')
        
        self.active_sessions = {}  # websocket -> session_info
        self.running = False
        
        # 初始化logger为None
        self.logger = None
        
        # 设置日志
        self.setup_logging()
        
        # 初始化音频处理器
        self.setup_audio_processor()
    
    def setup_logging(self):
        """设置日志"""
        try:
            log_level = self.config.get('logging', 'level', fallback='INFO')
            log_file = self.config.get('logging', 'websocket_file', 
                                       fallback='/var/log/websocket-audio-server.log')
            
            # 确保日志目录存在
            import os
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
                    # 如果文件日志失败，只使用控制台
                    print(f"Warning: Cannot create log file {log_file}: {e}")
                
                # 同时输出到控制台
                console_handler = logging.StreamHandler()
                formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
                console_handler.setFormatter(formatter)
                self.logger.addHandler(console_handler)
                
        except Exception as e:
            # 如果所有日志设置失败，使用基本的控制台输出
            print(f"Error setting up logging: {e}")
            self.logger = logging.getLogger('websocket_server_fallback')
            self.logger.addHandler(logging.StreamHandler())
    
    def log(self, level, message):
        """安全的日志记录方法"""
        if self.logger:
            getattr(self.logger, level)(message)
        else:
            # 如果logger未初始化，使用标准logging
            getattr(logging, level)(f"WebSocketServer: {message}")
    
    def setup_audio_processor(self):
        """设置音频处理器"""
        processor_type = self.config.get('audio_processing', 'type', fallback='echo')
        
        if processor_type == 'tts':
            self.audio_processor = TTSAudioProcessor(self.config)
        else:
            self.audio_processor = EchoAudioProcessor(self.config)
        
        self.log('info', f"Using audio processor: {processor_type}")
    
    async def handle_client(self, websocket):
        """处理客户端连接"""
        client_id = f"{websocket.remote_address[0]}:{websocket.remote_address[1]}"
        self.logger.info(f"New WebSocket connection from {client_id}")
        
        session_info = {
            'client_id': client_id,
            'connect_time': datetime.now(),
            'message_count': 0,
            'session_data': {}
        }
        
        self.active_sessions[websocket] = session_info
        
        try:
            async for message in websocket:
                await self.process_message(websocket, message, session_info)
                
        except websockets.exceptions.ConnectionClosed:
            self.logger.info(f"Client {client_id} disconnected")
        except Exception as e:
            self.logger.error(f"Error handling client {client_id}: {e}")
        finally:
            if websocket in self.active_sessions:
                del self.active_sessions[websocket]
    
    async def process_message(self, websocket, message, session_info: Dict):
        """处理收到的消息"""
        try:
            session_info['message_count'] += 1
            
            # 尝试解析JSON消息
            if isinstance(message, str) and message.startswith('{'):
                await self.handle_json_message(websocket, message, session_info)
            else:
                # 二进制音频数据
                await self.handle_audio_data(websocket, message, session_info)
                
        except Exception as e:
            self.logger.error(f"Error processing message: {e}")
    
    async def handle_json_message(self, websocket, message: str, session_info: Dict):
        """处理JSON消息"""
        try:
            data = json.loads(message)
            self.logger.info(f"Received JSON message: {data}")
            
            # 存储会话元数据
            if 'session_id' in data:
                session_info['session_data'].update(data)
            
            # 发送确认响应
            response = {
                'type': 'ack',
                'message': 'Message received',
                'timestamp': datetime.now().isoformat()
            }
            
            await websocket.send(json.dumps(response))
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON message: {e}")
    
    async def handle_audio_data(self, websocket, audio_data, session_info: Dict):
        """处理音频数据"""
        try:
            if isinstance(audio_data, str):
                # Base64编码的音频数据
                audio_bytes = base64.b64decode(audio_data)
            else:
                # 二进制音频数据
                audio_bytes = audio_data
            
            self.logger.debug(f"Received audio data: {len(audio_bytes)} bytes")
            
            # 处理音频数据
            response_audio = await self.audio_processor.process_audio(audio_bytes, session_info)
            
            if response_audio:
                await self.send_audio_response(websocket, response_audio, session_info)
            
        except Exception as e:
            self.logger.error(f"Error handling audio data: {e}")
    
    async def send_audio_response(self, websocket, audio_data: bytes, session_info: Dict):
        """发送音频响应"""
        try:
            # 构建响应消息
            response = {
                'type': 'streamAudio',
                'data': {
                    'audioDataType': 'raw',
                    'sampleRate': 8000,
                    'audioData': base64.b64encode(audio_data).decode('utf-8')
                }
            }
            
            await websocket.send(json.dumps(response))
            self.logger.info(f"Sent audio response: {len(audio_data)} bytes")
            
        except Exception as e:
            self.logger.error(f"Error sending audio response: {e}")
    
    async def send_text_response(self, websocket, text: str):
        """发送文本响应"""
        try:
            response = {
                'type': 'text',
                'data': {
                    'text': text,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            await websocket.send(json.dumps(response))
            self.logger.info(f"Sent text response: {text}")
            
        except Exception as e:
            self.logger.error(f"Error sending text response: {e}")
    
    def get_status(self) -> Dict:
        """获取服务器状态"""
        return {
            'running': self.running,
            'active_sessions': len(self.active_sessions),
            'host': self.host,
            'port': self.port,
            'path': self.path
        }
    
    async def start_server(self):
        """启动WebSocket服务器"""
        self.running = True
        self.logger.info(f"Starting WebSocket server on {self.host}:{self.port}{self.path}")
        
        # 启动状态报告任务
        asyncio.create_task(self.status_reporter())
        
        # 启动WebSocket服务器
        async with websockets.serve(self.handle_client, self.host, self.port):
            self.logger.info("WebSocket server started successfully")
            
            # 保持服务器运行
            try:
                while self.running:
                    await asyncio.sleep(1)
            except asyncio.CancelledError:
                pass
    
    async def status_reporter(self):
        """定期报告服务器状态"""
        while self.running:
            try:
                await asyncio.sleep(60)  # 每分钟报告一次
                status = self.get_status()
                self.logger.info(f"Server status: {status}")
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in status reporter: {e}")
    
    def stop_server(self):
        """停止服务器"""
        self.running = False
        self.logger.info("WebSocket server stopped")

class AudioServerService:
    """音频服务器服务主类"""
    
    def __init__(self, config_file='audio_server.conf'):
        self.config = configparser.ConfigParser()
        self.config.read(config_file)
        
        self.server = WebSocketAudioServer(self.config)
        
        # 注册信号处理
        signal.signal(signal.SIGTERM, self.signal_handler)
        signal.signal(signal.SIGINT, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """信号处理器"""
        logging.info(f"Received signal {signum}, shutting down...")
        self.stop()
    
    async def run_async(self):
        """异步运行服务"""
        try:
            await self.server.start_server()
        except Exception as e:
            logging.error(f"Error running server: {e}")
    
    def run(self):
        """运行服务"""
        try:
            asyncio.run(self.run_async())
        except KeyboardInterrupt:
            pass
        except Exception as e:
            logging.error(f"Unexpected error: {e}")
    
    def stop(self):
        """停止服务"""
        self.server.stop_server()

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='WebSocket Audio Processing Server')
    parser.add_argument('-c', '--config', default='audio_server.conf',
                        help='Configuration file path')
    parser.add_argument('-d', '--daemon', action='store_true',
                        help='Run as daemon')
    
    args = parser.parse_args()
    
    service = AudioServerService(args.config)
    
    if args.daemon:
        # 简单的守护进程实现
        import os
        if os.fork() > 0:
            sys.exit(0)
        os.setsid()
        if os.fork() > 0:
            sys.exit(0)
    
    try:
        service.run()
    except KeyboardInterrupt:
        service.stop()

if __name__ == '__main__':
    main()