# Video Transcriber

Paste a video link and get a transcript with timestamps. You can copy it, search it, or download it as
`.txt`, `.srt` or `.vtt`.

The app runs **on your own computer** at http://127.0.0.1:8765. Transcribing sends nothing to an outside
AI service, and there is no account, API key or cost per video.

It also has **Motion** ([section 6](#6-motion-animated-videos-made-by-claude)): describe a short animated
video and Claude writes it as code, which plays live next to the chat and exports to MP4, from short clips
to narrated explainers in the AlgoInsight daily-film look, as long as each topic needs. Motion is the one part that uses
outside AI services: Claude (through Claude Code with your Claude login, or an API key) and ElevenLabs for
the narration voice.

---

## Contents

1. [How it works](#1-how-it-works)
2. [What you need](#2-what-you-need)
3. [Installation (once)](#3-installation-once)
4. [Starting the app](#4-starting-the-app)
5. [Using the app](#5-using-the-app)
6. [Motion: animated videos made by Claude](#6-motion-animated-videos-made-by-claude)
7. [Speech models: speed and accuracy](#7-speech-models-speed-and-accuracy)
8. [Which sites work](#8-which-sites-work)
9. [Keeping it working (updates)](#9-keeping-it-working-updates)
10. [Troubleshooting](#10-troubleshooting)
11. [For developers](#11-for-developers)
12. [Cost, privacy and fair use](#12-cost-privacy-and-fair-use)
13. [Hosting it online](#13-hosting-it-online)
14. [Uninstalling](#14-uninstalling)

---

## 1. How it works

When you click **Transcribe**, the app:

1. **Reads the video page** (title, length, which captions exist) with
   [yt-dlp](https://github.com/yt-dlp/yt-dlp). Nothing is downloaded yet.
2. **Uses the video's own captions if it has any.** Captions written by people are used first, then
   the site's automatic captions. This takes about 2 seconds, whatever the video's length.
3. **Otherwise, transcribes the speech on your computer.** It downloads only the audio, converts it
   with FFmpeg, and runs **Whisper**, a free speech-recognition AI model from OpenAI, through
   [faster-whisper](https://github.com/SYSTRAN/faster-whisper). The audio file is deleted afterwards.

The result is labelled with where it came from: **Captions**, **Auto-captions** or **Speech-to-text**.

```
 Browser (React page)  ──►  Python server (FastAPI, 127.0.0.1:8765)
                               │
                               ├─ yt-dlp ──► video page, captions, audio
                               ├─ FFmpeg ──► audio → 16 kHz mono
                               └─ Whisper (faster-whisper, CPU) ──► text with timestamps
```

---

## 2. What you need

| What | Version | Why |
|------|---------|-----|
| Windows 10 or 11 | — | These steps are written for Windows. macOS and Linux work too, with the same tools. |
| **Python** | **3.13** | Runs the server. ⚠️ On Zema laptops, Microsoft Defender blocks Python 3.12.10 ("Access is denied"), so use 3.13. |
| **FFmpeg** | any recent version | Converts the audio for Whisper, and is needed for some streamed videos. |
| **Node.js** | **24** (LTS) | Only needed to build the web page, once, and again after page changes. ⚠️ Defender blocks Node 22.12.0 and 22.22.0 on Zema laptops. |
| Disk space | ~1.5 GB | ~600 MB of Python packages, ~460 MB for the default speech model, the rest for the page tools. |
| Internet | — | To install the tools, download the speech model once, and fetch the videos. |

You do **not** need a graphics card (GPU), administrator rights, or any API key.

---

## 3. Installation (once)

Use **PowerShell** for every command below. In VS Code, open it with **Terminal → New Terminal**.

### Step 1: Install Python 3.13

```powershell
winget install --id Python.Python.3.13 --scope user
```

Close the terminal, open a new one, and check it:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" --version
# Python 3.13.x
```

> No `winget`? Download the "Windows installer (64-bit)" for Python 3.13 from
> https://www.python.org/downloads/windows/ and run it. Choose "Install for me only".

### Step 2: Install FFmpeg

```powershell
winget install --id Gyan.FFmpeg.Essentials
```

Close the terminal and open a new one. The app finds FFmpeg in any of these places, in this order:

1. the folder in the `FFMPEG_LOCATION` environment variable, if you set one;
2. any `ffmpeg` on your `PATH`;
3. the winget install folder,
   `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg.Essentials_*\...\bin`.

You do not need to add it to `PATH` yourself.

### Step 3: Install Node.js 24

```powershell
winget install --id OpenJS.NodeJS.LTS
```

Open a new terminal and check it:

```powershell
node --version
# v24.x.x
```

> If `node` says **"Access is denied"**, Defender is blocking an older Node that is still first on your
> `PATH`, for example one from `nvm`. With nvm-windows, run `nvm install 24` and then, in an
> **administrator** PowerShell, `nvm use 24`. Do not try to unblock the old version; updating is the fix.

### Step 4: Get the project

Copy or clone the `video-transcriber` folder to your machine, for example
`C:\Users\<you>\projects\Zema-Projects\video-transcriber`. Then go into it:

```powershell
cd C:\Users\<you>\projects\Zema-Projects\video-transcriber
```

The folder looks like this:

```
video-transcriber/
├─ backend/          Python server (yt-dlp + Whisper)
│  ├─ app.py         HTTP API, and serves the built page
│  ├─ transcriber.py captions, audio download, Whisper, output formats
│  ├─ requirements.txt
│  ├─ setup.ps1      one-time Python setup
│  └─ run.ps1        starts the app
└─ frontend/         React page (Vite + TypeScript)
```

### Step 5: Set up the Python part

```powershell
.\backend\setup.ps1
```

This creates a private Python environment in `backend\.venv` and installs yt-dlp, faster-whisper,
FastAPI and uvicorn. It takes **5–20 minutes**, because `faster-whisper` pulls in large packages
(`ctranslate2`, `onnxruntime`).

<details>
<summary>The same steps by hand, if you can't run <code>.ps1</code> scripts</summary>

```powershell
cd backend
& "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --timeout 180 --resume-retries 50 -r requirements.txt
cd ..
```

</details>

> **"Download failed … not enough bytes were received"**: the network dropped a large download.
> Run the same command again. `--resume-retries` continues where it stopped.

Check that it worked:

```powershell
.\backend\.venv\Scripts\python.exe -c "import yt_dlp, faster_whisper; print('ok')"
# ok
```

### Step 6: Build the web page

```powershell
cd frontend
npm install
npm run build
cd ..
```

This creates `frontend\dist`, which the Python server serves. Run `npm run build` again whenever
the page code changes.

> `npm warn install-scripts … esbuild` is only a warning. The build works without it.

### Step 7: Check everything (optional)

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe check_captions.py "https://www.youtube.com/watch?v=jNQXAC9IVRw"
cd ..
```

The tests should end with `OK`. The second command should print "Me at the zoo" and its captions.

Installation is done.

---

## 4. Starting the app

```powershell
cd C:\Users\<you>\projects\Zema-Projects\video-transcriber
.\backend\run.ps1
```

When you see `Uvicorn running on http://127.0.0.1:8765`, open **http://127.0.0.1:8765** in your
browser.

- Keep the terminal open while you use the app.
- To stop it, press **Ctrl + C** in that terminal.

<details>
<summary>Start it without the script</summary>

```powershell
cd backend
.\.venv\Scripts\python.exe app.py
```

</details>

**To start with a different default speech model** (see [section 7](#7-speech-models-speed-and-accuracy)):

```powershell
$env:WHISPER_MODEL = "base"; .\backend\run.ps1
```

---

## 5. Using the app

1. Paste one or more video links into **Video links** (one per line; Shift+Enter starts a new line) and
   click **Transcribe** (it says *Transcribe 5 videos* when there are five). The box never locks: add more
   links while others run.
2. Each video goes into the **Videos** list under the form, newest first, with its own steps: *Reading the
   video → Looking for captions*, and for videos without captions also *Downloading the audio → Loading the
   speech model → Preparing the audio → Turning speech into text*, with a percentage. Several run at the
   same time (section 7); a row that waits says what for. **Cancel** stops one, **Remove** takes a finished
   one off the list, **Clear finished** takes them all. A video that failed (a site that didn't answer, a
   dropped connection) or was cancelled has **Retry**: the same link with the same options goes back in the
   queue in the same row, and the row counts the tries. **Retry failed (N)** in the list's header retries
   every failed one; they still go through the download limit, so a slow site isn't hit all at once.
3. Click a row to open its transcript below the list. On the result:

| Control | What it does |
|---------|--------------|
| **Copy** | Copies the whole transcript, with or without timestamps (follows the *Timestamps* switch). |
| **.txt** | Downloads plain text, one line per caption with `[hh:mm:ss]` timestamps. Untick *Timestamps* for flowing text. |
| **.srt** / **.vtt** | Downloads subtitle files you can load into a video player or editor. |
| **Search** | Shows only the paragraphs that contain your words, and highlights them. |
| **Timestamps** | Shows or hides the times. On YouTube, clicking a time opens the video at that moment. |
| Title | Opens the original video. |

**Options** (click *Options* under the URL box):

| Option | When to use it |
|--------|----------------|
| **Language** | Leave empty to detect it automatically. Type a code (`en`, `hi`, `fr`, `de`…) to pick that caption language, or to tell Whisper which language is spoken. |
| **Speech model** | Only used for videos without captions. Faster or more accurate, see [section 7](#7-speech-models-speed-and-accuracy). |
| **Ignore the video's captions** | Always use speech-to-text, for example when the automatic captions are poor. |
| **Screenshots for layout references** | On by default. After the transcript, takes stills of the video with what is said at each (see [Screenshots](#screenshots-layout-references-for-motion)). Untick it to skip the video download. |

The first time a speech model is used, it is downloaded from Hugging Face (`small` is ~460 MB, about
a minute). After that it is loaded from
`%USERPROFILE%\.cache\huggingface\hub` and works without that download.

Transcripts are kept only while the server runs. Download anything you want to keep.

### The video prompt

Under every finished transcript there is a **Video prompt**: the prompt that asks Claude to build an
AlgoInsight daily-series video from this video, written as soon as the transcript is ready. Paste it to
Claude as it is (**Copy prompt**) or save it (**.md**).

- **The details** at the top (topic, language, length, episode, stop for an OK after the script,
  anything special) fill in the prompt's first lines. The language, the length and the two
  transcript ticks are remembered for the next video.
- **Short forms and how to say them** lists every short form in the transcript (CI/CD, API, YAML,
  GitHub, K8s...) with how the voice should say it: letters joined by hyphens (C-I C-D), a word
  (YAML is "yammel") or the name as written (GitHub). Short forms that auto-captions of Hindi videos
  write in Hindi letters are found too (सीआईसीडी is CI/CD, एपीआई is API). A guess worth a second look
  is marked **check**. Untick a row to leave it out, edit what is written or said, or **Add a short
  form** of your own. They go into the prompt's section 4, which also tells Claude how to check each
  one against the speech lexicon.
- **Put the transcript in the prompt** adds the transcript at the end, so one paste does it all.

Nothing leaves your computer: the prompt is written in the page.

### Screenshots (layout references for Motion)

After the transcript (captions or Whisper), the app takes **screenshots** of the video and pairs each with
what is said then. The transcript shows at once; the **Screenshots** section under it shows the progress
(*Downloading the video → Finding the scene changes → Taking screenshots*), then a grid of stills, each with
its time and the line being said. Click one to see it large (left and right step through them).
**Download all (.zip)** gives the JPEGs with `REFERENCES.md` (a table of time, file and what is said) and
`references.json`.

- **When:** at every new scene (FFmpeg's scene-change detection) and at least every 15 seconds, never two
  within 4 seconds, at most 120 per video. Each is a JPEG 1280 wide.
- **What is said:** the transcript lines from 4 seconds before to 6 seconds after, trimmed to about two
  sentences.
- **How:** a video-only stream of at most 720p is downloaded to a temp folder and deleted afterwards. If the
  video can't be downloaded or FFmpeg fails, the transcript is still fine and the section says why there are
  no screenshots.
- **Where:** `transcriber-data\frames\<job id>\` next to `backend` (ignored by Git; `TRANSCRIBER_DATA_DIR`
  moves it), so they outlive a restart. Folders older than 14 days are deleted when the app starts.

**In Motion.** **Make a Motion video** takes the screenshots along (wait until they are done): they become
the video's assets `ref-<mm>m<ss>s.jpg`, with `docs\REFERENCES.md` (time, asset, what is said). The project
state tells Claude they exist, and its `view_references` tool shows it the screenshots for a stretch of the
reference (6 by default, up to 12), each with its time and words. They are research, like the transcript: they
show how that video put an idea on screen, and Claude then designs its own page in the paper look. It never
copies their layout, words, brand, logos, characters, numbers or images, and they are never shown in the video
(a scene that uses one gets a warning).

---

## 6. Motion: animated videos made by Claude

Open the **Motion** tab at the top of the page. Motion makes two kinds of video:

- **Short clips** (a 6-second logo sting, a 30-second reel, an animated chart): describe it in one sentence,
  pick a look from the cards Claude shows, and watch the scenes appear.
- **Narrated explainers in the AlgoInsight daily-film look**: graph paper, the logo card, torn labels, sticky
  notes, stamps, red pen, page tears and turns, the end screen, read by the YouTube voice (Pooja on ElevenLabs
  Eleven v4). The outline comes from **you**: your take, your stories, your real numbers and runs, and
  AlgoInsight's own lessons and code. Another creator's video (its transcript or screenshots) is **research
  only**, never the outline, the order, the examples or the length. Each video gets a **shape and length that
  fit its topic** (a story, a problem worked to its fix, a build-along, a comparison, a quick take, ...), and the
  script is **in your own words** before any scene is built.

Claude writes every scene as code (HTML, CSS and a GSAP animation), checks its own work (a layout report
for every scene at every cue: text off the frame or in the logo, label, title or narrator zones,
overlapping or tiny text, too many words) and fixes what it finds. It is not a video-generation model: it
animates text, shapes, diagrams, charts, icons and your images; it can't make realistic footage or people,
run programs or record screens (where a real recording belongs it leaves a marked placeholder).

### Setting it up (once)

1. **The Python packages** (the Claude Agent SDK with Claude Code inside it, Anthropic's SDK, Playwright,
   uploads):

   ```powershell
   .\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```

2. **Claude.** Motion runs on **Claude Code with your Claude login** by default (your plan, not per-token
   billing). If Claude Code has never been logged in on this computer, open a terminal, run `claude` and log
   in once. Motion doesn't load your personal Claude Code settings, memory or hooks, and its Claude can only
   touch the video (and search the web for facts). To use an **API key** instead, choose *API key* under
   **Claude** in the editor and put `ANTHROPIC_API_KEY=sk-ant-...` in `backend\.env`.
3. **The voice.** Put your ElevenLabs key in `backend\.env` (the file is ignored by Git):

   ```
   ELEVENLABS_API_KEY=...
   ```

   Restart the app afterwards. Audio is only made when you press **Generate voice**; Claude can't.
4. **Rebuild the page** (`cd frontend; npm install; npm run build`), which also builds `motion-player.html`,
   the page that plays the videos.
5. **A browser for exports.** The export uses the Microsoft Edge (or Chrome) already on the computer, in the
   background. Without either, run `.\backend\.venv\Scripts\python.exe -m playwright install chromium`.

### A narrated explainer, step by step

1. **Start** with **Make a Motion video** under a finished transcript, **+ New video**, or the *AlgoInsight
   daily (narrated)* starter. Each opens the **New video** dialog, where everything is chosen before the video
   exists: **Made for** YouTube or Udemy, the **playlist or course** (or a new one) and the **episode**
   (lecture) number, the Udemy **section**, the **script tone**, the **length** and **your notes**. The first
   message for Claude is written from these choices (open *The first message Claude gets* to read it) and lands
   in the chat box, where you can still change it before sending. A transcript comes along as the
   **reference**: the video covers every point it makes, nothing dropped, and runs about as long as it does
   (90 to 120 percent of its length: a three-minute reference makes a three-minute video). A length you set
   wins over the reference's; with neither, the topic decides.
2. **Claude decides everything.** It asks you nothing and leaves no places for your words: it writes the take
   and the opinions itself, in the narrator's voice, and tells a story as a worked example with someone from
   the cast (never an invented memory of yours). It picks the **shape**, sees the shapes of your other videos
   (so the channel doesn't repeat itself) and the episodes either side of this one in its playlist or course
   (so it builds on them instead of teaching them again). The **script tone**: **Normal** (simple, warm
   English with a little character), **Funny** (the same ideas with light, kind humour), **Focused**
   (knowledge-heavy and precise, still simple English) or **Informational** (research papers and technical
   sources decoded in simple English, in a calm tone; the *Research paper, decoded* starter sets it). Change it
   later from the top bar's **Tone** and a note reminds you to ask Claude to rewrite the script in the new tone.
3. Claude **checks the facts** (web search when it runs on Claude Code) and writes them to FACTS.md, with the
   reference's points listed in order at the top, plans the **storyboard** in parts, and writes the **script**
   for every scene (simple English, the voice rules: no digits, dashes, brackets, symbols or SSML). The script
   check holds the scenes back until the script is inside the length window, copies no run of eight or more of
   the reference's words, and has no `[[you: ...]]` place left (an older draft's places are Claude's to fill).
4. **The scenes, in the same turn.** There is no review step: Claude builds every scene right after the script.
   A scene you rewrite yourself (in the Script dialog or the scene's narration) is marked yours, and Claude
   changes it only when you ask.
5. **Script** in the top bar also shows the whole narration with its parts, labels, timings and cue marks,
   the **Chapters** (one per part) and Claude's documents (FACTS.md with sources, notes). Download or copy
   any of them.
6. Claude writes **every** scene, pinning every element to a `<cue/>` in the narration, then audits them. If
   it stops part-way, Motion sends it back to the remaining scenes. If it stops again without progress
   (or a turn hits an error), **Continue building** in the chat picks up where it left off.
7. **Voice** in the top bar, then **Generate voice**. Each scene's narration goes to ElevenLabs with the time
   of every character; scenes whose words didn't change reuse their audio for free. Every cue then moves to
   its spoken word, so the whole video re-times by itself. Edit the **pronunciation table** there too. Then
   ask Claude to audit again: the real voice runs faster than the estimate, and the timing checks show
   what now lands late.
   **A dialogue** (an interview, two people talking): ask for the characters in their own voices. Claude
   gives each scene a speaker (a cast id such as `arjun`) and hands the voice over inside a scene with
   `<as meera/>`, so one page holds a whole exchange. Under **Voice > Speakers** pick each person's
   ElevenLabs voice (or paste its ID if your key can't list voices); Generate voice waits until every
   speaker has one. Each turn is voiced in its own voice and joined into one clip with a short pause
   between speakers; narration without marks is voiced exactly as before.
8. At the hand-off Claude writes the **publishing details** (see *Playlists, courses and Details* below) and
   designs the **thumbnail**.
9. **Export** in 4K with the narration, the paper sounds (rip, page, stamp, pop, pencil, crumple) and an
   optional music bed mixed in. The captions are written next to the MP4. Downloading the MP4 from the page
   marks the video **Downloaded**; tick **Uploaded** (or paste its link) in **Details** once it is up.

### Making and changing a video

| What | How |
|------|-----|
| **Start** | **+ New video**, a narrated starter, or **Make a Motion video** under a finished transcript: the **New video** dialog (destination, playlist or course and episode, tone, length, your notes). The short starters (reel, sting, chart) start at once. |
| **Arrange** | The library groups the videos by playlist and course, in episode order (a course by section), with **↑ ↓** to reorder; the rest are under *In no playlist or course*. **+ YouTube playlist**, **+ Udemy course**, **Rename** and **Delete** (the videos stay) are there too. Move a video to another playlist or episode in its **Details**. |
| **Tags** | Each video shows how far it has got (Script, Scenes built, Voiced) until it is exported, then **Exported**, **Downloaded**, **Uploaded** (a link when you saved one) and whether its **Details** are written. |
| **Details** | The top bar's **Details** (or **Details** on a video in the library): where it sits, its status, and every YouTube or Udemy field with a copy button. See below. |
| **Attach material** | The paperclip, drag and drop, or paste: images, PDFs, text files, audio. Your own material (lessons, code, real run output) shapes the video; a transcript with timestamps is a reference, research only. |
| **Pick the look** | Click a style card, or **Other / my brand** and describe it. Paper videos skip this. |
| **Change something** | Say it in the chat ("the estimate is thirty minutes", "make part two shorter"). Claude patches only what you asked for. |
| **Point at it** | **Comment**, then click an element in the preview and write what should change. |
| **Pick the tone** | In the **New video** dialog, and later the top bar's **Tone** (or **Video settings > Script tone**): Normal, Funny, Focused or Informational. Claude writes the draft in it. |
| **Edit it yourself** | The panel under the preview: a scene's narration, torn label, part, hold, transition, and its props (text, numbers, colours, images). **Code** shows the scene's source. A changed narration needs its voice again. |
| **Undo** | Undoes Claude's last turn or your last edit, one step at a time. |
| **Commands** | Type `/export`, `/undo`, `/clear` (a new chat that keeps the scenes) or `/new`. |
| **Play** | Space plays and pauses (with the narration and sounds once the voice exists); left and right step one frame (Shift: one second); up and down move between scenes. **Guides** shows the safe area, **Sound** mutes the preview. |
| **Speed** | The menu beside **Sound** plays the preview at 0.5x to 2x: the picture, the narration, the music and the free voice all follow it. The browser remembers it. |
| **Free voice** | Hear a script before you pay for the real voice. **Free voice** (in the preview) reads each scene that has no voice yet aloud with the browser's own text-to-speech as it plays, from where its narration starts; scenes with a real voice play that instead. In **Script**, **Listen** reads the whole narration from any scene, with Pause, Resume (from the sentence it stopped on), Stop, the speed and the voice. Nothing is billed. Edge's natural "online" voices (Aria, Jenny...) sound best and send the words to Microsoft's speech service; the others stay on this computer. |
| **Find a scene** | The scene strip under the preview: every scene with its number, name, length and voice dot, grouped by part; the promo and the end screen are marked. The arrows in the scene panel step through scenes too. |
| **YouTube or Udemy** | The **For YouTube / For Udemy** button in the top bar. YouTube: choose the logo card, the web address, the AlgoInsight promo and the end screen. Udemy: always the AlgoInsight logo card (the icon and name, without the kit's tagline) and none of the others (a Udemy film shows no website, URL, price or platform of ours), and Claude is told to leave AlgoInsight out of the narration and its scenes. The target length lives there too. |

### Playlists, courses and Details

A **YouTube playlist** or a **Udemy course** holds videos in order. A video's place is its episode (or
lecture) number and, in a course, its section; putting it into a course makes it a Udemy video (the logo
card only: no web address, promo or end screen, and no AlgoInsight in the script), into a playlist a YouTube one. Claude
sees the place in every message: which episode this is, which come before and after, and the whole list,
so each one builds on the last.

**Details** is the one place for everything the upload asks for. Claude writes it at the hand-off with
`write_details` (or press **Ask Claude to write them**), in the format a top educational creator works from;
you edit any field, and each has a **Copy** button:

- **YouTube**: 3 to 5 title options (45 to 70 characters, the search phrase first) and the one picked; the
  **description as pasted**, assembled from the hook (the first 150 characters, all that search shows), two
  short paragraphs, 3 to 6 key points, one question for the comments ("Your turn: ..."), the chapters (from
  the parts), the series lines, real links and the hashtags; 10 to 15 tags (under 500 characters); the main
  keyword. The **series lines** are the app's, not Claude's: for a video in a YouTube playlist, under the
  chapters, "This is episode 2 of <playlist>.", the previous and the next episode by the title they went up
  with and their YouTube link once you mark them uploaded (or a nudge to subscribe after the latest one).
  They come from the playlist, so they stay right when episodes move; any "Previous:" or "Next:" line Claude
  wrote gives way to them. Two more lines are the app's too: **Read the full write-up** with the blog post's
  link, under the first paragraph (where the collapsed description still shows it), once the video has a
  blog post; and the website's address ("Practise system design, DSA and AI mock interviews on AlgoInsight")
  at the end, before the hashtags. Both links carry `utm_source=youtube`, `utm_medium=video` and the post's
  slug as `utm_campaign`, so analytics shows which video sent each visit; any line of Claude's that names
  the website gives way to them.
- **Blog**: the video's written companion on the website, at `<site>/articles/<slug>` (Claude writes it
  with `write_blog`, after the details; press **Write with Claude** on the Blog tab). It is built for
  search and for a reader: a 50 to 70 character title with the main keyword, a keyword-led slug, a search
  title of at most 50 characters (the site adds " | AlgoInsight") and a 120 to 160 character search
  description, an excerpt, a category and tags, and 1,400 to 2,000 words of Markdown: a section per part,
  a Mermaid diagram, a comparison table, a callout or two, key takeaways, an FAQ and 3 to 5 links to the
  website's own pages. The tab says what is still worth fixing (length, headings, the keyword in the first
  100 words, em dashes, words that read machine-written). **Download .md** gives `blog-<slug>.md` in the
  website's own format (AlgoInsight's `content/all-articles`), with the episodes either side linked to
  their posts at the foot: on AlgoInsight, **Admin, Articles, Import .md** brings it in as a draft (an
  address it already has is updated from the file and keeps its status), and you publish it there. Once
  the video's YouTube link is saved here, download and import it again: the video is then embedded above
  the article and its thumbnail becomes the share picture. Once the video is up, Claude keeps the slug, as
  the description on YouTube already links to it.
- **Social**: made by the app from the details, the thumbnail and the playlist, with no Claude run. The
  **Instagram story** (1080 x 1920): the kit's logo, NEW VIDEO with the series and episode, the title, the
  thumbnail as a playable card with the video's length, the "Your turn" question and a Watch it on YouTube
  button, everything below Instagram's top bar, with a free band under the web addresses for the story's
  Link sticker. The **WhatsApp community post**: the title, the series and episode, the hook, what the
  video covers, the video's YouTube link (first, so WhatsApp previews it; it fills in once the link is
  saved), the blog post's link (`utm_source=whatsapp`) and the question, in WhatsApp's own formatting.
- **Udemy**: the lecture title (80 characters), the lecture description with what the learner will be able
  to do (2 to 4 objectives that start with a verb you can check), key terms, resources, a 2 or 3 question
  quiz (four options, the right one marked, and why), and whether it suits the free preview. Nothing about
  AlgoInsight, our website, prices or the platform.
- **The playlist or course itself**: **Playlist details** (title, description) or **Course details** (title
  60, subtitle 120, a description of 200 words or more, at least 4 objectives, requirements, who it is for,
  level), from the library or a video's Details. Claude writes it with the first video's details when it
  has none.

Details also shows the video's **status** (script, scenes, voice, export, downloaded, uploaded) with the
**Downloaded** tick (set by itself when the MP4 is downloaded from the page) and **Uploaded** with the
video's link. **DETAILS.md** downloads every field in one file, and the publishing kit zip includes it,
with the blog post's file, the Instagram story and the WhatsApp post. A video from before Details shows its
old YOUTUBE.md there.

### The paper look

It follows the AlgoInsight film style guide: the 1600 x 900 frame, pale blue graph paper with grain, the
logo card and tagline top-left, the film's title and the part tag top-right, the web address bottom-right,
each page's torn black label at x 340, the content box x 140-1460 and y 150-849, and the narrator corner kept
clear. A new part tears the last page away, the next page in a part turns over like a book's page, and the
video ends on the paper end screen with Watch next, More from the series and Subscribe. Scenes use the
components (cards, sticky notes, marker headings, pen notes and arrows, ink stamps, badges, recording
windows) and the entrances (pop, unfold, tear on, write on, marker wipe, draw, stamp slam, crumple) with
the films' timings. Arrowheads are drawn by the player on the line's real end, and the layout check also
reports blocks of words closer than 18 px, red pen marks (arrows, loops) that run over words or another
card, and arrows drawn by hand as a curve.

**Animation tools** for explaining, not just revealing: a **camera** that zooms and pans to the part being
explained and back (`fx.focus`, `fx.unfocus`); the **flow kit**: packets travelling along a path for
requests and data on the move (`fx.flow`), any element moved along a path (`fx.travel`), a straight red-pen
arrow between two elements (`fx.link`: it bows only to get round something in its way, and a request and
its reply run side by side), a pen loop that hugs one (`fx.circle`), a bar or queue filling
(`fx.grow`) and text that changes with a small pop (`fx.change`); **code walkthroughs**: one code panel,
highlighted with line numbers, typed on line by line (`fx.code`) with a marker band moving to the lines the
voice explains (`fx.line`). Code on screen is always copied from your files or a real run, never written up
by Claude. An element marked `data-carry` in two scenes in a row moves across the page change instead of
leaving with the page, and each new part opens with a short sting.

**Timing checks.** Besides the layout, the audit reads each scene's timing: **still stretches** (nothing
moves for a while as the voice talks) and **late entrances** (an element pinned to a cue with an offset
that lands it in the next phrase, for example `cue(2) + 3.2 s` arriving 1.1 s after `cue(3)`). Claude
fixes both, and checks again after Generate voice.

**The thumbnail.** Claude designs the YouTube thumbnail as one more scene: a still on the 1600 x 900 paper
stage, 3 to 5 very large words, one marker stroke, one focal element, high contrast, the bottom-right corner
left clear for YouTube's time stamp, no frame chrome and no real people. It is rendered at 1280 x 720
(JPEG) the first time it is asked for after each change and kept in `renders\thumbnail-<hash>.jpg`; undo
covers it like the scenes. You can also edit its code and props yourself.

A video in a YouTube playlist wears the **series design**, the same on every episode: the series name and
episode number in a band on top, the topic in huge type, the system's own diagram on a white board (library
shapes on a grid, servers as white boxes with a kit icon for their job, arrows straight and clear of every
shape and caption), one hook sticker from the video, and the kit's icon, name and web address at the foot
(`{{brand.icon}}`, `{{brand.wordmark}}`, `{{brand.endCard.url}}`). The project state names the nearest
episode that already has one, and `read_series_thumbnail` hands Claude its file to copy, changing only the
episode number, the topic, the diagram and the hook. The band and logo (`data-badge`) and the diagram
(`data-diagram`) don't count toward the words: a series thumbnail keeps its eyebrow, topic and hook to 7.

**The AlgoInsight promo** (YouTube only, a tick in the video's settings): four narrated paper scenes of
about a minute, before the end screen: the road from the first lesson to the first offer, nearly 700
narrated lessons and the animations, 640+ problems in 30+ patterns and the four AI mock interviews, the AI
mentor and the prep planner, then algoinsight.io. The claims follow the live site's home page. Its scenes
live in `backend\motion\seed\promo`; a video gets its own copy when the promo is ticked. Its narration is
voiced like any scene, and every voice clip is also kept in `motion-data\voice-cache`, so the same words
are never paid for twice: the promo's minute costs nothing after the first video.

### The explainer kit (system design, AI, coding)

Building blocks for tech explainers that every scene can use, in the paper look or any brand kit. They are parts,
never page templates: Claude still lays out each page for its own content.

- **Icons and logos.**
  - The 1,539 Lucide line icons: `data-icon="database"` on any element draws one in ink, at any size
    (`--icon-size`), and `fx.drawIcon` draws it on like a pen.
  - The films' logo library: AWS and Azure architecture icons and brand marks for Docker, Kafka, Redis,
    Postgres, Kubernetes, GitHub and others. Use `data-logo="aws/s3"`; each group's terms are in
    `kit/logos/SOURCES.md`.
  - Claude's `find_icons` searches both in plain words ("message queue" finds SQS, Kafka and RabbitMQ). A
    scene naming an icon or logo the kit doesn't have is told so when it is written.
- **The Excalidraw sketch look.** Hand-drawn boxes, circles, ellipses and diamonds (`s-box`, `s-circle`,
  `s-ellipse`, `s-diamond`), using the Excalidraw palette and fills and the Virgil and Excalifont handwriting
  fonts. `fx.sketchIn` draws a shape on: outline, then fill, then words. `fx.sketchLink` draws a hand-drawn
  arrow that packets can travel along, and `fx.sketchCircle` rings a shape. The diagrams are sketched; the
  page around them keeps the paper look.
- **Diagram grids.** A diagram's boxes go on rows and columns: `<div class="d-grid" data-cols="3" data-rows="2">`
  with `data-cell="row col"` (and `data-span`) on each box. The player gives the boxes one size and centres
  each in its cell, so rows and columns line up and the arrows between them are straight and level. A grid
  too tight for its arrows is reported with the numbers, and the layout report names hand-placed boxes that
  are a few px out of line ("almost in line but not").
- **Straight arrows, highlights that clear.** Every arrow is a straight line, whatever its colour, dashes or
  hand-drawn look: `fx.link` and `fx.sketchLink` never curve round something in the way (the report names what
  a line crosses), and the player straightens a curved hand-drawn arrow. A ring (`fx.circle`,
  `fx.sketchCircle`) or a dim (`fx.dim`) fades by itself just before the next cue; `{until: cue(n)}` holds it
  longer and `{keep: true}` keeps it.
- **Your own Excalidraw drawings.** Attach a `.excalidraw` file to a video and Claude places it with
  `<div class="x-draw" data-src="asset://name.excalidraw">`. It is drawn as Excalidraw draws it (shapes,
  arrows, freehand, text, images, frames). `fx.drawIn` draws it in element by element, and `fx.drawPart`
  draws one part, picked by its words or its id, on the cue that names it. Claude reads what is in a
  drawing with `read_drawing`.
- **Excalidraw library shapes.** 116 ready-drawn shapes from public Excalidraw libraries (MIT): system
  design pieces (relational, document, columnar and graph DBs, cache, load balancer, message queue, object
  and cold storage, CDN, DNS, auth, servers, web and mobile apps), ready-made blocks (a database with
  replicas, an API gateway, a search service), C4 boxes, flowchart and BPMN symbols, and IT icons.
  The libraries were drawn by hand, so the build makes their geometry exact: lines levelled, near-circles made
  round, edges snapped into line, words centred on what they belong to, captions kept clear of the drawing,
  unreadable micro-text dropped; the flowchart symbols are drawn again as exact figures on one grid.
  `<div class="x-draw" data-shape="relational-db" data-label="Orders DB">` draws one. With a plain kit (the
  Zema kits) it is redrawn in the kit's own look: clean single lines, flat fills, rounded boxes, the kit's
  headline font, and every colour mapped by its role onto the kit's tokens (lines in its navy, coloured lines
  in its accent, white fills in its surface, light and hatched fills in its tint, saturated fills in its
  accent with white words), so the navy kit gets them in its own colours; on the paper look they keep
  Excalidraw's hand-drawn look (`data-look="sketch"` or `"brand"` picks one). `data-label` changes its label and `data-texts="a|b|c"` each of its words, which wrap inside the
  shape; `data-ink="#ffffff"` redraws its dark lines for a dark page. `fx.drawIn` draws it in as one picture
  (1 to 2.4 s). Claude's `find_icons` finds them by meaning and lists each one's words, and a scene that names
  a shape the library doesn't have is told so. They are the default for a diagram's components: the prompt
  and the Zema kits' style notes say so, and a scene whose d-grid draws a component the library has (a phone,
  a server, a cache, a database...) as a card with an icon is told which shape to use. In a d-grid a shape
  keeps its own size (its label at the size every shape's label is; a width from the scene is the most it
  takes), while cards beside it are made one size. The Film Studio's Add panel in AlgoInsight lists the same
  shapes.
- **Coding visuals.** Each builds in a box the scene places, clean ink by default or sketched (`sketch: true`):
  - `fx.array`: pointers like i, j, lo and hi, marks, ranges, swaps and a sliding window;
  - `fx.list`, `fx.stack`, `fx.queue` and `fx.hashmap` (buckets with chaining);
  - `fx.tree`, built from a LeetCode-style list: visits, paths, edits;
  - `fx.graph`: BFS and DFS frontiers, weights;
  - `fx.grid`: DP tables that fill cell by cell;
  - `fx.callstack`: frames for recursion.
- **Sequence diagrams.** `fx.sequence` takes actors (with icons) and messages (calls, replies, async calls,
  self-calls) and draws each message in on its cue, with lifelines and activation bars.
- **Terminal and diff.** A `p-term` window types a real command with `fx.term` and shows its real output. A
  code panel with `data-lang="diff"` (or `data-diff`) marks added lines green and removed lines red. As
  everywhere, code and output are copied from real files and runs, never written for the video.
- **People.** Our own cartoon cast, drawn in code by the player's rig (`kit/toon.ts`): one slim figure in an
  open jacket, tee, jeans and sneakers for everyone, bright skin, thick outlines and big expressive eyes. Only
  the hair, accessories and colours differ (each person's spec is in `kit/cast/cast.json`).
  - The cast: Meera (backend engineer), Kavya (student), Kabir (startup developer), Ishaan (fresher), Arjun
    (senior engineer and interviewer) and Priya (product manager).
  - Markup: `<div class="p-person" data-person="meera" data-pose="point" data-face="talk">`. They can be
    shown full length, as a framed bust (`data-crop="bust"`) or as a round avatar (`data-crop="head"`), and
    turned to face left (`data-flip`).
  - 8 poses: rest, wave, point, explain, think, shrug, hips and phone. The arms are joints, so `fx.pose`
    swings them to the new pose. There are 8 faces (smile, talk, happy, surprised, worried, thinking,
    confident, sad), changed with `fx.face`. `fx.nod` nods, `fx.talk` moves the mouth while a character
    speaks, and they blink by themselves.
  - Scenes written for the earlier cast keep working: its face and pose names ("Calm", "Explaining",
    "ease") map onto these.
  - `p-say` is a speech bubble.
  - The same person keeps the same role in every video.

The kit's files are in `frontend\public\assets\motion\kit` (icons, logos, fonts, cast, shapes), each folder
with its SOURCES.md. `frontend\scripts\build-kit-icons.mjs` rebuilds the icons and logos, and
`frontend\scripts\build-kit-shapes.mjs` the shape library from a pinned commit of the Excalidraw libraries
(their headers say how).

### B-roll

Short real clips or photos under the narration, where an idea meets everyday life (a queue at a shop counter,
a server room). Two sources:

- **Your own clips:** attach a video (.mp4, .mov, .webm, .mkv, up to 1 GB) with the paperclip or by dropping
  it on the chat. It is converted in the background (the chip says converting; a note says when it's ready):
  H.264, silent, at most 4K, a keyframe every 10 frames so the export lands on the exact frame. The original
  isn't kept: it stays where it came from.
- **Free stock (Pexels and Pixabay):** Claude searches with `find_broll`, looks at the candidates' pictures and
  imports one with `import_broll` (the best file up to 4K, trimmed to the part it needs). Both licences are free
  to use with no credit needed; every import still writes its credit to `CREDITS.md` (under Script > Documents).
  It needs your free keys in `backend\.env`:

  ```
  MOTION_PEXELS_KEY=your-pexels-key      # https://www.pexels.com/api/ (sign up, then "Your API key")
  MOTION_PIXABAY_KEY=your-pixabay-key    # https://pixabay.com/api/docs/ (sign up; the key is shown on that page)
  ```

  Restart the app after adding them. Without keys the stock search says how to get them; your own clips work
  without any.

In a scene a clip is `<video class="p-broll" data-src="asset://name.mp4">` (class `full` for a full-bleed shot
under the paper frame, or inside a `p-polaroid` or `p-window`), run with `fx.broll(el, at, {from, speed, until})`;
`fx.kenburns` pans and zooms slowly. Clips are always silent, and b-roll only illustrates: it is never presented
as a real demo, a measurement or our own data.

### Brand kits

A brand kit holds the colours by role, the fonts (Google Fonts or system fonts; Motion keeps a copy of each
Google font in `motion-data\fonts` so every frame uses the real font), radius, motion, logo, icon, wordmark,
tagline, end card, style notes, the theme (*plain* or *paper*) and, for a plain kit, the **frame**: where the
logo and web address sit over every page (bottom or top; a 9:16 video always has them at the top), how big
(small pills in the margin, or large cards at the paper look's size, with the scenes' safe area moved clear of
them) and whether the page has a border (a hairline in the accent, inset from the edge, with a tinted mat
outside it). Set it under **Brand kits** (*Logo and web address*, *Page border*). A kit with the large frame
also gets an end screen in its own look (`kitEndScreen.ts`): the logo card, Thanks for watching with the
highlighter swept behind the last word, Watch next and More from the series cards for YouTube's video elements,
Like, Share and Subscribe (in the accent), the subscribe spot with a ring drawn round it, and the web address in
the frame's globe card, inside the page border; other plain kits keep the dark end screen. Four kits come ready:

- **AlgoInsight** (navy with the indigo-to-purple gradient) and **AlgoInsight Paper** (the daily-film look).
- **Zema Global** and **Zema Global Navy** (its dark mode), the look of the Zema product walkthrough film in
  Zema's own brand colours (zema.global): cobalt `#003edd` for the brand, deep navy for product chrome, mint
  `#84ffc4` as the highlighter, a cool white (or deep navy) page with a faint dot grid. On the light page the
  highlight colour scenes use for icons and borders is amber `#d97706` (mint is invisible on white); on navy
  it is the mint. Headlines are Plus Jakarta Sans (Zema's own Lota Grotesque is a paid font Google doesn't
  serve; this is its nearest free match), text Inter, identifiers JetBrains Mono. The frame is the large one at
  the top (the AlgoInsight logo card top-left, the web address top-right) with a page border. Scenes in these
  kits are built from the product walkthrough parts in `kit/ui.ts` (they work in any plain kit; one set of
  tokens drives them all, so cards, shadows, radii and type agree):
  - title and closing cards (`ui-eyebrow`, `ui-title`, `ui-sub`, `ui-meta`, `ui-rule`, `ui-pill` rows), chapter
    cards (`ui-chapter`, the mint numbered badge) and concept diagrams (`ui-card` with `top`, `flat` and `ink`,
    `ui-file`, `ui-mono`, `ui-spark`, `ui-lines`, `ui-tag`, `ui-chip`, `ui-stat`, `ui-list`, `ui-quote` on a
    `d-grid`);
  - product screens drawn in HTML (`ui-app` with its navy top bar and sidebar, tabs, KPI cards, tables,
    buttons, inputs, modals, toasts, steppers), always a light screen as a real screenshot is;
  - the moves: `fx.spotlight` (greys the page and keeps one part bright), `fx.callout` (an ink note with a
    leader line to the part), `fx.cursor` (the pointer moving and clicking), `fx.press`, `fx.words` (a
    headline word by word; `mask: true` rises each word out of a slot), with `fx.focus` zooming in;
  - the editing moves: `fx.reveal` (a mask wipe), `fx.blurIn` (a focus pull), `fx.sweep` (a highlighter band
    behind a `ui-key` phrase), `fx.underline`, `fx.shine` (one light sweep across a card or button) and
    `fx.lowerThird` (a name strap bottom-left);
  - the page changes made for them: `push` (the next step of the same idea), `blur` (a jump in time or
    place), `through` (one level deeper) and `brand` (a panel in the accent sweeps across, for a chapter card),
    beside `fade`.

The kit you choose for a video stays: Claude builds every scene in it and changes it only when you ask for
another kit or look. A built-in kit you never edited follows the built-in look when it changes in a new version.

A kit added in a newer version also appears in an existing install the next time the app starts. A built-in
kit you delete stays deleted (`motion-data\seeded-kits.json` remembers which kits were added). Make your own
under **Brand kits**, or **Read from a website**. Claude never changes an existing kit (other videos use it).

### Exporting

**Export** makes a 4K MP4 (3840 x 2160, H.264 at 30 fps). The panel shows what goes in: the **narration**
(included on its own once the voice exists; it says how many scenes are voiced), the **paper sounds**, and
optional **music under the voice** (Motion has no built-in music: **Upload...** an MP3 or WAV you have the
rights to). Every frame is captured in the background browser, drawn at the full 4K size; a frame that is
the same as the one before (a page held while the voice talks) is captured once and repeated. Each scene is
encoded on the laptop's GPU (Intel Quick Sync) when FFmpeg has it, otherwise with x264, while the next scene
is being captured; the scenes are then joined and the narration, the sounds and any music mixed last. The
export result says which encoder ran and how many frames were captured.

**Several videos at once.** Two videos export at the same time (`MOTION_EXPORTS`), each in its own
background browser, so they never queue behind each other; a third waits for a free slot and its editor says
so. The library's cards show **Exporting 45%** or **Waiting to export** for every one. An export alone
captures with 3 pages; beside another it gets its share of `MOTION_PAGE_BUDGET` (4). Measured on this laptop
(19 Nov 2026, a 112-second paper video at 4K): one export alone took 287 s; two at the same time finished
both in 465 s, against 574 s one after the other (about 19% sooner). Each export on its own runs slower
while another runs, so start the one you need soonest on its own first.

**The audio finish.** The music is **ducked** under the voice: a sidechain compressor keyed by the
narration pulls it about 10 dB down while the voice talks and lets it back up in the pauses and page
changes. Then the whole mix is brought to YouTube's loudness, **-14 LUFS integrated with the true peak at
-1.5 dBTP**, in two passes: the first measures it, the second applies one linear gain (a look-ahead limiter
first holds the few peaks that would cross the ceiling, so the gain stays linear instead of riding the
level). The export result reports the loudness it measured and set. A video with only paper sounds keeps
them at their own level. To leave the loudness alone, send `"loudness": false` with the export.

**Captions.** Every export writes `<the MP4's name>.srt` and `.vtt` next to it, for YouTube's subtitles
upload. They show the narration as written (LLM, not L-L-M, and no cue marks), timed by the voice: each word
appears when the voice says it (scenes without their voice yet use the estimate). Each caption is at most two
lines of 42 characters and stays up 1 to 7 seconds, broken at the end of a sentence first, then at a comma.
The current captions are also at `/api/motion/projects/<id>/captions.srt` and `captions.vtt`. Unchanged
scenes are reused from the last export, so after a small edit only that scene (and the one that tears or
turns from it) is rendered again. Files are under `motion-data\projects\<id>\renders\` and the Download
button.

### Models and cost

**Claude** in the editor's top bar picks the engine (Claude Code or API key), the model (Claude Opus 5.5 by
default, Sonnet 5.5 or Haiku 5.5) and the effort. Each Claude turn ends with a line of tokens and their API
price; on Claude Code that's counted against your plan, not billed per token. ElevenLabs bills the voice by
characters; the Voice menu says how many characters a Generate will send.

### Where it is kept

Everything is in the `motion-data` folder next to `backend` (ignored by Git): one folder per video with
`project.json`, one HTML file per scene, the thumbnail (`thumbnail.html`), uploads, the timed source
(`source.json`, a reference), the voice clips, documents, the chat, undo snapshots and exports with their captions. Set
`MOTION_DATA_DIR` to keep it elsewhere.

---

## 7. Speech models: speed and accuracy

Only used for videos **without** captions.

| Model | Download | Time for 1 hour of audio on a laptop CPU | Accuracy |
|-------|----------|------------------------------------------|----------|
| `tiny` | ~75 MB | ~4 min (estimate) | Fair: fine for clear speech |
| `base` | ~145 MB | ~7 min (estimate) | Good |
| `small` | ~460 MB | **~14 min (measured)**, the default | Very good |
| `medium` | ~1.5 GB | ~40 min (estimate) | Best: accents, noisy audio |

Measured on this laptop: a 15-minute talk took **3 min 33 s** with `small`. A rough rule is **1 minute of
waiting for every 4 minutes of video**. Videos *with* captions take a few seconds whatever their
length.

**Several videos at once.** Paste many links and they are transcribed side by side. Each step has its own
limit, so a long video never holds up the rest:

| Step | At once | Setting |
|------|---------|---------|
| Reading the video and its captions | every video (quick network calls) | |
| Downloading the audio (videos without captions) | 3 | `TRANSCRIBE_DOWNLOADS` |
| Speech-to-text (Whisper), one model shared | 2, with 4 CPU threads each | `TRANSCRIBE_PARALLEL`, `WHISPER_THREADS` |
| Screenshots, after the transcript | 2, in their own queue | `TRANSCRIBE_SCREENSHOTS` |

A video with captions is done in seconds even while two others are in speech-to-text, and the next
transcript no longer waits for the previous video's screenshots. Measured on this laptop (i5-13420H,
19 Nov 2026): two videos through Whisper side by side took about 15% less time than one after the other.
Six threads each was slower than four (the threads fight over the 8 cores), so four is the default.

---

## 8. Which sites work

yt-dlp supports more than 1,000 sites. The full list is at
https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md.

| Tested and working | Supported by yt-dlp, not tested here | Does not work (on purpose) |
|--------------------|--------------------------------------|----------------------------|
| YouTube: captions, auto-captions and speech-to-text | X / Twitter, LinkedIn, Facebook, TikTok, Reddit, Dailymotion, news sites… (public videos) | Videos that need a login: **Vimeo** now needs one for downloads; Instagram often does |
| Direct `.mp4` links | Direct `.webm`, `.mov`, `.mp3`, `.m4a`, `.m3u8` links | Private and members-only videos |
| | | DRM services: Netflix, Prime Video, Disney+… |
| | | Live streams that have not ended yet |

When a video can't be fetched, the page says why, for example *"This site only lets signed-in users
download this video"*. The app does not use your browser's logins or cookies.

---

## 9. Keeping it working (updates)

**Update yt-dlp every few weeks.** YouTube and other sites change often, and yt-dlp releases fixes
quickly. If videos that used to work start failing, do this first:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install --upgrade yt-dlp
```

Then restart the app.

Update everything:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install --upgrade -r backend\requirements.txt
cd frontend; npm install; npm run build; cd ..
```

---

## 10. Troubleshooting

| Problem | Cause and fix |
|---------|---------------|
| **"Access is denied"** when running `python` or `node` | Defender blocks that old version. Install the current one (Python 3.13, Node 24) as in [section 3](#3-installation-once). Check the cause in *Event Viewer → Applications and Services → Microsoft → Windows → Windows Defender → Operational* (event 1116, `TvmWarn`). Do not try to unblock it. |
| **"running scripts is disabled on this system"** for `setup.ps1` / `run.ps1` | Your PowerShell blocks scripts. Use the "by hand" commands in steps 5 and 4. |
| **"Download failed … not enough bytes were received"** during setup | The network dropped a large download. Run the command again; it resumes. |
| The page shows **"The transcriber service is not running"** | Start it with `.\backend\run.ps1` and reload the page. |
| **http://127.0.0.1:8765 shows `{"detail":"Not Found"}`** | The page was not built. Run step 6 (`npm run build`), then restart the app. |
| **"error while attempting to bind on address … 8765"** | The app is already running in another terminal, or something else uses port 8765. Close the other one, or find it with `Get-NetTCPConnection -LocalPort 8765`. |
| **"FFmpeg was not found"** banner | Install it (step 2) and open a new terminal, or point to its `bin` folder: `$env:FFMPEG_LOCATION = "C:\path\to\ffmpeg\bin"`. |
| **"The site asked for a sign-in to prove this is not a bot"** | YouTube is limiting downloads from your network. Wait and try later, and update yt-dlp (section 9). On cloud servers this happens a lot. |
| **"This site only lets signed-in users download this video"** | For example Vimeo. Not supported. |
| **Speech model download fails** (first run of a model) | The network blocks or drops `huggingface.co`. Try again, or copy the folder `%USERPROFILE%\.cache\huggingface\hub\models--Systran--faster-whisper-small` from a colleague's machine to the same place on yours. |
| **"open() got an unexpected keyword argument 'metadata_errors'"** | An old copy of `transcriber.py`. Newer PyAV versions broke faster-whisper's own audio reader, and the current code decodes with FFmpeg instead. Update the project files. |
| Transcribing is **very slow** | Use `base` or `tiny` under *Options*. Close heavy apps. Long videos without captions take minutes (section 7). |
| Transcript has **wrong words** or the wrong language | Set the *Language* option, or pick `medium`. For videos with poor automatic captions, tick *Ignore the video's captions*. |
| Wrong caption language picked | Type the language code in *Options → Language*. |
| A video worked yesterday but not today | Update yt-dlp (section 9). |

The terminal running the server shows the full error for anything the page reports as
"Something went wrong".

---

## 11. For developers

### Development mode: hot reload for the server and the page

Terminal 1 (the server, with hot reload, like nodemon):

```powershell
.\backend\run.ps1 -Dev
```

It runs the server and watches the backend's Python files (`backend\**\*.py`, tests and `.venv` left out). When one changes, it restarts the server and prints which file it was:

- **It waits for running work.** A change made while an export, a voice job, a Claude turn or a transcription is running (it asks `GET /api/busy`) waits for that work to finish. It says once what it is waiting for, then restarts.
- **Nothing is left running.** A restart stops the server's whole process tree, the export's headless browser and FFmpeg included.
- **A crash waits too.** If the server stops on an error (a typo in the file you just saved), it says so and waits for your next save.
- Type `rs` and Enter to restart at once. Ctrl+C stops it all.

`uvicorn --reload` is not used because on Windows it leaves the export's browser running and cuts an export short without a word.

Terminal 2 (the page, with live reload):

```powershell
cd frontend
npm run dev
```

Open http://localhost:5180. A change to the page's code shows at once, without a reload. Calls to `/api` are passed to the server on port 8765. The page at http://127.0.0.1:8765 (and Motion's exports) use the *built* page, so run `npm run build` when you are done.

To run a second copy beside the usual one (a test copy, say), set its port: `$env:TRANSCRIBER_PORT = "8799"; .\backend\run.ps1`.

### Tests and checks

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest -v          # captions, formats, errors; Motion's store, patches, undo, hashes, chat loop
.\.venv\Scripts\python.exe check_captions.py <url>  # can this machine read a video and its captions?
.\.venv\Scripts\python.exe check_audio.py <url> ... # can it download the audio?
cd ..\frontend
npx tsc -b                                          # type-check the page
```

### HTTP API

| Call | What it does |
|------|--------------|
| `GET /api/health` | `{ ok, ffmpeg, models, defaultModel }` |
| `GET /api/busy` | Work a restart would cut short: `{ busy, transcriptions, exports, voice, claude }` (counts). The dev runner waits for it. |
| `POST /api/jobs` with body `{ "url": "...", "language": "en", "model": "small", "forceWhisper": false, "screenshots": true }` | Starts a transcription and returns `{ "id": "..." }`. Only `url` is required. |
| `GET /api/jobs` | Every job in memory, newest first, without the transcripts (a finished one has a `summary`: source, language, length, lines) |
| `GET /api/jobs/{id}` | `state` (`queued` / `running` / `done` / `error` / `cancelled`), `stage` (`waiting` while it waits for a download or speech-to-text slot), `percent`, `message`, `title` once known, `transcript` when done, and `frames` (how the screenshots are going) |
| `POST /api/jobs/{id}/cancel` | Stops a waiting or running transcription |
| `DELETE /api/jobs/{id}` | Forgets a finished one (its screenshots stay on disk) |
| `GET /api/jobs/{id}/download?format=txt\|srt\|vtt&timestamps=true\|false` | The transcript as a file |
| `GET /api/jobs/{id}/frames` | The screenshots: `{ state, percent, message, items: [{ t, url, file, text }] }`. `state` is `off`, `waiting`, `running`, `done` or `none` (then `message` says why). Answered from disk after a restart. |
| `GET /api/jobs/{id}/frames/{file}` | One screenshot (JPEG) |
| `GET /api/jobs/{id}/frames.zip` | Every screenshot with `REFERENCES.md` and `references.json` |
| `/api/motion/...` | Motion: projects, scenes, undo, assets, chat (with long-polled live updates), export, brand kits, playlists and courses (`/collections`) and each video's publishing details (`/projects/<id>/details`). The list is at the top of `backend/motion/api.py`. |

Example:

```powershell
$job = Invoke-RestMethod -Method Post http://127.0.0.1:8765/api/jobs -ContentType "application/json" `
  -Body '{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw"}'
Invoke-RestMethod "http://127.0.0.1:8765/api/jobs/$($job.id)"
```

### Code map

| File | What is in it |
|------|---------------|
| `backend/transcriber.py` | `transcribe_url()` runs the whole flow: `fetch_info` → `fetch_captions` (picks the track, reads json3 / VTT / SRT, follows HLS caption playlists, removes rolling repeats) → `download_audio` → `decode_audio` (FFmpeg) → `run_whisper`. Also friendly error messages and the `to_txt` / `to_srt` / `to_vtt` formats. |
| `backend/screenshots.py` | The screenshots: `download_video` (720p video only), `scene_changes` and `pick_moments` (scene cuts plus the 15 s grid), `extract_frame`, `text_around` (what is said then), `take_screenshots` (all of that on a local file), the job folder, the zip and the 14-day clean-up. |
| `backend/app.py` | FastAPI: the job queue (several videos at once, with separate limits for downloads, speech-to-text and screenshots; jobs in memory, at most 50 kept), the endpoints, and serving `frontend/dist`. |
| `backend/dev.py` | Hot reload for development (`run.ps1 -Dev`): restarts the server when a backend `.py` file changes, after any running work (`/api/busy`). |
| `backend/test_transcriber.py` | Offline unit tests (the screenshots run on a test video FFmpeg makes). |
| `frontend/src/App.tsx` | The page: form, options, progress, transcript, search, copy and download, and the video prompt under a transcript. |
| `frontend/src/api.ts` | Calls to the server. |
| `frontend/src/format.ts` | Time format, paragraph grouping, "open the video at this time" links. |
| `frontend/src/PromptPanel.tsx` | The video prompt under a transcript: its details, the short forms table, copy and download. |
| `frontend/src/Screenshots.tsx` | The Screenshots section: progress, the grid, one screenshot large, the zip. |
| `frontend/src/videoPrompt.ts` | The prompt itself: the standing instructions, filled in with the video's details, its short forms and the transcript. |
| `frontend/src/shortForms.ts` | Finds short forms (Latin letters, and English letters written in Hindi) and suggests how each is said. |
| `frontend/src/styles.css` | Light and dark theme (follows the system setting), phone layout. |
| `backend/motion/store.py` | Motion's projects on disk: scenes, props, storyboard, patches, undo snapshots, assets, brand kits (and the built-in AlgoInsight and Zema Global kits), the bundle the player draws, the project state Claude sees, and the checks run on every scene Claude writes. |
| `backend/motion/prompts.py` | Claude's system prompt (how to make a video, the scene file contract, the rules) and its tools. |
| `backend/motion/publishing.py` | Playlists and courses (`collections.json`), the publishing details' format for YouTube and Udemy (what each field holds and its limits), the checks a top creator would make on them, and the descriptions assembled as they are pasted (and DETAILS.md). |
| `backend/motion/agent.py` | The chat loop on the API: streams Claude's reply into the chat, runs its tools, the style question, error handling, cost. |
| `backend/motion/claude_code.py` | The same turn on Claude Code (the Claude Agent SDK): Motion's tools served in-process, web search for facts, your login. |
| `backend/motion/voice.py` | Narration: the pronunciation table, cue positions, ElevenLabs with-timestamps (Pooja, Eleven v4), cue times, the narration track. |
| `frontend/src/motion/player/paper.ts` | The paper look: the frame, torn labels, components, tear and turn, the end screen, the fx entrances and their sounds. |
| `frontend/src/motion/player/kitEndScreen.ts` | The end screen for a kit with the large frame (the Zema kits): the kit's logo card, cards, highlighter, buttons, web-address card and page border, wide and tall. |
| `frontend/src/motion/player/frame.ts` | The frame in the other kits: the kit's logo bottom-left and its web address bottom-right, as pills in the kit's colours (at the top in 9:16). |
| `frontend/src/motion/player/kit/` | The explainer kit: `types.ts` (what a module gets and gives back), `index.ts` (the modules, and the load, prepare, make, finish, ready and sync steps the runtime calls), and one module per part: `icons.ts` (icons and logos), `sketch.ts` (the Excalidraw look), `excalidraw.ts` (the user's drawings and the shape library), `ds.ts` (coding visuals and the terminal), `sequence.ts`, `cast.ts` and `toon.ts` (people: our own cartoon rig) and `broll.ts` (clips kept at the scene time; an export frame waits for its clip). |
| `frontend/scripts/build-kit-icons.mjs` | Writes the kit's icons and logo index into `public/assets/motion/kit` from the Lucide package and the films' logo library (its header says how to run it). |
| `frontend/scripts/build-kit-shapes.mjs` | Writes the shape library (`kit/shapes/shapes.json`, with its SOURCES.md and the MIT licence) from eight public Excalidraw libraries at a pinned commit, and the same file for AlgoInsight's Film Studio. |
| `backend/motion/kitdata.py` | The kit as the backend reads it: find_icons, the checks for icon, logo, shape and person names, and the cast list in the system prompt. |
| `backend/motion/broll.py` | B-roll: clip conversion (a background worker), the Pexels and Pixabay search and import, and the credits. |
| `backend/motion/render.py` | Headless Edge/Chrome through Playwright: one frame with a layout report (for Claude's checks and posters), and the MP4 export (per-scene H.264, content-hash cache, concat, soundtrack). |
| `backend/motion/brand.py`, `hub.py`, `jobs.py`, `api.py` | Brand kit from a website; the chat log and live updates; the export queue (several videos at once, each on a renderer lane of its own); the HTTP routes. |
| `backend/test_motion.py` | Offline Motion tests (no API key, browser or network). |
| `frontend/motion-player.html`, `frontend/src/motion/player/` | The player: builds each scene in its own shadow root with a paused GSAP timeline and shows any moment on request. The preview and the export both use it, so the MP4 matches the preview. |
| `frontend/src/motion/` | The Motion pages: library, editor, chat, preview, properties, brand kit dialog. |

### Settings

| Environment variable | Default | What it does |
|----------------------|---------|--------------|
| `WHISPER_MODEL` | `small` | Default speech model (`tiny`, `base`, `small`, `medium`) |
| `FFMPEG_LOCATION` | found automatically | Folder that contains `ffmpeg.exe` |
| `ANTHROPIC_API_KEY` | none | Claude's API key, for the API-key engine (or put it in `backend\.env`) |
| `ELEVENLABS_API_KEY` | none | The ElevenLabs key for Generate voice (or put it in `backend\.env`) |
| `MOTION_ENGINE` | `claude-code` when installed | `claude-code` (your Claude login) or `api` (an API key) |
| `MOTION_VOICE_ID` | `fydPJq00SigRIaPxWgiS` (Pooja) | The ElevenLabs voice for new videos |
| `MOTION_MODEL`, `MOTION_EFFORT` | `claude-opus-5-5`, `high` | Motion's default model and effort (each video can change them) |
| `TRANSCRIBER_DATA_DIR` | `transcriber-data` next to `backend` | Where the screenshots are kept (`frames\<job id>\`) |
| `MOTION_DATA_DIR` | `motion-data` next to `backend` | Where Motion keeps its videos and brand kits |
| `MOTION_BROWSER_CHANNEL` | `msedge`, then `chrome` | Which installed browser renders Motion's frames |
| `MOTION_RENDER_PAGES` | `3` | Browser pages that render scenes at the same time during an export (one export alone) |
| `MOTION_TURNS` | `3` | Videos Claude works on at the same time (1 to 6); a message to one more is turned away until one finishes |
| `MOTION_EXPORTS` | `2` | Videos that export at the same time (1 to 4), each in its own background browser |
| `MOTION_SITE_URL` | `https://algoinsight.io` | The website the YouTube descriptions, blog posts and WhatsApp posts link to |
| `MOTION_YOUTUBE_CHANNEL` | `@AlgoInsight_io` | The YouTube channel's handle, shown on the Instagram story |
| `MOTION_PAGE_BUDGET` | `4` | Capture pages shared by exports running together (each gets its share) |
| `TRANSCRIBE_PARALLEL` | `2` | Videos in speech-to-text at the same time (1 to 4), sharing one Whisper model |
| `WHISPER_THREADS` | `4` | CPU threads for each video's speech-to-text |
| `TRANSCRIBE_DOWNLOADS` | `3` | Audio downloads at the same time |
| `TRANSCRIBE_SCREENSHOTS` | `2` | Videos whose screenshots are taken at the same time |

The server listens on `127.0.0.1` only, so other computers on the network can't reach it.

---

## 12. Cost, privacy and fair use

**Cost:** free, now and later. Whisper (model and code) is open source under the MIT licence.
faster-whisper is MIT, yt-dlp is public domain, FFmpeg is GPL/LGPL, and FastAPI and React are MIT.
There is no subscription, key or per-minute charge. OpenAI's *paid* Whisper cloud API is a
different product and is **not** used. The only costs are your laptop's CPU time and ~0.5–1.5 GB of
disk space for a model. **Motion** is the exception: Claude turns count against your Claude plan (on
Claude Code) or are billed to your Anthropic API account (with an API key), and Generate voice is billed by
ElevenLabs per character. The chat shows each turn's tokens; the Voice menu shows the characters.

**Privacy:** the audio and transcripts stay on your computer. The only outside connections are to the
video site and, once per model, to Hugging Face for the download. Transcripts disappear when the
server stops. **Motion** sends what you write in its chat, the files you attach there, the project's
scenes and the frames Claude checks to Anthropic (through Claude Code or the API), and each scene's
narration to ElevenLabs when you press Generate voice; the brand kit reader fetches the website you give
it, Claude may search the web for facts, and fonts come from Google Fonts once. Motion's videos stay in
`motion-data` on your computer.

**AI:** for transcripts, only Whisper, a speech-to-text model, and only for videos without captions. It
runs on your machine, and nothing is summarised or rewritten. Motion uses Claude, a language model, to
write the videos.

**Fair use:** many sites' terms limit downloading. Use this for videos you are allowed to use, such as
your own, your company's, or public talks for personal notes. Respect copyright, and do not publish
other people's transcripts.

---

## 13. Hosting it online

It is built to run locally. Serverless hosts like **Netlify** and **Vercel** can host the page but
**not** the full app:

- the Whisper model, FFmpeg and the libraries are larger than their function size limits;
- long transcriptions take longer than their function time limits;
- jobs are kept in the server's memory, which serverless functions don't keep between requests;
- YouTube often blocks downloads from cloud servers ("confirm you're not a bot").

To share it with a team, run the whole app unchanged on one small server, for example the company's
AWS. Put it behind a sign-in with usage limits, get approval first, and test YouTube access from that
server before you rely on it.

---

## 14. Uninstalling

1. Stop the app (**Ctrl + C**).
2. Delete the `video-transcriber` folder (Motion's videos are in its `motion-data` folder: copy them out first
   if you want to keep them).
3. Delete the downloaded speech models: `%USERPROFILE%\.cache\huggingface\hub\models--Systran--faster-whisper-*`.
4. If you don't need them for anything else, uninstall Python 3.13, FFmpeg and Node.js from
   **Settings → Apps**, or with `winget uninstall Python.Python.3.13`,
   `winget uninstall Gyan.FFmpeg.Essentials`, `winget uninstall OpenJS.NodeJS.LTS`.
