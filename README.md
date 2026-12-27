# Project Pilot

[<kbd>**English**</kbd>](README.md) [<kbd>Français</kbd>](README.fr.md)

Run several tasks in parallel from one main conversation per project. Your code and agents stay on the VPS even when your PC is off. On a PC, connect with `ssh pilot` over Tailscale. On an iPhone, choose how you want to work.

| On iPhone | How to start Project Pilot |
|---|---|
| [Termius](docs/setup.md#termius) · SSH over Tailscale | Run `project new Atlas` to create a project or `project open Atlas` to return to its tmux session. |
| [Codex Remote](docs/setup.md#codex-remote) · ChatGPT app | Select the VPS and project folder. Send `$project-init` to define the scope or `$orchestrator` if the scope is already set. |

[Optional Telegram alerts](docs/setup.md#telegram) tell you when a phase or project ends, work stalls, or an agent needs approval. Each message shows the project and its status, such as **Atlas · Need Review 🟢**. For **Need Approval 🟠**, tap **ℹ️** to read the request. **✅ GO** approves only that operation in the corresponding Codex thread. Claude Code supports outgoing alerts only.

In Codex Remote, open one VPS folder per repository, such as `~/projects/Atlas`. Threads in the same folder share files and keep separate histories. You don’t need a separate ChatGPT project. Keep one orchestration thread active per repository. Use Termius to return to the terminal you used on your PC.

**The `project` launcher** defaults to GPT-6.3 Astra High for the orchestrator and all workers. **Claude Code** requires Anthropic access and uses its own models. Both engines follow the same instructions. Configure models, the engine and tmux display settings in [config.toml](config.toml).

[Install Project Pilot on your VPS and resume work on your iPhone](docs/setup.md)

## From connection to orchestration

```mermaid
flowchart TD
    PC["PC · Terminal"] -->|SSH via Tailscale| HOST["Oracle VPS"]
    PHONE["iPhone"] --> SSH["Termius"]
    PHONE <-->|Alerts and GO| BOT["Personal Telegram bot"]
    HOST <-->|Telegram API · long polling| BOT
    PHONE --> REMOTE["ChatGPT · Codex Remote"]
    SSH -->|SSH via Tailscale| HOST
    REMOTE -->|Secure OpenAI relay| HOST
    HOST --> REPO["Project Pilot · Project folder"]
    REPO --> A["Plan phase X"]
    A --> B{"Owner approval"}
    B -->|Revise| A
    B -->|GO| C["Orchestrator"]
    C --> D["Worker X.A"]
    C --> E["Worker X.B"]
    C --> F["Worker X.C"]
    D --> G["Integrate changes and resolve conflicts"]
    E --> G
    F --> G
    G --> H["Test and push to dev"]
    H --> I["Review results and propose phase X+1"]
    I --> J{"Owner approval"}
    J -->|Revise| I
    J -->|GO| K["Open PR from dev to main"]
    K --> L["Run phase X+1"]
```

Each worker pushes its branch from its own worktree. The orchestrator integrates changes on `dev`. GO authorizes opening a pull request. **Merging, deploying and activating each require separate approval.** The final phase also goes through a pull request. These rules guide agents. Configure GitHub branch protection on `main` to enforce checks on the server.

## VPS terminal commands (PC or Termius)

| Command | What it does |
|---|---|
| `project new Atlas` | Create the Atlas folder and start defining the project scope |
| `project open Atlas` | Reattach to the active session or resume the latest conversation |
| `project start Atlas` | Start a new conversation in an existing project once its session is closed |
| `project off Atlas` | Close the tmux session and interrupt running tasks while keeping the folder |
| `project list` | Show each project’s session status (● active or ○ inactive) |

The [complete command guide](docs/commandes.md) covers **every Project Pilot command** with options and examples.

**To disconnect while work continues**, press Ctrl+B, then D. Connect over SSH on another device and run `project open Atlas`. To switch projects, detach first or use separate SSH connections.

<details>
<summary>Change a phase, add a skill or install a plugin</summary>

- [Scoping](skills/project-init/SKILL.md) and [iteration](skills/orchestrator/SKILL.md) are independent. After approval, the scoping skill prepares `docs/setup.md`, `docs/agents.md`, `docs/roadmap.md` and `docs/northstar.md`. Documentation changes require specific approval. The workflow preauthorizes cleanup of temporary reports once they have been read and the phase has closed. Keep iteration history out of these reference files.
- You can update the [rules](workflow/rules.md), [delegation process](workflow/dispatch.md), [integration process](workflow/integration.md) and [worker profile](agents/worker.md) independently. [engines.py](engines.py) adapts the options for each client. The instruction files require no additional service.
- Configure `model`, `effort`, `worker_model` and `worker_effort` per engine in [config.toml](config.toml). New projects use the default engine. Switching is manual. [Sync the worker profile](docs/commandes.md#sync) and restart affected clients once their current tasks finish. Available models and capabilities depend on your client and account.
- Add a `skills/name/SKILL.md` file and [sync the links](docs/commandes.md#sync). Use the engine’s own manager for plugins. Keep shared instructions here and credentials out of Git. Client-specific plugins require manual adaptation.
- The setup guide enables YOLO mode for terminal launches in `~/.config/project-pilot/config.toml`. In Codex Remote, set thread permissions in the app. Use an isolated VPS and reserve the `pilot` account for trusted projects. Workers share its permissions and can access its secrets. Agents follow the approval rules as instructions.

</details>
