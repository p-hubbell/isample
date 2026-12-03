# iSample

**Turn Instagram reels into tagged WAV samples by sharing them to Discord from your phone.**

See a beat, loop or sound you like on Instagram? Share it to a private Discord channel. A few seconds
later (or as soon as your computer wakes up) it's a WAV in your samples folder, ready to drop into
Ableton or FL Studio. The filename already holds the tempo and key:

```
123bpm G#min - @beatsbycryptic - circles sample this - 2026-12-02.wav
```

iSample runs quietly in the background on your **Mac or Windows PC**. You don't open it and there's
nothing to click. Each person runs their own copy, with their own Discord bot, on their own computer.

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

## What you need

- **A Mac** (Apple silicon or Intel) with [Homebrew](https://brew.sh), **or a Windows 10/11 PC**.
  Linux isn't supported.
- A **Discord account** and the Discord app on your phone.
- About **15 minutes** for setup, once.

> **Windows support is new.** Its parts have automated tests, but it hasn't had much real-world use
> yet. If something doesn't work, please [open an issue](https://github.com/p-hubbell/isample/issues)
> and include the log (see Troubleshooting).

---

## Setup

Steps 2–3 (Discord) are the same everywhere. Steps 1, 4 and 5 have a **Mac** and a **Windows**
version. On Windows, type the commands into **PowerShell** (Start menu → "PowerShell").

### 1. Install iSample

**Mac** (Terminal):

```bash
brew install ffmpeg python@3.11 git
```

```bash
git clone https://github.com/p-hubbell/isample.git ~/isample
```

```bash
cd ~/isample && "$(brew --prefix)/bin/python3.11" -m venv .venv && .venv/bin/pip install -e .
```

**Windows** (PowerShell):

```powershell
winget install -e --id Python.Python.3.11; winget install -e --id Gyan.FFmpeg; winget install -e --id Git.Git
```

**Close PowerShell and open a new one** so it finds the tools you just installed. Then:

```powershell
git clone https://github.com/p-hubbell/isample.git $HOME\isample
```

```powershell
cd $HOME\isample; py -3.11 -m venv .venv; .venv\Scripts\pip install -e .
```

You can put the folder anywhere. If you move it later, re-run step 5.

### 2. Make a private Discord server

1. In Discord, click **+** at the bottom of the server list → **Create My Own** → **For me and my
   friends**. Give it any name.
2. Create a text channel, for example `#samples`.

Keep this server to yourself. iSample only reacts to *your* messages anyway, but your samples channel
stays tidier that way.

### 3. Create your bot

Go to the [Discord Developer Portal](https://discord.com/developers/applications):

1. Click **New Application** and name it (for example *iSample*).
2. Open the **Bot** tab:
   - Turn on **Message Content Intent**, then **Save Changes**. *(If you skip this, the bot can't read
     your links.)*
   - Click **Reset Token** and copy the token. **Treat it like a password.** Don't paste it into chats,
     files or screenshots. You'll enter it in step 5.
3. Open **OAuth2 → URL Generator**:
   - Scopes: tick **bot**.
   - Bot permissions: tick **View Channels**, **Read Message History**, **Send Messages**, **Add
     Reactions**.
   - Open the generated URL at the bottom and add the bot to your server.

### 4. Tell iSample which channel is yours

1. In Discord: **Settings → Advanced → Developer Mode** on.
2. Right-click your `#samples` channel → **Copy Channel ID**.
3. Right-click your own name → **Copy User ID**.
4. Create the config file and open it:

   **Mac:**

   ```bash
   mkdir -p ~/Library/Application\ Support/isample && cp config.example.toml ~/Library/Application\ Support/isample/config.toml
   ```

   ```bash
   open -e ~/Library/Application\ Support/isample/config.toml
   ```

   **Windows:**

   ```powershell
   mkdir -Force "$env:APPDATA\isample"; copy config.example.toml "$env:APPDATA\isample\config.toml"
   ```

   ```powershell
   notepad "$env:APPDATA\isample\config.toml"
   ```

5. Paste the two numbers in (no quotes) and save:

   ```toml
   channel_id = 123456789012345678   # your #samples channel
   owner_id = 234567890123456789     # you
   ```

### 5. Save the token and start iSample

**Mac:**

```bash
.venv/bin/python -m isample set-token
```

```bash
.venv/bin/python -m isample install-agent
```

**Windows:**

```powershell
.venv\Scripts\python -m isample set-token
```

```powershell
.venv\Scripts\python -m isample install-agent
```

`set-token` asks for the bot token. Paste it and press Enter. Nothing appears while you type. The token
is stored in the macOS Keychain or the Windows Credential Manager, not in a file.

`install-agent` starts iSample in the background. From then on it starts by itself every time you log
in and restarts if it ever stops. On a Mac this is a launchd agent: if macOS asks whether Python may
use the `isample` Keychain item, choose **Always Allow**. On Windows it's a Task Scheduler task called
*iSample*. It runs without a window.

### 6. Point your DAW at the samples folder

Samples go to the **iSample** folder inside your **Music** folder (created on the first save):
`~/Music/iSample` on a Mac, `C:\Users\<you>\Music\iSample` on Windows.

- **Ableton Live:** Browser → Places → **Add Folder…**
- **FL Studio:** Options → File settings → **Browser extra search folders**

### 7. Try it

On your phone, open any Instagram reel → **Share** → **Discord** → your `#samples` channel → send.
Watch for ⏳, then ✅ and a reply like *123 BPM · G# minor · saved as "…"*. You'll also get a
notification on your computer.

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

## Settings

The config file is at `~/Library/Application Support/isample/config.toml` (Mac) or
`%APPDATA%\isample\config.toml` (Windows). Run `install-agent` again after changing it.

| Setting | Default | What it does |
|---|---|---|
| `channel_id` | *(required)* | The channel iSample watches |
| `owner_id` | *(required)* | Your Discord user ID. Only your messages are processed |
| `samples_dir` | `"~/Music/iSample"` | Where WAVs are saved |
| `cookies_browser` | *(off)* | Use your Instagram login from a browser for posts that need it (see below) |
| `retry_interval_hours` | `3` | Minimum time between retries of a temporary failure |
| `give_up_after_days` | `7` | When a temporary failure becomes ❌ |

On Windows, write folder paths in **single** quotes so the backslashes are kept as they are:
`samples_dir = 'D:\Samples\iSample'`.

`cookies_browser` is optional. Most public reels work without it. Turn it on if you keep seeing 🔁
with "login required" or rate-limit messages, and stay logged in to Instagram in that browser.

- **Mac:** `"chrome"`, `"firefox"`, `"brave"` or `"safari"`. Safari needs **Full Disk Access** for the
  Python in your `.venv` (System Settings → Privacy & Security).
- **Windows:** use `"firefox"`. Chrome, Edge and Brave on Windows lock their cookies so that other
  programs can't read them.

## Commands

Run from the iSample folder. On Windows, write `.venv\Scripts\python` instead of `.venv/bin/python`.

| Command | What it does |
|---|---|
| `.venv/bin/python -m isample install-agent` | Start iSample in the background (or restart it) |
| `.venv/bin/python -m isample uninstall-agent` | Stop it and remove it from login |
| `.venv/bin/python -m isample set-token` | Save or replace the bot token |
| `.venv/bin/python -m isample delete-token` | Remove the saved bot token |
| `.venv/bin/python -m isample run` | Run in the foreground, logging to the terminal (for debugging) |

## Troubleshooting

Start with the log.

**Mac:**

```bash
tail -50 ~/Library/Logs/isample.log
```

**Windows:**

```powershell
Get-Content "$env:LOCALAPPDATA\isample\isample.log" -Tail 50
```

**The bot doesn't react at all.**
- Is it running?
  - Mac: `launchctl print gui/$(id -u)/com.isample.worker | grep state` should say `running`.
  - Windows: `schtasks /Query /TN iSample` should say `Running`.
- Is the bot online in your server's member list? If not, check the log for a token error, then run
  `set-token` and `install-agent` again.
- "Privileged intents" in the log means **Message Content Intent** is off (setup step 3).
- Double-check `channel_id` and `owner_id`. Shares in other channels or from other people are ignored
  on purpose.
- Make sure the bot can see the channel and has the four permissions from step 3.

**🔁 "login required" or rate-limit messages:** set `cookies_browser` (see Settings), log in to
Instagram in that browser, and run `install-agent` again.

**❌ "no audio in this post":** it's a photo post, or a post with no sound.

**❌ "not a post or reel":** the link points at a profile, story or audio page. Share the reel itself.

**❌ "audio conversion failed" or a missing-ffmpeg error (Windows):** ffmpeg isn't on the PATH yet.
Sign out of Windows and back in (or restart), then run `install-agent` again.

**It worked, then stopped after I moved the folder:** run `install-agent` again from the new location.

**Downloads started failing everywhere:** Instagram changes often. iSample updates its downloader
(yt-dlp) every day and retries failures after each update, so this usually fixes itself within a day.

## Updating

**Mac:**

```bash
git pull && .venv/bin/pip install -e . && .venv/bin/python -m isample install-agent
```

**Windows:**

```powershell
git pull; .venv\Scripts\pip install -e .; .venv\Scripts\python -m isample install-agent
```

## Uninstalling

Stop iSample and remove its token (on Windows, use `.venv\Scripts\python`):

```bash
.venv/bin/python -m isample uninstall-agent
```

```bash
.venv/bin/python -m isample delete-token
```

Then delete its settings and log.

**Mac:**

```bash
rm -rf ~/Library/Application\ Support/isample ~/Library/Logs/isample.log
```

**Windows:**

```powershell
Remove-Item -Recurse "$env:APPDATA\isample", "$env:LOCALAPPDATA\isample"
```

Your samples are left alone. Delete them yourself if you want. You can also delete the bot in the
Discord Developer Portal.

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
