# comfyui-arksd

[English](README_EN.md) | 中文说明

用于 **火山方舟（Volcengine Ark）** 的 ComfyUI 节点：**Seedance 2.6(flash)/2.x**
视频生成，以及 **Seed Audio 1.5** 音频生成。

通过 HTTP 直接调用方舟 API。视频走异步任务接口，支持把方舟**素材**
（`asset://<id>`）作为参考图、参考视频和参考音频；音频走同步接口，覆盖
**文生音频、多模态参考生音频、音频分轨、视频翻配**四类能力。

> **为什么有 ArkSD Load 系列**：官方的 Load Image / Audio / Video 只能看到
> `input/` 根目录，素材一多就难以整理和引用。**ArkSD Load Image / Audio /
> Video** 可以从任意文件夹读取，支持递归子目录、下拉列表带缩略图，方便按
> 项目分门别类地管理素材。默认只允许 `input/`；要读取其他文件夹，需通过
> `ARKSD_LOAD_ROOTS` 环境变量显式授权，详见下方「从任意文件夹加载」。

> **为什么有 ArkSD Save Video**：在 Linux 下用 ComfyUI 生成的视频，音轨是 aac。
> **DaVinci Resolve Studio 不接受这种 aac**，所以拖进时间线没有声音。
> 同一个视频，只要音频换成 mp3 或 flac、容器是 mp4 或 mkv，Resolve 就能正常读。
> 官方的 SaveVideo 把音频编码写死了，只能出 aac；本节点补上这个选择。

## 功能

- **ArkSD Load Image / Audio / Video**：从任意文件夹加载素材，支持递归子目录、下拉列表带缩略图，方便按项目整理引用
- **ArkSD Save Video**：保存时视频/音频可各自选 **copy（默认，直出）/ h264 / h265 / av1** 与 **copy（默认，直出）/ flac / mp3 / aac**，容器 mp4 或 mkv —— 专治 Resolve 不认 aac 的问题
- **Seedance 2.6**、**2.6 Flash**、**2.5**、**2.5 Flash**、**2.0**、**2.0 Fast**、**2.0 Mini** 各自独立的节点
- **Seed Audio 1.5** 音频生成：**文生音频**、**多模态参考生音频**（音频 / 图片 / 视频参考）、**音频分轨**（最多 6 条音轨）、**视频翻配**（30 语种，自动翻译或按字幕配音）
- 音频节点可输出字幕（SRT / JSONL），并配 **ArkSD Save Audio**（mp3 / flac / wav / ogg_opus）与 **ArkSD Save Subtitle** 落盘
- 参考素材支持**素材 ID**、公网 URL，或 ComfyUI 本地图片
- Seedance 2.5 的**样片模式**：先出一段便宜的 480p 预览，再生成 1080p 成片
- 阻塞（等待出片）与非阻塞（立即返回任务 ID）两种模式
- 任务列表节点：浏览、自动刷新、取消排队中的任务，且不经过 ComfyUI 执行队列
- 带缩略图的素材选择器，选之前能看清是哪张图

## 预览

![预览图](img/example.jpg)

## 安装

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/gornear/comfyui-arksd.git 
pip install -r comfyui-arksd/requirements.txt
```

重启 ComfyUI。节点出现在 `api node/ArkSD` 分类下。

唯一依赖是 `httpx`，ComfyUI 已自带。

## 更新

```bash
cd ComfyUI/custom_nodes/comfyui-arksd
git pull
```

然后重启 ComfyUI。`requirements.txt` 有变动时再跑一次
`pip install -r requirements.txt`。

## 凭据配置

两个文件，都已被 git 忽略，都由对应的 `.example` 文件复制而来。凭据只从文件
读取 —— 没有用于填写凭据的输入框，因为输入框的值会被存进工作流 JSON。

### `api_keys.json` —— 用于视频生成

在方舟控制台获取 API Key：<https://ark.volcengine.com/region:cn-beijing/apikey>

```json
[
  { "customName": "Ark-Main", "apiKey": "your-ark-api-key" }
]
```

### `ak_sk.json` —— 用于素材库

素材接口属于管控面 API，只接受 Access Key / Secret Key 对，不接受 API Key。
在 <https://console.volcengine.com/iam/keymanage> 获取。

```json
[
  {
    "customName": "Ark-AK",
    "accessKey": "your-access-key",
    "secretKey": "your-secret-key",
    "region": "cn-beijing"
  }
]
```

只有使用 **ArkSD Asset** 节点时才需要 `ak_sk.json`。生成类节点仅凭
`api_keys.json` 即可工作。

## 节点一览

所有生成节点的 `duration` 默认都是 5 秒；填 `-1` 表示让模型自行决定，也可以
直接指定具体秒数。

每个生成节点都会输出 `VIDEO`、`seed`（整数）、`task_id`（字符串）和
`last_frame`（图像）。`last_frame` 仅在开启 `return_last_frame` 时才有值。
未开启时该输出会被**阻断**：连在它下游的节点会被跳过并给出说明，而不是拿着
空值崩溃。断开该连线，或开启 `return_last_frame`。

| 节点 | 作用 |
|---|---|
| **ArkSD Asset** | 从方舟素材库选择素材，输出 `asset://<id>` |
| **ArkSD Asset (Manual ID)** | 直接手填素材 ID，用于列表看不到的授权素材 |
| **ArkSD Seedance 2.5** | Seedance 2.5 生成，含样片模式（支持 4k） |
| **ArkSD Seedance 2.5 Frames** | 首帧 / 首尾帧生视频；两张都空时等同文生视频 |
| **ArkSD Seedance 2.5 Flash** | 画质接近 2.5，速度约两倍、价格更低，仅 480p/720p |
| **ArkSD Seedance 2.6** | Seedance 2.6 生成，无 480p、无样片模式，支持联网搜索（720p/1080p/4k） |
| **ArkSD Seedance 2.6 Frames** | 2.6 首帧 / 首尾帧生视频；两张都空时等同文生视频 |
| **ArkSD Seedance 2.6 Flash** | 2.6 的性价比版本，更快更便宜，480p/720p/1080p |
| **ArkSD Seedance 2.0** | Seedance 2.0 生成（支持 4k） |
| **ArkSD Seedance 2.0 Fast** | 更快更便宜，仅 480p/720p |
| **ArkSD Seedance 2.0 Mini** | 成本最低，仅 480p/720p |
| **ArkSD Draft to Video** | 把样片任务 ID 转成 1080p 成片 |
| **ArkSD Query Task** | 按任务 ID 查询并等待出片；输出视频、种子、状态和该任务 ID |
| **ArkSD Last Frame** | 读取视频的最后一帧，无需全量解码 |
| **ArkSD Paint** | 在节点内对图像涂鸦（画笔 / 橡皮、大小、颜色、撤销），输出合成后的图 |
| **ArkSD Save Video** | 保存视频，视频/音频编码可各自选 copy / h264 / h265 / av1 与 copy / flac / mp3 / aac |
| **ArkSD Task List** | 浏览、自动刷新、翻页、取消任务（纯 UI） |
| **ArkSD LLM** | 调用方舟对话接口，返回文本，最多 5 张图 |
| **ArkSD Texts** | 把最多 10 段文本拼接成一段 |
| **ArkSD Audio** | Seed Audio 1.5 文生音频 / 多模态参考生音频，输出单条音频 |
| **ArkSD Audio Separate** | Seed Audio 1.5 音频分轨，输出最多 6 条音轨（列表） |
| **ArkSD Audio Dub** | Seed Audio 1.5 视频翻配，输出音频、可选视频与字幕 |
| **ArkSD Save Audio** | 保存音频为 mp3 / flac / wav / ogg_opus，支持列表 |
| **ArkSD Save Subtitle** | 保存字幕为 srt / jsonl，自动识别格式 |
| **ArkSD Load Image** | 从任意文件夹加载图片，下拉带缩略图 |
| **ArkSD Load Audio** | 从任意文件夹加载音频，下拉带图标、选中可试听 |
| **ArkSD Load Video** | 从任意文件夹加载视频，下拉带缩略图 |

### Seedance 2.5 首帧 / 首尾帧

方舟把「图生视频-首帧」「图生视频-首尾帧」「全模态参考生视频」定义为**三种互斥
场景，不可混用**。因此首尾帧能力单独做成 **ArkSD Seedance 2.5 Frames** 节点，
它不提供任何 `reference_*` 输入，从结构上就不可能出现冲突组合。

- `first_frame` / `last_frame` 各接受一个 IMAGE 或 `asset://` / URL 字符串
- `ratio` 固定为 `adaptive`（方舟在该场景只接受这个值），因此不提供该输入
- 不发送 `omni_reference_task_type`，该参数仅属于参考生视频
- 两张帧都留空时按文生视频处理，正常出片

### Seedance 2.5 Flash

`doubao-seedance-2-5-flash-261115` 是 Seedance 2.5 的性价比版本：画质接近
2.5，生成速度约两倍，价格低约 34%，适合批量出片。

与 Seedance 2.5 的差异：

- 只支持 **480p / 720p**，没有 1080p 和 4k（2.5 旗舰版最高 4k）；
- 参考素材上限为 **10 张图 / 5 段视频 / 5 段音频**（2.5 是 30 / 10 / 10）；
- **不支持样片模式**（`draft`），因此节点上没有该输入。

时长上限（30 秒）与 Seedance 2.5 相同。

### Seedance 2.6

`doubao-seedance-2-6-261215` 是 Seedance 2.5 的升级版，能力与 2.5 基本一致，
差异有三点：

- **没有 480p**，分辨率只有 **720p / 1080p / 4k**；
- **不支持样片模式**（`draft`），因此节点上没有该输入；
- 支持**联网搜索**（见下节）。

参考素材上限（30 图 / 10 视频 / 10 音频）与时长上限（30 秒）与 2.5 相同。
与 2.5 一样，首尾帧能力单独做成 **ArkSD Seedance 2.6 Frames** 节点。

### 联网搜索

Seedance 2.6、2.5 系列和 2.0 系列都支持**联网搜索工具**。节点上的 `web_search`
开关默认关闭；打开后，模型会根据提示词**自主判断**是否搜索互联网内容（如商品、
天气、新闻等），把实时信息融进生成的视频，可提升时效性，但**会增加生成时延**。

请求体对应 `"tools": [{"type": "web_search"}]`。实际搜索次数可在方舟控制台查询
任务结果时看到（`usage.tool_usage.web_search`），为 `0` 表示未触发搜索。

## 音频生成（Seed Audio 1.5）

`doubao-seed-audio-1-5-261128` 通过方舟的**同步**接口
`POST /api/v3/contents/generations` 提供四类互斥能力。结果 URL 24 小时后失效、
最多下载 100 次，因此节点会在同一次执行内把产物全部下载下来。

| 能力 | 节点 | 输入 | 输出 |
|---|---|---|---|
| 文生音频 | **ArkSD Audio**（`task_type=text`） | 提示词 | 1 条音频 |
| 多模态参考生音频 | **ArkSD Audio**（`task_type=reference`） | 提示词 + 音频(≤6) / 图片(1) / 视频(1) | 1 条音频 |
| 音频分轨 | **ArkSD Audio Separate** | 提示词 + 1 段音频 | 最多 6 条音轨 |
| 视频翻配 | **ArkSD Audio Dub** | 1 段视频 | 音频 + 可选视频 + 字幕 |

### ArkSD Audio

- `task_type` 选 `text` 时只发提示词；选 `reference` 时叠加参考素材。
- 参考音频接受 ComfyUI `AUDIO`（内联为 WAV）或 URL / `speaker://` 音色 ID /
  `file://` 音色 ID 字符串，最多 6 段、每段 30 秒。
- 参考图片与参考音频/视频**不能同时传入**（方舟限制）。
- 参考视频只接受 URL，本地视频会被拒绝并给出提示。
- `output_format` 可选 `wav` / `mp3` / `ogg_opus`（不提供裸 `pcm`：它没有
  容器头，无法解码）。
- `audio_config` 可调语速 / 音量 / 音调 / 采样率。`sample_rate` 随
  `output_format` 联动：选 `ogg_opus` 时只提供 48000（该格式仅支持此值）。
- `include_subtitles` 可选 `none` / `srt` / `jsonl` / `both`，字幕以文本输出，
  可直接接 **ArkSD Save Subtitle**。
- 输出单条 `AUDIO`，可接任意原生音频节点。

> 需要生成人声时，提示词里必须写明具体台词，否则方舟会报错。

### ArkSD Audio Separate

- 输入 1 段音频（`AUDIO` 或 URL），提示词描述分轨目标。
- 输出 `audio` 是**列表**，最多 6 条音轨；`track_info` 每行说明一条音轨的
  类型（`speaker` / `sfx` / `bgm` / `composite`）与内容。
- 列表输出只能接列表输入节点，例如 **ArkSD Save Audio**。
- 分轨不支持 `audio_config`，节点上也没有这些参数。

### ArkSD Audio Dub

- 输入 1 段视频 URL（HTTP(S) 或 `tos://`），**不支持提示词**。
- 默认自动翻译配音：识别原语音 → 翻译成 `target_language` → 配音，并返回
  译文与原文两套字幕。
- 填入 `custom_subtitle`（SRT 文件 URL）时跳过翻译，严格按该字幕的文本与
  时间轴配音，此时**不返回字幕**。
- `custom_subtitle` 与 `glossaries`（术语词/热词）互斥，同时填会报错。
- `dialogue_enhancement` 可选 `off` / `low` / `medium` / `high`，压低背景音
  突出人声。
- `include_video` 为真时额外返回带配音的视频。
- `include_subtitles` 默认 `srt`，同时请求译文（`subtitles`）与原文
  （`subtitles_source`）两套字幕；用 `custom_subtitle` 时方舟不返回字幕，
  该参数被忽略。

### ArkSD Save Audio

- 接受 `AUDIO` **列表**，一次写入全部音轨。
- 格式可选 `mp3` / `flac` / `wav` / `ogg_opus`，默认 `mp3` + `V0`。`quality` 随格式
  联动：`flac` 与 `wav` 无损无此参数，`mp3` 与 `ogg_opus` 各自只显示有效档位。
- `wav` 为 16-bit PCM，无损。
- 分轨音轨的文件名带类型尾注，例如 `audio/ComfyUI-sfx_00001.mp3`。
- `ogg_opus` 会自动重采样到 48000 Hz。

### ArkSD Save Subtitle

- 把字幕文本写入 `output/`（或 `temp/`）。
- `format=auto` 时按内容判断：含 `-->` 视为 SRT，否则视为 JSONL。
- 输入为空时**跳过**（不写文件、不报错），因为上游可能没有请求字幕。

## 文本生成

**ArkSD LLM** 调用方舟 OpenAI 兼容的 `/chat/completions` 接口。接口地址固定
为方舟，凭据取自 `api_keys.json`，因此没有 API 地址或 API Key 输入框，工作流
文件里也不会残留任何密钥。

`model` 字段默认为空。旁边的下拉框列出方舟模型目录（来自
`GET /api/v3/models`，按 domain 分组，已隐藏 `Shutdown` 与 `Retiring`
状态的模型）；选中即填入该字段，同时仍可手填任意模型 ID 或 `ep-` 开头的
接入点 ID。该目录是全平台目录，**不是**你账号已开通的模型：选了未开通的模型
会返回 `ModelNotOpen`，错误信息会提示你到方舟控制台开通。

输入项与参考节点保持一致：`system_prompt`、`prompt`、`temperature`、
`top_k`、`top_p`、`presence_penalty`、`frequency_penalty`、`max_tokens`、
`timeout`、最多 5 张可选图片，以及三项图片编码限制。`top_k` 仅在大于 0 时
发送。图片会转成 JPEG 并压缩，直到不超过 `image_max_kb`。

**ArkSD Texts** 把最多 10 段文本用可选分隔符拼接起来，适合把多段生成结果
拼成一段提示词。

```
ArkSD LLM ──text──> ArkSD Texts ──text──> ArkSD Seedance 2.5.prompt
```

## 参考素材

### 从任意文件夹加载

官方的 Load Image / Load Audio / Load Video 只能看到 `input/` 根目录。这三个
ArkSD 节点可以从**任意文件夹**读取（默认 `input/`）：

| 参数 | 说明 |
|---|---|
| `location` | 文件夹路径。留空表示 `input/`；可填绝对路径，或点旁边的 **pick folder** 按钮弹原生选择框 |
| `recursive` | 是否递归扫描子文件夹，默认开启 |
| `max_depth` | 递归层数，默认 1（`location/a/file` 能扫到，再深一层扫不到） |

下拉列表每行显示缩略图（图片/视频）或音符图标（音频），选中后节点上显示预览。

> **性能提示**：列表会为每一行加载缩略图。文件夹里文件很多（尤其开了递归）
> 时，打开列表会变慢，甚至卡顿。建议把 `max_depth` 调小，或把素材分到更小的
> 子文件夹里。

**允许的根目录**：`input/` 始终允许。要读取其他文件夹，设置环境变量
`ARKSD_LOAD_ROOTS`，多个路径用系统分隔符隔开：

- Linux / macOS（`:`）：`export ARKSD_LOAD_ROOTS=/mnt/nas/refs:/data/assets`
- Windows（`;`）：`set ARKSD_LOAD_ROOTS=D:\assets;E:\refs`（**不要加引号**，`set` 会把引号也存进变量值）

`ARKSD_LOAD_ROOTS` 是**额外**授权的目录，不会取代 `input/`。

> **安全提示（请务必阅读）**：`location` 能指向允许根目录内的任何文件夹，
> 这些文件夹里的文件对**任何能访问 ComfyUI 服务端口的人**都可读。
>
> - **不要把整个磁盘、家目录或含敏感数据的目录加进 `ARKSD_LOAD_ROOTS`**，
>   只加确实需要共享的素材目录。
> - **如果 ComfyUI 监听在 `0.0.0.0` 或经 nginx 等对外暴露**，那么任何能访问
>   该端口的人都能**列出并下载**这些目录里的文件。请务必在反向代理层加认证
>   （如 basic auth / OAuth），并限制来源 IP。
> - **文件夹选择按钮在 ComfyUI 进程所在机器上弹窗**，仅适合本机使用。远程
>   访问时窗口会弹在服务器上（用户看不到），且该接口无鉴权，可被反复触发。
> - 因暴露 `ARKSD_LOAD_ROOTS` 或对外监听而导致的任何数据泄露或安全问题，
>   **由使用者自行负责**。

| 插槽 | 接受类型 | 说明 |
|---|---|---|
| `reference_image_N` | `IMAGE` 或 `STRING` | `LoadImage` 的输出会自动转 base64 |
| `reference_video_N` | `VIDEO` 或 `STRING` | 必须是 `asset://<id>` 或公网 URL；接 `LoadVideo` 会在提交前报错并给出这两条出路 |
| `reference_audio_N` | `AUDIO` 或 `STRING` | `LoadAudio` 的输出按下方限额转成 WAV；字符串则视为 `asset://<id>` 或公网 URL |

三种插槽都同时接受 ComfyUI 的值和字符串。连接字符串时会原样使用：可以是
`asset://<id>`、公网 URL，或 `data:` URI。

### 本地音频参考

音频可以直接从 **Load Audio** 连入。只有同时满足两项限制时才会以 base64
内联发送：

| 限制 | 音频 |
|---|---|
| 体积 | 30 MB |
| 时长 | Seedance 2.0 / Fast / Mini：15 秒<br>Seedance 2.5 / 2.5 Flash / 2.6 / 2.6 Flash：30 秒 |
| 编码 | 16-bit PCM WAV，再 base64 |

超出任一限制都会在请求发出前被拒绝，错误信息里会写明真实限额。要用更长或更大
的素材，请上传到方舟素材库后传 `asset://` ID，或放到公网 URL。

**视频不能内联。** 方舟文档里 `content.video_url.url` 只接受**公网 URL** 与
**素材 ID**（`asset://`），没有 Base64 这一项；而图片和音频的同一字段都明确
支持 Base64。因此接 **Load Video** 到 `reference_video_N` 会在提交前直接报错。
请把片段上传到方舟素材库后用 **ArkSD Asset** 节点取 `asset://` ID，或放到
公网 URL 后传字符串。

本地视频的时长仍会按上表校验。其余要求由方舟在提交时校验，超出会作为 API
错误返回：

| 项 | 要求 |
|---|---|
| 容器与编码 | MP4（`video/mp4`）或 MOV（`video/quicktime`）；视频 H.264/AVC 或 H.265/HEVC；音频 AAC、MP3（MOV 另支持 PCM） |
| 分辨率 | 480p、720p、1080p、4K |
| 帧率 | 24–60 FPS |
| 宽高比 | 0.4–2.5 |
| 单边像素 | 300–6000 |
| 单段大小 | ≤ 200 MB |

音频 30 MB 是本插件的门槛：方舟对压缩后的原始音频限 15 MB，但解码后的波形
会被重新编码成不压缩的 WAV，直接套 15 MB 会误杀很多合理片段。这里放宽到
30 MB，既给 WAV 膨胀留了余量，又不至于把 64 MB 的请求体填满。

**不涉及格式转换，也不需要 ffmpeg。** ComfyUI 在节点拿到数据之前就已把各种
容器格式（mp4、mov、mp3、wav、flac、m4a）解码成内存中的值，因此不存在格式不
匹配的问题。音频之所以重新编码成 WAV，是因为方舟没有可以直接传递的内存表示；
WAV 不压缩，所以即使时长没超限，特别长的片段也可能先撞上体积上限。

各模型的参考素材数量上限：

| 模型 | 图片 | 视频 | 音频 |
|---|---|---|---|
| Seedance 2.5 | 30 | 10 | 10 |
| Seedance 2.6 | 30 | 10 | 10 |
| Seedance 2.6 Flash | 10 | 5 | 5 |
| Seedance 2.5 Flash | 10 | 5 | 5 |
| Seedance 2.0 / Fast / Mini | 9 | 3 | 3 |

### 本地图片会自动调整

方舟要求每张参考图不超过 30 MB，宽高比在 0.4–2.5 之间，单边在 300–6000
像素之间。`LoadImage` 的输出很容易超出这些范围，因此图片会被缩放并重新编码
直到合规，每次调整都会打日志：

```
[ArkSD] reference_image_0 resized 4096x4096 -> 2048x2048 (edge/ratio limit)
[ArkSD] reference_image_0 re-encoded as JPEG (size limit)
```

## 工作流示例

### 文生视频

```
ArkSD Seedance 2.5 ──VIDEO──> SaveVideo
```

### 图生视频

```
LoadImage ──IMAGE──> ArkSD Seedance 2.5.reference_image_0
ArkSD Seedance 2.5 ──VIDEO──> SaveVideo
```

### 使用素材（例如他人授权的真人人像）

```
ArkSD Asset ──asset──> ArkSD Seedance 2.5.reference_image_0
ArkSD Seedance 2.5 ──VIDEO──> SaveVideo
```

在提示词中按位置引用素材，例如 `image1`，不要直接写素材 ID。

### 该用哪个素材节点

| 你的情况 | 使用节点 |
|---|---|
| 素材属于你自己的账号 | **ArkSD Asset** —— 从列表选择，带缩略图 |
| 素材是别人授权给你的 | **ArkSD Asset (Manual ID)** —— 手填控制台里的素材 ID |

方舟的素材管理 API 只能看到你账号自己拥有的素材。方舟真人人像素材指南原文：

> Asset (Group) 管理 API 仅可查询、更新或删除用户所在账户内的素材组/素材，
> 其他账户授权使用的素材无法通过以上素材管理 API 进行查询、更新或删除操作。

视频生成 API 仍然接受这些 ID，所以 **ArkSD Asset (Manual ID)** 就是入口。
在方舟控制台的「我的 → 真人人像 → 授权给我的」中复制素材 ID 填入即可。该 ID
会被原样传为 `asset://<id>`，不做任何查询，因此不显示预览。

素材归属于方舟的**项目**。默认项目名为 `default`，但素材也可以放在命名项目
下。如果 **ArkSD Asset** 里看不到你的素材，请把 `project_name` 设为控制台里
显示的项目名。项目名填错时会静默返回空列表，不会报错。

`group_type` 选择器有三个取值：

| 取值 | 列出的内容 |
|---|---|
| `AIGC` | 你自己创建的虚拟人像素材 |
| `LivenessFace` | 真人人像素材，包含他人授权给你的 |
| `All` | 两者都包含 —— 节点会按类型各查一次再合并 |

方舟每次请求只接受一种 group type，所以 `All` 会产生两次 API 调用。

### 样片模式（Seedance 2.5）

Seedance 2.5 的 `draft` **默认开启**。开启期间节点界面上的 `resolution` 会
被锁定为 `480p`，因为方舟对样片只接受这一种分辨率。关闭它即可直接生成成片。

样片成片阶段方舟只接受 `1080p`，因此**要出 4k 必须关闭 `draft`**。

```
ArkSD Seedance 2.5（draft=true, resolution=480p）
    ├── VIDEO     -> 预览 480p 样片
    └── task_id   -> ArkSD Draft to Video -> VIDEO（1080p）-> SaveVideo
```

样片模式是两个独立计费的任务。样片任务 ID 的有效期取决于创建时间：2026 年
10 月 28 日 10:00（UTC+8）及之后创建的是 **14 天**，此前创建的仍是 7 天。
超期后无法再用该 ID 生成成片。
`ArkSD Draft to Video` 会自动复用样片阶段的提示词、参考素材、时长、宽高比、
随机种子和音频设置；它只允许你重新指定 `output_format`、`watermark`、
`return_last_frame`、`priority` 和 `execution_expires_after`。

### 非阻塞提交

```
ArkSD Seedance 2.5（non_blocking=true）──task_id──>（保存起来）
ArkSD Query Task（task_id=...）──VIDEO──> SaveVideo
```

### 用 ArkSD Last Frame 衔接片段

```
LoadVideo ──VIDEO──> ArkSD Last Frame ──IMAGE──> ArkSD Seedance 2.5.reference_image_0
```

该节点把最后一帧作为单张图片批次输出，因此上一段的结尾可以直接作为下一段的开头。
它只 seek 到接近末尾再解码，不做全量解码 —— 长视频全量解码会消耗数 GB 内存。

### 保存视频与音频编码

**背景**：在 Linux 下用 ComfyUI 出片，音轨默认是 aac。**DaVinci Resolve Studio 不接受
这种 aac** —— 导入后没有声音。换成 mp3 或 flac，容器用 mp4 或 mkv，Resolve 就能读。
官方 `SaveVideo` 的音频编码写死在 `video_types.py` 里（mp4 出 aac，webm 出 opus），
选 mkv 也只是换容器，音轨依旧是 aac。**ArkSD Save Video** 把音频编码的选择权交给你：

| 输入 | 默认 | 选项 |
|---|---|---|
| `container` | mp4 | mp4 / mkv |
| `video_codec` | **copy** | copy / h264 / h265 / av1 |
| `preset` | medium | fastest / fast / medium / slow / slowest |
| `crf` | 23 | 0–51 |
| `audio_codec` | **copy** | copy / flac / mp3 / aac |
| `quality` | V0 | V0 / 128k / 320k（仅选 mp3 时出现） |

- **copy 直出**：该轨道原样拷贝，不解码、不重编码（同 ffmpeg 的 `-c copy`）。`copy` + `copy` 就是纯转封装（remux），视频和音频码流都不变
- **只换音频**：`video_codec=copy` + `audio_codec=flac` 保留原始视频码流，只把音频转成 flac
- **只换视频**：`video_codec=h264` + `audio_codec=copy` 保留原始音频码流，只重编码视频
- **flac 固定 16-bit**，无损；mp4 和 mkv 都能装 flac
- **mp3** 的 `V0` 是可变码率（平均约 245 kbps），`128k` / `320k` 是固定码率
- **crf** 软编硬编共用同一个数字；`preset` 的五个名字在 CPU 和 NVIDIA 上都有效；选 `copy` 时两者被忽略
- 有 NVIDIA 显卡时自动用硬件编码，没有则回退到 CPU，无需手动切换
- 输出 `video` 原样透传，和官方节点一致

**给 DaVinci Resolve 用户**：`flac` 或 `mp3` + `mp4` 或 `mkv` 都能直接导入。
要无损存档选 `flac` + `mkv`；要兼容性最广选 `mp3 192k` + `mp4`。

```
ArkSD Seedance 2.5 ──VIDEO──> ArkSD Save Video
```

### 把种子写进文件名

`SaveVideo` 会在节点上内联预览并保存文件。要把种子写进文件名，把生成节点的
`seed` 输出经「转字符串」和「文本拼接」节点接到 `SaveVideo` 的
`filename_prefix` 即可。

## 素材列表缓存

素材列表会缓存 **5 分钟**。生成一个视频至少需要这么久，因此一次运行期间在方舟
控制台做的改动会在下一次运行时生效。勾选 **ArkSD Asset** 节点上的 `refresh`
可强制立即重新拉取。

## 修改凭据后需要重启

`customName` 下拉框是在启动时注册节点定义的那一刻生成的，这是 ComfyUI 的
限制。如果你在 `api_keys.json` 或 `ak_sk.json` 中新增或重命名了条目，需要重启
ComfyUI 才能看到。仅修改已有条目的密钥值则立即生效。

## 取消任务

方舟只允许取消仍处于**排队中**的任务。已经开始运行的任务无法取消。

- **生成节点正在等待时**，按 ComfyUI 的 **Cancel** 按钮。节点会取消远端的
  任务并停止等待。
- **对于其它任务**，使用 **ArkSD Task List** 节点上的 **Cancel** 按钮。它不
  经过执行队列，因此即使在 ComfyUI 队列繁忙时也能工作。

## 模型开通状态

没有 API 可以查询你的账号开通了哪些模型。如果你提交到未开通的模型，节点会
停止并给出写明模型名称的清晰错误。到方舟控制台（模型广场 → 对应 Seedance
模型 → 开通）开通后重试即可。

## 备注

- 任务 ID 和视频 URL 只保留有限时间。普通视频任务 ID 有效期为 7 天；Draft
  任务 ID 为 14 天（2026 年 10 月 28 日 10:00（UTC+8）之前创建的仍为 7 天）。
  超期后无法再用该 ID 查询或转成片。视频 URL 在 24 小时后失效，Seedance 2.5
  的视频 URL 有 100 次下载上限。
- 任务列表只显示最近 7 天的任务。
- Seedance 2.5 和 2.0 不接受直接上传含真人人脸的参考图或视频。请改用素材库中
  已授权的素材。

## 许可协议

MIT。见 [LICENSE](LICENSE)。
