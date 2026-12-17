# mimo_tts

小米 MiMo 2.5 TTS(mimo-v2.5-tts / voicedesign / voiceclone)批量配音实践 —— 《零号边境 EP001:2026年AGI元年》44 段完整配音成品与生成脚本。

## 内容

| 文件 | 说明 |
|---|---|
| `EP001_MiMo_WAV_44.zip` | **成品**:44 段 WAV 平铺(24kHz/16bit/单声道),文件名与任务清单一一对应 |
| `task_list_EP001.json` | 配音任务清单:44 条 clips(SH001–SH028),含角色、情绪、语速、停顿、正文 |
| `ep001_generate.py` | 批量生成脚本(Python3 标准库,无第三方依赖) |

## 成品概况

- 成功 44/44,零失败;角色分布:旁白 28、陈默 7、AI 零 6、女儿 2、研究员 1
- 5 个角色各锁定一个固定音色(全程不换声):
  - NARRATOR 成熟沉稳男声(基频 ~84Hz)
  - CHENMO 自然克制生活化男声(~109Hz)
  - AI_ZERO 清晰柔和冷静女声(~155Hz)
  - DAUGHTER 自然好奇女孩声(~205Hz)
  - RESEARCHER 清亮审慎男声(~118Hz)
- SH028 三段按规格尾部保留约 1 秒静默;`_01`/`_02` 对白各自独立未合并

## 生成原理

模型走网关 `/v1/chat/completions` 协议:

- `messages` 仅允许 `user` + `assistant` 两条
- **user = 音色/表演指令**,**assistant = 待朗读正文**(不改写)
- 响应 `choices[0].message.audio.data` = base64 WAV(24kHz/16bit/mono)

音色控制:

1. 用 `xiaomi/mimo-v2.5-tts-voicedesign` 按文字描述生成 5 条参考音频
2. 用 `xiaomi/mimo-v2.5-tts-voiceclone` + `audio.voice`(data URL 格式
   `data:audio/wav;base64,...`)锁定参考音色批量合成
3. 每段的 emotion/speed/pause 作为该次调用的表演指令(语速指令实测生效)

## 复现

```bash
export MIFY_API_KEY="sk-..."     # 网关 token
# 可选:export MIFY_BASE_URL="http://..."(默认小米内网网关)
python3 ep001_generate.py        # 输出 ./EP001_MiMo_WAV_44/
```

`refs/` 目录需自备 5 个角色参考音频(voicedesign 生成或其他来源)。

## 校验方法

- 格式:RIFF/WAVE 头、可解码、非空、时长合理性
- 音色一致性:LTAS(长时平均频谱 0–4kHz 余弦距离)+ 自相关基频
  - 同角色跨段 LTAS 0.85–0.98;跨角色 0.3–0.8
