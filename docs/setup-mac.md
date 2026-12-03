# Set up iSample on a Mac

About 15 minutes, once. You need a Mac (Apple silicon or Intel), a Discord account, and the Discord
app on your phone. Type the commands into **Terminal** (Applications → Utilities → Terminal).

← [Back to the README](../README.md)

## 1. Install iSample

If you don't have [Homebrew](https://brew.sh) yet, install it first. Then:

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

## 2. Make a private Discord server

1. In Discord, click **+** at the bottom of the server list → **Create My Own** → **For me and my
   friends**. Give it any name.
2. Create a text channel, for example `#samples`.

Keep this server to yourself. iSample only reacts to *your* messages anyway, but your samples channel
stays tidier that way.

## 3. Create your bot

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

## 4. Tell iSample which channel is yours

1. In Discord: **Settings → Advanced → Developer Mode** on.
2. Right-click your `#samples` channel → **Copy Channel ID**.
3. Right-click your own name → **Copy User ID**.
4. Create the config file and open it:

   ```bash
   mkdir -p ~/Library/Application\ Support/isample && cp config.example.toml ~/Library/Application\ Support/isample/config.toml
   ```

   ```bash
   open -e ~/Library/Application\ Support/isample/config.toml
   ```

5. Paste the two numbers in (no quotes) and save:

   ```toml
   channel_id = 123456789012345678   # your #samples channel
   owner_id = 234567890123456789     # you
   ```

## 5. Save the token and start iSample

```bash
.venv/bin/python -m isample set-token
```

Paste the bot token and press Enter. Nothing appears while you type. The token is stored in your macOS
Keychain, not in a file.

```bash
.venv/bin/python -m isample install-agent
```

iSample is now running in the background. It starts by itself every time you log in and restarts if it
ever stops. If macOS asks whether Python may use the `isample` Keychain item, choose **Always Allow**.

## 6. Point your DAW at the samples folder

Samples go to `~/Music/iSample` (created on the first save).

- **Ableton Live:** Browser → Places → **Add Folder…**
- **FL Studio:** Options → File settings → **Browser extra search folders**

## 7. Try it

On your phone, open any Instagram reel → **Share** → **Discord** → your `#samples` channel → send.
Watch for ⏳, then ✅ and a reply like *123 BPM · G# minor · saved as "…"*. You'll also get a
notification on your Mac.

That's it. See [Using it](../README.md#using-it) for what the reactions mean and how files are named.

---

## Commands

Run from the iSample folder:

| Command | What it does |
|---|---|
| `.venv/bin/python -m isample install-agent` | Start iSample in the background (or restart it) |
| `.venv/bin/python -m isample uninstall-agent` | Stop it and remove it from login |
| `.venv/bin/python -m isample set-token` | Save or replace the bot token |
| `.venv/bin/python -m isample delete-token` | Remove the saved bot token |
| `.venv/bin/python -m isample run` | Run in the foreground, logging to the terminal (for debugging) |

Settings live in `~/Library/Application Support/isample/config.toml`. See
[Settings](../README.md#settings), and run `install-agent` again after changing them.

## Troubleshooting

Start with the log:

```bash
tail -50 ~/Library/Logs/isample.log
```

**The bot doesn't react at all.**
- Is it running? This should print `state = running`:

  ```bash
  launchctl print gui/$(id -u)/com.isample.worker | grep state
  ```

- Is the bot online in your server's member list? If not, check the log for a token error, then run
  `set-token` and `install-agent` again.
- "Privileged intents" in the log means **Message Content Intent** is off (step 3).
- Double-check `channel_id` and `owner_id`. Shares in other channels or from other people are ignored
  on purpose.
- Make sure the bot can see the channel and has the four permissions from step 3.

**🔁 "login required" or rate-limit messages:** add `cookies_browser = "chrome"` (or `"firefox"`,
`"brave"`, `"safari"`) to the config, stay logged in to Instagram in that browser, and run
`install-agent` again. Safari also needs **Full Disk Access** for `.venv/bin/python` (System Settings →
Privacy & Security).

**❌ "no audio in this post":** it's a photo post, or a post with no sound.

**❌ "not a post or reel":** the link points at a profile, story or audio page. Share the reel itself.

**It worked, then stopped after I moved the folder:** run `install-agent` again from the new location.

**Downloads started failing everywhere:** Instagram changes often. iSample updates its downloader
(yt-dlp) every day and retries failures after each update, so this usually fixes itself within a day.

## Updating

```bash
cd ~/isample && git pull && .venv/bin/pip install -e . && .venv/bin/python -m isample install-agent
```

## Uninstalling

From the iSample folder:

```bash
.venv/bin/python -m isample uninstall-agent && .venv/bin/python -m isample delete-token
```

```bash
rm -rf ~/Library/Application\ Support/isample ~/Library/Logs/isample.log
```

Your samples in `~/Music/iSample` are left alone. Delete them yourself if you want. You can also delete
the bot in the Discord Developer Portal.
