# voice-transfer

基于 [hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) 的小工具，把**纯文本 / 网页正文 / YouTube 音频**转成语音（Kokoro TTS 输出 `wav`）或者直接抓取音频文件（`yt-dlp` 输出 `mp3` 等）。使用 `uv` 管理依赖。

## 功能一览

| 子命令 | 输入 | 输出 |
|---|---|---|
| `voice-transfer text` | 命令行文本 / `.txt` 文件 | 24kHz 单声道 `wav` |
| `voice-transfer url` | 网页 URL（自动抽取正文） | 24kHz 单声道 `wav` |
| `voice-transfer video` | YouTube / Bilibili 等 1800+ 站点视频 URL | `mp3` / `m4a` / `wav` / … |

## 环境要求

- macOS / Linux（Windows 未验证）
- Python **3.12**（`torch` 在 3.13 上不稳，且 Kokoro 依赖官方 wheel）
- [`uv`](https://docs.astral.sh/uv/) 用于依赖管理
- [`ffmpeg`](https://ffmpeg.org/)：`video` 子命令用它做音频抽取/转码（除非用 `--format best`）
- （可选）Hugging Face Token，加快 Kokoro 权重下载

---

## 从零开始安装（一台干净的 Mac）

如果你的 Mac 什么都没装，按下面顺序一路复制粘贴即可。已装过某一步的直接跳过。

### 1. Xcode Command Line Tools

Homebrew 和 `uv` 都需要它（提供 `git`、`clang`、`make`）。

```bash
xcode-select --install
```

弹窗点「安装」，等它完成（~几分钟）。

### 2. Homebrew

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

装完按提示把 `brew` 加进 `PATH`（Apple Silicon 一般是这两行，脚本会告诉你）：

```bash
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"
```

### 3. `ffmpeg`

```bash
brew install ffmpeg
```

验证：

```bash
ffmpeg -version | head -1
```

### 4. `uv`

两种任选其一：

```bash
# 方式 A：官方安装脚本（推荐，独立于 Homebrew）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 方式 B：通过 Homebrew
brew install uv
```

验证：

```bash
uv --version
```

### 5. 克隆本仓库

```bash
git clone <本仓库地址> voice-transfer
cd voice-transfer
```

### 6. 同步依赖 & 创建虚拟环境

```bash
uv sync --python 3.12
```

这一步 `uv` 会：

- 下载并管理一个 Python 3.12
- 建立 `.venv/`
- 安装 `torch`、`kokoro`、`yt-dlp`、`trafilatura` 等所有依赖（首次约 500MB～1GB，视 `torch` 大小）

### 7. （可选）Hugging Face Token

Kokoro 首次运行会从 HF 拉权重，匿名下载有速率限制。想更快/更稳可以：

```bash
export HF_TOKEN="hf_xxx_your_token_here"
# 想持久化就加到 ~/.zshrc
```

Token 在 https://huggingface.co/settings/tokens 申请，选 read 权限即可。

---

## 使用

所有命令通过 `uv run` 执行，`uv` 会自动激活虚拟环境。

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

如果运行环境存在 HTTPS 证书校验问题（例如企业代理/自签证书），可临时禁用证书校验：

```bash
uv run voice-transfer url "https://example.com" --insecure --output page.wav
```

### 3) 视频音频下载（基于 `yt-dlp`）

从 YouTube、Bilibili 等 `yt-dlp` 支持的 1800+ 站点下载音频轨：

```bash
uv run voice-transfer video "https://www.youtube.com/watch?v=XXXX" --output audio.mp3
```

常用参数：

- `--format`：`mp3`（默认）/ `m4a` / `wav` / `opus` / `flac` / `aac` / `best`（保留原始音轨，最快，不重编码）
- `--quality`：kbps 目标码率，默认 `192`（`--format best` 时忽略）

`--format best` 直接复用远端音轨、不会调用 ffmpeg；其它 format 依赖第 3 步装的 `ffmpeg`。

## 运行原理概览

- 文本处理：对长文本按段落切分，逐段送入 Kokoro 推理后拼接音频
- 网页抽取：下载 HTML 后使用 `trafilatura` 抽取可读正文
- 视频音频：`yt-dlp` 抓取 `bestaudio` 流，可选 `ffmpeg` 转码
- 音频输出：Kokoro 生成 24kHz 单声道 WAV；`video` 命令按 `--format` 决定

## 常见问题

### 首次运行很慢/会下载很多内容

首次运行会自动下载 Kokoro 权重与 voice 文件（几百 MB），部分语言/处理链路也会触发安装模型数据，属于正常现象。设置 `HF_TOKEN` 可以显著加速。

### `RuntimeError: ffmpeg not found on PATH`

`video` 子命令需要 `ffmpeg`。按「从零开始安装」第 3 步 `brew install ffmpeg`。或者用 `--format best` 跳过转码环节。

### 证书错误（`CERTIFICATE_VERIFY_FAILED`）

- 优先建议修复系统证书链/代理配置
- 仅在你信任目标站点时，才使用 `--insecure` 作为临时方案（仅 `url` 子命令支持）

### `uv sync` 报 `torch` 相关错误

确认用的是 3.12：`uv sync --python 3.12`。若曾用 3.13 建过 `.venv`，先删掉：`rm -rf .venv` 再重试。

### YouTube 下载失败 / 报签名错误

`yt-dlp` 需要跟随 YouTube 网页变化更新，报错先升级：

```bash
uv sync --upgrade-package yt-dlp
```

Bilibili / 需要登录的内容需要传 cookies，当前 CLI 尚未暴露该参数，如需请提 issue。
