"""_gen_douyin_video v2 控制流单测 (图片类视觉改造, 技术方案 V2)。

v2 实现: 逐句 mflux 文生图 + Ken Burns 运镜拼接 (失败 raise, 不跳过不降级)。
mock 面: _gen_sd_mflux (出图) 与 _concat_slides_kenburns (拼接),
不打真实 mflux/ffmpeg; _sd_cache_dir 重定向到 tmp_path, 不污染真实 .cache。

用例契约: ai-work/douyin-video/v2/design/接口设计说明_V2.md §四 (6 用例)。
"""
import os

import pytest

import modules.viz_animation as va
from modules.viz_animation import VizAnimationGenerator

IMG_SIZE = 2048  # > 1024B: 缓存命中与产物校验的有效阈值


def _forbid_popen(*a, **k):
    raise AssertionError("v2 实现不得触达真实子进程 (mflux/ffmpeg 均被 mock)")


@pytest.fixture
def douyin_viz(monkeypatch, tmp_path):
    config = {
        "visualization": {"mode": "douyin", "width": 1080, "fps": 30},
        "video": {"height": 1920},
    }
    viz = VizAnimationGenerator(config)
    viz.width = 1080    # animation_only: pipeline 会覆盖为全屏
    viz.height = 1920
    # 缓存目录重定向到 tmp, 不污染真实 .cache/sd/
    monkeypatch.setattr(viz, "_sd_cache_dir", lambda m: str(tmp_path),
                        raising=False)
    monkeypatch.setattr(va.time, "sleep", lambda s: None)   # 跳过重试退避等待
    monkeypatch.setattr(va.subprocess, "Popen", _forbid_popen)
    return viz


def _fake_mflux_ok(monkeypatch, viz, calls):
    """出图成功: 记录 (text, prompt), 写 >1024B 假图"""
    def fake(text, output, label="", prompt=""):
        calls.append((text, prompt))
        with open(output, "wb") as f:
            f.write(b"x" * IMG_SIZE)
        return True
    monkeypatch.setattr(viz, "_gen_sd_mflux", fake)


def _fake_concat_ok(monkeypatch, viz, calls):
    """拼接成功: 记录 img_files 三元组列表, 写 >1024B 假产物"""
    def fake(img_files, output_path):
        calls.append(list(img_files))
        with open(output_path, "wb") as f:
            f.write(b"y" * IMG_SIZE)
        return output_path
    monkeypatch.setattr(viz, "_concat_slides_kenburns", fake)


def test_gen_douyin_video_hook_plus_sentences(monkeypatch, tmp_path, douyin_viz):
    """标题非空 + 3 非空句 → 出图 4 次 (hook 1 + 句 3), 拼接 1 次, 返回绝对路径。"""
    viz = douyin_viz
    mflux_calls, concat_calls = [], []
    _fake_mflux_ok(monkeypatch, viz, mflux_calls)
    _fake_concat_ok(monkeypatch, viz, concat_calls)

    out = str(tmp_path / "out.mp4")
    timestamps = [{"start": 0, "end": 3, "text": "第一句"},
                  {"start": 3, "end": 6, "text": "第二句"},
                  {"start": 6, "end": 9, "text": "第三句"}]
    result = viz._gen_douyin_video(
        "标题", [{"text": "第一句"}], 9.0, out, timestamps)

    assert result == os.path.abspath(out), f"返回 {result!r}"
    assert len(mflux_calls) == 4, f"出图应 4 次 (hook+3 句), 实际 {len(mflux_calls)}"
    assert mflux_calls[0][0] == "标题"                       # 首张 = hook
    assert [c[0] for c in mflux_calls[1:]] == ["第一句", "第二句", "第三句"]
    # prompt 契约 (D3): 句子原文开头 + 竖屏构图后缀
    for text, prompt in mflux_calls:
        assert prompt.startswith(text), f"prompt 未以原文开头: {prompt[:30]}"
        assert "9:16" in prompt
    # 拼接 1 次, 4 个 (img, start, end) 三元组
    assert len(concat_calls) == 1
    assert len(concat_calls[0]) == 4
    for item in concat_calls[0]:
        assert len(item) == 3 and os.path.isfile(item[0])


def test_gen_douyin_video_empty_title_no_hook(monkeypatch, tmp_path, douyin_viz):
    """标题为空 → 不出 hook 图, 出图次数 = 非空句数。"""
    viz = douyin_viz
    mflux_calls, concat_calls = [], []
    _fake_mflux_ok(monkeypatch, viz, mflux_calls)
    _fake_concat_ok(monkeypatch, viz, concat_calls)

    out = str(tmp_path / "out.mp4")
    result = viz._gen_douyin_video(
        "", [{"text": "A"}], 6.0, out,
        [{"start": 0, "end": 6, "text": "A"}])

    assert result == os.path.abspath(out)
    assert len(mflux_calls) == 1, f"无 hook 应仅 1 次出图, 实际 {len(mflux_calls)}"
    assert mflux_calls[0][0] == "A"


def test_gen_douyin_video_image_failure_retries_then_raises(monkeypatch, tmp_path, douyin_viz):
    """出图恒失败 → 同句重试 3 次后 raise (不跳过不降级)。"""
    viz = douyin_viz
    mflux_calls = []

    def fake_fail(text, output, label="", prompt=""):
        mflux_calls.append(text)
        return False
    monkeypatch.setattr(viz, "_gen_sd_mflux", fake_fail)

    out = str(tmp_path / "out.mp4")
    with pytest.raises(RuntimeError):
        viz._gen_douyin_video(
            "", [{"text": "A"}], 6.0, out,
            [{"start": 0, "end": 6, "text": "A"}])
    assert mflux_calls == ["A", "A", "A"], f"应重试 3 次, 实际 {mflux_calls}"


def test_gen_douyin_video_empty_text_skipped(monkeypatch, tmp_path, douyin_viz):
    """空白/空文本段跳过 → 出图 = hook + 非空句。"""
    viz = douyin_viz
    mflux_calls, concat_calls = [], []
    _fake_mflux_ok(monkeypatch, viz, mflux_calls)
    _fake_concat_ok(monkeypatch, viz, concat_calls)

    out = str(tmp_path / "out.mp4")
    timestamps = [{"start": 0, "end": 2, "text": "   "},   # 空白 → 跳过
                  {"start": 2, "end": 4, "text": "A"},
                  {"start": 4, "end": 6, "text": ""},       # 空 → 跳过
                  {"start": 6, "end": 8, "text": "B"}]
    result = viz._gen_douyin_video("T", [], 8.0, out, timestamps)

    assert result == os.path.abspath(out)
    assert [c[0] for c in mflux_calls] == ["T", "A", "B"], \
        f"应 hook+2 句, 实际 {[c[0] for c in mflux_calls]}"


def test_gen_douyin_video_concat_failure_raises(monkeypatch, tmp_path, douyin_viz):
    """拼接失败 (产物未写出) → raise, 绝不返回假成功路径。"""
    viz = douyin_viz
    mflux_calls = []
    _fake_mflux_ok(monkeypatch, viz, mflux_calls)

    def fake_concat_fail(img_files, output_path):
        return ""   # 拼接失败, 不写产物
    monkeypatch.setattr(viz, "_concat_slides_kenburns", fake_concat_fail)

    out = str(tmp_path / "out.mp4")
    with pytest.raises(RuntimeError):
        viz._gen_douyin_video(
            "T", [], 6.0, out,
            [{"start": 0, "end": 6, "text": "A"}])


def test_gen_douyin_video_empty_timestamps_single_image(monkeypatch, tmp_path, douyin_viz):
    """timestamps=None → 不崩溃, 至少 1 次出图 (hook), 整段单图路径。"""
    viz = douyin_viz
    mflux_calls, concat_calls = [], []
    _fake_mflux_ok(monkeypatch, viz, mflux_calls)
    _fake_concat_ok(monkeypatch, viz, concat_calls)

    out = str(tmp_path / "out.mp4")
    result = viz._gen_douyin_video("T", [], 6.0, out, None)

    assert result == os.path.abspath(out)
    assert len(mflux_calls) >= 1, "至少 hook 一次出图"
    assert mflux_calls[0][0] == "T"


def test_gen_douyin_video_kb_cache_path_copied_to_output(monkeypatch, tmp_path, douyin_viz):
    """回归 (e2e 实bug): Ken Burns 产物在缓存路径 (≠ output_path)
    → 必须拷贝到 output_path 并返回 output_path 绝对路径。"""
    viz = douyin_viz
    mflux_calls = []
    _fake_mflux_ok(monkeypatch, viz, mflux_calls)
    cache_dir = tmp_path / "kb_cache"
    cache_dir.mkdir()

    def fake_concat_cache(img_files, output_path):
        cached = str(cache_dir / "kb_concat_x.mp4")
        with open(cached, "wb") as f:
            f.write(b"z" * IMG_SIZE)
        return cached   # 产物在缓存路径, 不写 output_path
    monkeypatch.setattr(viz, "_concat_slides_kenburns", fake_concat_cache)

    out = str(tmp_path / "out.mp4")
    result = viz._gen_douyin_video(
        "T", [], 6.0, out,
        [{"start": 0, "end": 6, "text": "A"}])

    assert result == os.path.abspath(out), f"应返回 output_path 绝对路径, 实际 {result!r}"
    assert os.path.isfile(out) and os.path.getsize(out) > 1024, "产物未拷贝到 output_path"

def test_generate_douyin_no_cover_frame(monkeypatch, tmp_path, douyin_viz):
    """验收调整: douyin 模式无时间封面, 第一帧直接是内容; _cover_video 恒 None。
    _make_cover_frame/_make_cover_video 被触达即断言失败。"""
    viz = douyin_viz

    def _boom(*a, **k):
        raise AssertionError("douyin 模式不应生成封面")
    monkeypatch.setattr(viz, "_make_cover_frame", _boom)
    monkeypatch.setattr(viz, "_make_cover_video", _boom)

    def fake_gen(title, segments, duration, output_path, timestamps):
        with open(output_path, "wb") as f:
            f.write(b"y" * IMG_SIZE)
        return output_path
    monkeypatch.setattr(viz, "_gen_douyin_video", fake_gen)

    out = str(tmp_path / "out.mp4")
    result = viz.generate("标题", [{"text": "A"}], 6.0, out,
                          [{"start": 0, "end": 6, "text": "A"}])
    assert result == out
    assert viz._cover_video is None, "douyin 模式 _cover_video 应为 None"
