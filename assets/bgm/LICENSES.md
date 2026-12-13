# BGM 音频来源与许可证记录

> 依据本目录 README 约定：仅放免版权（CC0 / 明确授权）曲目，保留来源记录。
> 本文件是 `assets/bgm/` 下所有音频的许可证台账，新增曲目必须同步登记。

## 来源条目

| 项目 | 信息 |
| --- | --- |
| 来源条目 | Musopen - The Complete Chopin Collection |
| 条目链接 | https://archive.org/details/musopen-chopin |
| 条目创建者 | Aaron Dunn（Musopen 合集整理者） |
| 曲目作曲 | Frédéric Chopin（1810–1849，作品本身已属公有领域） |
| 录音许可证 | **CC0 1.0 Universal**（条目 licenseurl 经 archive.org metadata API 核实：http://creativecommons.org/publicdomain/zero/1.0/ ） |
| 下载日期 | 2026-12-13 |
| 获取方式 | archive.org 公开直链下载，未绕过任何访问控制 |

## 曲目台账

| 文件名（= 曲目名） | 源文件 | 时长 | SHA256 |
| --- | --- | --- | --- |
| chopin-nocturne-op9n2.mp3 | Nocturne Op. 9 no. 2 in E flat major.mp3 | 4:37 (276.6s) | d6a289cd51123f0033fb6e4014277495340c6d3afa3a4e42e7cd89bcf634d917 |
| chopin-nocturne-op15n1.mp3 | Nocturne Op. 15 no. 1 In F major.mp3 | 5:06 (305.5s) | a10b15bfeecf00811ef8f3f5b043ad9ad2be3feec79d44a31109bd120d7ca734 |
| chopin-nocturne-op55n2.mp3 | Nocturne Op. 55 no. 2 in E flat major.mp3 | 5:10 (309.9s) | 2391fc163f2fa37f3facc1e6c9610010d20dbc9b4b4ff6a1c87c25d8a887bb44 |

源文件直链格式：`https://archive.org/download/musopen-chopin/<源文件名 URL 编码>`

## 入库校验（2026-12-13）

- ffprobe 格式/时长/码率校验：✅ 3/3 通过（MP3，130–155 kbps VBR）
- ffmpeg 全轨解码校验（`-f null -` 无错误输出）：✅ 3/3 通过
- SHA256 已记录于上表，重新下载可比对

## 筛选过程中排除的候选（留档）

| 候选 | 排除原因 |
| --- | --- |
| Wikimedia Commons CC0-CH 系列（瑞士 Anker 等老唱片） | 20 世纪 20–30 年代虫胶唱片转录，音质陈旧，不适合作现代视频默认垫乐 |
| archive.org `ClairDeLunedebussy` | CC BY-ND 3.0（需署名且禁止演绎），不满足免署名诉求 |
| archive.org `GymnopedieNo.1` / `ClaudeDebussyClairDeLuneFromTwilight` 等 | 条目无许可证信息，无法核实，按"仅放明确授权曲目"原则排除 |
| FreePD.com | 站点已停止服务 |
| Musopen 官网 / Pixabay | Cloudflare 人机验证拦截，无法程序化核实与下载 |