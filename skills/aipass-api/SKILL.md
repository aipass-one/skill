---
name: aipass-api
description: Call text, image, image-edit, speech, transcription, embedding, decision, and video models through AI Pass with a developer API key or an existing app funding key. Use for personal scripts, internal tools and server jobs. Use aipass-app-credit to set up developer-paid model calls or per-user attribution. For products whose end users should connect and fund their own AI usage, use aipass-integration instead.
---

# AI Pass API: Complete Skill

Choose the credential by who pays.

- For an app that pays for AI, including Fal images and video, use the backend’s existing `AIPASS_FUNDING_KEY`. An agent can start owner approval when the key is missing. Key-only server jobs appear as **App usage**. Pass a verified app subject or the app-funded OAuth token to attribute a call to a user. [App Funding](../aipass-app-credit/SKILL.md)
- For a personal script or internal tool with a developer API key, use `AIPASS_API_KEY`.
- For a product where customers pay from their own AI Pass wallets, use the user-funded OAuth integration. [AI Pass integration](https://aipass.one/skills/aipass-integration/SKILL.md)

## Auth

Use `Authorization: Bearer <server key>` on public model routes. The Fal SDK also accepts `Authorization: Key <server key>` on both AI Pass Fal routes. Keep the chosen credential on the backend. The examples below read `AIPASS_API_KEY` for personal API access. When implementing App Funding, read `AIPASS_FUNDING_KEY` in its place and include the user attribution on every call made for an app user.

## Base URL
`https://aipass.one/v1`

The shared `/v1` resource API selects API-key authentication from the bearer
token. Existing `/apikey/v1` URLs remain supported as compatibility aliases.

## List Available Models

The default response is the OpenAI-compatible `{ "object": "list", "data": [...] }` envelope. Filter by catalog metadata instead of provider-name patterns:

```bash
curl -sS "https://aipass.one/v1/models?type=image&method=image_generation" \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  | jq -r '.data[].id'
```

The explicit compatibility query `?detailed=false` returns the historical string array.

---

## Recommended Stable IDs

Confirm each ID through runtime discovery before use.

### Text Generation (Chat Completions)
| Model | Notes |
|-------|-------|
| `gpt-5-nano` | Cheapest, simple tasks |
| `gpt-5-mini` | Good balance, recommended default |
| `gpt-5` | Premium OpenAI |
| `gpt-5.1` | Latest OpenAI |
| `gpt-5.1-codex` | Code-optimized |
| `gpt-5.1-codex-mini` | Code-optimized, cheaper |
| `claude-opus-4-6` | Anthropic best (reasoning, code) |
| `claude-sonnet-4-5` | Anthropic premium |
| `claude-haiku-4-5` | Anthropic fast/cheap |
| `gemini-2.5-flash` | Google fast |
| `gemini-2.5-flash-lite` | Google cheapest |
| `gemini-2.5-pro` | Google premium |
| `gemini-3.1-pro-preview` | Google latest |
| `gemini-3-flash-preview` | Google latest fast |
| `gemma-3-27b-it` | Google open model |

### Image Generation
| Model | Notes |
|-------|-------|
| `flux-pro-v1.1` | Fast, good quality (~$0.05) |
| `flux-pro-v1.1-ultra` | High quality |
| `imagen-4-ultra` | Google's best |
| `dall-e-3` | DALL-E 3 |
| `gpt-image-1` | OpenAI native image gen |
| `gpt-image-1-mini` | OpenAI image gen, cheaper |
| `recraft-v3` | Design-focused |
| `seedream-v3` | ByteDance |
| `dreamina-v3.1` | ByteDance |

### Image Editing
| Model | Notes |
|-------|-------|
| `gemini-3-pro-image-preview` | Best for editing (via chat completions) |
| `gemini-2.5-flash-image-preview` | Faster, cheaper editing |

### Text-to-Speech
| Model | Notes |
|-------|-------|
| `tts-1` | Standard quality |
| `tts-1-hd` | High quality |
| `gpt-4o-mini-tts` | OpenAI mini TTS |

### Text Embeddings
| Model | Notes |
|-------|-------|
| `text-embedding-3-small` | Fast, cheap, 1536 dimensions |
| `text-embedding-3-large` | Higher quality, 3072 dimensions |

### Audio (Speech-to-Text + Audio Understanding)
| Model | Notes |
|-------|-------|
| `whisper-1` | Transcription |
| `gpt-4o-audio-preview` | Audio understanding |

### Video Generation
| Model | Notes |
|-------|-------|
| `veo-3.0-fast-generate-preview` | Fast video |
| `veo-3.0-generate-preview` | Quality video |
| `veo-3.1-fast-generate-preview` | Latest fast video |
| `sora-2` | OpenAI video |
| `sora-2-pro` | OpenAI premium video |

---

## 1. Text Generation (Chat Completions)

**Endpoint:** `POST /v1/chat/completions`

```bash
curl -s -X POST https://aipass.one/v1/chat/completions \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-5-mini",
    "messages": [
      {"role": "system", "content": "You are a helpful assistant."},
      {"role": "user", "content": "Your prompt here"}
    ]
  }'
```

**Response:** `response.choices[0].message.content`

### Python
```python
import requests, os
AIPASS_API_KEY = os.environ["AIPASS_API_KEY"]

def chat(prompt, model="gpt-5-mini", system="You are a helpful assistant."):
    r = requests.post("https://aipass.one/v1/chat/completions",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={"model": model, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt}
        ]})
    return r.json()["choices"][0]["message"]["content"]
```

---

## 2. Image Generation

**Endpoint:** `POST /v1/images/generations`

```bash
curl -s -X POST https://aipass.one/v1/images/generations \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "flux-pro-v1.1",
    "prompt": "A cute monster with big eyes and small horns, digital art",
    "size": "1024x1024",
    "n": 1
  }'
```

**Response:** `response.data[0].url` (image URL) or `response.data[0].b64_json` (base64)

### Python
```python
def generate_image(prompt, model="flux-pro-v1.1", size="1024x1024"):
    r = requests.post("https://aipass.one/v1/images/generations",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={"model": model, "prompt": prompt, "size": size, "n": 1})
    return r.json()["data"][0]["url"]
```

### Download image
```bash
URL=$(curl -s -X POST https://aipass.one/v1/images/generations \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"flux-pro-v1.1","prompt":"your prompt","size":"1024x1024","n":1}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['data'][0]['url'])")
curl -s "$URL" -o output.png
```

---

## 3. Image Editing

**Endpoint:** `POST /v1/chat/completions` (routes through chat completions for Gemini image models)

⚠️ **Note:** The `/v1/images/edits` endpoint has a known bug. Use chat completions with base64 image instead.

```python
import base64

def edit_image(image_path, prompt, model="gemini-3-pro-image-preview"):
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    
    ext = image_path.rsplit(".", 1)[-1].lower()
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")
    
    r = requests.post("https://aipass.one/v1/chat/completions",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                ]
            }]
        })
    return r.json()["choices"][0]["message"]["content"]
```

### Bash
```bash
B64=$(base64 -w0 input.png)
curl -s -X POST https://aipass.one/v1/chat/completions \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gemini-3-pro-image-preview",
    "messages": [{"role": "user", "content": [
      {"type": "text", "text": "Remove the background"},
      {"type": "image_url", "image_url": {"url": "data:image/png;base64,'$B64'"}}
    ]}]
  }'
```

---

## 4. Text-to-Speech

**Endpoint:** `POST /v1/audio/speech`

**Voices:** `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer`

```bash
curl -s -X POST https://aipass.one/v1/audio/speech \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "tts-1",
    "input": "Hello, this is AI Pass speaking!",
    "voice": "nova"
  }' --output speech.mp3
```

### Python
```python
def text_to_speech(text, voice="nova", model="tts-1", output="speech.mp3"):
    r = requests.post("https://aipass.one/v1/audio/speech",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={"model": model, "input": text, "voice": voice})
    with open(output, "wb") as f:
        f.write(r.content)
    return output
```

---

## 5. Audio Transcription (Speech-to-Text)

**Endpoint:** `POST /v1/audio/transcriptions`

**Formats:** mp3, mp4, mpeg, mpga, m4a, wav, webm, ogg

```bash
curl -s -X POST https://aipass.one/v1/audio/transcriptions \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -F "file=@audio.mp3" \
  -F "model=whisper-1" \
  -F "language=en"
```

**Response:** `response.text`

### Python
```python
def transcribe(file_path, language="en"):
    with open(file_path, "rb") as f:
        r = requests.post("https://aipass.one/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {AIPASS_API_KEY}"},
            files={"file": f},
            data={"model": "whisper-1", "language": language})
    return r.json()["text"]
```

---

## 6. Video Generation (Async)

**Endpoint:** `POST /v1/videos`

Video generation is async: start, poll, download.

```python
import time

def generate_video(prompt, model="veo-3.1-fast-generate-preview", seconds=5):
    # Start
    r = requests.post("https://aipass.one/v1/videos",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={"model": model, "prompt": prompt, "seconds": seconds})
    video_id = r.json()["videoId"]
    
    # Poll
    while True:
        status = requests.get(f"https://aipass.one/v1/videos/{video_id}/status",
            headers={"Authorization": f"Bearer {AIPASS_API_KEY}"}).json()
        if status["status"] == "completed":
            return status["downloadUrl"]
        elif status["status"] == "failed":
            raise Exception(f"Failed: {status}")
        time.sleep(5)
```

### Bash
```bash
# Start video generation
VIDEO_ID=$(curl -s -X POST https://aipass.one/v1/videos \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"veo-3.1-fast-generate-preview","prompt":"A monster dancing in the rain","seconds":5}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['videoId'])")

# Poll status
curl -s "https://aipass.one/v1/videos/$VIDEO_ID/status" \
  -H "Authorization: Bearer $AIPASS_API_KEY"
```

---

## Quick Reference

| Feature | Endpoint | Recommended Model | Response |
|---------|----------|-------------------|----------|
| Text gen | `POST /chat/completions` | `gpt-5-mini` | `.choices[0].message.content` |
| Image gen | `POST /images/generations` | `flux-pro-v1.1` | `.data[0].url` |
| Image edit | `POST /chat/completions` | `gemini-3-pro-image-preview` | base64 in content |
| TTS | `POST /audio/speech` | `tts-1` | binary audio |
| STT | `POST /audio/transcriptions` | `whisper-1` | `.text` |
| Video | `POST /videos` | `veo-3.1-fast-generate-preview` | async → poll → `.downloadUrl` |
| Embeddings | `POST /embeddings` | `text-embedding-3-small` | `.data[0].embedding` |
| Decisions | `POST /apikey/v1/decisions` | Discover `type=decision` | `.answers` |
| List models | `GET /models` | None | `.data[].id` |

## 7. Text Embeddings

**Endpoint:** `POST /v1/embeddings`

```bash
curl -s -X POST https://aipass.one/v1/embeddings \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "text-embedding-3-small",
    "input": "Your text to embed"
  }'
```

**Response:** `response.data[0].embedding` (array of floats)

### Python
```python
def embed(text, model="text-embedding-3-small"):
    r = requests.post("https://aipass.one/v1/embeddings",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={"model": model, "input": text})
    return r.json()["data"][0]["embedding"]

# Batch embedding
def embed_batch(texts, model="text-embedding-3-small"):
    r = requests.post("https://aipass.one/v1/embeddings",
        headers={"Authorization": f"Bearer {AIPASS_API_KEY}", "Content-Type": "application/json"},
        json={"model": model, "input": texts})
    return [d["embedding"] for d in r.json()["data"]]
```

---

## 8. Decisions

Use decisions for classification, routing, moderation, scoring, or yes/no checks. Discover current IDs with `GET /v1/models?type=decision`. Catalog type and capability are `decision`; the method is `decisions`.

```bash
curl -sS "https://aipass.one/v1/models?type=decision" \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  | jq -r '.data[].id'
```

**Endpoint:** `POST /apikey/v1/decisions`

Example model ID only: `jev-1.14` (TypeSafe Jev). Confirm availability through discovery before use.

```bash
curl -sS -X POST https://aipass.one/apikey/v1/decisions \
  -H "Authorization: Bearer $AIPASS_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "jev-1.14",
    "state": "My integration is broken and I am unhappy.",
    "questions": {
      "team": {"type":"choice","instructions":"Pick a team","criteria":{"billing":"Payments","technical":"Bugs"}},
      "happy": {"type":"score","instructions":"Rate happiness","criteria":["Unhappy","Neutral","Happy"]},
      "angry": {"type":"noul","instructions":"Is the customer angry?"}
    }
  }'
```

`state` and question `instructions` accept text, objects, or arrays. Choice uses a criteria object with 2..255 options. In this common format, score uses an **ordered criteria array** with 2..10 entries. Noul criteria are optional: `{"true":"Yes condition","false":"No condition"}`.

**Response:** `{ model, answers, usage }`, JSON only, never streamed. Read `response.answers.team.choice`, `response.answers.happy.score`, and `response.answers.angry.noul`. Choice and score include `confidence` and `probabilities`. Score is 0-based against its `legend` and may fall between entries; `1.43` is between entries 1 and 2. Noul is the probability of yes; `0.86` means 86%. Usage includes `input_tokens` and `output_tokens`.

### Native OpenAI format and image input

Read [decision-formats.md](https://aipass.one/skills/aipass-integration/v15/references/decision-formats.md) before constructing an image request or native answer parser. Common requests above use `state`, named questions, and `criteria`. Native OpenAI REST uses `input`, a question array, `choices`, `levels`, and `predicate`; native `answers` and probabilities are arrays. Do not mix the formats. `AiPass.decide()` currently serializes only common text/JSON requests; use REST for native image input.

Discover the public decision alias, such as `gpt-6-luna-decisions`, through the catalog and keep it in requests. A native response may name underlying `gpt-6-luna`; that alone does not mean a fallback model was used. Verify the app's exact image/text/JSON representation and answer parser before claiming it works. Keep schema/provider failures separate from valid low-confidence or manual-review results; a text-only smoke test does not verify an image request.

**Pricing and limits:** The example TypeSafe Jev model costs $0.042 per 1M input tokens with free output. It is text-only, with a 64k request limit and 32k for state plus the longest question. Check catalog pricing for other models.

**Tips:** Batch questions against one state. Confidence is separate from probability; use low choice/score confidence to fall back to an LLM or a human.

---

## Cost Tips
- `gpt-5-nano` for simple text (cheapest)
- `gemini-2.5-flash-lite` for cheap text with good quality
- `flux-pro-v1.1` for standard images (~$0.05)
- `whisper-1` for audio (very cheap)
- `tts-1` cheaper than `tts-1-hd`
- `gpt-image-1-mini` cheaper than `gpt-image-1`

## Building Apps with AI Pass SDK

If building web apps (not server-side), use the JS SDK instead:

```html
<script src="https://aipass.one/aipass-sdk.js"></script>
<script>
AiPass.initialize({ clientId: 'YOUR_CLIENT_ID', requireLogin: true, darkMode: true });
</script>
```

Get your Client ID: https://aipass.one/panel/developer.html → OAuth2 Clients

SDK methods mirror the API: `AiPass.generateCompletion()`, `AiPass.generateImage()`, `AiPass.editImage()`, `AiPass.generateSpeech()`, `AiPass.transcribeAudio()`, `AiPass.generateVideo()`, `AiPass.decide()`

Developers earn **50% commission** on every API call their users make.

Full SDK docs: https://aipass.one/docs/sdk/reference.html
