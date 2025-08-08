#!/usr/bin/env python3
"""
音频播放队列测试脚本
演示如何使用音频播放队列功能
"""

import json
import time
import requests
import logging

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def test_audio_queue():
    """测试音频播放队列功能"""
    
    # 模拟多个音频播放请求
    audio_files = [
        {"file": "/tmp/audio1.wav", "priority": 0},
        {"file": "/tmp/audio2.wav", "priority": 1},  # 高优先级
        {"file": "/tmp/audio3.wav", "priority": 0},
        {"file": "/tmp/audio4.wav", "priority": 0},
        {"file": "/tmp/audio5.wav", "priority": 2},  # 最高优先级
    ]
    
    # 模拟会话UUID
    session_uuid = "test-uuid-12345"
    
    # WebSocket服务器地址（如果你有运行的话）
    websocket_url = "ws://localhost:8080/audio"
    
    print("=" * 60)
    print("音频播放队列测试")
    print("=" * 60)
    
    print(f"会话UUID: {session_uuid}")
    print(f"待播放音频文件数量: {len(audio_files)}")
    print("")
    
    # 模拟发送音频播放请求
    print("发送音频播放请求...")
    for i, audio in enumerate(audio_files, 1):
        print(f"  {i}. 文件: {audio['file']}, 优先级: {audio['priority']}")
        
        # 创建播放请求JSON
        play_request = {
            "type": "audio_playback",
            "session_id": session_uuid,
            **audio
        }
        
        # 这里你可以通过WebSocket或其他方式发送请求
        # 对于测试，我们只是打印出来
        print(f"     JSON: {json.dumps(play_request)}")
        
        # 模拟间隔发送
        time.sleep(0.1)
    
    print("")
    print("说明:")
    print("- 音频文件将按照添加到队列的顺序播放")
    print("- 优先级功能可以在将来扩展（当前按FIFO顺序）")
    print("- 每个会话有独立的播放队列")
    print("- 队列支持配置最大大小限制")
    print("- 播放线程会自动管理音频的顺序播放")

def create_sample_audio_files():
    """创建示例音频文件（空文件用于测试）"""
    import os
    
    # 创建临时目录
    temp_dir = "/tmp"
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    
    # 创建示例音频文件
    for i in range(1, 6):
        file_path = f"/tmp/audio{i}.wav"
        with open(file_path, 'w') as f:
            f.write(f"# Sample audio file {i}\n")
        print(f"Created sample file: {file_path}")

def show_queue_configuration():
    """显示队列配置说明"""
    print("")
    print("=" * 60)
    print("队列配置说明")
    print("=" * 60)
    
    config_info = """
[audio_stream]
# 音频播放队列配置
max_queue_size = 50              # 队列最大大小（0表示无限制）
default_audio_duration = 3.0     # 默认音频播放时长（秒）
max_audio_duration = 30.0        # 最大音频播放时长（秒）
queue_timeout = 5                # 队列超时时间（秒）

队列功能特性:
1. 每个会话独立的音频播放队列
2. 按FIFO顺序播放音频文件
3. 自动估算音频播放时长
4. 支持队列大小限制，防止内存溢出
5. 会话结束时自动清理队列
6. 线程安全的队列操作
7. 播放状态实时跟踪

使用方法:
- 音频播放请求会自动添加到队列
- 系统确保音频按顺序播放，一个播完再播下一个
- 可以通过get_queue_status()查看队列状态
- 支持手动停止队列播放
"""
    
    print(config_info)

if __name__ == "__main__":
    # 创建示例文件
    create_sample_audio_files()
    
    # 运行测试
    test_audio_queue()
    
    # 显示配置说明
    show_queue_configuration()
    
    print("\n测试完成!")
    print("现在你可以:")
    print("1. 启动FreeSWITCH音频监控服务")
    print("2. 建立通话连接")  
    print("3. 通过WebSocket发送音频播放请求")
    print("4. 观察音频按队列顺序播放") 