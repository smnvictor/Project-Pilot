# Install Project Pilot on an Oracle VPS with Ubuntu 24.04, an Arch Linux PC and an iPhone

[<kbd>**English**</kbd>](setup.md) [<kbd>Français</kbd>](setup.fr.md)

[Back to the README](../README.md) · [Command reference](commandes.md)

## 1. PC — Connect to the VPS as `ubuntu`

If you don’t have a `vps` alias, add this block to `~/.ssh/config`. Substitute your server address and the path to your Oracle key.

```sshconfig
Host vps
    HostName VPS_ADDRESS
    User ubuntu
    IdentityFile ~/.ssh/ORACLE_KEY
    IdentitiesOnly yes
```

Open the administrator session.

```bash
ssh vps
```

## 2. VPS · ubuntu — Install system tools

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git gh python3 tmux util-linux openssh-server nano zsh
```

## 3. VPS · ubuntu — Create the pilot account and prepare SSH

```bash
sudo adduser --disabled-password --gecos "" pilot
sudo install -d -m 700 -o pilot -g pilot /home/pilot/.ssh
sudo -u pilot touch /home/pilot/.ssh/authorized_keys
sudo chmod 600 /home/pilot/.ssh/authorized_keys
```

## 4. PC · second terminal — Create a dedicated SSH key for Project Pilot

```bash
mkdir -p ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/pilot_vps -C "pilot-pc"
```

## 5. PC — Add the public key to the pilot account

```bash
ssh vps 'sudo -u pilot tee -a /home/pilot/.ssh/authorized_keys >/dev/null' < ~/.ssh/pilot_vps.pub
```

## 6. VPS · ubuntu — Install Tailscale and open the sign-in link

```bash
curl -fsSL https://tailscale.com/install.sh -o install-tailscale.sh
sudo sh install-tailscale.sh
sudo tailscale up
```

On the VPS as `ubuntu`, record the address to use in place of `VPS_TAILSCALE_IP`.

```bash
tailscale ip -4
```

## 7. PC · Arch Linux — Install Tailscale

```bash
sudo pacman -Syu --needed tailscale micro
```

If the kernel was updated, save your work and restart your PC.

```bash
sudo systemctl reboot
```

Enable Tailscale on your PC. Open the link and sign in with the same account you used on the VPS.

```bash
sudo systemctl enable --now tailscaled
sudo tailscale up
```

## 8. Connect your PC to the VPS over Tailscale

On your PC, use the administrator connection to retrieve the server’s SSH fingerprint.

```bash
ssh vps 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub'
```

Replace `VPS_TAILSCALE_IP` with the address from step 6. Accept the connection only if the ED25519 fingerprint matches the one you retrieved.

```bash
ssh -o IdentitiesOnly=yes -o HostKeyAlgorithms=ssh-ed25519 -i ~/.ssh/pilot_vps pilot@VPS_TAILSCALE_IP
```

## 9. PC — Create the `pilot` SSH shortcut

Return to your local terminal.

```bash
exit
```

Open your SSH configuration.

```bash
micro ~/.ssh/config
```

Add this block at the top of the file, replacing `VPS_TAILSCALE_IP`.

```sshconfig
Host pilot
    HostName VPS_TAILSCALE_IP
    User pilot
    IdentityFile ~/.ssh/pilot_vps
    IdentitiesOnly yes
```

Save with Ctrl+S and exit with Ctrl+Q.

Connect to the VPS.

```bash
ssh pilot
```

## 10. VPS · pilot — Connect to GitHub over HTTPS

```bash
gh auth login --hostname github.com --git-protocol https --web
```

If prompted, allow Git authentication, then press Enter.

On your PC, enter the code at [github.com/login/device](https://github.com/login/device) and authorize GitHub CLI using the account that has access to Project Pilot.

Back on the VPS as `pilot`, configure Git for GitHub.

```bash
gh auth setup-git --hostname github.com
```

## 11. VPS · pilot — Use your GitHub username and noreply address for commits

```bash
login=$(gh api user --jq .login) &&
id_github=$(gh api user --jq .id) &&
git config --global user.name "$login" &&
git config --global user.email "${id_github}+${login}@users.noreply.github.com"
```

## 12. VPS · pilot — Clone Project Pilot and switch to the `dev` branch

```bash
mkdir -p ~/tools
gh repo clone smnvictor/Project-Pilot ~/tools/project-pilot
cd ~/tools/project-pilot
git switch dev
```

## 13. VPS · pilot — Install Codex CLI

```bash
export PATH="$HOME/.local/bin:$PATH"
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

## 14. Connect Codex CLI to your ChatGPT account

On your PC, enable device code authentication for Codex in [ChatGPT security settings](https://chatgpt.com/#settings/Security).

On the VPS as `pilot`, generate a one-time code.

```bash
codex login --device-auth
```

On your PC, open the link Codex displays and enter the one-time code.

## 15. VPS · pilot — Install Project Pilot, its skills and the worker profile

```bash
cd ~/tools/project-pilot
./scripts/install.sh
```

## 16. VPS · pilot — Enable YOLO mode for Codex sessions launched with `project` and their subagents

**Use an isolated VPS.** Agents will be able to read the `pilot` account’s secrets, change its files and access the network without asking for command approval.

```bash
mkdir -p ~/.config/project-pilot
(set -C; printf '%s\n' 'codex.yolo = true' > ~/.config/project-pilot/config.toml)
```

## Choose how to connect from your iPhone

- [Termius](#termius) gives you the same tmux terminal you use on your PC. Follow steps 17–23.
- [Codex Remote](#codex-remote) lets you control Codex from the ChatGPT app. Skip to section B. Use your PC or an existing SSH session for setup.

Keep only one orchestrator active per project.

<a id="termius"></a>

## A. Termius and Tailscale

## 17. VPS · pilot — Replace `MyProject` with your project name and start scoping

```bash
project new MyProject
```

## 18. PC — Detach with `Ctrl+B` followed by `D`, then close the SSH connection

```bash
exit
```

Reconnect to the VPS.

```bash
ssh pilot
```

Resume the conversation.

```bash
project open MyProject
```

## 19. iPhone — Install [Tailscale](https://apps.apple.com/app/tailscale/id1470499037)

Allow the VPN configuration and sign in with the same account you used on the VPS.

## 20. iPhone — Install the free version of [Termius](https://apps.apple.com/app/termius-modern-ssh-client/id549039908) and create a dedicated SSH key

In Keychain, generate an Ed25519 key named `pilot-iphone`, set a passphrase and save it.

## 21. VPS · pilot — Authorize the iPhone SSH key

On your iPhone, open Termius → Keychain → pilot-iphone → Export → Copy Public Key.

Transfer only the public key line beginning with `ssh-ed25519` to your PC.

Open a new terminal on your PC and connect to the VPS.

```bash
ssh pilot
```

On the VPS as `pilot`, open the authorized keys file.

```bash
nano ~/.ssh/authorized_keys
```

Append the public key on a new line at the end of the file. Keep the PC key in place.

Save with Ctrl+O, press Enter, then exit with Ctrl+X.

## 22. iPhone — Connect to the VPS with Termius

Turn on Tailscale, then open Termius → Hosts → + → New Host.

| Field | Value |
|---|---|
| Label | `Project Pilot` |
| Address | VPS Tailscale IP address |
| Port | `22` |
| Username | `pilot` |
| Password | Leave blank |
| Key | `pilot-iphone` |

Save and open Project Pilot. Accept only the known VPS fingerprint.

## 23. iPhone · Termius — Resume the project conversation

```bash
project open MyProject
```

If Termius offers task completion notifications, allow them on your iPhone.

<a id="codex-remote"></a>

## B. Codex Remote in the ChatGPT iPhone app

### B1. VPS · pilot — Configure Codex permissions for the dedicated account

**Use an isolated VPS and trusted repositories only.** By default, these settings let Codex access the files, secrets and network available to `pilot` without requesting command approval. They also affect other Codex sessions that use this account’s defaults. The workflow still requires its usual approvals.

```bash
nano ~/.codex/config.toml
```

Add or update these two lines before the first `[...]` section. Avoid duplicate entries.

```toml
approval_policy = "never"
sandbox_mode = "danger-full-access"
```

Save with Ctrl+O, press Enter, then exit with Ctrl+X.

On the VPS as `pilot`, start Codex Remote (experimental on Linux).

```bash
codex remote-control start
```

### B2. Pair your iPhone using either method

**Keep the code and link private.** Never send them in a chat. Use the same account and workspace as in step 14.

**From your PC** connected to the VPS as `pilot`, generate a temporary code.

```bash
codex remote-control pair
```

On your iPhone, open ChatGPT → Codex → Connect a computer → Enter code manually.

**From Termius on your iPhone**, you can generate a temporary link instead.

```bash
codex remote-control pair --json | python3 -c 'import json,sys,urllib.parse; print("https://chatgpt.com/codex/pair?" + urllib.parse.urlencode({"pairing_code":json.load(sys.stdin)["pairingCode"]}))'
```

Paste the link into a local note, press Return, touch and hold the link, choose “Open in ChatGPT” and delete the note.

### B3. VPS · pilot — Create a folder only if this is a new project

```bash
mkdir -p ~/projects/MyProject
```

### B4. iPhone · ChatGPT → Codex — Select the VPS and open `~/projects/MyProject` or the existing repository folder

Before delegating, choose the project’s model and reasoning effort (GPT-6.3 Astra High by default). In the permissions menu, select “Custom (config.toml)” if available.

With the settings from B1, this grants full access. If the menu only offers presets, choose “Full access”. Workers inherit the parent thread’s permissions when they start. The `codex.yolo` setting from step 16 applies only to the `project` launcher.

### B5. Send one of these messages in the project folder

| Situation | First message |
|---|---|
| New project or repository that needs scoping | `$project-init` |
| Project already scoped | `$orchestrator` |

Continue working in that thread. To return to an existing tmux session, run `project open MyProject` in Termius.

## 24. VPS · ubuntu — Reuse the Powerlevel10k theme if ubuntu already uses it and pilot has no Zsh configuration

Open a new terminal on your PC and start an administrator session.

```bash
ssh vps
```

On the VPS as `ubuntu`, copy only the theme and its configuration.

```bash
cd ~
tar --exclude=.git --exclude='*.zwc' -cf - .powerlevel10k .p10k.zsh | sudo -u pilot tar -C /home/pilot -xkf -
```

Create `.zshrc` for `pilot` and keep local commands on the search path.

```bash
sudo -H -u pilot sh -c 'set -C; cat > "$HOME/.zshrc"' <<'ZSH'
export PATH="$HOME/.local/bin:$PATH"
source ~/.powerlevel10k/powerlevel10k.zsh-theme
source ~/.p10k.zsh
ZSH
```

Use Zsh the next time `pilot` signs in.

```bash
sudo chsh -s /usr/bin/zsh pilot
```

<a id="telegram"></a>

## C. Personal Telegram bot (optional)

One bot covers all folders directly under `~/projects`. Use the same `pilot` account, `~/.codex` directory and Codex server for both the terminal and Remote. No additional port is required.

### C1. VPS · ubuntu — Install the WebSocket client for the Codex Unix socket and keep services running after logout

```bash
sudo apt-get update
sudo apt-get install -y python3-websockets
sudo loginctl enable-linger pilot
```

### C2. VPS · pilot — Update the clone from step 12 once you’ve approved the version

Wait for current turns to finish and close the Codex and Claude clients. If you have local changes or your branch has diverged, preserve your work before continuing.

```bash
cd ~/tools/project-pilot
git status --short --branch
git fetch origin
git switch dev && git pull --ff-only origin dev
./scripts/install.sh
codex --version
codex queue --help
python3 -I -c 'import websockets; print(websockets.__version__)'
```

### C3. iPhone — Create the bot with [@BotFather](https://t.me/BotFather)

1. Send `/newbot`, choose a display name and pick a username ending in `bot`.
2. Keep the token private. Never paste it into a command, an agent conversation or a browser.
3. Open a private chat with the new bot and tap **Start**. Allow iOS notifications. Leave webhooks and other receivers disabled.

### C4. VPS · pilot — Pair your Telegram account and private chat

```bash
cd ~/tools/project-pilot
umask 077
python3 -I scripts/telegram.py pair
```

1. Paste the token into the hidden input prompt.
2. Send the displayed code to the bot from your personal Telegram account.
3. Check the bot name and displayed number, then type `OUI` (the script requires this exact French confirmation).

The token and both IDs stay in `~/.config/project-pilot/telegram.json` with permissions set to `600`. Pairing preserves existing files. Agents with `pilot` privileges can read this file. Reserve this account for trusted projects.

### C5. VPS · pilot — Configure end-of-turn notifications and Codex approval checks

```bash
nano ~/.codex/config.toml
```

Add the following line once before the first `[...]` section. If a `notify` entry already exists, preserve it and resolve the conflict before enabling notifications.

```toml
notify = ["/home/pilot/tools/project-pilot/scripts/notify.py"]
```

Add this hook once at the end of the file. Also check `~/.codex/hooks.json` for duplicates.

```toml
[[hooks.UserPromptSubmit]]
[[hooks.UserPromptSubmit.hooks]]
type = "command"
command = "/home/pilot/tools/project-pilot/scripts/notify.py submit"
timeout = 10
```

### C6. VPS · pilot — Approve the hook and restart the shared server

```bash
cd ~/tools/project-pilot
codex --no-daemon
```

In Codex, open `/hooks`, review and approve only the command from C5, then quit with `/exit`. Close other clients before restarting the server.

```bash
codex app-server daemon restart
codex app-server daemon version
```

For iPhone access through Codex Remote, also run `codex remote-control start` and reopen the app. Repeat B2 if needed.

### C7. VPS · pilot — Enable events and buttons

```bash
nano ~/.config/project-pilot/config.toml
```

Keep `codex.yolo` and other settings in place. Add or update a single notifications section.

```toml
[notifications]
enabled = true
provider = "telegram"
review = true
done = true
blocked = true
consent = true
buttons = true
expiry_minutes = 60
retention_days = 7
```

### C8. VPS · pilot — Enable the shared service

```bash
cd ~/tools/project-pilot
mkdir -p ~/.config/systemd/user
ln -s "$PWD/scripts/project-pilot-telegram.service" ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now project-pilot-telegram.service
systemctl --user status project-pilot-telegram.service --no-pager
```

If the link already exists, check its target with `readlink -f ~/.config/systemd/user/project-pilot-telegram.service`. After changes, run `systemctl --user restart project-pilot-telegram.service`. Restart clients, including those in existing tmux sessions.

### C9. VPS · pilot — Test a phase completion alert without running a model

```bash
cd ~/tools/project-pilot
python3 -I scripts/telegram.py test
```

Look for **Test Project Pilot · Need Review 🟢** with no buttons. This command tests outgoing delivery only.

### C10. VPS · pilot — Test the Codex thread and approval button in an empty folder

Use the ChatGPT sign-in from step 14. No API key or credit purchase is needed. These turns count against your regular Codex quota. The test requires no repository, tools or real tasks.

```bash
mkdir -p ~/projects
test_dir=$(mktemp -d "$HOME/projects/PilotTest-XXXXXXXX") &&
codex --remote unix:// --cd "$test_dir" --sandbox read-only --ask-for-approval never '$orchestrator Notification test only. Do not use tools, files, workers or Git operations at any point in this thread. Simulate a completed review. Reply with exactly two lines, PP {"phase":1,"title":"Telegram test"} followed by [REVIEW].'
```

1. Look for **PilotTest · Need Review 🟢**. The temporary folder suffix is hidden.
2. Send this message in the same thread.

```text
$orchestrator Test only. No tools. Reply with two lines, PP {"phase":1,"title":"Telegram test","operation":"Allow only a GO received reply in this thread?"} followed by [CONSENT]. After verified approval, reply only with GO received and the request ID.
```

3. On **PilotTest · Need Approval 🟠**, tap **ℹ️** to read the request, then **✅ GO**. The message changes to **Working ⚙️** with no buttons. Check the Codex thread for **GO received** and the ticket ID.
4. Quit with `/exit`. To test Remote, repeat the test in another empty folder using B4. Send the same messages, starting with `$orchestrator`.

### C11. VPS · pilot — Disable notifications or revoke the token

Set `enabled = false` in the section from C7, then stop the service.

```bash
systemctl --user disable --now project-pilot-telegram.service
```

Remove only the additions from C5 and restart the clients and server as in C6. To invalidate the token, use `/revoke` in BotFather. Before pairing again, stop the service and move the private configuration file and database out of their active paths.

### How notifications work

- Codex 0.179.0 uses [notify](https://developers.openai.com/codex/config-advanced/), the [hook](https://developers.openai.com/codex/hooks/) and the [local server](https://developers.openai.com/codex/app-server/). For `new`, `start`, `open` and Remote, keep one main thread and start your message with `$project-init` or `$orchestrator`. If the client drops the skill marker after resuming or compacting the thread, send the skill again. See [Communication](../workflow/rules.md#communication) for the final message format.
- When buttons are enabled and the server is available, the launcher uses `--remote unix://`. In restricted mode, Codex rejects `--add-dir` on this connection. The server’s permissions still govern external worktrees. Permissions never change automatically.
- A thread can receive approval only if it is loaded and idle, has no queued messages and its latest turn matches the request. A new message invalidates the button. The [Codex queue](https://developers.openai.com/codex/cli/reference/) carries a ticket that grants no permission by itself. The hook checks the thread again and adds the specific approval. **Working ⚙️** appears when the ticket enters the queue and stays visible after the turn. Check the Codex thread to confirm the result. There is no automatic retry.
- If the server is unavailable, Codex alerts wait for origin verification until they expire. If the thread is unloaded or the hook lacks approval, reply in Codex. Remote requires the server to supply the same events and IDs. Claude Code launched via `project` uses [Stop](https://code.claude.com/docs/en/hooks) for outgoing alerts only.
- The service uses [getUpdates](https://core.telegram.org/bots/api#getupdates) and stores events, routing IDs and the read position in `~/.local/share/project-pilot/alerts/telegram.sqlite3`. Expiration ranges from 1 to 1,440 minutes. Local records are purged after 1–90 days. Telegram messages remain in place. If a connection drops and delivery is uncertain, the service may skip a message to avoid sending it twice.
