"""시뮬레이션 영상에 한국어 음성 나레이션을 입힌다 (인터넷 연결된 개인 PC에서 실행).

준비:  pip install edge-tts      (ffmpeg 필요: https://ffmpeg.org 또는 winget install ffmpeg)
실행:  python media/add_narration.py                 # 기본 음성: ko-KR-InJoonNeural (남성)
       python media/add_narration.py --voice ko-KR-SunHiNeural   # 여성 음성
       python media/add_narration.py --mic my_voice.m4a          # 직접 녹음한 음성 파일을 그대로 입힐 때

동작:  narration.py 의 장면별 문장을 TTS 로 합성 -> 자막 시작 시각에 배치
       (문장이 자막 구간보다 길면 atempo 로 최대 1.35배까지 빠르게) -> 영상과 합쳐
       media/edu_die_bonder_v2_simulation_narrated.mp4 생성
"""
import argparse
import asyncio
import subprocess
import tempfile
from pathlib import Path

from narration import SCENES

HERE = Path(__file__).resolve().parent
VIDEO = HERE / "edu_die_bonder_v2_simulation.mp4"
OUT = HERE / "edu_die_bonder_v2_simulation_narrated.mp4"


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return float(r.stdout.strip())


def timeline():
    t, items = 0.0, []
    for _, dur, lines in SCENES:
        lens = [len(s) for s in lines]
        tot = sum(lens)
        acc = 0
        for s, n in zip(lines, lens):
            start = t + dur * acc / tot
            slot = dur * n / tot
            items.append((start, slot, s))
            acc += n
        t += dur
    return items


async def synth(items, voice, tmp):
    import edge_tts
    files = []
    for k, (start, slot, text) in enumerate(items):
        raw = tmp / f"l{k:02d}.mp3"
        await edge_tts.Communicate(text, voice, rate="+8%").save(str(raw))
        d = duration(raw)
        fit = tmp / f"f{k:02d}.wav"
        tempo = min(max(d / (slot - 0.25), 1.0), 1.35)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-filter:a", f"atempo={tempo:.3f}", str(fit)], check=True)
        if d / tempo > slot:
            print(f"  [주의] {k}번 문장이 구간보다 {d / tempo - slot:.1f}s 깁니다: {text[:20]}...")
        files.append((start, fit))
        print(f"  {k + 1}/{len(items)} {text[:30]}...")
    return files


def mux(files, out):
    args = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO)]
    filt = []
    for i, (start, f) in enumerate(files):
        args += ["-i", str(f)]
        ms = int(start * 1000) + 150
        filt.append(f"[{i + 1}:a]adelay={ms}|{ms}[a{i}]")
    filt.append("".join(f"[a{i}]" for i in range(len(files))) + f"amix=inputs={len(files)}:normalize=0[aout]")
    args += ["-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)]
    subprocess.run(args, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="ko-KR-InJoonNeural")
    ap.add_argument("--mic", help="직접 녹음한 나레이션 오디오 파일 (영상 시작부터 재생)")
    a = ap.parse_args()
    if a.mic:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO), "-i", a.mic, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-shortest", str(OUT)], check=True)
    else:
        with tempfile.TemporaryDirectory() as d:
            files = asyncio.run(synth(timeline(), a.voice, Path(d)))
            mux(files, OUT)
    print("완료:", OUT)


if __name__ == "__main__":
    main()
