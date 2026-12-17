#!/usr/bin/env python3
"""EP001 配音批量生成脚本(mimo-v2.5-tts-voiceclone)。

用法:
  export MIFY_API_KEY="sk-..."        # 网关 token
  python3 ep001_generate.py           # 生成 44 段到 ./EP001_MiMo_WAV_44/

依赖:仅 Python3 标准库。
说明:5 个角色音色由各自的参考音频(data URL)锁定;每段的 emotion/speed/pause
作为表演指令传给 user 消息,assistant 消息为待朗读正文(一字不改)。
"""
import json, base64, urllib.request, wave, io, os, sys, time

KEY = os.environ.get("MIFY_API_KEY") or sys.exit("请设置环境变量 MIFY_API_KEY")
BASE = os.environ.get("MIFY_BASE_URL", "http://model.mify.ai.srv") + "/v1/chat/completions"
TASK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "task_list_EP001.json")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "EP001_MiMo_WAV_44")
# 5 个角色的参考音色 WAV(自行生成后放 refs/ 目录,文件名如下)
REFS = {
    "NARRATOR":   "refs/NARRATOR.wav",
    "CHENMO":     "refs/CHENMO.wav",
    "AI_ZERO":    "refs/AI_ZERO.wav",
    "DAUGHTER":   "refs/DAUGHTER.wav",
    "RESEARCHER": "refs/RESEARCHER.wav",
}

def load_refs():
    out = {}
    for k, p in REFS.items():
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), p)
        out[k] = "data:audio/wav;base64," + base64.b64encode(open(p, "rb").read()).decode()
    return out

def synth(ref_url, user_msg, text, timeout=120):
    body = {"model": "xiaomi/mimo-v2.5-tts-voiceclone",
            "audio": {"voice": ref_url},
            "messages": [{"role": "user", "content": user_msg},
                         {"role": "assistant", "content": text}]}
    req = urllib.request.Request(BASE, data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return base64.b64decode(d['choices'][0]['message']['audio']['data'])

def validate(raw, text):
    """校验:RIFF/WAVE 头、非空、时长合理。返回 (ok, dur, err)"""
    if len(raw) < 44 or raw[:4] != b'RIFF' or raw[8:12] != b'WAVE':
        return False, 0, "not a RIFF/WAVE file"
    try:
        w = wave.open(io.BytesIO(raw))
        dur = w.getnframes() / w.getframerate()
        w.close()
    except Exception as e:
        return False, 0, f"wave open failed: {e}"
    if dur < 0.3:
        return False, dur, f"too short ({dur:.2f}s)"
    nchars = len([c for c in text if c.strip()])
    if dur > 0.9 * nchars + 4:
        return False, dur, f"suspiciously long ({dur:.1f}s for {nchars} chars)"
    return True, dur, ""

def pad_trailing_silence(raw, target_s=1.0):
    """把结尾静默补到约 target_s(SH028 末句后留约 1 秒静默)"""
    w = wave.open(io.BytesIO(raw))
    sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
    frames = w.readframes(w.getnframes()); w.close()
    x = bytearray(frames)
    if sw == 2 and ch == 1:
        import array
        a = array.array('h'); a.frombytes(frames)
        i = len(a)
        while i > 0 and abs(a[i-1]) < 300: i -= 1
        trail = (len(a) - i) / sr
        need = target_s - trail
        if need > 0.05:
            x += b'\x00\x00' * int(need * sr)
    buf = io.BytesIO()
    ww = wave.open(buf, 'wb')
    ww.setnchannels(ch); ww.setsampwidth(sw); ww.setframerate(sr)
    ww.writeframes(bytes(x)); ww.close()
    return buf.getvalue()

def main():
    os.makedirs(OUT, exist_ok=True)
    task = json.load(open(TASK, encoding="utf-8"))
    clips = task["clips"]
    refs = load_refs()
    results = []
    for i, c in enumerate(clips):
        name = c["audio_filename"]
        char = c["character_id"]
        text = c["text"]
        user_msg = f"用{c['emotion']}的情绪朗读,语速{c['speed']},{c['pause']}。"
        path = os.path.join(OUT, name)
        ok = False; dur = 0; err = ""
        for attempt in (1, 2):
            try:
                raw = synth(refs[char], user_msg, text)
                ok, dur, err = validate(raw, text)
                if ok:
                    if c["shot_id"] == "SH028":
                        raw = pad_trailing_silence(raw, 1.0)
                    open(path, "wb").write(raw)
                    break
                else:
                    err = f"attempt{attempt}: {err}"
            except Exception as e:
                err = f"attempt{attempt}: {type(e).__name__}: {e}"
            if attempt == 1:
                time.sleep(2)
        results.append({"name": name, "char": char, "ok": ok, "dur": round(dur, 2), "err": err,
                        "size": os.path.getsize(path) if ok and os.path.exists(path) else 0})
        print(f"[{i+1:2d}/{len(clips)}] {name:32s} {'OK ' if ok else 'FAIL'} dur={dur:5.2f}s "
              f"size={results[-1]['size']:7d} {err}", flush=True)
    json.dump(results, open(os.path.join(OUT, "..", "ep001_results.json"), "w"), ensure_ascii=False, indent=1)
    ok_n = sum(1 for r in results if r["ok"])
    print(f"\nDONE: {ok_n}/{len(clips)} succeeded")
    for r in results:
        if not r["ok"]:
            print(f"  FAIL {r['name']}: {r['err']}")

if __name__ == "__main__":
    main()
