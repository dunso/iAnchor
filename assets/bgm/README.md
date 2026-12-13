# BGM 免版权音乐库

本目录存放抖音视频创作链路使用的**免版权背景音乐**（R10）。

## 状态：✅ 已入库 3 首 CC0 曲目（2026-12-13）

来源：Internet Archive「Musopen - The Complete Chopin Collection」（CC0 1.0，许可证与 SHA256 台账见 `LICENSES.md`）。

| 曲目名（= 文件名） | 曲目 | 时长 |
| --- | --- | --- |
| chopin-nocturne-op9n2 | 肖邦夜曲 Op.9 No.2（降E大调，最著名的一首，宁静） | 4:37 |
| chopin-nocturne-op15n1 | 肖邦夜曲 Op.15 No.1（F大调，轻柔） | 5:06 |
| chopin-nocturne-op55n2 | 肖邦夜曲 Op.55 No.2（降E大调，平静） | 5:10 |

启用方式：`config.yaml` 设 `douyin.default_bgm: "chopin-nocturne-op9n2"`，或 API `bgm` 参数按曲目名引用。

**禁止用合成音/占位音冒充免版权音乐**（CLAUDE.md 禁止造假/降级）。新增曲目必须同步登记 `LICENSES.md`。

## 约定

- **支持格式**：`.mp3` / `.wav`
- **曲目名 = 文件名**（去扩展名）：`douyin.default_bgm` 与 API `bgm` 参数按曲目名引用本目录下的文件
- **音量**：混音时按 `douyin.bgm_volume`（默认 0.2）压低，相对配音
- **版权**：仅放免版权（CC0 / 明确授权）曲目，保留来源记录

## 示例

放入 `happy.mp3` 后：
```yaml
douyin:
  default_bgm: "happy"   # 引用 assets/bgm/happy.mp3
```