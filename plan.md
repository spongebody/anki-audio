## 目标
基于 spec.md 构建一个端到端的「Anki 英语音频卡片生成器」Web 应用：上传音频与字幕，按句切分并生成卡片，支持预览、导出 apkg、AnkiConnect 入库。

## 整体方案
1) **后端**：FastAPI + uvicorn。提供 API 用于上传/处理、生成卡片、导出 apkg、推送 AnkiConnect。使用 pysubs2 解析字幕，pydub 进行音频切分，genanki 生成牌组。存储在 `data/sessions/{uuid}`，并通过静态路由暴露切片音频与导出文件。
2) **字幕处理**：解析英文字幕为句子（标点分句，必要时支持 LLM 分句），按「句子数/卡」合并，并对齐时间轴；中文字幕若存在则按时间范围拼接；缺失时可调用 OpenRouter 翻译。
3) **音频切片**：基于每张卡的起止时间使用 pydub 裁剪，转 mp3，文件名绑定卡序号，供预览与导出。
4) **卡片/导出**：卡字段 audio/english/chinese/tags。默认 deck 名 `English::Audio::{字幕文件名}`；首 10 张卡提供预览；导出为 apkg（genanki），或调用 AnkiConnect 添加到 deck。
5) **前端**：原生 HTML/JS + Tailwind CDN。表单收集文件与参数（句子数、LLM 选项、deck 名等），展示处理进度、预览前 10 张卡（含音频播放器），提供“导出 apkg”和“推送到 Anki”按钮。
6) **配置/健壮性**：通过 env 读取 `OPENROUTER_API_KEY`，未配置则提示跳过 LLM。检测 ffmpeg 可用性，给出友好错误。API 返回结构化错误信息。

## 关键 API 设计
- `POST /api/prepare`：multipart 上传音频/字幕与参数，返回 session_id、deck 名、卡片列表（含音频切片 URL）用于预览。
- `POST /api/export/apkg`：输入 session_id（可选覆盖 deck 名/标签），生成 apkg，返回下载 URL。
- `POST /api/export/ankiconnect`：输入 session_id 与 deck 名，将卡片推送至 AnkiConnect。
- `GET /sessions/{session_id}/clips/{file}` 等静态访问切片与导出文件。

## 验证
- 手动跑 `uvicorn app.main:app --reload`，用浏览器完成一次从上传到预览、导出 apkg 的流程。
