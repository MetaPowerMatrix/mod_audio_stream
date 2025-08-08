#!/bin/bash
# FreeSWITCH Audio Monitor 卸载脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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

# 停止和禁用服务
stop_services() {
    print_status "Stopping and disabling services..."
    
    # 停止服务
    if systemctl is-active --quiet freeswitch-audio-monitor.service; then
        systemctl stop freeswitch-audio-monitor.service
        print_status "Stopped freeswitch-audio-monitor service"
    fi
    
    if systemctl is-active --quiet websocket-audio-server.service; then
        systemctl stop websocket-audio-server.service
        print_status "Stopped websocket-audio-server service"
    fi
    
    # 禁用服务
    if systemctl is-enabled --quiet freeswitch-audio-monitor.service; then
        systemctl disable freeswitch-audio-monitor.service
        print_status "Disabled freeswitch-audio-monitor service"
    fi
    
    if systemctl is-enabled --quiet websocket-audio-server.service; then
        systemctl disable websocket-audio-server.service
        print_status "Disabled websocket-audio-server service"
    fi
}

# 删除服务文件
remove_service_files() {
    print_status "Removing service files..."
    
    # 删除systemd服务文件
    rm -f /etc/systemd/system/freeswitch-audio-monitor.service
    rm -f /etc/systemd/system/websocket-audio-server.service
    
    # 重新加载systemd
    systemctl daemon-reload
    
    print_success "Service files removed"
}

# 删除程序文件
remove_program_files() {
    print_status "Removing program files..."
    
    # 删除程序目录
    if [[ -d "/opt/freeswitch-audio-monitor" ]]; then
        rm -rf /opt/freeswitch-audio-monitor
        print_status "Removed /opt/freeswitch-audio-monitor"
    fi
}

# 删除日志轮转配置
remove_log_rotation() {
    print_status "Removing log rotation configuration..."
    
    rm -f /etc/logrotate.d/freeswitch-audio-monitor
    print_status "Removed log rotation configuration"
}

# 清理日志文件
cleanup_logs() {
    print_status "Cleaning up log files..."
    
    read -p "Do you want to remove log files? [y/N]: " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -f /var/log/freeswitch-audio-monitor.log*
        rm -f /var/log/websocket-audio-server.log*
        print_status "Log files removed"
    else
        print_status "Log files preserved"
    fi
}

# 删除用户（可选）
remove_user() {
    print_status "Checking freeswitch user..."
    
    # 检查是否还有其他FreeSWITCH相关进程
    if pgrep -u freeswitch > /dev/null 2>&1; then
        print_warning "FreeSWITCH processes still running, keeping freeswitch user"
        return
    fi
    
    # 检查是否还有FreeSWITCH安装
    if [[ -d "/usr/local/freeswitch" ]] || [[ -d "/opt/freeswitch" ]] || command -v freeswitch > /dev/null; then
        print_warning "FreeSWITCH installation detected, keeping freeswitch user"
        return
    fi
    
    read -p "Do you want to remove the freeswitch user? [y/N]: " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        if id "freeswitch" &>/dev/null; then
            userdel freeswitch
            print_status "Removed freeswitch user"
        fi
    else
        print_status "Keeping freeswitch user"
    fi
}

# 显示卸载后信息
show_post_uninstall_info() {
    print_success "Uninstallation completed successfully!"
    echo
    print_status "The following items have been removed:"
    echo "  - SystemD service files"
    echo "  - Program files in /opt/freeswitch-audio-monitor"
    echo "  - Log rotation configuration"
    echo
    print_status "The following items may still exist:"
    echo "  - Log files (if you chose to keep them)"
    echo "  - freeswitch user (if FreeSWITCH is still installed)"
    echo "  - Python dependencies (websockets, configparser)"
    echo
    print_warning "mod_audio_stream module is NOT removed from FreeSWITCH"
}

# 主卸载流程
main() {
    print_status "Starting FreeSWITCH Audio Monitor uninstallation..."
    echo
    print_warning "This will remove all FreeSWITCH Audio Monitor components"
    read -p "Are you sure you want to continue? [y/N]: " -n 1 -r
    echo
    
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        print_status "Uninstallation cancelled"
        exit 0
    fi
    
    check_root
    stop_services
    remove_service_files
    remove_program_files
    remove_log_rotation
    cleanup_logs
    remove_user
    show_post_uninstall_info
}

# 运行卸载
main "$@"