# Anki 英语音频卡片生成器

基于 FastAPI 的 Web 应用：上传音频与字幕，按句切分生成 Anki 卡片，预览、导出 apkg 或推送到 AnkiConnect。

## 运行
```bash
python -m venv .venv
.\.venv\Scripts\activate  # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
浏览器访问 `http://localhost:8000/`。

## 依赖
- ffmpeg（pydub 切片必需，需在 PATH）
- OpenRouter（可选，用于中文字幕缺失时的翻译）
  - 环境变量 `OPENROUTER_API_KEY=<your_key>`
- AnkiConnect（可选，需在桌面 Anki 中安装插件并开启 8765 端口）

## 主要流程
1. 上传音频 + 英文字幕（中文字幕可选），设置“句子数/卡”、“Deck 名称”、“标签”。
2. 点击“生成预览”，后端解析字幕、按句合并、切出音频片段，返回前 10 张卡预览。
3. 选择：
   - “导出 apkg”：生成 `sessions/{id}/exports/*.apkg` 并自动下载。
   - “推送到 AnkiConnect”：将卡片写入指定 deck（默认 `English::Audio::{字幕名}`）。

## API 摘要
- `POST /api/prepare` (multipart)：audio、subtitle_en、subtitle_zh?、sentences_per_card、deck_name、tags、use_llm_translation、llm_model -> {session_id, deck_name, total_cards, preview, warnings}
- `POST /api/export/apkg` (json)：{session_id, deck_name?, tags?} -> {download_url, deck_name, total_cards}
- `POST /api/export/ankiconnect` (json)：{session_id, deck_name?, tags?} -> {deck_name, total_cards}

## 注意
- 文件大小上限参考 spec：200MB。
- 默认 deck 名：`English::Audio::{英文字幕文件名}`。
- 切片与导出结果存放在 `data/sessions/{session_id}`，静态暴露为 `/sessions/{session_id}/...`。
- 可选快速模式：勾选“仅英文卡片”跳过中文字幕与翻译，直接基于英文字幕生成卡片。
