import sys, os, uuid, json, queue, threading, logging, io, time
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

# 终端连续日志: root logger 挂 stdout StreamHandler (逐条即时 flush),
# pipeline/viz 的 INFO 进度日志实时上终端; 不配则兜底机制只输出 WARNING+
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)

# Add iAnchor root to path
ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import DigitalHumanPipeline
from modules.llm_script import LLMScriptGenerator
import yaml

app = FastAPI(title="iAnchor API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

jobs: dict[str, dict] = {}

def load_config():
    path = ROOT / "config.yaml"
    if path.is_file():
        with open(path) as f: return yaml.safe_load(f)
    return {"paths": {"output_dir": "./output"}}

class GenerateRequest(BaseModel):
    topic: str = ""
    extra: str = ""
    script_text: str = ""
    use_llm: bool = True
    voice: str = "zh-CN-YunyangNeural"
    viz_mode: str = "card"
    sd_provider: str = "mflux"
    image_path: str = ""
    animation_only: bool = False
    with_subtitles: Optional[bool] = None
    bgm: str = ""
    max_duration: float = 0

@app.post("/api/generate")
def generate(req: GenerateRequest):
    job_id = uuid.uuid4().hex[:12]
    log_queue = queue.Queue()
    job = {"status": "running", "log_queue": log_queue, "output_path": "",
           "logs": []}   # logs: 全量日志历史, 供断线重连后重放
    jobs[job_id] = job

    class QueueHandler(logging.Handler):
        def emit(self, record):
            msg = self.format(record)
            if len(job["logs"]) < 5000:   # 上限防长任务内存无限增长
                job["logs"].append(msg)

    def run():
        config = load_config()
        config.setdefault("paths", {})["output_dir"] = f"./output/api_{job_id}"
        if req.viz_mode:
            config.setdefault("visualization", {})["mode"] = req.viz_mode
        if req.sd_provider:
            config.setdefault("visualization", {})["sd_provider"] = req.sd_provider
        config.setdefault("tts", {})["edge_voice"] = req.voice or "zh-CN-YunyangNeural"

        handler = QueueHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%H:%M:%S"))
        root_logger = logging.getLogger()
        root_logger.addHandler(handler)

        try:
            pipeline = DigitalHumanPipeline(config)
            script_text = req.script_text or req.topic or req.extra or ""
            script_data = None
            if not req.use_llm and script_text:
                script_data = pipeline._step_llm(script_text, skip=True)

            image = req.image_path
            if not image or not os.path.isfile(image):
                image = ""
                if exists := sorted(Path("output/avatar_gen").glob("*.png")):
                    image = str(exists[-1])

            # 解析 BGM (曲目名 → bgm_dir 下文件; 缺失抛异常, 不降级)
            bgm_path = ""
            if req.bgm:
                if os.path.isfile(req.bgm):
                    bgm_path = req.bgm
                else:
                    bgm_dir = config.get("douyin", {}).get("bgm_dir", "./assets/bgm")
                    for ext in (".mp3", ".wav"):
                        candidate = os.path.join(bgm_dir, req.bgm + ext)
                        if os.path.isfile(candidate):
                            bgm_path = candidate
                            break
                    if not bgm_path:
                        raise FileNotFoundError(
                            f"BGM 未找到: {req.bgm} (已搜索 {bgm_dir})")
            pipeline.run(
                image_path=image or ".gitkeep",
                stock_text=script_text,
                skip_llm=not req.use_llm,
                script_data=script_data,
                animation_only=req.animation_only,
                with_subtitles=req.with_subtitles,
                bgm_path=bgm_path,
                max_duration=req.max_duration,
            )
            jobs[job_id]["output_path"] = str(pipeline.final_path)
            jobs[job_id]["status"] = "done"
        except Exception as e:
            log_queue.put(f"ERROR: {e}")
            jobs[job_id]["status"] = "error"
        finally:
            root_logger.removeHandler(handler)

    threading.Thread(target=run, daemon=True).start()
    return {"job_id": job_id}

@app.get("/api/logs/{job_id}")
def logs(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404)
    def stream():
        # 单一数据源: job["logs"] 只增列表; 每连接独立 idx 尾随, 不重不丢
        logs = job["logs"]
        idx = 0
        # 1) 重放全量历史 (断线/刷新重连后日志框仍能看到完整进度)
        while idx < len(logs):
            yield "data: " + json.dumps({"text": logs[idx] + "\n"}) + "\n\n"
            idx += 1
        yield "data: " + json.dumps({"text": f"Job {job_id} started\n"}) + "\n\n"
        # 2) 实时尾随: 有新日志立即推送 (连续不断), 无新日志发心跳
        while True:
            if idx < len(logs):
                yield "data: " + json.dumps({"text": logs[idx] + "\n"}) + "\n\n"
                idx += 1
                continue
            if job["status"] != "running":
                yield "data: " + json.dumps(
                    {"text": f"=== {job['status']} ===\n", "done": True}) + "\n\n"
                break
            # 心跳: done=false, 前端忽略文本、保持连接 (勿当完成信号)
            yield "data: " + json.dumps({"text": "", "done": False}) + "\n\n"
            time.sleep(1)
    return StreamingResponse(stream(), media_type="text/event-stream")

@app.get("/api/video/{job_id}")
def video(job_id: str):
    job = jobs.get(job_id)
    if not job or not job.get("output_path"):
        raise HTTPException(404)
    path = job["output_path"]
    if not os.path.isfile(path):
        raise HTTPException(404, "Video not found")
    return FileResponse(path, media_type="video/mp4")

@app.post("/api/script")
def generate_script(topic: str = "", extra: str = "", use_llm: bool = True):
    if not topic and not extra:
        raise HTTPException(400, "need topic or extra")
    config = load_config()
    gen = LLMScriptGenerator(config)
    if not use_llm or not gen.check_availability():
        text = (topic + "\n" + extra).strip()
        import re
        parts = re.split(r"(?<=[。！？；\n])", text)
        return {"script": text, "title": "口播视频", "segments": [{"text": p.strip(), "data": {}} for p in parts if p.strip()]}
    result = gen.generate(stock_text=(topic + "\n" + extra).strip())
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=10000)
