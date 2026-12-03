# Set up iSample on Windows

> **⚠️ Experimental:** Windows support hasn't been run on a real Windows PC yet. It may not work.
> If you try it, please [open an issue](https://github.com/p-hubbell/isample/issues) saying what
> happened, and include the log (see [Troubleshooting](#troubleshooting)), whether it worked or not.

About 15 minutes, once. You need a Windows 10 or 11 PC, a Discord account, and the Discord app on
your phone. Type the commands into **PowerShell** (Start menu → type "PowerShell" → open it).

← [Back to the README](../README.md)

## 1. Install iSample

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

## 5. Save the token and start iSample

```powershell
.venv\Scripts\python -m isample set-token
```

Paste the bot token (right-click pastes in PowerShell) and press Enter. Nothing appears while you type.
The token is stored in the Windows Credential Manager, not in a file.

```powershell
.venv\Scripts\python -m isample install-agent
```

iSample is now running in the background as a Task Scheduler task called *iSample*, without a window.
It starts by itself every time you log in and restarts if it ever stops.

## 6. Point your DAW at the samples folder

Samples go to `C:\Users\<you>\Music\iSample` (created on the first save).

- **Ableton Live:** Browser → Places → **Add Folder…**
- **FL Studio:** Options → File settings → **Browser extra search folders**

## 7. Try it

On your phone, open any Instagram reel → **Share** → **Discord** → your `#samples` channel → send.
Watch for ⏳, then ✅ and a reply like *123 BPM · G# minor · saved as "…"*. You'll also get a
notification on your PC.

That's it. See [Using it](../README.md#using-it) for what the reactions mean and how files are named.

---

## Commands

Run from the iSample folder:

| Command | What it does |
|---|---|
| `.venv\Scripts\python -m isample install-agent` | Start iSample in the background (or restart it) |
| `.venv\Scripts\python -m isample uninstall-agent` | Stop it and remove it from login |
| `.venv\Scripts\python -m isample set-token` | Save or replace the bot token |
| `.venv\Scripts\python -m isample delete-token` | Remove the saved bot token |
| `.venv\Scripts\python -m isample run` | Run in the foreground, logging to the window (for debugging) |

Settings live in `%APPDATA%\isample\config.toml`. See [Settings](../README.md#settings), and run
`install-agent` again after changing them. Write folder paths in **single** quotes so the backslashes
are kept as they are: `samples_dir = 'D:\Samples\iSample'`.

## Troubleshooting

Start with the log:

```powershell
Get-Content "$env:LOCALAPPDATA\isample\isample.log" -Tail 50
```

**The bot doesn't react at all.**
- Is it running? This should show `Running`:

  ```powershell
  schtasks /Query /TN iSample
  ```

- Is the bot online in your server's member list? If not, check the log for a token error, then run
  `set-token` and `install-agent` again.
- "Privileged intents" in the log means **Message Content Intent** is off (step 3).
- Double-check `channel_id` and `owner_id`. Shares in other channels or from other people are ignored
  on purpose.
- Make sure the bot can see the channel and has the four permissions from step 3.

**❌ "audio conversion failed" or a missing-ffmpeg error:** ffmpeg isn't on the PATH yet. Sign out of
Windows and back in (or restart), then run `install-agent` again.

**🔁 "login required" or rate-limit messages:** add `cookies_browser = "firefox"` to the config, stay
logged in to Instagram in Firefox, and run `install-agent` again. Chrome, Edge and Brave on Windows lock
their cookies so other programs can't read them, so only Firefox works here.

**❌ "no audio in this post":** it's a photo post, or a post with no sound.

**❌ "not a post or reel":** the link points at a profile, story or audio page. Share the reel itself.

**It worked, then stopped after I moved the folder:** run `install-agent` again from the new location.

**Downloads started failing everywhere:** Instagram changes often. iSample updates its downloader
(yt-dlp) every day and retries failures after each update, so this usually fixes itself within a day.

## Updating

```powershell
cd $HOME\isample; git pull; .venv\Scripts\pip install -e .; .venv\Scripts\python -m isample install-agent
```

## Uninstalling

From the iSample folder:

```powershell
.venv\Scripts\python -m isample uninstall-agent; .venv\Scripts\python -m isample delete-token
```

```powershell
Remove-Item -Recurse "$env:APPDATA\isample", "$env:LOCALAPPDATA\isample"
```

Your samples in `Music\iSample` are left alone. Delete them yourself if you want. You can also delete
the bot in the Discord Developer Portal.
