const BASE = '/api'

async function errorDetail(r: Response): Promise<string> {
  try {
    const d = await r.json()
    return typeof d.detail === 'string' ? d.detail : `HTTP ${r.status}`
  } catch {
    return `HTTP ${r.status}`
  }
}

export async function generateScript(topic: string, extra: string, useLLM: boolean) {
  const params = new URLSearchParams({ topic, extra, use_llm: String(useLLM) })
  const r = await fetch(`${BASE}/script?${params}`, { method: 'POST' })
  if (!r.ok) throw new Error(await errorDetail(r))
  return r.json()
}

export async function generateVideo(params: {
  topic: string; extra: string; script_text: string;
  use_llm: boolean; voice: string; viz_mode: string;
  sd_provider: string; image_path: string; animation_only: boolean;
  with_subtitles?: boolean | null; bgm?: string; max_duration?: number;
}) {
  const r = await fetch(`${BASE}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  })
  if (!r.ok) throw new Error(await errorDetail(r))
  return r.json() as Promise<{ job_id: string }>
}

export function streamLogs(jobId: string, onLog: (text: string) => void, onDone: () => void,
                           onReset?: () => void) {
  const es = new EventSource(`${BASE}/logs/${jobId}`)
  es.onmessage = (e) => {
    const data = JSON.parse(e.data)
    if (data.done) { es.close(); onDone(); return }
    if (data.text) onLog(data.text)
    // 心跳 (text 空且 done=false): 忽略, 保持连接——不是完成信号
  }
  es.onerror = () => {
    if (es.readyState === EventSource.CLOSED) {
      // 服务端已关闭 (任务结束或异常): 放弃重连
      onLog('\n[日志连接已断开]\n')
      onDone()
    } else {
      // 瞬时断线: EventSource 自动重连, 服务端会重放全量历史;
      // 先清空本地日志, 避免与重放内容重复
      if (onReset) onReset()
      onLog('[日志连接中断, 正在重连...]\n')
    }
  }
  return es
}

export function videoUrl(jobId: string) {
  return `${BASE}/video/${jobId}`
}
