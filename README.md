 # voice-transfer
 
 基于 [hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) 的文本/网页链接转语音小工具，使用 `uv` 管理依赖，输出 `wav` 音频。
 
 ## 环境要求
 
 - macOS / Linux
 - Python：建议 `3.12`（项目依赖里包含 `torch`，在部分环境下对 3.13 支持不稳定）
 - `uv` 已安装
 
 ## 安装
 
 1. 同步依赖并创建虚拟环境：
 
 ```bash
 uv sync --python 3.12
 ```
 
 2. （可选）设置 Hugging Face Token，提高下载限额与速度：
 
 ```bash
 export HF_TOKEN="YOUR_TOKEN"
 ```
 
 ## 使用
 
 项目提供一个命令 `voice-transfer`（通过 `uv run` 执行）。
 
 ### 1) 文本转语音
 
 ```bash
 uv run voice-transfer text "你好，世界" --output out.wav
 ```
 
 也可以从 UTF-8 文本文件读取：
 
 ```bash
 uv run voice-transfer text --file input.txt --output out.wav
 ```
 
 常用参数：
 
 - `--voice`：默认 `af_heart`
 - `--lang`：默认 `a`
 - `--max-chars`：长文本分段阈值（默认 4000）
 
 ### 2) 网页链接转语音（自动抽取正文）
 
 ```bash
 uv run voice-transfer url "https://example.com" --output page.wav
 ```
 
 如果你的运行环境存在 HTTPS 证书校验问题（例如企业代理/自签证书），可临时禁用证书校验：
 
 ```bash
 uv run voice-transfer url "https://example.com" --insecure --output page.wav
 ```
 
 ### 3) YouTube 音频下载（基于 `yt-dlp`）
 
 从 YouTube（以及 `yt-dlp` 支持的其它 1000+ 站点）下载视频的音频轨：
 
 ```bash
 uv run voice-transfer video "https://www.youtube.com/watch?v=XXXX" --output audio.mp3
 ```
 
 常用参数：
 
 - `--format`：`mp3`（默认）/ `m4a` / `wav` / `opus` / `flac` / `aac` / `best`（保留原始音轨，最快，不重编码）
 - `--quality`：kbps 目标码率，默认 `192`（`--format best` 时忽略）
 
 需要系统上安装 [`ffmpeg`](https://ffmpeg.org/)：macOS 用户执行 `brew install ffmpeg` 即可。`--format best` 直接复用远端音轨，不会调用 ffmpeg。
 
 ## 运行原理概览
 
 - 文本处理：对长文本按段落切分，逐段送入 Kokoro 推理后拼接音频
 - 网页抽取：下载 HTML 后使用 `trafilatura` 抽取可读正文
 - YouTube 音频：`yt-dlp` 抓取 bestaudio 流，可选 ffmpeg 转码
 - 音频输出：生成 24kHz 单声道 WAV
 
 ## 常见问题
 
 ### 首次运行很慢/会下载很多内容
 
 首次运行会自动下载 Kokoro 权重与 voice 文件；部分语言/处理链路也会触发安装模型数据，属于正常现象。
 
 ### 证书错误（CERTIFICATE_VERIFY_FAILED）
 
 - 优先建议修复系统证书链/代理配置
 - 仅在你信任目标站点时，才使用 `--insecure` 作为临时方案
