#!/bin/bash
# FreeSWITCH Audio Monitor 安装脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查是否以root身份运行
check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root"
        exit 1
    fi
}

# 检查系统类型
check_system() {
    if [[ ! -f /etc/os-release ]]; then
        print_error "Cannot determine system type"
        exit 1
    fi
    
    . /etc/os-release
    
    case $ID in
        ubuntu|debian)
            PACKAGE_MANAGER="apt-get"
            ;;
        centos|rhel|fedora)
            PACKAGE_MANAGER="yum"
            ;;
        *)
            print_error "Unsupported system: $ID"
            exit 1
            ;;
    esac
    
    print_status "Detected system: $PRETTY_NAME"
}

# 安装依赖包
install_dependencies() {
    print_status "Installing dependencies..."
    
    case $PACKAGE_MANAGER in
        apt-get)
            apt-get update
            apt-get install -y python3 python3-pip python3-venv systemd
            ;;
        yum)
            yum update -y
            yum install -y python3 python3-pip systemd
            ;;
    esac
    
    # 安装Python依赖
    pip3 install websockets configparser
}

# 创建用户和目录
setup_user_and_directories() {
    print_status "Setting up user and directories..."
    
    # 检查freeswitch用户是否存在
    if ! id "freeswitch" &>/dev/null; then
        useradd -r -s /bin/false freeswitch
        print_status "Created freeswitch user"
    fi
    
    # 创建目录
    mkdir -p /opt/freeswitch-audio-monitor
    mkdir -p /var/log
    
    # 设置权限
    chown -R freeswitch:freeswitch /opt/freeswitch-audio-monitor
    
    print_success "User and directories setup completed"
}

# 安装服务文件
install_services() {
    print_status "Installing service files..."
    
    # 当前脚本目录
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    
    # 复制Python脚本
    cp "$SCRIPT_DIR/freeswitch_audio_monitor.py" /opt/freeswitch-audio-monitor/
    cp "$SCRIPT_DIR/websocket_audio_server.py" /opt/freeswitch-audio-monitor/
    
    # 复制配置文件
    cp "$SCRIPT_DIR/audio_monitor.conf" /opt/freeswitch-audio-monitor/
    cp "$SCRIPT_DIR/audio_server.conf" /opt/freeswitch-audio-monitor/
    
    # 设置执行权限
    chmod +x /opt/freeswitch-audio-monitor/freeswitch_audio_monitor.py
    chmod +x /opt/freeswitch-audio-monitor/websocket_audio_server.py
    
    # 安装systemd服务文件
    cp "$SCRIPT_DIR/freeswitch-audio-monitor.service" /etc/systemd/system/
    cp "$SCRIPT_DIR/websocket-audio-server.service" /etc/systemd/system/
    
    # 设置文件权限
    chown -R freeswitch:freeswitch /opt/freeswitch-audio-monitor
    chmod 644 /etc/systemd/system/freeswitch-audio-monitor.service
    chmod 644 /etc/systemd/system/websocket-audio-server.service
    
    print_success "Service files installed"
}

# 配置日志轮转
setup_log_rotation() {
    print_status "Setting up log rotation..."
    
    cat > /etc/logrotate.d/freeswitch-audio-monitor << 'EOF'
/var/log/freeswitch-audio-monitor.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    copytruncate
    create 0644 freeswitch freeswitch
}

/var/log/websocket-audio-server.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    copytruncate
    create 0644 freeswitch freeswitch
}
EOF
    
    print_success "Log rotation configured"
}

# 启用和启动服务
enable_services() {
    print_status "Enabling and starting services..."
    
    # 重新加载systemd
    systemctl daemon-reload
    
    # 启用服务
    systemctl enable websocket-audio-server.service
    systemctl enable freeswitch-audio-monitor.service
    
    # 启动WebSocket服务器
    systemctl start websocket-audio-server.service
    sleep 2
    
    # 检查WebSocket服务器状态
    if systemctl is-active --quiet websocket-audio-server.service; then
        print_success "WebSocket Audio Server started successfully"
    else
        print_error "Failed to start WebSocket Audio Server"
        systemctl status websocket-audio-server.service
        exit 1
    fi
    
    # 启动音频监控服务（需要FreeSWITCH运行）
    if systemctl is-active --quiet freeswitch.service; then
        systemctl start freeswitch-audio-monitor.service
        sleep 2
        
        if systemctl is-active --quiet freeswitch-audio-monitor.service; then
            print_success "FreeSWITCH Audio Monitor started successfully"
        else
            print_warning "FreeSWITCH Audio Monitor failed to start (FreeSWITCH may not be running)"
        fi
    else
        print_warning "FreeSWITCH is not running, Audio Monitor will start when FreeSWITCH starts"
    fi
}

# 显示安装后信息
show_post_install_info() {
    print_success "Installation completed successfully!"
    echo
    print_status "Service Management:"
    echo "  Start services:   systemctl start websocket-audio-server freeswitch-audio-monitor"
    echo "  Stop services:    systemctl stop websocket-audio-server freeswitch-audio-monitor"
    echo "  Restart services: systemctl restart websocket-audio-server freeswitch-audio-monitor"
    echo "  Check status:     systemctl status websocket-audio-server freeswitch-audio-monitor"
    echo
    print_status "Configuration Files:"
    echo "  Audio Monitor:    /opt/freeswitch-audio-monitor/audio_monitor.conf"
    echo "  WebSocket Server: /opt/freeswitch-audio-monitor/audio_server.conf"
    echo
    print_status "Log Files:"
    echo "  Audio Monitor:    /var/log/freeswitch-audio-monitor.log"
    echo "  WebSocket Server: /var/log/websocket-audio-server.log"
    echo
    print_status "Default WebSocket URL: ws://localhost:8080/audio"
    echo
    print_warning "Please ensure mod_audio_stream is compiled and loaded in FreeSWITCH"
    print_warning "Edit configuration files as needed before starting services"
}

# 主安装流程
main() {
    print_status "Starting FreeSWITCH Audio Monitor installation..."
    
    check_root
    check_system
    install_dependencies
    setup_user_and_directories
    install_services
    setup_log_rotation
    enable_services
    show_post_install_info
}

# 运行安装
main "$@"