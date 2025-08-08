#ifndef AUDIO_PLAYER_H
#define AUDIO_PLAYER_H

#include <switch.h>
#include <speex/speex_preprocess.h>
#include <queue>
#include <thread>
#include <mutex>
#include <condition_variable>
#include <atomic>
#include <string>

struct AudioData {
    std::string filePath;
    std::string audioDataType;
    int sampleRate;
    std::vector<uint8_t> rawData;
    
    AudioData(const std::string& path, const std::string& type, int rate)
        : filePath(path), audioDataType(type), sampleRate(rate) {}
        
    AudioData(const std::vector<uint8_t>& data, const std::string& type, int rate)
        : rawData(data), audioDataType(type), sampleRate(rate) {}
};

class AudioPlayer {
public:
    AudioPlayer(switch_core_session_t* session);
    ~AudioPlayer();
    
    // 启动播放器
    bool start();
    
    // 停止播放器
    void stop();
    
    // 添加音频到播放队列
    void enqueueAudio(const AudioData& audioData);
    
    // 设置VAD参数
    void setVADEnabled(bool enabled);
    void setVADThreshold(float threshold);
    void setMinSilenceDuration(int ms);
    
    // 获取队列状态
    size_t getQueueSize() const;
    bool isPlaying() const;

private:
    // VAD检测函数
    bool detectVoiceActivity(const std::vector<uint8_t>& audioData, int sampleRate);
    
    // 音频播放工作线程
    void playbackWorker();
    
    // 播放单个音频文件
    bool playAudioFile(const std::string& filePath);
    
    // 播放原始音频数据
    bool playRawAudio(const std::vector<uint8_t>& audioData, int sampleRate);
    
    // 从WAV文件读取音频数据进行VAD检测
    bool readWavDataForVAD(const std::string& filePath, std::vector<int16_t>& audioSamples, int& sampleRate);
    
    // 计算音频能量
    float calculateAudioEnergy(const int16_t* samples, size_t sampleCount);
    
    // 清理临时文件
    void cleanupTempFiles();

private:
    switch_core_session_t* m_session;
    
    // 播放队列
    std::queue<AudioData> m_audioQueue;
    std::mutex m_queueMutex;
    std::condition_variable m_queueCondition;
    
    // 线程控制
    std::thread m_playbackThread;
    std::atomic<bool> m_running;
    std::atomic<bool> m_playing;
    
    // VAD相关
    SpeexPreprocessState* m_vadState;
    bool m_vadEnabled;
    float m_vadThreshold;
    int m_minSilenceDuration;
    int m_currentSilenceDuration;
    
    // 临时文件管理
    std::vector<std::string> m_tempFiles;
    std::mutex m_tempFilesMutex;
    
    // 会话ID用于日志
    std::string m_sessionId;
};

#endif // AUDIO_PLAYER_H