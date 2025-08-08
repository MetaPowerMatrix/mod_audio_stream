#!/bin/bash
# FreeSWITCH Audio Monitor 快速启动脚本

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

# 检查依赖
check_dependencies() {
    print_status "Checking dependencies..."
    
    # 检查Python
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 is required but not installed"
        exit 1
    fi
    
    # 检查pip
    if ! command -v pip3 &> /dev/null; then
        print_error "pip3 is required but not installed"
        exit 1
    fi
    
    # 检查websockets模块
    if ! python3 -c "import websockets" 2>/dev/null; then
        print_warning "websockets module not found, installing..."
        pip3 install websockets
    fi
    
    print_success "Dependencies checked"
}

# 创建必要的目录和权限
setup_environment() {
    print_status "Setting up environment..."
    
    # 创建日志目录
    mkdir -p /tmp/freeswitch-audio-logs
    
    # 设置文件权限
    chmod +x *.py 2>/dev/null || true
    chmod +x *.sh 2>/dev/null || true
    
    print_success "Environment setup completed"
}

# 测试配置
test_configuration() {
    print_status "Testing configuration..."
    
    if [[ -f "test_logging.py" ]]; then
        python3 test_logging.py
        if [[ $? -eq 0 ]]; then
            print_success "Configuration test passed"
        else
            print_error "Configuration test failed"
            exit 1
        fi
    fi
}

# 启动WebSocket服务器
start_websocket_server() {
    print_status "Starting WebSocket Audio Server..."
    
    if [[ ! -f "audio_server.conf" ]]; then
        print_error "audio_server.conf not found"
        exit 1
    fi
    
    # 后台启动WebSocket服务器
    python3 websocket_audio_server.py -c audio_server.conf &
    WS_PID=$!
    
    # 等待服务器启动
    sleep 2
    
    # 检查进程是否还在运行
    if kill -0 $WS_PID 2>/dev/null; then
        print_success "WebSocket Audio Server started (PID: $WS_PID)"
        echo $WS_PID > /tmp/websocket-server.pid
    else
        print_error "Failed to start WebSocket Audio Server"
        exit 1
    fi
}

# 启动音频监控服务
start_audio_monitor() {
    print_status "Starting FreeSWITCH Audio Monitor..."
    
    if [[ ! -f "audio_monitor.conf" ]]; then
        print_error "audio_monitor.conf not found"
        exit 1
    fi
    
    # 检查FreeSWITCH是否运行
    if ! nc -z localhost 8021 2>/dev/null; then
        print_warning "FreeSWITCH Event Socket (port 8021) is not available"
        print_warning "The audio monitor will keep trying to connect..."
    fi
    
    # 前台运行音频监控（这样可以看到日志）
    print_status "Starting audio monitor in foreground mode..."
    print_status "Press Ctrl+C to stop both services"
    
    # 设置退出处理
    trap 'cleanup_and_exit' SIGINT SIGTERM
    
    python3 freeswitch_audio_monitor.py -c audio_monitor.conf
}

# 清理和退出
cleanup_and_exit() {
    print_status "Shutting down services..."
    
    # 停止WebSocket服务器
    if [[ -f "/tmp/websocket-server.pid" ]]; then
        WS_PID=$(cat /tmp/websocket-server.pid)
        if kill -0 $WS_PID 2>/dev/null; then
            kill $WS_PID
            print_status "WebSocket server stopped"
        fi
        rm -f /tmp/websocket-server.pid
    fi
    
    print_success "Services stopped"
    exit 0
}

# 显示状态信息
show_status() {
    print_status "Service Information:"
    echo "  WebSocket Server: ws://localhost:8080/audio"
    echo "  FreeSWITCH Event Socket: localhost:8021"
    echo "  Log files: /tmp/freeswitch-audio-logs/"
    echo ""
    print_status "To test the WebSocket server:"
    echo "  curl -i -N -H \"Connection: Upgrade\" -H \"Upgrade: websocket\" -H \"Sec-WebSocket-Key: test\" -H \"Sec-WebSocket-Version: 13\" http://localhost:8080/audio"
}

# 主函数
main() {
    print_status "FreeSWITCH Audio Monitor - Quick Start"
    echo "======================================"
    
    check_dependencies
    setup_environment
    test_configuration
    start_websocket_server
    show_status
    start_audio_monitor
}

# 检查命令行参数
case "${1:-}" in
    "test")
        print_status "Running tests only..."
        check_dependencies
        setup_environment
        test_configuration
        print_success "All tests passed!"
        ;;
    "ws-only")
        print_status "Starting WebSocket server only..."
        check_dependencies
        setup_environment
        start_websocket_server
        show_status
        print_status "WebSocket server is running. Press Ctrl+C to stop."
        wait
        ;;
    *)
        main
        ;;
esac