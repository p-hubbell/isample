# iSample

**Turn Instagram reels into tagged WAV samples by sharing them to Discord from your phone.**

See a beat, loop or sound you like on Instagram? Share it to a private Discord channel. A few seconds
later (or as soon as your Mac wakes up) it's a WAV in your samples folder, ready to drop into Ableton or
FL Studio. The filename already holds the tempo and key:

```
123bpm G#min - @beatsbycryptic - circles sample this - 2026-12-02.wav
```

iSample runs quietly in the background on your Mac. You don't open it and there's nothing to click. Each
person runs their own copy, with their own Discord bot, on their own Mac.

---

## How it works

```
 Phone                     Discord                     Your Mac (iSample, in the background)
 ─────                     ───────                     ─────────────────────────────────────
 Instagram → Share  ──►   #samples channel   ──►   download audio (yt-dlp)
                            ⏳ … ✅               → convert to 24-bit WAV (ffmpeg)
                            "123 BPM · G# minor"  → estimate tempo + key (librosa)
                                    ▲             → name it, save it, notify you
                                    └──── reply ──┘
```

- **Your private Discord server is the inbox.** Sharing a link from your phone takes two taps, and
  Discord keeps every share until your Mac picks it up, even if your Mac was asleep or off.
- **iSample only acts on your messages in your one channel.** It ignores everyone and everything else.
- **Nothing runs in the cloud.** The download, conversion and analysis all happen on your Mac.

## What you need

- A **Mac** (Apple silicon or Intel) with [Homebrew](https://brew.sh). iSample uses the macOS Keychain,
  notifications and launchd, so it doesn't run on Windows or Linux.
- A **Discord account** and the Discord app on your phone.
- About **15 minutes** for setup, once.

---

## Setup

### 1. Install iSample

```bash
brew install ffmpeg python@3.11 git
```

```bash
git clone https://github.com/p-hubbell/isample.git ~/isample
```

```bash
cd ~/isample && "$(brew --prefix)/bin/python3.11" -m venv .venv && .venv/bin/pip install -e .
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
4. Create the config file and paste the two numbers in (no quotes):

   ```bash
   mkdir -p ~/Library/Application\ Support/isample && cp config.example.toml ~/Library/Application\ Support/isample/config.toml
   ```

   ```bash
   open -e ~/Library/Application\ Support/isample/config.toml
   ```

   ```toml
   channel_id = 123456789012345678   # your #samples channel
   owner_id = 234567890123456789     # you
   ```

### 5. Save the token and start iSample

```bash
.venv/bin/python -m isample set-token
```

Paste the bot token when asked. Nothing appears while you type, and it's stored in your macOS Keychain,
not in a file.

```bash
.venv/bin/python -m isample install-agent
```

iSample is now running. It starts by itself every time you log in and restarts if it ever crashes. If
macOS asks whether Python may use the `isample` Keychain item, choose **Always Allow**.

### 6. Point your DAW at the samples folder

Samples go to `~/Music/iSample` (created on the first save).

- **Ableton Live:** Browser → Places → **Add Folder…**
- **FL Studio:** Options → File settings → **Browser extra search folders**

### 7. Try it

On your phone, open any Instagram reel → **Share** → **Discord** → your `#samples` channel → send.
Watch for ⏳, then ✅ and a reply like *123 BPM · G# minor · saved as "…"*. You'll also get a
notification on your Mac.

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
`~/Music/iSample/.isample/index.csv`, a spreadsheet of everything you've saved.

**Sharing the same post twice** doesn't make a duplicate. If the file is still there, you get "already
saved as …". If you deleted it, it's downloaded again.

**When your Mac is asleep or offline,** shares wait in Discord. When it's back, iSample works through
them oldest first.

**Temporary failures** retry at most every 3 hours, when iSample reconnects, and after its daily
update. After 7 days of failing they become ❌. The reply on your message is updated in place, so the
channel doesn't fill up with bot messages.

## Settings

All in `~/Library/Application Support/isample/config.toml`. Run `install-agent` again after changing it.

| Setting | Default | What it does |
|---|---|---|
| `channel_id` | *(required)* | The channel iSample watches |
| `owner_id` | *(required)* | Your Discord user ID. Only your messages are processed |
| `samples_dir` | `"~/Music/iSample"` | Where WAVs are saved |
| `cookies_browser` | *(off)* | Use your Instagram login from a browser (`"chrome"`, `"safari"`, `"firefox"`, `"brave"`, …) for posts that need it |
| `retry_interval_hours` | `3` | Minimum time between retries of a temporary failure |
| `give_up_after_days` | `7` | When a temporary failure becomes ❌ |

`cookies_browser` is optional. Most public reels work without it. Turn it on if you keep seeing 🔁
with "login required" or rate-limit messages. Safari needs **Full Disk Access** for the Python in your
`.venv` (System Settings → Privacy & Security).

## Commands

Run from the iSample folder:

| Command | What it does |
|---|---|
| `.venv/bin/python -m isample install-agent` | Start iSample in the background (or restart it) |
| `.venv/bin/python -m isample uninstall-agent` | Stop it and remove it from login |
| `.venv/bin/python -m isample set-token` | Save or replace the bot token in the Keychain |
| `.venv/bin/python -m isample run` | Run in the foreground, logging to the terminal (for debugging) |

Logs: `~/Library/Logs/isample.log`

## Troubleshooting

Start with the log:

```bash
tail -50 ~/Library/Logs/isample.log
```

**The bot doesn't react at all.**
- Is it running? `launchctl print gui/$(id -u)/com.isample.worker | grep state` should say `running`.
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

**It worked, then stopped after I moved the folder:** run `install-agent` again from the new location.

**Downloads started failing everywhere:** Instagram changes often. iSample updates its downloader
(yt-dlp) every day and retries failures after each update, so this usually fixes itself within a day.

## Updating

```bash
git pull && .venv/bin/pip install -e . && .venv/bin/python -m isample install-agent
```

## Uninstalling

```bash
.venv/bin/python -m isample uninstall-agent
```

```bash
security delete-generic-password -s isample -a discord-bot-token
```

```bash
rm -rf ~/Library/Application\ Support/isample ~/Library/Logs/isample.log
```

Your samples in `~/Music/iSample` are left alone. Delete them yourself if you want. You can also delete
the bot in the Discord Developer Portal.

## Privacy and fair use

- Everything happens on your Mac. iSample talks only to Discord (your channel) and Instagram (the
  posts you share).
- Your bot token lives in the macOS Keychain. Your Instagram login is only used if you turn on
  `cookies_browser`, and then only by yt-dlp on your machine.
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

The code lives in `src/isample/`:

- `bot.py`: Discord events and the job queue
- `inbox.py`: decides what each message needs
- `pipeline.py`: download → WAV → analyse → save
- `media.py`: yt-dlp and ffmpeg
- `analysis.py`: tempo and key estimation
- `naming.py`: filenames
- `store.py`: SQLite state and the index CSV

The design and implementation plan are in `docs/superpowers/`.

## License

[MIT](LICENSE). The license covers the iSample code only, not the samples you download with it (see
[Privacy and fair use](#privacy-and-fair-use)).
