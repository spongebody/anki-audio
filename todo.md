### 准备
- [ ] 创建项目结构（app 模块、static 目录、data/sessions 持久化）。
- [ ] requirements.txt 与运行说明。

### 核心后端
- [ ] Pydantic 配置与错误响应格式。
- [ ] 字幕解析与句子切分（英文必选，支持标点/LLM；中文字幕时间对齐）。
- [ ] 句子合并为卡片（按句子数/卡），生成卡片元数据。
- [ ] 音频切片（pydub + ffmpeg 检测），输出 mp3，并暴露静态路径。
- [ ] LLM 翻译/分句（OpenRouter，可关闭/降级）。
- [ ] 导出 apkg（genanki，音频媒体打包）。
- [ ] AnkiConnect 推送（HTTP 调用，可选）。

### API 层
- [ ] /api/prepare：接收上传与参数，返回 session+预览卡片。
- [ ] /api/export/apkg：基于 session 导出并返回下载链接。
- [ ] /api/export/ankiconnect：推送到 Anki deck。

### 前端
- [ ] 上传表单与参数面板（句子数、LLM 选项、deck 名、标签）。
- [ ] 进度/错误提示。
- [ ] 预览首 10 张卡（音频播放器 + 中英文）。
- [ ] 导出 apkg / 推送 Anki 按钮与结果提示。

### 验证与文档
- [ ] 手动跑一遍流程（示例文件）并记录注意事项。
- [ ] README 使用说明（运行、依赖、环境变量、限制）。
