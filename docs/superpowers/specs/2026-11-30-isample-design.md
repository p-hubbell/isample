# iSample: design

## Intent

Get the audio from an Instagram post into Ableton or FL Studio with as little effort as possible.

The user finds audio worth sampling while scrolling Instagram on their phone. Sometimes they are at their Mac and want the sample in a session right away. Other times they want it in a session days or weeks later.

## Goals

- Capture is one share from the phone: Instagram → Share → Discord → the samples channel. Nothing else happens on the phone.
- The sample lands in one samples folder on the Mac that both Ableton (Places) and FL Studio (browser extra search folder) show, so it never needs importing twice.
- When the Mac is awake, the sample is ready a few seconds after sharing, with a macOS notification.
- When the Mac is asleep or closed, shares wait in Discord and are processed when it wakes, however long that takes.
- Every sample gets a tempo and key estimate.
- Samples are findable weeks later from the filename alone, and the original post link is kept.
- Idle cost on the Mac is close to zero. The Discord desktop app is not used or required.

## Non-goals

- Stem separation. The user does this themselves when needed.
- Trimming, chopping, or loop detection. The full clip is delivered.
- Sampling on the phone or sending audio back to the phone.
- Platforms other than Instagram in v1 (my call).
- Photo or carousel posts whose only audio is an attached song, and Instagram audio pages (`/reels/audio/...`). Only video posts and reels are sampled; anything else is a permanent "no audio in this post" failure.

## Anti-goals

- Noticeable CPU or battery use while idle.
- A shared link that silently never becomes a sample. Every share ends in either a saved file or a visible reason it failed.
- Shares lost because the Mac was offline.

## Constraints

- Mac: M3 MacBook Air, macOS. DAWs: Ableton Live and FL Studio.
- Phone needs the Discord app. iOS and Android both work, since Discord is in the share sheet on both.
- Downloading uses `yt-dlp`. Instagram changes break it periodically, so it must stay current.
- Login-gated posts need the user's Instagram session cookies, read from a browser on the Mac (`yt-dlp --cookies-from-browser`). Personal-volume use on the user's own account.
- No cloud server does the downloading: Instagram heavily blocks datacenter IPs.
- The Discord bot needs the Message Content intent turned on in the Discord developer portal to read link text.

## Approaches

1. **iCloud Drive inbox.** An iOS Shortcut writes the link to an iCloud Drive folder that the Mac watches. Queues while the Mac sleeps. Ties capture to Apple's ecosystem and iCloud sync delay. Rejected: the user wants no dependence on the Apple ecosystem.
2. **Direct to the Mac** (Shortcuts SSH action or a small local server). Near-instant, but fails when the Mac is asleep or on another network, and nothing queues. Rejected: doesn't cover the "later" case on its own.
3. **Chat-bot inbox.** Share to a chat; a small background process on the Mac picks links up.
   - Telegram: simplest bot setup, but the Bot API keeps undelivered updates for at most 24 hours, so shares are lost if the Mac is closed longer than a day.
   - **Discord (picked):** messages stay in the channel indefinitely, so the Mac catches up after any length of absence. The user already uses Discord. The channel doubles as a log of everything saved.

## Design

### Flow

```
Phone: Instagram post → Share → Discord → #samples (private server)
                                   │
Mac:  isample worker (always running, ~idle) ◄──┘
        1. pick up message, react ⏳
        2. yt-dlp: download audio
        3. ffmpeg: convert to WAV
        4. estimate tempo + key
        5. name file, write to ~/Music/iSample
        6. record post link + metadata
        7. react ✅ and reply with result  (or ❌ + reason)
        8. macOS notification
```

### Discord side

- A private Discord server owned by the user with one text channel, `#samples`.
- A bot application added to that server, Message Content intent enabled.
- The worker only acts on messages in `#samples` from the user's own Discord user ID. Everything else is ignored.
- A message can contain any text; the worker extracts every `instagram.com` post (`/p/<id>`) or reel (`/reel/<id>`, `/reels/<id>`, but not `/reels/audio/...`) URL in it, plus the `instagram.com/share/<code>` links the phone share sheet produces, which are resolved to the post or reel they redirect to. Other Instagram URLs get a one-line "not a post or reel" reply.
- Status is tracked per URL and shown on the message (my call):
  - ⏳ while the message is being processed.
  - ✅ when every URL succeeded.
  - 🔁 when any URL hit a temporary failure and is waiting to retry.
  - ❌ when any URL failed permanently and nothing is waiting to retry.
- On completion the bot replies with one line per URL (later retries edit that same reply), e.g. `92 BPM · F minor · saved as "92bpm Fmin - @account - late night keys - 2026-11-30.wav"`, or that URL's failure reason.

### Failures and retry (my call)

- **Permanent:** private post the user's account can't see, post deleted, no audio. Never retried automatically.
- **Temporary:** download blocked or rate-limited, expired cookies, network down, `yt-dlp` extractor error. Marked 🔁 and retried after the next `yt-dlp` update, on the next startup or reconnect, and otherwise at most every few hours. After 7 days of temporary failures the URL becomes a permanent failure, with the last reason in the reply.
- Re-sharing a failed link always tries again.

### Mac worker

- Python, run as a launchd user agent: starts at login, restarts if it crashes (my call).
- Holds one Discord gateway connection and does nothing until a message arrives.
- **Catch-up:** keeps a local state file with per-URL status. On startup and on every reconnect (including after sleep/wake), it fetches all `#samples` messages newer than the last one it has seen and processes them oldest-first, then retries any URLs due for retry, before handling live messages. URLs already saved or permanently failed are never reprocessed from the same message.
- Processes one link at a time.
- Keeps `yt-dlp` current: updates it on startup and once a day.
- The bot token is stored in the macOS Keychain (my call), never in the project folder.

### Output

- Folder: `~/Music/iSample` (my call; configurable).
- Format: WAV, 24-bit, at the source sample rate (my call).
- Filename: `{bpm}bpm {key} - @{account} - {caption words} - {YYYY-MM-DD}.wav`
  - Example: `92bpm Fmin - @someaccount - late night keys - 2026-11-30.wav`
  - Tempo first so sorting by name groups samples by tempo (my call).
  - Key as root + `maj`/`min`, e.g. `Fmin`, `C#maj`.
  - Caption words: the first few words of the caption, stripped of hashtags, emoji, and characters unsafe in filenames; omitted if the caption is empty.
  - Date: the date the sample was saved (my call).
- Carousel posts with several videos: one file per video, suffixed `(2 of 3)`, counting videos only (photos in the carousel are skipped and not counted).
- The original post URL is written into the WAV's comment metadata and into an index file at `~/Music/iSample/.isample/index.csv` (filename, post URL, account, caption, tempo, key, saved date).
- Duplicates (my call): a post (and carousel position) counts as already saved only if the index lists it and that file still exists at its indexed path. Then the bot replies with the existing filename instead of downloading again. If the file was moved, renamed, or deleted, re-sharing downloads it again.

### Tempo and key

- Estimates only, shown as-is in the filename. Half/double tempo errors are expected occasionally.
- If either estimate fails, that part of the filename is omitted rather than guessed.

## Left to the builder

- Choice of Python libraries for Discord, tempo detection, and key detection.
- How `yt-dlp` updates itself, and which browser cookies are read from (configurable).
- Config file format and location, logging, reconnect/backoff behavior.
- Install/setup script, including step-by-step setup of the Discord server and bot.
- How the macOS notification is sent.
