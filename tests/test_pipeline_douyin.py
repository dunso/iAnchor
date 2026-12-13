"""pipeline.run() 抖音分支单测 (T6 新增逻辑)。

嵌入在 run() 里的字幕解耦 / BGM 混音 / 时长裁剪, 用 monkeypatch 隔离重依赖
(LLM/TTS/viz/avatar/compose), 不重构生产代码。BGM 混音与裁剪用 ffmpeg 真跑。
"""
import os
import subprocess

import pytest

from pipeline import DigitalHumanPipeline


def _make_video(path, dur=10):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=blue:s=160x284:d={dur}",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}",
         "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path)],
        capture_output=True, text=True, check=True)


def _make_bgm(path, dur=15):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=880:duration={dur}",
         "-c:a", "libmp3lame", str(path)],
        capture_output=True, check=True)


def _probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True)
    return float(r.stdout.strip())


def _setup(monkeypatch, tmp_path, timestamps=None):
    """构造 pipeline + monkeypatch 重依赖步骤, 返回 (pipe, calls)。

    timestamps 可注入 (默认用合法分句边界), 便于测试裁剪边界分支。
    """
    config = {
        "paths": {"output_dir": str(tmp_path)},
        "visualization": {"mode": "douyin", "width": 1080, "fps": 30},
        "video": {"height": 1920, "audio_codec": "aac", "audio_bitrate": "192k"},
        "tts": {}, "llm": {}, "avatar": {}, "subtitle": {},
        "douyin": {"bgm_volume": 0.2},
        "pipeline": {},
    }
    pipe = DigitalHumanPipeline(config)
    calls = {"viz": 0, "avatar": 0, "subtitle": 0, "compose": 0}

    monkeypatch.setattr(pipe, "check_prerequisites", lambda: {})
    monkeypatch.setattr(
        pipe, "_step_llm",
        lambda *a, **k: {"title": "T", "script": "S", "segments": [{"text": "A"}]})
    if timestamps is None:
        timestamps = [{"start": 0, "end": 5, "text": "A"},
                       {"start": 5, "end": 10, "text": "B"}]
    audio_result = {
        "duration": 10.0,
        "timestamps": timestamps,
        "audio_path": str(tmp_path / "a.wav"),
        "sub_segments": [{"text": "A"}, {"text": "B"}],
    }
    monkeypatch.setattr(pipe, "_step_tts_segments", lambda *a, **k: audio_result)
    monkeypatch.setattr(pipe, "_step_tts", lambda *a, **k: audio_result)

    def fake_viz(*a, **k):
        calls["viz"] += 1
        return str(tmp_path / "viz.mp4")

    def fake_avatar(*a, **k):
        calls["avatar"] += 1
        return ""

    def fake_subtitle(*a, **k):
        calls["subtitle"] += 1
        return {"srt": "x.srt", "clip": ""}

    def fake_compose(viz_path, avatar_path, srt_result, audio_path, duration):
        calls["compose"] += 1
        _make_video(pipe.final_path, 10)   # 真 mp4 供 BGM/裁剪真跑
        return str(pipe.final_path)

    monkeypatch.setattr(pipe, "_step_viz", fake_viz)
    monkeypatch.setattr(pipe, "_step_avatar_segments", fake_avatar)
    monkeypatch.setattr(pipe, "_step_subtitle", fake_subtitle)
    monkeypatch.setattr(pipe, "_step_compose", fake_compose)
    return pipe, calls


def test_run_animation_only_skips_avatar(monkeypatch, tmp_path):
    pipe, calls = _setup(monkeypatch, tmp_path)
    pipe.run(image_path="", stock_text="S", animation_only=True)
    assert calls["viz"] == 1
    assert calls["avatar"] == 0, "animation_only 不应驱动数字人"


def test_run_with_subtitles_true_generates(monkeypatch, tmp_path):
    """with_subtitles=True 显式覆盖 animation_only → 生成字幕。"""
    pipe, calls = _setup(monkeypatch, tmp_path)
    pipe.run(image_path="", stock_text="S", animation_only=True,
             with_subtitles=True)
    assert calls["subtitle"] == 1, "with_subtitles=True 应生成字幕"


def test_run_with_subtitles_false_skips(monkeypatch, tmp_path):
    pipe, calls = _setup(monkeypatch, tmp_path)
    pipe.run(image_path="", stock_text="S", animation_only=False,
             with_subtitles=False)
    assert calls["subtitle"] == 0, "with_subtitles=False 应跳过字幕"


def test_run_with_subtitles_none_defaults_to_animation_only(monkeypatch, tmp_path):
    """with_subtitles=None 沿用现状: animation_only=True 时跳过字幕。"""
    pipe, calls = _setup(monkeypatch, tmp_path)
    pipe.run(image_path="", stock_text="S", animation_only=True,
             with_subtitles=None)
    assert calls["subtitle"] == 0, "None + animation_only 应沿用现状跳过字幕"


def test_run_bgm_and_trim(monkeypatch, tmp_path):
    """BGM 混音 + 时长裁剪真跑: 10s 成片 + 15s BGM + max_duration=6 → 裁到分句边界 5s。"""
    pipe, calls = _setup(monkeypatch, tmp_path)
    bgm = str(tmp_path / "bgm.mp3")
    _make_bgm(bgm, 15)
    pipe.run(image_path="", stock_text="S", animation_only=True,
             with_subtitles=False, bgm_path=bgm, max_duration=6.0)
    assert calls["compose"] == 1
    dur = _probe_dur(pipe.final_path)
    # timestamps 分句边界 [0-5,5-10], max_duration=6 → 最大 <=6 边界=5 → 裁到 ~5s
    assert 4.5 < dur < 6.0, f"裁剪后时长 {dur} 应落在分句边界 ~5s"


def test_run_trim_not_triggered_when_within_limit(monkeypatch, tmp_path):
    """max_duration 大于成片时长 → 不裁剪, 时长保持。"""
    pipe, calls = _setup(monkeypatch, tmp_path)
    pipe.run(image_path="", stock_text="S", animation_only=True,
             with_subtitles=False, max_duration=99.0)
    dur = _probe_dur(pipe.final_path)
    assert 9.0 < dur < 11.0, f"未超限不应裁剪, 时长 {dur} 应 ~10s"


def test_run_trim_bad_timestamp_falls_back_to_hard_cut(monkeypatch, tmp_path):
    """坏时间戳 end (非数值) → ValueError 被捕获 → 无可用分句边界 → 硬切到上限 (R12 边界分支)。"""
    pipe, calls = _setup(
        monkeypatch, tmp_path,
        timestamps=[{"start": 0, "end": "not a number", "text": "A"}])
    pipe.run(image_path="", stock_text="S", animation_only=True,
             with_subtitles=False, max_duration=6.0)
    dur = _probe_dur(pipe.final_path)
    # 无可用边界 → 硬切到上限 6s (原片 10s)
    assert 5.0 < dur < 7.0, f"硬切后时长 {dur} 应 ~6s"