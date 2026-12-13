"""api_server GenerateRequest 单测 (T7 新增字段)。只加测试, 不改生产代码。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "apps", "ianchor-web", "server"))

import api_server  # noqa: E402  (导入即建 FastAPI app, 无副作用)

GR = api_server.GenerateRequest


def test_generate_request_new_fields_present_with_safe_defaults():
    fields = GR.model_fields
    assert "with_subtitles" in fields
    assert "bgm" in fields
    assert "max_duration" in fields
    assert fields["with_subtitles"].default is None
    assert fields["bgm"].default == ""
    assert fields["max_duration"].default == 0


def test_generate_request_existing_fields_intact():
    fields = GR.model_fields
    for f in ("topic", "extra", "script_text", "use_llm", "voice", "viz_mode",
              "sd_provider", "image_path", "animation_only"):
        assert f in fields, f"现有字段 {f} 丢失"
    assert fields["use_llm"].default is True
    assert fields["animation_only"].default is False


def test_generate_request_accepts_douyin_payload():
    req = GR(script_text="S", use_llm=False, viz_mode="douyin",
             animation_only=True, with_subtitles=True, bgm="track",
             max_duration=60)
    assert req.with_subtitles is True
    assert req.bgm == "track"
    assert req.max_duration == 60
    assert req.viz_mode == "douyin"
    assert req.animation_only is True


# --- BGM 解析 (嵌入 /api/generate 的 run() 线程, 用 TestClient + FakePipeline 隔离, 不重构生产代码) ---
import time  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def _poll_job_status(job_id, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = api_server.jobs.get(job_id)
        if job is not None and job["status"] != "running":
            return job["status"]
        time.sleep(0.05)
    job = api_server.jobs.get(job_id)
    return job["status"] if job else "unknown"


def _make_client(monkeypatch, tmp_path):
    """monkeypatch load_config + DigitalHumanPipeline, 返回 (client, run_calls, bgm_dir)。"""
    bgm_dir = tmp_path / "bgm"
    bgm_dir.mkdir(exist_ok=True)
    (bgm_dir / "track.mp3").write_bytes(b"")
    monkeypatch.setattr(api_server, "load_config", lambda: {
        "paths": {"output_dir": str(tmp_path)},
        "douyin": {"bgm_dir": str(bgm_dir)},
    })
    run_calls = []

    class FakePipeline:
        def __init__(self, config):
            self.config = config
            self.final_path = tmp_path / "final.mp4"

        def _step_llm(self, text, skip=False):
            return {"title": "T", "script": text, "segments": [{"text": "A"}]}

        def run(self, **kwargs):
            run_calls.append(kwargs)
            return str(self.final_path)

    monkeypatch.setattr(api_server, "DigitalHumanPipeline", FakePipeline)
    return TestClient(api_server.app), run_calls, bgm_dir


def test_bgm_resolution_track_name_resolves_to_path(monkeypatch, tmp_path):
    client, run_calls, bgm_dir = _make_client(monkeypatch, tmp_path)
    r = client.post("/api/generate", json={
        "script_text": "S", "use_llm": False, "viz_mode": "douyin",
        "animation_only": True, "bgm": "track",
    })
    job_id = r.json()["job_id"]
    status = _poll_job_status(job_id)
    assert status == "done", f"job status={status}"
    assert run_calls, "pipeline.run 未被调用"
    assert run_calls[0]["bgm_path"] == str(bgm_dir / "track.mp3")
    assert run_calls[0]["animation_only"] is True
    assert run_calls[0]["with_subtitles"] is None


def test_bgm_resolution_full_path_used_directly(monkeypatch, tmp_path):
    client, run_calls, bgm_dir = _make_client(monkeypatch, tmp_path)
    full = str(bgm_dir / "track.mp3")
    r = client.post("/api/generate", json={
        "script_text": "S", "use_llm": False, "viz_mode": "douyin",
        "animation_only": True, "bgm": full,
    })
    job_id = r.json()["job_id"]
    assert _poll_job_status(job_id) == "done"
    assert run_calls[0]["bgm_path"] == full


def test_bgm_resolution_missing_track_errors_job(monkeypatch, tmp_path):
    client, run_calls, bgm_dir = _make_client(monkeypatch, tmp_path)
    r = client.post("/api/generate", json={
        "script_text": "S", "use_llm": False, "viz_mode": "douyin",
        "animation_only": True, "bgm": "nonexistent",
    })
    job_id = r.json()["job_id"]
    status = _poll_job_status(job_id)
    assert status == "error", f"期望 error, 实际 {status}"
    assert not run_calls, "BGM 缺失时 pipeline.run 不应被调用"


def test_bgm_resolution_empty_bgm_no_mixing(monkeypatch, tmp_path):
    client, run_calls, bgm_dir = _make_client(monkeypatch, tmp_path)
    r = client.post("/api/generate", json={
        "script_text": "S", "use_llm": False, "viz_mode": "douyin",
        "animation_only": True, "bgm": "",
    })
    job_id = r.json()["job_id"]
    assert _poll_job_status(job_id) == "done"
    assert run_calls[0]["bgm_path"] == "", "bgm 为空 → bgm_path 应为空(不混音)"

def test_logs_stream_replay_and_done_contract(monkeypatch, tmp_path):
    """SSE 契约 (验收调整): 历史日志重放 + 终态 done=True; 心跳 done=False 不当完成。"""
    import json  # 函数开头 import, 作用域安全
    client, run_calls, bgm_dir = _make_client(monkeypatch, tmp_path)
    r = client.post("/api/generate", json={
        "script_text": "S", "use_llm": False, "viz_mode": "douyin",
        "animation_only": True, "bgm": "",
    })
    job_id = r.json()["job_id"]
    assert _poll_job_status(job_id) == "done", "前置: job 应先完成"
    # 注入历史日志行, 验证重放
    api_server.jobs[job_id]["logs"].append("历史日志行")

    r2 = client.get(f"/api/logs/{job_id}")
    assert r2.status_code == 200
    events = [json.loads(line[len("data: "):])
              for line in r2.text.split("\n\n") if line.startswith("data: ")]
    assert events, "SSE 无事件"
    texts = [e.get("text", "") for e in events]
    assert "历史日志行\n" in texts, f"历史未重放: {texts}"
    assert any(f"Job {job_id} started" in t for t in texts), "缺 started 行"
    done_events = [e for e in events if e.get("done") is True]
    assert done_events and "=== done ===\n" in [e["text"] for e in done_events], \
        "终态应带 done=True"
    # 心跳事件 (done=False) 的 text 必须为空, 且不得携带 done=True
    for e in events:
        if e.get("done") is False:
            assert e.get("text", "") == "", "心跳 text 应为空"
