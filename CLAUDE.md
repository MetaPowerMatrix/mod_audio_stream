# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is `mod_audio_stream`, a FreeSWITCH module that streams L16 audio from a channel to a websocket endpoint with bidirectional support. The module can receive responses from ASR engines or other websocket services and supports audio playback.

## Build System and Commands

### Dependencies
The module requires these packages on Debian/Ubuntu:
- `libfreeswitch-dev`
- `libssl-dev` 
- `zlib1g-dev`
- `libevent-dev`
- `libspeexdsp-dev`

### Building from Source
```bash
# Initialize git submodules first
git submodule init
git submodule update

# Standard build process
mkdir build && cd build
cmake -DCMAKE_BUILD_TYPE=Release ..
make
sudo make install

# With TLS support
cmake -DCMAKE_BUILD_TYPE=Release -DUSE_TLS=ON ..
```

### Custom FreeSWITCH Installation Path
If FreeSWITCH is installed in a custom location (e.g., `/usr/local/freeswitch`):
```bash
export PKG_CONFIG_PATH=/usr/local/freeswitch/lib/pkgconfig
```

### Scripted Build
Use the provided script for automated installation:
```bash
sudo bash ./build-mod-audio-stream.sh
```

### Package Creation
Create a Debian package after building:
```bash
cpack -G DEB
```
Package will be placed in `_packages` folder.

## Architecture

### Core Components

- **mod_audio_stream.c/h**: Main FreeSWITCH module implementation with media bug callbacks
- **audio_streamer_glue.cpp/h**: C++ wrapper that integrates with the websocket client
- **base64.cpp/h**: Base64 encoding utilities for audio data
- **libs/libwsc/**: Custom RFC-6455 compliant websocket client library (git submodule)

### Key Classes and Structures

- `AudioStreamer`: Main C++ class handling websocket connections and audio streaming
- `private_data`: Per-session data structure containing resampler, buffers, and configuration
- Media bug callback system for real-time audio capture

### Audio Processing Flow

1. FreeSWITCH media bug captures audio frames (default 20ms chunks)
2. Audio is resampled if needed (supports 8kHz and 16kHz output)
3. Audio can be mono (caller only), mixed (both parties), or stereo (separate channels)
4. Data is sent to websocket in L16 format
5. Websocket responses can trigger audio playback events

### Configuration

Channel variables control module behavior:
- `STREAM_BUFFER_SIZE`: Audio chunk duration in milliseconds (default: 20ms)
- `STREAM_MESSAGE_DEFLATE`: Enable/disable compression
- `STREAM_HEART_BEAT`: Heartbeat interval in seconds
- `STREAM_SUPPRESS_LOG`: Suppress response logging
- `STREAM_EXTRA_HEADERS`: JSON object for additional HTTP headers
- `STREAM_TLS_*`: TLS configuration options

### API Commands

- `uuid_audio_stream <uuid> start <wss-url> <mix-type> <sampling-rate> [metadata]`
- `uuid_audio_stream <uuid> send_text <metadata>`
- `uuid_audio_stream <uuid> stop [metadata]`
- `uuid_audio_stream <uuid> pause/resume`

### Events Generated

- `mod_audio_stream::connect`: Websocket connection established
- `mod_audio_stream::disconnect`: Websocket disconnected
- `mod_audio_stream::error`: Connection or processing errors
- `mod_audio_stream::json`: Responses received from websocket
- `mod_audio_stream::play`: Audio playback events from websocket responses

## Development Notes

- The module uses libwsc instead of ixwebsocket for better performance
- Supports both base64 encoded and raw binary audio streaming
- TLS support is optional and controlled via cmake flag `-DUSE_TLS=ON`
- Automatic reconnection is not supported by libwsc
- Generated audio files for playback are stored in temp directory and cleaned up on session close

## Auto-Deploy System

This repository includes a complete auto-deploy system for production use:

### Event Socket Monitoring
- **freeswitch_audio_monitor.py**: Automatically monitors FreeSWITCH events and manages audio streams
- Supports both inbound and outbound call scenarios  
- Configurable triggers for outbound calls (answer vs bridge events)
- Optional delayed start for outbound audio streams
- Dual-leg monitoring for outbound scenarios

### WebSocket Audio Server
- **websocket_audio_server.py**: Processes audio data and returns intelligent responses
- Supports multiple audio processors (echo, TTS, custom)
- Handles audio format conversion and playback integration
- Configurable audio processing pipelines

### SystemD Integration
- Production-ready systemd services with automatic restart
- Proper dependency management and health checks
- Comprehensive logging and rotation
- Security hardening and resource limits

### Installation
```bash
sudo ./install.sh
```

### Key Configuration Options
- `enabled_directions`: Control inbound/outbound processing
- `start_trigger`: Configure when to start audio streams for outbound calls  
- `monitor_both_legs`: Enable dual-channel monitoring
- `start_delay`: Add delay before starting outbound audio streams