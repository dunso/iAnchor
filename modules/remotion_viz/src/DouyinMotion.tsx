// 注意: v2 起 douyin 模式改用 mflux 文生图 + Ken Burns 视觉 (viz_animation._gen_douyin_video),
// 本组件保留备用, 不再被调用。
import React from "react";
import { useCurrentFrame, useVideoConfig, interpolate, spring } from "remotion";

interface Hook {
  text: string;
  subText?: string;
  durationFrames: number;
}

interface Segment {
  text: string;
  startFrame: number;
  endFrame: number;
  style?: string;
}

interface Props {
  hook: Hook;
  segments: Segment[];
}

// 抖音品牌色: 青 + 红
const ACCENT = "#00f2ea";
const ACCENT2 = "#ff0050";

export const DouyinMotion: React.FC<Props> = ({ hook, segments }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const hookEnd = hook?.durationFrames ?? 0;
  const segs = segments ?? [];

  // ─── 开场 hook 场景 (前 ~3s 抓人): 标题弹入 + 副标题淡入 + 渐变条展开 ───
  if (frame < hookEnd) {
    const enter = spring({
      frame,
      fps,
      config: { damping: 14, stiffness: 120, mass: 0.8 },
    });
    const scale = interpolate(enter, [0, 1], [0.72, 1]);
    const titleOpacity = interpolate(frame, [0, 12], [0, 1], {
      extrapolateRight: "clamp",
    });
    const subOpacity = interpolate(frame, [18, 38], [0, 1], {
      extrapolateRight: "clamp",
    });
    const barWidth = interpolate(frame, [8, 48], [0, 380], {
      extrapolateRight: "clamp",
    });
    return (
      <div
        style={{
          width: 1080,
          height: "100%",
          background:
            "radial-gradient(circle at 50% 32%, #1c2a3a 0%, #0a0b10 78%)",
          fontFamily: "PingFang SC, Microsoft YaHei, Arial, sans-serif",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          position: "relative",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            fontSize: 92,
            fontWeight: 900,
            color: "#ffffff",
            textAlign: "center",
            lineHeight: 1.22,
            padding: "0 56px",
            transform: `scale(${scale})`,
            opacity: titleOpacity,
            textShadow: `0 0 44px ${ACCENT}66`,
          }}
        >
          {hook?.text ?? ""}
        </div>
        {hook?.subText ? (
          <div
            style={{
              fontSize: 40,
              fontWeight: 500,
              color: ACCENT,
              marginTop: 34,
              textAlign: "center",
              padding: "0 80px",
              opacity: subOpacity,
            }}
          >
            {hook.subText}
          </div>
        ) : null}
        <div
          style={{
            width: barWidth,
            height: 6,
            marginTop: 46,
            borderRadius: 3,
            background: `linear-gradient(90deg, ${ACCENT}, ${ACCENT2})`,
          }}
        />
      </div>
    );
  }

  // ─── 逐句 Motion Graphics 场景 ───
  if (!segs.length) {
    return (
      <div style={{ width: 1080, height: "100%", background: "#0a0b10" }} />
    );
  }

  let cur = segs[segs.length - 1];
  let curIdx = segs.length - 1;
  for (let i = 0; i < segs.length; i++) {
    if (frame < segs[i].endFrame) {
      cur = segs[i];
      curIdx = i;
      break;
    }
  }

  const sinceStart = frame - cur.startFrame;
  const segSpan = Math.max(cur.endFrame - cur.startFrame, 1);
  const progress = Math.max(0, Math.min(1, sinceStart / segSpan));

  const enter = spring({
    frame: sinceStart,
    fps,
    config: { damping: 16, stiffness: 130, mass: 0.7 },
  });
  const translateY = interpolate(enter, [0, 1], [56, 0]);
  const inOpacity = interpolate(sinceStart, [0, 10], [0, 1], {
    extrapolateRight: "clamp",
  });
  const outOpacity = interpolate(
    frame,
    [cur.endFrame - 8, cur.endFrame],
    [1, 0.35],
    { extrapolateLeft: "clamp" }
  );
  const underWidth = interpolate(sinceStart, [6, 32], [0, 240], {
    extrapolateRight: "clamp",
  });
  const accent = cur.style === "alt" ? ACCENT2 : ACCENT;

  return (
    <div
      style={{
        width: 1080,
        height: "100%",
        background: "linear-gradient(158deg, #15202f 0%, #0b0b12 100%)",
        fontFamily: "PingFang SC, Microsoft YaHei, Arial, sans-serif",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {/* 顶部进度条 */}
      <div
        style={{
          position: "absolute",
          top: 70,
          left: 44,
          right: 44,
          height: 4,
          background: "rgba(255,255,255,0.12)",
          borderRadius: 2,
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${progress * 100}%`,
            borderRadius: 2,
            background: `linear-gradient(90deg, ${ACCENT}, ${ACCENT2})`,
          }}
        />
      </div>

      {/* 正文: 上滑弹入 + 淡出转场 */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          padding: "0 72px",
          transform: `translateY(${translateY}px)`,
          opacity: inOpacity * outOpacity,
        }}
      >
        <div
          style={{
            fontSize: 70,
            fontWeight: 800,
            color: "#ffffff",
            textAlign: "center",
            lineHeight: 1.36,
            textShadow: "0 4px 26px rgba(0,0,0,0.6)",
          }}
        >
          {cur.text}
        </div>
        <div
          style={{
            width: underWidth,
            height: 5,
            marginTop: 40,
            borderRadius: 3,
            background: accent,
          }}
        />
      </div>

      {/* 页码 */}
      <div
        style={{
          position: "absolute",
          bottom: 96,
          right: 52,
          fontSize: 28,
          color: "rgba(255,255,255,0.42)",
        }}
      >
        {curIdx + 1}/{segs.length}
      </div>
    </div>
  );
};