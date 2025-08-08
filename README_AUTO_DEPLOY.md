# FreeSWITCH 自动音频流转发系统

这是一个完整的 FreeSWITCH 音频流自动转发和语音回复系统，整合了 Event Socket 监听器和 WebSocket 音频处理服务器。

## 系统架构

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────────┐
│   FreeSWITCH    │    │  Event Socket    │    │   WebSocket Audio   │
│                 │    │   Monitor        │    │      Server         │
│  ┌───────────┐  │    │                  │    │                     │
│  │mod_audio_ │  │◄──►│ - 监听呼叫事件   │◄──►│ - 处理音频数据      │
│  │stream     │  │    │ - 自动启动音频流 │    │ - ASR/TTS处理       │
│  └───────────┘  │    │ - 管理音频会话   │    │ - 返回语音回复      │
└─────────────────┘    └──────────────────┘    └─────────────────────┘
```

## 功能特性

- **自动监听**: 监听 FreeSWITCH 呼叫事件，自动启动音频流
- **双向支持**: 支持呼入和外呼场景的音频流管理
- **智能触发**: 外呼场景支持应答时或桥接时启动音频流
- **双向音频**: 实时转发通话音频到 WebSocket 服务器
- **智能回复**: 处理音频数据并自动回复语音到通话线路
- **延迟启动**: 支持外呼场景延迟启动音频流
- **服务管理**: systemd 服务自动启动和监控
- **配置灵活**: 支持多种配置选项和处理器
- **日志完整**: 完整的日志记录和轮转

## 快速开始

### 1. 前置要求

- FreeSWITCH 已安装并运行
- mod_audio_stream 模块已编译和加载
- Python 3.6+ 
- pip3 和 websockets 模块

### 2. 快速测试（推荐）

```bash
# 克隆仓库
git clone https://github.com/amigniter/mod_audio_stream.git
cd mod_audio_stream

# 快速启动测试
chmod +x quick_start.sh
./quick_start.sh test          # 仅运行测试
./quick_start.sh ws-only       # 仅启动WebSocket服务器
./quick_start.sh               # 启动完整服务
```

### 3. 生产环境安装

```bash
# 运行安装脚本
sudo chmod +x install.sh
sudo ./install.sh
```

### 4. 配置

编辑配置文件：

```bash
# 开发测试环境 - 直接编辑当前目录的配置文件
nano audio_monitor.conf
nano audio_server.conf

# 生产环境 - 编辑安装后的配置文件
sudo nano /opt/freeswitch-audio-monitor/audio_monitor.conf
sudo nano /opt/freeswitch-audio-monitor/audio_server.conf
```

### 5. 启动服务

```bash
# 开发测试环境 - 使用快速启动脚本
./quick_start.sh

# 生产环境 - 使用systemd服务
sudo systemctl start websocket-audio-server
sudo systemctl start freeswitch-audio-monitor

# 检查状态
sudo systemctl status websocket-audio-server
sudo systemctl status freeswitch-audio-monitor
```

## 详细配置

### FreeSWITCH 配置

1. **加载模块**: 在 `conf/autoload_configs/modules.conf.xml` 中添加：
```xml
<load module="mod_audio_stream"/>
```

2. **Event Socket**: 确保 Event Socket 已启用（默认端口 8021）

### 音频监控配置 (audio_monitor.conf)

```ini
[freeswitch]
host = localhost
port = 8021
password = ClueCon

[websocket]
url = ws://localhost:8080/audio

[audio_stream]
buffer_size = 20
heart_beat = 30
mix_type = mono
sample_rate = 8000

# 启用的呼叫方向（逗号分隔）
enabled_directions = inbound,outbound

# 是否同时监控通话双方（仅适用于外呼场景）
monitor_both_legs = false

# 启用/禁用模式
enabled_patterns = 
disabled_patterns = 1000,1001

# 外呼场景特殊配置
[outbound]
# 启动时机: bridge（桥接时）, answer（应答时）
start_trigger = bridge
# 外呼延迟启动时间（秒）
start_delay = 0
```

### WebSocket 服务器配置 (audio_server.conf)

```ini
[websocket]
host = localhost
port = 8080
path = /audio

[audio_processing]
type = tts

[tts]
enabled = true
provider = festival
language = zh-CN
```

## 服务管理

### 服务控制

```bash
# 启动服务
sudo systemctl start websocket-audio-server
sudo systemctl start freeswitch-audio-monitor

# 停止服务
sudo systemctl stop websocket-audio-server
sudo systemctl stop freeswitch-audio-monitor

# 重启服务
sudo systemctl restart websocket-audio-server
sudo systemctl restart freeswitch-audio-monitor

# 开机自启
sudo systemctl enable websocket-audio-server
sudo systemctl enable freeswitch-audio-monitor
```

### 日志查看

```bash
# 实时查看日志
sudo journalctl -f -u websocket-audio-server
sudo journalctl -f -u freeswitch-audio-monitor

# 查看日志文件
sudo tail -f /var/log/websocket-audio-server.log
sudo tail -f /var/log/freeswitch-audio-monitor.log
```

## 工作流程

### 1. 呼入场景流程

1. FreeSWITCH 收到呼入
2. Event Socket Monitor 监听到 `CHANNEL_ANSWER` 事件
3. 检查是否需要启动音频流（根据号码模式和方向配置）
4. 设置通道变量并启动音频流
5. 建立与 WebSocket 服务器的连接

### 2. 外呼场景流程

1. FreeSWITCH 发起外呼
2. Event Socket Monitor 根据配置监听不同事件：
   - **应答时启动**: 监听 `CHANNEL_ANSWER` 事件
   - **桥接时启动**: 监听 `CHANNEL_BRIDGE` 事件（默认）
3. 检查是否需要启动音频流
4. 可选延迟启动（配置 `start_delay`）
5. 设置通道变量并启动音频流
6. 可选同时监控通话双方

### 3. 音频处理流程

1. mod_audio_stream 实时捕获音频数据
2. 音频数据发送到 WebSocket 服务器
3. 服务器处理音频（ASR、AI、TTS等）
4. 返回 JSON 格式的音频响应
5. mod_audio_stream 自动播放返回的音频

### 4. 呼叫结束流程

1. 监听到 `CHANNEL_HANGUP` 或 `CHANNEL_UNBRIDGE` 事件
2. 自动停止对应的音频流
3. 清理会话资源

## 音频响应格式

WebSocket 服务器返回的音频响应必须符合以下格式：

```json
{
  "type": "streamAudio",
  "data": {
    "audioDataType": "raw",
    "sampleRate": 8000,
    "audioData": "base64编码的音频数据"
  }
}
```

支持的音频格式：
- `raw`: 16位PCM音频
- `wav`: WAV格式
- `mp3`: MP3格式
- `ogg`: OGG格式

## 自定义音频处理器

可以通过继承 `AudioProcessor` 类来实现自定义音频处理：

```python
class CustomAudioProcessor(AudioProcessor):
    async def process_audio(self, audio_data: bytes, session_info: Dict) -> Optional[bytes]:
        # 实现自定义处理逻辑
        # 1. 语音识别
        # 2. 自然语言处理
        # 3. 文本转语音
        # 4. 返回音频数据
        return processed_audio_data
```

## 外呼场景配置示例

### 1. 标准外呼配置（桥接时启动）

```ini
[audio_stream]
enabled_directions = outbound
monitor_both_legs = false

[outbound]
start_trigger = bridge
start_delay = 1.0
```

### 2. 外呼双向监控配置

```ini
[audio_stream]
enabled_directions = outbound
monitor_both_legs = true

[outbound]
start_trigger = bridge
start_delay = 0
```

### 3. 混合场景配置（呼入+外呼）

```ini
[audio_stream]
enabled_directions = inbound,outbound
enabled_patterns = 1*,2*,800*
disabled_patterns = 1000,1001

[outbound]
start_trigger = bridge
start_delay = 0.5
```

## 故障排除

### 常见问题

1. **权限问题 (PermissionError)**
   ```bash
   # 问题：无法写入日志文件到 /var/log/
   # 解决方案1：使用临时目录（推荐用于测试）
   # 配置文件中设置：
   # file = /tmp/freeswitch-audio-monitor.log
   
   # 解决方案2：创建日志目录并设置权限
   sudo mkdir -p /var/log
   sudo chown $(whoami):$(whoami) /var/log/freeswitch-*.log
   
   # 解决方案3：使用快速启动脚本（自动处理权限）
   ./quick_start.sh test
   ```

2. **缺少Python模块**
   ```bash
   # 安装websockets模块
   pip3 install websockets
   
   # 或使用requirements.txt
   pip3 install -r requirements.txt
   ```

3. **服务启动失败**
   ```bash
   # 检查FreeSWITCH是否运行
   sudo systemctl status freeswitch
   
   # 检查Event Socket连接
   telnet localhost 8021
   ```

4. **音频流不启动**
   ```bash
   # 检查mod_audio_stream是否加载
   fs_cli -x "show modules" | grep audio_stream
   
   # 检查配置文件
   nano audio_monitor.conf  # 开发环境
   sudo nano /opt/freeswitch-audio-monitor/audio_monitor.conf  # 生产环境
   ```

5. **WebSocket连接失败**
   ```bash
   # 检查端口是否被占用
   sudo netstat -tlnp | grep 8080
   
   # 测试WebSocket服务器
   ./quick_start.sh ws-only
   ```

### 调试模式

启用详细日志记录：

```ini
# 在配置文件中设置
[logging]
level = DEBUG
```

## 性能优化

### 系统优化

1. **调整系统限制**
   ```bash
   # 编辑 /etc/security/limits.conf
   freeswitch soft nofile 65535
   freeswitch hard nofile 65535
   ```

2. **优化网络设置**
   ```bash
   # 调整TCP缓冲区
   echo 'net.core.rmem_max = 16777216' >> /etc/sysctl.conf
   echo 'net.core.wmem_max = 16777216' >> /etc/sysctl.conf
   ```

### 应用优化

1. **减少音频缓冲**
   ```ini
   [audio_stream]
   buffer_size = 20  # 最小值
   ```

2. **启用压缩**
   ```ini
   [audio_stream]
   message_deflate = true
   ```

## 卸载

```bash
sudo chmod +x uninstall.sh
sudo ./uninstall.sh
```

## 技术支持

- **文档**: 查看 CLAUDE.md 了解更多技术细节
- **日志**: 检查 `/var/log/` 下的日志文件
- **测试**: 使用 `telnet localhost 8080` 测试 WebSocket 连接

## 许可证

本项目遵循与 mod_audio_stream 相同的许可证。