# comfyui-arksd

English | [中文说明](README.md)

ComfyUI nodes for **Volcengine Ark (火山方舟)**: **Seedance 2.6(flash)/2.x** video
generation and **Seed Audio 1.5** audio generation.

Calls the Ark API directly over HTTP. Video uses the async task API and
supports Ark **assets** (`asset://<id>`) as reference images, videos, and
audio; audio uses the synchronous API and covers **text-to-audio, multimodal
reference-to-audio, audio separation, and video dubbing**.

> **Why the ArkSD Load nodes exist**: the official Load Image / Audio / Video
> nodes only see the root of `input/`, which gets hard to organize once there
> is more than a handful of files. **ArkSD Load Image / Audio / Video** read
> from any folder, recurse into subfolders, and show a thumbnail per row, so
> reference material can be kept in per-project folders. Only `input/` is
> allowed by default; reading other folders requires an explicit
> `ARKSD_LOAD_ROOTS` allowlist, described under "Loading from any folder".

> **Why ArkSD Save Video exists**: videos generated with ComfyUI on Linux carry an aac soundtrack.
> **DaVinci Resolve Studio rejects that aac**, so the clip imports silently. The same video with
> mp3 or flac audio in an mp4 or mkv container imports fine. The official Save Video node hardcodes
> the audio codec, so it cannot produce either; this node adds the choice.

## Features

- **ArkSD Load Image / Audio / Video**: load material from any folder, with subfolder recursion and a thumbnail per row, so references can be kept in per-project folders
- **ArkSD Save Video**: pick the audio codec when saving — **flac (default, 16-bit lossless)**, **mp3**, or **aac** — in an mp4 or mkv container. Built for Resolve users whose editor will not open an aac track.
- Seedance **2.6**, **2.6 Flash**, **2.5**, **2.5 Flash**, **2.0**, **2.0 Fast**, and **2.0 Mini** as separate nodes
- **Seed Audio 1.5** generation: **text-to-audio**, **multimodal reference-to-audio** (audio / image / video references), **audio separation** (up to 6 tracks), and **video dubbing** (30 languages, auto-translate or dub to a subtitle file)
- Audio nodes return subtitles (SRT / JSONL) and pair with **ArkSD Save Audio** (mp3 / flac / wav / ogg_opus) and **ArkSD Save Subtitle** to write them to disk
- Reference input by **asset id**, public URL, or a local ComfyUI image
- **Draft mode** for Seedance 2.5: a cheap 480p preview, then a 1080p final
- Blocking (wait for the video) and non-blocking (return the task id) modes
- A task list node that browses, auto-refreshes, and cancels queued tasks
  without going through the ComfyUI queue
- An asset picker with thumbnails, so you can see what you are selecting

## Preview

![preview](img/example.jpg)

## Installation

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/gornear/comfyui-arksd.git 
pip install -r comfyui-arksd/requirements.txt
```

Restart ComfyUI. The nodes appear under the `api node/ArkSD` category.

The only dependency is `httpx`, which ComfyUI already ships.

## Updating

```bash
cd ComfyUI/custom_nodes/comfyui-arksd
git pull
```

Then restart ComfyUI. Run `pip install -r requirements.txt` again only when
`requirements.txt` changed.

## Credentials

Two files, both git-ignored, both created by copying the matching `.example`
file. Credentials are read from files only — there are no credential input
widgets, because widget values are stored in the workflow JSON.

### `api_keys.json` — for video generation

Get an API key from the Ark console: <https://ark.volcengine.com/region:cn-beijing/apikey>

```json
[
  { "customName": "Ark-Main", "apiKey": "your-ark-api-key" }
]
```

### `ak_sk.json` — for the asset library

The asset API is a management-plane API and only accepts an Access Key /
Secret Key pair, not an API key. Get one from
<https://console.volcengine.com/iam/keymanage>.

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

You only need `ak_sk.json` if you want to use the **ArkSD Asset** node. The
generation nodes work with just `api_keys.json`.

## Nodes

Every generation node defaults to `duration` = 5 seconds; use `-1` to let the
model pick, or set it explicitly.

Each generation node outputs `VIDEO`, `seed` (INT), `task_id` (STRING), and
`last_frame` (IMAGE). `last_frame` is only filled when `return_last_frame` is
on. When it is off, the `last_frame` output is **blocked**: any node connected
to it is skipped with an explanatory message instead of crashing on an empty
value. Disconnect it, or turn `return_last_frame` on.

| Node | What it does |
|---|---|
| **ArkSD Asset** | Pick an asset from your Ark library; outputs `asset://<id>` |
| **ArkSD Asset (Manual ID)** | Type an asset id directly; for authorized assets the list cannot show |
| **ArkSD Seedance 2.5** | Seedance 2.5 generation, including draft mode (supports 4k) |
| **ArkSD Seedance 2.5 Frames** | First-frame and first/last-frame generation; both empty means text-to-video |
| **ArkSD Seedance 2.5 Flash** | Quality close to 2.5, roughly twice the speed and cheaper, 480p/720p only |
| **ArkSD Seedance 2.6** | Seedance 2.6 generation, no 480p and no draft mode, with web search (720p/1080p/4k) |
| **ArkSD Seedance 2.6 Frames** | 2.6 first-frame and first/last-frame generation; both empty means text-to-video |
| **ArkSD Seedance 2.6 Flash** | The value version of 2.6: faster and cheaper, 480p/720p/1080p |
| **ArkSD Seedance 2.0** | Seedance 2.0 generation (supports 4k) |
| **ArkSD Seedance 2.0 Fast** | Cheaper and faster, 480p/720p |
| **ArkSD Seedance 2.0 Mini** | Lowest cost, 480p/720p |
| **ArkSD Draft to Video** | Turn a draft task id into the 1080p final |
| **ArkSD Query Task** | Fetch one task by id and wait for its video; outputs the video, seed, status, and the task id |
| **ArkSD Last Frame** | Read the last frame of a video without decoding all of it |
| **ArkSD Paint** | Paint on an image inside the node (brush / eraser, size, color, undo) and output the flattened result |
| **ArkSD Save Video** | Save a video with selectable copy / h264 / h265 / av1 video and copy / flac / mp3 / aac audio codecs |
| **ArkSD Task List** | Browse, auto-refresh, page through, and cancel tasks (UI only) |
| **ArkSD LLM** | Call Ark's chat completions endpoint; returns text, up to 5 images |
| **ArkSD Texts** | Concatenate up to 10 text inputs into one string |
| **ArkSD Audio** | Seed Audio 1.5 text-to-audio / reference-to-audio; one audio track |
| **ArkSD Audio Separate** | Seed Audio 1.5 audio separation; up to 6 tracks (list) |
| **ArkSD Audio Dub** | Seed Audio 1.5 video dubbing; audio, optional video, subtitles |
| **ArkSD Save Audio** | Save audio as mp3 / flac / wav / ogg_opus; accepts a list |
| **ArkSD Save Subtitle** | Save subtitles as srt / jsonl, format auto-detected |
| **ArkSD Load Image** | Load an image from any folder, dropdown with thumbnails |
| **ArkSD Load Audio** | Load audio from any folder, dropdown with icons and a player |
| **ArkSD Load Video** | Load a video from any folder, dropdown with thumbnails |

### Seedance 2.5 first / last frame

Ark defines first-frame generation, first/last-frame generation, and
omni-reference generation as **three mutually exclusive scenarios that cannot be
mixed**. The frame capability therefore gets its own node, **ArkSD Seedance 2.5
Frames**, which exposes no `reference_*` inputs, so a conflicting combination
cannot be built in the first place.

- `first_frame` / `last_frame` each accept an IMAGE or an `asset://` / URL string
- `ratio` is fixed to `adaptive` (the only value Ark accepts here), so it is not
  an input
- `omni_reference_task_type` is never sent; that parameter belongs to reference
  generation only
- Leaving both frames empty runs text-to-video

### Seedance 2.5 Flash

`doubao-seedance-2-5-flash-261115` is the value tier of Seedance 2.5: quality
close to 2.5, roughly twice the generation speed, and about 34% cheaper, aimed
at batch production.

Differences from Seedance 2.5:

- **480p / 720p** only, with no 1080p or 4k (the 2.5 flagship goes up to 4k);
- reference limits are **10 images / 5 videos / 5 audios** (2.5 allows 30 / 10 / 10);
- **no draft mode**, so the node has no `draft` input.

The 30 s duration limit matches Seedance 2.5.

### Seedance 2.6

`doubao-seedance-2-6-261215` is the successor to Seedance 2.5. Its capabilities
match 2.5 with three differences:

- **no 480p**: resolutions are **720p / 1080p / 4k** only;
- **no draft mode**, so the node has no `draft` input;
- it supports **web search** (see below).

Reference limits (30 images / 10 videos / 10 audios) and the 30 s duration limit
match 2.5. As with 2.5, first/last-frame generation gets its own node,
**ArkSD Seedance 2.6 Frames**.

### Web search

Seedance 2.6, the 2.5 series, and the 2.0 series all support the **web search
tool**. The node's `web_search` switch is off by default; when on, the model
**decides on its own** whether to search the web for time-sensitive content
(products, weather, news) and folds the result into the video. It improves
freshness but **adds latency**.

The request field is `"tools": [{"type": "web_search"}]`. The actual number of
searches appears in the Ark console when you query the task
(`usage.tool_usage.web_search`); `0` means no search was triggered.

## Audio generation (Seed Audio 1.5)

`doubao-seed-audio-1-5-261128` exposes four mutually exclusive capabilities
through Ark's **synchronous** `POST /api/v3/contents/generations` endpoint.
Result URLs expire after 24 hours and allow at most 100 downloads, so the nodes
download every artifact in the same execution.

| Capability | Node | Input | Output |
|---|---|---|---|
| Text to audio | **ArkSD Audio** (`task_type=text`) | prompt | 1 track |
| Reference to audio | **ArkSD Audio** (`task_type=reference`) | prompt + audio (≤6) / image (1) / video (1) | 1 track |
| Audio separation | **ArkSD Audio Separate** | prompt + 1 audio | up to 6 tracks |
| Video dubbing | **ArkSD Audio Dub** | 1 video | audio + optional video + subtitles |

### ArkSD Audio

- `task_type=text` sends the prompt only; `reference` adds reference material.
- Reference audio accepts a ComfyUI `AUDIO` (inlined as WAV) or a URL /
  `speaker://` / `file://` string, up to 6 clips of 30 s each.
- A reference image **cannot** be combined with reference audio or video (Ark
  limit).
- A reference video must be a URL; a local file is refused with guidance.
- `output_format` is `wav` / `mp3` / `ogg_opus` (raw `pcm` is not offered:
  it has no container header and cannot be decoded).
- `audio_config` adjusts speed / volume / pitch / sample rate. The
  `sample_rate` input follows `output_format`: `ogg_opus` offers only 48000
  (the only value that format supports).
- `include_subtitles` is `none` / `srt` / `jsonl` / `both`; subtitles are
  returned as text and connect straight to **ArkSD Save Subtitle**.
- The output is a single `AUDIO`, so it connects to any native audio node.

> To generate speech you must write the exact lines in the prompt, or Ark
> returns an error.

### ArkSD Audio Separate

- Takes one audio (`AUDIO` or URL) and a prompt describing the split.
- The `audio` output is a **list** of up to 6 tracks; `track_info` describes
  each track's type (`speaker` / `sfx` / `bgm` / `composite`) and content.
- A list output only connects to list-input nodes such as **ArkSD Save Audio**.
- Separation does not accept `audio_config`, so the node has no such inputs.

### ArkSD Audio Dub

- Takes one video URL (HTTP(S) or `tos://`); **no prompt** is accepted.
- By default it auto-translates: it recognizes the original speech, translates
  it into `target_language`, dubs it, and returns both translated and original
  subtitles.
- Supplying `custom_subtitle` (an SRT file URL) skips translation and dubs
  strictly to that text and timeline; no subtitles are returned in that mode.
- `custom_subtitle` and `glossaries` (terms / hotwords) are mutually exclusive;
  setting both raises an error.
- `dialogue_enhancement` is `off` / `low` / `medium` / `high`, lowering the
  background to make the voice stand out.
- `include_video` also returns the video with the dubbed audio.
- `include_subtitles` defaults to `srt`, requesting both the translated
  (`subtitles`) and original (`subtitles_source`) subtitles; with
  `custom_subtitle` Ark returns no subtitles, so the setting is ignored.

### ArkSD Save Audio

- Accepts an `AUDIO` **list** and writes every track in one run.
- Formats are `mp3` / `flac` / `wav` / `ogg_opus`, defaulting to `mp3` + `V0`. The
  `quality` input follows the format: `flac` and `wav` are lossless and have none,
  while `mp3` and `ogg_opus` each show only their valid levels.
- `wav` is 16-bit PCM and lossless.
- Separated tracks get a type suffix, e.g. `audio/ComfyUI-sfx_00001.mp3`.
- `ogg_opus` is resampled to 48000 Hz automatically.

### ArkSD Save Subtitle

- Writes subtitle text to `output/` (or `temp/`).
- With `format=auto` the type is detected from the content: SRT when it
  contains `-->`, otherwise JSONL.
- An empty input is **skipped** (no file, no error), since the upstream node
  may not have requested subtitles.

## Text generation

**ArkSD LLM** calls Ark's OpenAI-compatible `/chat/completions` endpoint. The
endpoint is fixed to Ark and the credential is taken from `api_keys.json`, so
there is no api url or api key widget and no secret ends up in the workflow
file.

The `model` field starts empty. A dropdown next to it lists the Ark model
catalog (from `GET /api/v3/models`, grouped by domain, with `Shutdown` and
`Retiring` models hidden); picking one fills the field, and you can still type
any id or an `ep-` endpoint id by hand. The catalog is platform-wide, not the set of models your account
has opened: choosing one you have not opened makes the request fail with
`ModelNotOpen`, and the error tells you to open it in the Ark console.

Inputs mirror the reference node: `system_prompt`, `prompt`, `temperature`,
`top_k`, `top_p`, `presence_penalty`, `frequency_penalty`, `max_tokens`,
`timeout`, up to 5 optional images, and three image-encoding limits. `top_k` is
only sent when it is greater than 0. Images are converted to JPEG and shrunk
until they fit `image_max_kb`.

**ArkSD Texts** concatenates up to 10 text slots with an optional delimiter,
which is handy for building a prompt out of generated pieces.

```
ArkSD LLM ──text──> ArkSD Texts ──text──> ArkSD Seedance 2.5.prompt
```

## Reference inputs

### Loading from any folder

The official Load Image / Load Audio / Load Video nodes only see the root of
`input/`. These three ArkSD nodes read from **any folder** (default `input/`):

| Input | Meaning |
|---|---|
| `location` | Folder path. Empty means `input/`; an absolute path is allowed, or click the **pick folder** button for a native picker |
| `recursive` | Scan subfolders, on by default |
| `max_depth` | How many levels to recurse, default 1 (`location/a/file` is reached, one level deeper is not) |

The dropdown shows a thumbnail per row (image/video) or a note icon (audio);
selecting a file shows a preview on the node.

> **Performance note**: the list loads a thumbnail for every row. A folder with
> many files (especially with recursion on) makes the list slow to open, and it
> can stutter. Keep `max_depth` small, or split material into smaller
> subfolders.

**Allowed roots**: `input/` is always allowed. To read other folders, set the
`ARKSD_LOAD_ROOTS` environment variable, with paths separated by the platform
separator:

- Linux / macOS (`:`): `export ARKSD_LOAD_ROOTS=/mnt/nas/refs:/data/assets`
- Windows (`;`): `set ARKSD_LOAD_ROOTS=D:\assets;E:\refs` (do **not** add quotes; `set` keeps them in the value)

`ARKSD_LOAD_ROOTS` adds folders on top of `input/`; it does not replace it.

> **Security note (please read)**: `location` can point at any folder inside
> the allowed roots, and those files are readable by **anyone who can reach the
> ComfyUI server port**.
>
> - **Do not add a whole disk, your home directory, or any folder with
>   sensitive data to `ARKSD_LOAD_ROOTS`**; add only the material folders you
>   actually mean to share.
> - **If ComfyUI listens on `0.0.0.0` or is exposed through nginx or similar**,
>   anyone who can reach that port can **list and download** files in those
>   folders. Put authentication (basic auth / OAuth) and source-IP limits in
>   front of it.
> - **The folder picker opens on the machine running the ComfyUI process**, so
>   it is for local use only. Over a remote connection the window appears on the
>   server (the user cannot see it), and the endpoint has no authentication, so
>   it can be triggered repeatedly.
> - **You are responsible** for any data exposure or security problem caused by
>   exposing `ARKSD_LOAD_ROOTS` or listening on a public interface.

| Slot | Accepts | Notes |
|---|---|---|
| `reference_image_N` | `IMAGE` or `STRING` | A `LoadImage` output is converted to base64 automatically |
| `reference_video_N` | `VIDEO` or `STRING` | Must be an `asset://<id>` or a public URL; a `LoadVideo` output is refused before submitting, with both ways forward named |
| `reference_audio_N` | `AUDIO` or `STRING` | A `LoadAudio` output is inlined as WAV within the limits below; a string is an `asset://<id>` or a public URL |

All three slots accept either a ComfyUI value or a string. When a string is
connected it is used as-is: an `asset://<id>`, a public URL, or a `data:` URI.

### Local audio references

Audio can be connected straight from **Load Audio**. It is inlined as base64
only when it passes both gates:

| Gate | Audio |
|---|---|
| Size | 30 MB |
| Duration | Seedance 2.0 / Fast / Mini: 15 s<br>Seedance 2.5 / 2.5 Flash / 2.6 / 2.6 Flash: 30 s |
| Encoding | 16-bit PCM WAV, then base64 |

Anything over a limit is refused before the request is sent, with the real
limit named in the error. To use longer or larger footage, upload it to your
Ark asset library and pass the `asset://` id, or host it at a public URL.

**Video cannot be inlined.** In Ark's docs, `content.video_url.url` accepts a
**public URL** or an **asset id** (`asset://`) only — unlike `image_url.url`
and `audio_url.url`, both of which also list a Base64 form. Connecting
**Load Video** to `reference_video_N` therefore fails before submitting.
Upload the clip to your Ark asset library and read the `asset://` id with
**ArkSD Asset**, or host it publicly and pass that string.

A local video's duration is still gated as in the table above. Ark checks the
rest on submit and returns an API error when it does not match:

| Item | Requirement |
|---|---|
| Container and codec | MP4 (`video/mp4`) or MOV (`video/quicktime`); H.264/AVC or H.265/HEVC video, AAC or MP3 audio (MOV also allows PCM) |
| Resolution | 480p, 720p, 1080p, 4K |
| Frame rate | 24–60 FPS |
| Aspect ratio | 0.4–2.5 |
| Edge length | 300–6000 px |
| Size | at most 200 MB per clip |

The 30 MB audio cap is this plugin's gate: Ark allows 15 MB for the compressed
original, but the decoded waveform is re-encoded as uncompressed WAV, so 15 MB
would refuse clips that would otherwise fit. The relaxed cap leaves room for
WAV inflation without filling the 64 MB request body.

**No format conversion and no ffmpeg are involved.** ComfyUI decodes whatever
container you load (mp4, mov, mp3, wav, flac, m4a) into an in-memory value
before the node sees it, so there is no format mismatch to resolve. Audio is
re-encoded to WAV because Ark has no in-memory representation to pass through;
WAV is uncompressed, so a very long clip can reach the size cap even when it is
inside the duration cap.

Reference limits per model:

| Model | Images | Videos | Audio |
|---|---|---|---|
| Seedance 2.5 | 30 | 10 | 10 |
| Seedance 2.6 | 30 | 10 | 10 |
| Seedance 2.6 Flash | 10 | 5 | 5 |
| Seedance 2.5 Flash | 10 | 5 | 5 |
| Seedance 2.0 / Fast / Mini | 9 | 3 | 3 |

### Local images are adjusted automatically

Ark requires each reference image to be at most 30 MB, with an aspect ratio
between 0.4 and 2.5 and each edge between 300 and 6000 px. A `LoadImage`
output can easily exceed that, so images are scaled and re-encoded until they
fit, and every adjustment is logged:

```
[ArkSD] reference_image_0 resized 4096x4096 -> 2048x2048 (edge/ratio limit)
[ArkSD] reference_image_0 re-encoded as JPEG (size limit)
```

## Workflows

### Text to video

```
ArkSD Seedance 2.5 ──VIDEO──> SaveVideo
```

### Image to video

```
LoadImage ──IMAGE──> ArkSD Seedance 2.5.reference_image_0
ArkSD Seedance 2.5 ──VIDEO──> SaveVideo
```

### Using an asset (for example an authorized real-person portrait)

```
ArkSD Asset ──asset──> ArkSD Seedance 2.5.reference_image_0
ArkSD Seedance 2.5 ──VIDEO──> SaveVideo
```

In the prompt, refer to the asset by its position, for example `image1`, not by
its asset id.

### Which asset node to use

| Your situation | Node |
|---|---|
| The asset belongs to your own account | **ArkSD Asset** — browse the list, pick with a thumbnail |
| Another account authorized the asset to you | **ArkSD Asset (Manual ID)** — type the id from the Ark console |

Ark's asset management API can only see assets your own account owns. From the
Ark real-person asset guide:

> Asset (Group) management APIs can only query, update, or delete asset groups
> and assets inside the user's own account. Assets authorized by other accounts
> cannot be queried, updated, or deleted through these APIs.

The video generation API still accepts those ids, so **ArkSD Asset (Manual ID)**
is the way in. Copy the asset id from the Ark console under
"My → Real-person portrait → Authorized to me" and paste it there. It is passed
through as `asset://<id>` with no lookup, so no preview is shown.

Assets live inside an Ark **project**. The default project is called
`default`, but assets can live in a named project. If your assets do not show up
in **ArkSD Asset**, set `project_name` to the project shown in the Ark console.
A wrong project returns an empty list without an error.

The `group_type` selector has three values:

| Value | What it lists |
|---|---|
| `AIGC` | Virtual-avatar assets you created |
| `LivenessFace` | Real-person assets, including ones another account authorized to you |
| `All` | Both — the node issues one query per type and merges the results |

Ark accepts only one group type per request, so `All` costs two API calls.

### Draft mode (Seedance 2.5)

`draft` is **on by default** for Seedance 2.5. While it is on, `resolution` is
locked to `480p` in the node UI, because Ark rejects any other resolution for a
draft. Turn it off to generate the final video directly.

Ark only accepts `1080p` for the final pass of a draft, so **4k requires draft
to be off**.

```
ArkSD Seedance 2.5 (draft=true, resolution=480p)
    ├── VIDEO     -> preview the 480p draft
    └── task_id   -> ArkSD Draft to Video -> VIDEO (1080p) -> SaveVideo
```

Draft mode is two separately billed tasks. The draft task id is valid for **14
days** when created on or after 2026-10-28 10:00 (UTC+8), and 7 days for drafts
created before that. An expired draft id can no longer produce a final video.
`ArkSD Draft to Video` reuses the draft's prompt, references, duration,
ratio, seed, and audio setting automatically; it only lets you re-specify
`output_format`, `watermark`, `return_last_frame`, `priority`, and
`execution_expires_after`.

### Non-blocking submission

```
ArkSD Seedance 2.5 (non_blocking=true) ──task_id──> (save it)
ArkSD Query Task (task_id=...) ──VIDEO──> SaveVideo
```

### Saving a video and its audio codec

**The problem**: a video generated by ComfyUI on Linux carries an aac soundtrack, and
**DaVinci Resolve Studio will not accept that aac** — the clip imports without audio. The same
video with mp3 or flac audio in an mp4 or mkv container plays fine. The official `SaveVideo` node
hardcodes the audio codec in `video_types.py` (aac for mp4, opus for webm), so choosing mkv only
changes the container and leaves the soundtrack as aac. **ArkSD Save Video** hands you the choice:

| Input | Default | Options |
|---|---|---|
| `container` | mp4 | mp4 / mkv |
| `video_codec` | **copy** | copy / h264 / h265 / av1 |
| `preset` | medium | fastest / fast / medium / slow / slowest |
| `crf` | 23 | 0–51 |
| `audio_codec` | **copy** | copy / flac / mp3 / aac |
| `quality` | V0 | V0 / 128k / 320k (only shown for mp3) |

- **copy keeps the track** without decoding or re-encoding (like ffmpeg's `-c copy`). `copy` + `copy` is a pure remux: both bitstreams are unchanged
- **Audio only**: `video_codec=copy` + `audio_codec=flac` keeps the original video bitstream and converts only the audio
- **Video only**: `video_codec=h264` + `audio_codec=copy` keeps the original audio bitstream and re-encodes only the video
- **flac is 16-bit** and lossless; both mp4 and mkv carry it
- **mp3** `V0` is variable bitrate at roughly 245 kbps; `128k` and `320k` are constant bitrate
- **crf** is one number shared by hardware and software encoding; all five `preset` names exist on both CPU and NVIDIA encoders; both are ignored when `copy` is chosen
- NVIDIA hardware encoding is used automatically when available, with a CPU fallback, so there is nothing to switch
- The `video` output passes the input through unchanged, like the official node

**For DaVinci Resolve**: any of `flac` or `mp3` with `mp4` or `mkv` imports directly. Pick
`flac` + `mkv` for a lossless archive, or `mp3 192k` + `mp4` for the widest compatibility.

```
ArkSD Seedance 2.5 ──VIDEO──> ArkSD Save Video
```

### Chaining clips with ArkSD Last Frame

```
LoadVideo ──VIDEO──> ArkSD Last Frame ──IMAGE──> ArkSD Seedance 2.5.reference_image_0
```

The node emits the final frame as a one-image batch, so one clip's ending can
start the next one. It seeks near the end instead of decoding the whole file,
which matters because a full decode of a long clip costs gigabytes of RAM.

### Putting the seed in the filename

`SaveVideo` renders an inline preview and saves the file. To include the seed
in the filename, connect the node's `seed` output through a convert-to-string
and a text concatenate node into `SaveVideo`'s `filename_prefix`.

## Asset list cache

The asset list is cached for **5 minutes**. Generating a video takes at least
that long, so a change you make in the Ark console during a run is picked up on
the next run. Toggle `refresh` on the **ArkSD Asset** node to force an
immediate re-fetch.

## Changing credentials requires a restart

The `customName` dropdowns are built when the node definitions are registered at
startup, which is a ComfyUI limitation. If you add or rename an entry in
`api_keys.json` or `ak_sk.json`, restart ComfyUI for it to appear. Editing only
the secret value of an existing entry takes effect immediately.

## Cancelling tasks

Ark only allows cancelling a task while it is still **queued**. A task that has
started running cannot be cancelled.

- **While a generation node is waiting**, press ComfyUI's **Cancel** button.
  The node cancels the remote task and stops waiting.
- **For any other task**, use the **Cancel** button on the **ArkSD Task List**
  node. It works even while the ComfyUI queue is busy, because it does not go
  through the execution queue.

## Model availability

There is no API that reports which models your account has opened. If you
submit to a model you have not opened, the node stops with a clear error naming
the model. Open it in the Ark console (Model Square → the Seedance model →
Open) and retry.

## Notes

- Task ids and video URLs are only kept for a limited time. A regular video task
  id is valid for 7 days; a draft task id is valid for 14 days (7 days for
  drafts created before 2026-10-28 10:00 UTC+8). An expired id can no longer be
  queried or turned into a final video. Video URLs expire after 24 hours, and
  Seedance 2.5 video URLs have a 100-download limit.
- The task list only shows the last 7 days of tasks.
- Seedance 2.5 and 2.0 do not accept reference images or videos containing a
  real human face directly. Use an authorized asset from your asset library
  instead.

## License

MIT. See [LICENSE](LICENSE).
