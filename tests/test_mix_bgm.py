"""mix_bgm 单测 (T2 新增逻辑) — 用 ffmpeg 合成测试音 fixture, 真跑混音。"""
import os
import subprocess

import pytest

from modules.video_composer import VideoComposer


def _make_video(path, dur=10):
    """160x284 小尺寸 + 440Hz 音轨, 加快测试。"""
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=blue:s=160x284:d={dur}",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}",
         "-c:v", "libx264", "-c:a", "aac", "-shortest", path],
        capture_output=True, text=True, check=True)


def _make_bgm(path, dur=15):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=880:duration={dur}",
         "-c:a", "libmp3lame", path],
        capture_output=True, check=True)


def _probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True)
    return float(r.stdout.strip())


def test_mix_bgm_aligns_output_to_voice_duration(tmp_path):
    """BGM(15s) 混入 10s 成片 → 输出对齐配音 (~10s), 而非 BGM 长度。"""
    video = str(tmp_path / "v.mp4")
    bgm = str(tmp_path / "b.mp3")
    out = str(tmp_path / "o.mp4")
    _make_video(video, 10)
    _make_bgm(bgm, 15)
    composer = VideoComposer({"video": {"audio_codec": "aac", "audio_bitrate": "192k"}})
    result = composer.mix_bgm(video, bgm, out, bgm_volume=0.2)
    assert os.path.isfile(result)
    dur = _probe_dur(result)
    assert 9.0 < dur < 11.0, f"输出时长 {dur} 未对齐配音 ~10s"


def test_mix_bgm_creates_parent_dir(tmp_path):
    """输出目录不存在时自动创建。"""
    video = str(tmp_path / "v.mp4")
    bgm = str(tmp_path / "b.mp3")
    _make_video(video, 3)
    _make_bgm(bgm, 5)
    out = str(tmp_path / "nested" / "deep" / "o.mp4")
    composer = VideoComposer({"video": {}})
    result = composer.mix_bgm(video, bgm, out)
    assert os.path.isfile(result)


def test_mix_bgm_missing_bgm_raises(tmp_path):
    """BGM 文件缺失 → FileNotFoundError, 不静默降级 (CLAUDE.md)。"""
    video = str(tmp_path / "v.mp4")
    _make_video(video, 3)
    composer = VideoComposer({"video": {}})
    with pytest.raises(FileNotFoundError):
        composer.mix_bgm(video, str(tmp_path / "nope.mp3"), str(tmp_path / "o.mp4"))


def test_mix_bgm_missing_video_raises(tmp_path):
    """输入视频缺失 → FileNotFoundError。"""
    bgm = str(tmp_path / "b.mp3")
    _make_bgm(bgm, 5)
    composer = VideoComposer({"video": {}})
    with pytest.raises(FileNotFoundError):
        composer.mix_bgm(str(tmp_path / "nope.mp4"), bgm, str(tmp_path / "o.mp4"))


def test_mix_bgm_invalid_bgm_raises(tmp_path):
    """BGM 文件存在但损坏 → ffmpeg 解码失败 → CalledProcessError, 不静默跳过 (CLAUDE.md)。"""
    video = str(tmp_path / "v.mp4")
    _make_video(video, 3)
    bad_bgm = str(tmp_path / "bad.mp3")
    with open(bad_bgm, "wb") as f:
        f.write(b"this is not valid audio data at all")   # 存在但损坏
    composer = VideoComposer({"video": {}})
    with pytest.raises(subprocess.CalledProcessError):
        composer.mix_bgm(video, bad_bgm, str(tmp_path / "o.mp4"))