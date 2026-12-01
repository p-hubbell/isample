# iSample

Share an Instagram reel or video post from your phone to a private Discord channel; a few seconds later
(or whenever your Mac next wakes up) it is a tempo- and key-tagged WAV in `~/Music/iSample`, visible in
Ableton and FL Studio.

```
92bpm Fmin - @someaccount - late night keys - 2026-11-30.wav
```

The bot reacts on your message (⏳ working, ✅ saved, 🔁 will retry, ❌ failed) and replies with the
BPM, key and filename. The original post link is in each WAV's comment tag and in
`~/Music/iSample/.isample/index.csv`.

## Setup (once)

1. **Install tools and the package** (Apple silicon Mac, Homebrew):

   ```bash
   brew install ffmpeg python@3.11
   cd ~/projects/isample
   /opt/homebrew/bin/python3.11 -m venv .venv
   .venv/bin/pip install -e .
   ```

2. **Create a private Discord server** (or use one you own) with a text channel, e.g. `#samples`.

3. **Create the bot** at <https://discord.com/developers/applications>:
   - New Application → **Bot** → Reset Token, copy the token (you'll paste it in step 5).
   - On the same Bot page, turn on **Message Content Intent**.
   - **OAuth2 → URL Generator**: scope `bot`; permissions **View Channels, Read Message History,
     Send Messages, Add Reactions**. Open the generated URL and add the bot to your server.

4. **Write the config.** In Discord: Settings → Advanced → **Developer Mode** on. Right-click the
   `#samples` channel → Copy Channel ID; right-click your own name → Copy User ID. Then:

   ```bash
   mkdir -p ~/Library/Application\ Support/isample
   cp config.example.toml ~/Library/Application\ Support/isample/config.toml
   open -e ~/Library/Application\ Support/isample/config.toml
   ```

   Put the two IDs in (numbers, no quotes).

5. **Store the token and start the worker:**

   ```bash
   .venv/bin/python -m isample set-token
   ```

   ```bash
   .venv/bin/python -m isample install-agent
   ```

   On first start macOS asks whether Python may read the `isample` Keychain item: choose **Always Allow**.
   The worker now starts at login and restarts if it crashes. Logs: `~/Library/Logs/isample.log`.

6. **Point your DAWs at the folder** (`~/Music/iSample`, created on first save):
   - Ableton Live: Browser → Places → **Add Folder…**
   - FL Studio: Options → File settings → **Browser extra search folders**

7. **Optional — login-gated posts:** add `cookies_browser = "chrome"` (or `safari`, `firefox`,
   `brave`, …) to the config to let yt-dlp use your Instagram session from that browser, then
   `python -m isample install-agent` again to restart. Safari needs Full Disk Access for the Python binary.

## Use

Instagram → Share → Discord → `#samples`. Any message text is fine; every post/reel link in it is
processed. Photo posts and audio pages get a ❌ with the reason. Share the same post again to retry a
failure; if the file is still where iSample saved it, you get "already saved as …" instead of a duplicate.

## Commands

| Command | What it does |
|---|---|
| `python -m isample run` | Run in the foreground (what launchd runs) |
| `python -m isample set-token` | Save the bot token to the Keychain |
| `python -m isample install-agent` | Install/restart the background agent |
| `python -m isample uninstall-agent` | Stop and remove it |

## How it behaves

- One Discord gateway connection, otherwise idle. After sleep or a restart it reads every message newer
  than the last one it handled, oldest first, then retries anything due.
- Temporary failures (rate limits, network, expired cookies) retry at most every 3 hours, on reconnect,
  and after each daily yt-dlp update; after 7 days they become ❌. The same reply is edited each time.
- yt-dlp updates itself daily (it breaks when Instagram changes).

## Development

```bash
.venv/bin/pip install -e '.[dev]'
```

```bash
.venv/bin/pytest
```
