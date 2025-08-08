#!/bin/bash
# 修复依赖和权限问题

set -e

print_status() {
    echo -e "\033[0;34m[INFO]\033[0m $1"
}

print_success() {
    echo -e "\033[0;32m[SUCCESS]\033[0m $1"
}

print_error() {
    echo -e "\033[0;31m[ERROR]\033[0m $1"
}

# 检查Python和pip
check_python() {
    print_status "Checking Python installation..."
    
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 is not installed"
        exit 1
    fi
    
    if ! command -v pip3 &> /dev/null; then
        print_error "pip3 is not installed"
        exit 1
    fi
    
    print_success "Python3 and pip3 are available"
}

# 安装Python依赖
install_dependencies() {
    print_status "Installing Python dependencies..."
    
    # 尝试从requirements.txt安装
    if [[ -f "requirements.txt" ]]; then
        pip3 install -r requirements.txt
    else
        # 手动安装依赖
        pip3 install websockets configparser
    fi
    
    print_success "Python dependencies installed"
}

# 创建日志目录
create_log_directories() {
    print_status "Creating log directories..."
    
    sudo mkdir -p /var/log
    sudo chown $(whoami):$(whoami) /var/log 2>/dev/null || true
    
    # 创建临时日志目录用于测试
    mkdir -p /tmp/freeswitch-audio-logs
    
    print_success "Log directories created"
}

# 测试配置
test_configuration() {
    print_status "Testing configuration..."
    
    if [[ -f "test_config_simple.py" ]]; then
        python3 test_config_simple.py
        if [[ $? -eq 0 ]]; then
            print_success "Configuration test passed"
        else
            print_error "Configuration test failed"
            return 1
        fi
    else
        print_status "No test file found, skipping configuration test"
    fi
}

# 修复文件权限
fix_permissions() {
    print_status "Fixing file permissions..."
    
    chmod +x *.py 2>/dev/null || true
    chmod +x *.sh 2>/dev/null || true
    
    print_success "File permissions fixed"
}

# 创建示例配置
create_sample_configs() {
    print_status "Creating sample configuration files..."
    
    # 如果配置文件不存在，创建示例配置
    if [[ ! -f "audio_monitor.conf" ]]; then
        print_status "Creating sample audio_monitor.conf"
        cat > audio_monitor.conf << 'EOF'
[freeswitch]
host = localhost
port = 8021
password = ClueCon

[websocket]
url = ws://localhost:8080/audio

[audio_stream]
buffer_size = 20
heart_beat = 30
suppress_log = false
message_deflate = true
mix_type = mono
sample_rate = 8000
enabled_directions = inbound,outbound
monitor_both_legs = false
enabled_patterns = 
disabled_patterns = 

[outbound]
start_trigger = bridge
start_delay = 0

[logging]
level = INFO
file = /tmp/freeswitch-audio-logs/freeswitch-audio-monitor.log
EOF
    fi
    
    if [[ ! -f "audio_server.conf" ]]; then
        print_status "Creating sample audio_server.conf"
        cat > audio_server.conf << 'EOF'
[websocket]
host = localhost
port = 8080
path = /audio

[audio_processing]
type = echo

[tts]
enabled = false

[logging]
level = INFO
websocket_file = /tmp/freeswitch-audio-logs/websocket-audio-server.log

[security]
allowed_origins = *
max_connections = 100
max_message_size = 1048576
connection_timeout = 300
EOF
    fi
    
    print_success "Sample configuration files created"
}

# 主函数
main() {
    print_status "Starting dependency and configuration fix..."
    
    check_python
    install_dependencies
    create_log_directories
    fix_permissions
    create_sample_configs
    test_configuration
    
    print_success "All fixes completed successfully!"
    echo
    print_status "You can now test the services with:"
    echo "  python3 websocket_audio_server.py -c audio_server.conf"
    echo "  python3 freeswitch_audio_monitor.py -c audio_monitor.conf"
}

# 运行修复
main "$@"