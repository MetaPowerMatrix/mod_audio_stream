#include "audio_player.h"
#include "mod_audio_stream.h"
#include <switch.h>
#include <fstream>
#include <algorithm>
#include <cmath>

AudioPlayer::AudioPlayer(switch_core_session_t* session)
    : m_session(session)
    , m_running(false)
    , m_playing(false)
    , m_vadState(nullptr)
    , m_vadEnabled(true)
    , m_vadThreshold(0.01f)
    , m_minSilenceDuration(300)
    , m_currentSilenceDuration(0)
{
    if (session) {
        m_sessionId = switch_core_session_get_uuid(session);
    }
    
    // 初始化VAD (使用24kHz采样率，20ms帧)
    // 24kHz * 0.02s = 480 samples per frame
    m_vadState = speex_preprocess_state_init(480, 24000);
    if (m_vadState) {
        int vad_enabled = 1;
        int denoise_enabled = 0;
        int agc_enabled = 0;
        
        speex_preprocess_ctl(m_vadState, SPEEX_PREPROCESS_SET_VAD, &vad_enabled);
        speex_preprocess_ctl(m_vadState, SPEEX_PREPROCESS_SET_DENOISE, &denoise_enabled);
        speex_preprocess_ctl(m_vadState, SPEEX_PREPROCESS_SET_AGC, &agc_enabled);
        
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                         "AudioPlayer(%s): VAD initialized\n", m_sessionId.c_str());
    }
}

AudioPlayer::~AudioPlayer()
{
    stop();
    
    if (m_vadState) {
        speex_preprocess_state_destroy(m_vadState);
        m_vadState = nullptr;
    }
    
    cleanupTempFiles();
}

bool AudioPlayer::start()
{
    if (m_running.load()) {
        return true;
    }
    
    try {
        m_running = true;
        m_playbackThread = std::thread(&AudioPlayer::playbackWorker, this);
        
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                         "AudioPlayer(%s): Started playback thread\n", m_sessionId.c_str());
        return true;
    } catch (const std::exception& e) {
        m_running = false;
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_ERROR,
                         "AudioPlayer(%s): Failed to start playback thread: %s\n", 
                         m_sessionId.c_str(), e.what());
        return false;
    }
}

void AudioPlayer::stop()
{
    if (!m_running.load()) {
        return;
    }
    
    m_running = false;
    m_queueCondition.notify_all();
    
    if (m_playbackThread.joinable()) {
        m_playbackThread.join();
    }
    
    // 清空队列
    std::lock_guard<std::mutex> lock(m_queueMutex);
    while (!m_audioQueue.empty()) {
        m_audioQueue.pop();
    }
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): Stopped\n", m_sessionId.c_str());
}

void AudioPlayer::enqueueAudio(const AudioData& audioData)
{
    if (!m_running.load()) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_WARNING,
                         "AudioPlayer(%s): Cannot enqueue audio, player not running\n", 
                         m_sessionId.c_str());
        return;
    }
    
    std::lock_guard<std::mutex> lock(m_queueMutex);
    m_audioQueue.push(audioData);
    m_queueCondition.notify_one();
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                     "AudioPlayer(%s): Enqueued audio, queue size: %zu\n", 
                     m_sessionId.c_str(), m_audioQueue.size());
}

void AudioPlayer::setVADEnabled(bool enabled)
{
    m_vadEnabled = enabled;
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): VAD %s\n", 
                     m_sessionId.c_str(), enabled ? "enabled" : "disabled");
}

void AudioPlayer::setVADThreshold(float threshold)
{
    m_vadThreshold = threshold;
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): VAD threshold set to %.3f\n", 
                     m_sessionId.c_str(), threshold);
}

void AudioPlayer::setMinSilenceDuration(int ms)
{
    m_minSilenceDuration = ms;
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): Min silence duration set to %dms\n", 
                     m_sessionId.c_str(), ms);
}

size_t AudioPlayer::getQueueSize() const
{
    std::lock_guard<std::mutex> lock(m_queueMutex);
    return m_audioQueue.size();
}

bool AudioPlayer::isPlaying() const
{
    return m_playing.load();
}

bool AudioPlayer::detectVoiceActivity(const std::vector<uint8_t>& audioData, int sampleRate)
{
    if (!m_vadEnabled || !m_vadState || audioData.empty()) {
        return true; // 如果VAD未启用，默认认为有语音
    }
    
    // 将数据转换为16位整数
    const int16_t* samples = reinterpret_cast<const int16_t*>(audioData.data());
    size_t sampleCount = audioData.size() / sizeof(int16_t);
    
    if (sampleCount == 0) {
        return false;
    }
    
    // 计算音频能量
    float energy = calculateAudioEnergy(samples, sampleCount);
    
    // 简单的能量阈值检测
    bool hasVoice = energy > m_vadThreshold;
    
    // 如果有VAD状态，也使用Speex VAD
    if (sampleRate == 24000 && sampleCount >= 480) {
        // 处理20ms帧 (480 samples at 24kHz)
        std::vector<int16_t> frame(samples, samples + std::min(size_t(480), sampleCount));
        int speexVadResult = speex_preprocess_run(m_vadState, frame.data());
        
        // 结合能量检测和Speex VAD结果
        hasVoice = hasVoice || (speexVadResult == 1);
    } else if (sampleRate == 16000 && sampleCount >= 320) {
        // 兼容16kHz采样率 (320 samples at 16kHz)
        std::vector<int16_t> frame(samples, samples + std::min(size_t(320), sampleCount));
        // 对于16kHz，需要重新初始化VAD或使用不同的VAD实例
        // 这里暂时跳过Speex VAD，仅使用能量检测
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                         "AudioPlayer(%s): Using energy-only VAD for 16kHz audio\n",
                         m_sessionId.c_str());
    }
    
    // 更新静音持续时间
    if (!hasVoice) {
        m_currentSilenceDuration += 20; // 假设每帧20ms
    } else {
        m_currentSilenceDuration = 0;
    }
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                     "AudioPlayer(%s): VAD result: %s, energy: %.6f, silence: %dms\n",
                     m_sessionId.c_str(), hasVoice ? "voice" : "silence", 
                     energy, m_currentSilenceDuration);
    
    return hasVoice;
}

void AudioPlayer::playbackWorker()
{
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): Playback worker started\n", m_sessionId.c_str());
    
    while (m_running.load()) {
        std::unique_lock<std::mutex> lock(m_queueMutex);
        
        // 等待队列中有数据或者收到停止信号
        m_queueCondition.wait(lock, [this] {
            return !m_audioQueue.empty() || !m_running.load();
        });
        
        if (!m_running.load()) {
            break;
        }
        
        if (m_audioQueue.empty()) {
            continue;
        }
        
        // 获取队列中的音频数据
        AudioData audioData = m_audioQueue.front();
        m_audioQueue.pop();
        lock.unlock();
        
        // 执行VAD检测
        bool hasVoice = true;
        if (!audioData.rawData.empty()) {
            hasVoice = detectVoiceActivity(audioData.rawData, audioData.sampleRate);
        } else if (!audioData.filePath.empty()) {
            // 对于WAV文件，读取音频数据进行VAD检测
            if (audioData.audioDataType == "wav") {
                std::vector<int16_t> samples;
                int sampleRate = 0;
                if (readWavDataForVAD(audioData.filePath, samples, sampleRate)) {
                    // 将int16_t转换为uint8_t进行VAD检测
                    std::vector<uint8_t> rawData(samples.size() * sizeof(int16_t));
                    std::memcpy(rawData.data(), samples.data(), rawData.size());
                    hasVoice = detectVoiceActivity(rawData, sampleRate);
                    
                    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                                     "AudioPlayer(%s): VAD detection for WAV file: %s, hasVoice: %s\n",
                                     m_sessionId.c_str(), audioData.filePath.c_str(), 
                                     hasVoice ? "true" : "false");
                } else {
                    // 如果无法读取WAV文件进行VAD，默认播放
                    hasVoice = true;
                    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_WARNING,
                                     "AudioPlayer(%s): Failed to read WAV for VAD, playing anyway\n",
                                     m_sessionId.c_str());
                }
            } else {
                // 对于其他格式文件，直接播放
                hasVoice = true;
            }
        }
        
        // 如果检测到静音且超过最小静音持续时间，跳过播放
        if (!hasVoice && m_currentSilenceDuration >= m_minSilenceDuration) {
            switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                             "AudioPlayer(%s): Skipping silent audio (duration: %dms)\n",
                             m_sessionId.c_str(), m_currentSilenceDuration);
            continue;
        }
        
        // 播放音频
        m_playing = true;
        bool playResult = false;
        
        if (!audioData.filePath.empty()) {
            playResult = playAudioFile(audioData.filePath);
        } else if (!audioData.rawData.empty()) {
            playResult = playRawAudio(audioData.rawData, audioData.sampleRate);
        }
        
        m_playing = false;
        
        if (!playResult) {
            switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_ERROR,
                             "AudioPlayer(%s): Failed to play audio\n", m_sessionId.c_str());
        }
    }
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): Playback worker stopped\n", m_sessionId.c_str());
}

bool AudioPlayer::playAudioFile(const std::string& filePath)
{
    if (!m_session) {
        return false;
    }
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): Playing file: %s\n", 
                     m_sessionId.c_str(), filePath.c_str());
    
    switch_status_t status = switch_ivr_displace_session(m_session, filePath.c_str(), 0, "mr");
    
    if (status != SWITCH_STATUS_SUCCESS) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_ERROR,
                         "AudioPlayer(%s): Failed to play file %s, status: %d\n",
                         m_sessionId.c_str(), filePath.c_str(), status);
        return false;
    }
    
    return true;
}

bool AudioPlayer::playRawAudio(const std::vector<uint8_t>& audioData, int sampleRate)
{
    if (audioData.empty() || !m_session) {
        return false;
    }
    
    // 创建临时文件
    char tempFilePath[256];
    std::string fileExt = (sampleRate == 8000) ? ".r8" : 
                         (sampleRate == 16000) ? ".r16" : 
                         (sampleRate == 24000) ? ".r24" : 
                         (sampleRate == 32000) ? ".r32" : 
                         (sampleRate == 48000) ? ".r48" : 
                         (sampleRate == 64000) ? ".r64" : ".raw";
    
    switch_snprintf(tempFilePath, sizeof(tempFilePath), 
                   "%s%s%s_audio_%ld.tmp%s",
                   SWITCH_GLOBAL_dirs.temp_dir,
                   SWITCH_PATH_SEPARATOR,
                   m_sessionId.c_str(),
                   std::time(nullptr),
                   fileExt.c_str());
    
    // 写入音频数据到临时文件
    std::ofstream file(tempFilePath, std::ios::binary);
    if (!file.is_open()) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_ERROR,
                         "AudioPlayer(%s): Failed to create temp file: %s\n",
                         m_sessionId.c_str(), tempFilePath);
        return false;
    }
    
    file.write(reinterpret_cast<const char*>(audioData.data()), audioData.size());
    file.close();
    
    // 添加到临时文件列表，用于后续清理
    {
        std::lock_guard<std::mutex> lock(m_tempFilesMutex);
        m_tempFiles.push_back(tempFilePath);
    }
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_INFO,
                     "AudioPlayer(%s): Playing raw audio from temp file: %s\n",
                     m_sessionId.c_str(), tempFilePath);
    
    // 播放临时文件
    return playAudioFile(tempFilePath);
}

float AudioPlayer::calculateAudioEnergy(const int16_t* samples, size_t sampleCount)
{
    if (!samples || sampleCount == 0) {
        return 0.0f;
    }
    
    double energy = 0.0;
    for (size_t i = 0; i < sampleCount; ++i) {
        double sample = static_cast<double>(samples[i]) / 32768.0; // 归一化到[-1, 1]
        energy += sample * sample;
    }
    
    return static_cast<float>(energy / sampleCount);
}

void AudioPlayer::cleanupTempFiles()
{
    std::lock_guard<std::mutex> lock(m_tempFilesMutex);
    
    for (const std::string& filePath : m_tempFiles) {
        if (remove(filePath.c_str()) == 0) {
            switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                             "AudioPlayer(%s): Cleaned up temp file: %s\n",
                             m_sessionId.c_str(), filePath.c_str());
        } else {
            switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_WARNING,
                             "AudioPlayer(%s): Failed to cleanup temp file: %s\n",
                             m_sessionId.c_str(), filePath.c_str());
        }
    }
    
    m_tempFiles.clear();
}

bool AudioPlayer::readWavDataForVAD(const std::string& filePath, std::vector<int16_t>& audioSamples, int& sampleRate)
{
    std::ifstream file(filePath, std::ios::binary);
    if (!file.is_open()) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_ERROR,
                         "AudioPlayer(%s): Failed to open WAV file for VAD: %s\n",
                         m_sessionId.c_str(), filePath.c_str());
        return false;
    }
    
    // 读取WAV头信息
    struct WavHeader {
        char riff[4];           // "RIFF"
        uint32_t fileSize;
        char wave[4];           // "WAVE" 
        char fmt[4];            // "fmt "
        uint32_t fmtSize;
        uint16_t audioFormat;   // 1 = PCM
        uint16_t numChannels;
        uint32_t sampleRate;
        uint32_t byteRate;
        uint16_t blockAlign;
        uint16_t bitsPerSample;
        char data[4];           // "data"
        uint32_t dataSize;
    } header;
    
    file.read(reinterpret_cast<char*>(&header), sizeof(header));
    
    // 验证WAV文件格式
    if (std::strncmp(header.riff, "RIFF", 4) != 0 || 
        std::strncmp(header.wave, "WAVE", 4) != 0 ||
        std::strncmp(header.data, "data", 4) != 0) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_ERROR,
                         "AudioPlayer(%s): Invalid WAV file format: %s\n",
                         m_sessionId.c_str(), filePath.c_str());
        return false;
    }
    
    // 检查是否为16位PCM格式
    if (header.audioFormat != 1 || header.bitsPerSample != 16) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_WARNING,
                         "AudioPlayer(%s): WAV file not 16-bit PCM (format=%d, bits=%d): %s\n",
                         m_sessionId.c_str(), header.audioFormat, header.bitsPerSample, filePath.c_str());
        return false;
    }
    
    sampleRate = header.sampleRate;
    
    // 读取音频数据（只读取前几秒用于VAD检测，避免内存占用过大）
    uint32_t maxSamples = sampleRate * 2; // 最多读取2秒
    uint32_t samplesToRead = std::min(header.dataSize / sizeof(int16_t), maxSamples);
    
    audioSamples.resize(samplesToRead);
    file.read(reinterpret_cast<char*>(audioSamples.data()), samplesToRead * sizeof(int16_t));
    
    if (file.gcount() != static_cast<std::streamsize>(samplesToRead * sizeof(int16_t))) {
        switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_WARNING,
                         "AudioPlayer(%s): Incomplete WAV data read for VAD: %s\n",
                         m_sessionId.c_str(), filePath.c_str());
    }
    
    switch_log_printf(SWITCH_CHANNEL_SESSION_LOG(m_session), SWITCH_LOG_DEBUG,
                     "AudioPlayer(%s): Read WAV for VAD - rate: %dHz, channels: %d, samples: %zu\n",
                     m_sessionId.c_str(), sampleRate, header.numChannels, audioSamples.size());
    
    return true;
}