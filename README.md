# iSample

**Turn Instagram reels into tagged WAV samples by sharing them to Discord from your phone.**

See a beat, loop or sound you like on Instagram? Share it to a private Discord channel. A few seconds
later (or as soon as your computer wakes up) it's a WAV in your samples folder, ready to drop into
Ableton or FL Studio. The filename already holds the tempo and key:

```
123bpm G#min - @beatsbycryptic - circles sample this - 2026-12-02.wav
```

iSample runs quietly in the background on your computer. You don't open it and there's nothing to
click. Each person runs their own copy, with their own Discord bot, on their own computer.

---

## How it works

```
 Phone                     Discord                     Your computer (iSample, in the background)
 ─────                     ───────                     ──────────────────────────────────────────
 Instagram → Share  ──►   #samples channel   ──►   download audio (yt-dlp)
                            ⏳ … ✅               → convert to 24-bit WAV (ffmpeg)
                            "123 BPM · G# minor"  → estimate tempo + key (librosa)
                                    ▲             → name it, save it, notify you
                                    └──── reply ──┘
```

- **Your private Discord server is the inbox.** Sharing a link from your phone takes two taps, and
  Discord keeps every share until your computer picks it up, even if it was asleep or off.
- **iSample only acts on your messages in your one channel.** It ignores everyone and everything else.
- **Nothing runs in the cloud.** The download, conversion and analysis all happen on your computer.

## Get started

You need a computer, a Discord account, and the Discord app on your phone. Setup takes about 15
minutes, once.

| | |
|---|---|
| 🍎 **[Set up on a Mac](docs/setup-mac.md)** | Apple silicon or Intel, with Homebrew |
| 🪟 **[Set up on Windows](docs/setup-windows.md)** | Windows 10 or 11. **Experimental:** not yet run on a real Windows PC |

Linux isn't supported.

---

## Using it

Share any reel or video post to `#samples`. You can add a note, and links pasted from a browser work
too. Every Instagram post or reel link in a message is processed.

| Reaction | Meaning |
|---|---|
| ⏳ | Working on it |
| ✅ | Saved. The reply has the BPM, key and filename |
| 🔁 | Temporary problem (rate limit, network). It retries by itself |
| ❌ | Can't be done. The reply says why (for example a photo post has no audio) |

**Filenames** look like `{bpm}bpm {key} - @{account} - {first caption words} - {date}.wav`. If the
tempo or key can't be estimated (silence, pure noise), that part is left out rather than guessed.

**Carousels** with several videos save one file per video, numbered by video and skipping the photos:
`… (1 of 3).wav`, `… (2 of 3).wav`, `… (3 of 3).wav`.

**Each WAV keeps its source.** The original post link is in the WAV's comment tag and in
`.isample/index.csv` inside the samples folder, a spreadsheet of everything you've saved.

**Sharing the same post twice** doesn't make a duplicate. If the file is still there, you get "already
saved as …". If you deleted it, it's downloaded again.

**When your computer is asleep or offline,** shares wait in Discord. When it's back, iSample works
through them oldest first.

**Temporary failures** retry at most every 3 hours, when iSample reconnects, and after its daily
update. After 7 days of failing they become ❌. The reply on your message is updated in place, so the
channel doesn't fill up with bot messages.

If something isn't working, see the troubleshooting section of the
[Mac](docs/setup-mac.md#troubleshooting) or [Windows](docs/setup-windows.md#troubleshooting) guide.

## Settings

The config file is at `~/Library/Application Support/isample/config.toml` on a Mac and
`%APPDATA%\isample\config.toml` on Windows. Run `install-agent` again after changing it.

| Setting | Default | What it does |
|---|---|---|
| `channel_id` | *(required)* | The channel iSample watches |
| `owner_id` | *(required)* | Your Discord user ID. Only your messages are processed |
| `samples_dir` | `"~/Music/iSample"` | Where WAVs are saved |
| `cookies_browser` | *(off)* | Use your Instagram login from a browser for posts that need it: `"chrome"`, `"firefox"`, `"brave"`, `"safari"` on a Mac; `"firefox"` only on Windows |
| `retry_interval_hours` | `3` | Minimum time between retries of a temporary failure |
| `give_up_after_days` | `7` | When a temporary failure becomes ❌ |

Most public reels work without `cookies_browser`. Turn it on if you keep seeing 🔁 with "login
required" or rate-limit messages.

## Privacy and fair use

- Everything happens on your computer. iSample talks only to Discord (your channel) and Instagram (the
  posts you share).
- Your bot token lives in the macOS Keychain or the Windows Credential Manager. Your Instagram login is
  only used if you turn on `cookies_browser`, and then only by yt-dlp on your machine.
- Samples belong to the people who made them. iSample is for your own practice, study and crate-digging.
  Clear samples before releasing music that uses them, and credit the creators. The `@account` is in
  every filename to make that easy.
- Downloading from Instagram may conflict with Instagram's Terms of Use. Use it for personal purposes,
  at your own discretion.

## Development

```bash
.venv/bin/pip install -e '.[dev]'
```

```bash
.venv/bin/pytest
```

GitHub Actions runs the tests on macOS and Windows on every push. On the Windows runner,
`ISAMPLE_SYSTEM_TESTS=1` also registers the real Task Scheduler task and shows a real notification.
Don't set that variable on your own PC.

The code lives in `src/isample/`:

- `bot.py`: Discord events and the job queue
- `inbox.py`: decides what each message needs
- `pipeline.py`: download → WAV → analyse → save
- `media.py`: yt-dlp and ffmpeg
- `analysis.py`: tempo and key estimation
- `naming.py`: filenames
- `store.py`: SQLite state and the index CSV
- `system.py`: picks the Mac or Windows pieces
- `macos.py`: launchd agent and notifications
- `windows.py`: Task Scheduler task and notifications

The design and implementation plan are in `docs/superpowers/`.

## License

[MIT](LICENSE). The license covers the iSample code only, not the samples you download with it (see
[Privacy and fair use](#privacy-and-fair-use)).
