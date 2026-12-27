# Project Pilot command reference

[<kbd>**English**</kbd>](commandes.md) [<kbd>Français</kbd>](commandes.fr.md)

[Back to the README](../README.md) · [VPS setup](setup.md)

In your SSH terminal on the VPS, replace `Atlas` with the exact project name, including capitalization. Run `project --help` for an overview or add `-h` or `--help` to any command, for example `project report ready --help`.

## Projects and sessions

| Command | When to use it |
|---|---|
| `project new Atlas` | Create a project and start defining its scope. The name must be available. |
| `project open Atlas` | Reattach to the active tmux session. If the session is closed, the engine tries to resume the latest conversation in the folder. |
| `project start Atlas` | Start a new orchestration thread in an existing folder, for example after cloning a repository. Close any active session first. |
| `project off Atlas` | Close the entire project session, including all tmux windows and panes. The folder and engine preference stay in place. If the session is already closed, the command reports the project as inactive. |
| `project list` | List project folders. ● active means a tmux session is open, even if detached. ○ inactive means the folder has no open Project Pilot session. |

Names must be 1–63 characters long. Start with an ASCII letter or digit. The remaining characters can also include `-` and `_`.

**To keep tasks running**, press Ctrl+B, then D. This returns you to the SSH terminal, where you can work on another project. To stop work, check that it’s safe to interrupt running tasks and run `project off Atlas` from that terminal. Services started independently of tmux may keep running.

### Choose an engine

Only `new` and `start` accept `--engine`. Choose `codex` or `claude`.

- `project new Atlas --engine claude` creates Atlas with Claude Code.
- `project start Atlas --engine codex` starts a new Codex conversation after the session closes.

The launcher saves your choice for the project. Without the option, it uses the saved engine or falls back to the [configured default](../config.toml). The `project open Atlas` command uses the saved engine.

## Sync

`project sync` installs or updates the launcher and skill links and the Codex worker profile. Run it after adding a skill or changing the profile. Finish current tasks before restarting affected clients. If a custom file blocks synchronization, the launcher reports the conflict and preserves the file.

## Prepare assignments

`project split 3.A 3.B` creates two Git branches, `worker/3.A` and `worker/3.B`, each with a separate worktree. The orchestrator runs this command from the project root on a clean `dev` branch. Both assignments start at the same commit.

Supply one or more distinct assignment IDs. Each ID consists of a positive phase number, a period and one uppercase letter. An existing assignment branch or directory blocks setup.

## Share research reports

Run `project report` subcommands from the root of the relevant repository or worktree. Git must ignore both the report and its manifest. Neither path may traverse a symbolic link.

### Publish a report

```sh
project report ready 3.A --recommend "Test on a small sample" --prototype examples/demo.py
```

The command reads the nonempty report at `docs/temp/3.A.md`, creates `data/research/3.A/READY.json` and prints the report’s SHA-256 digest. It refuses to overwrite an existing manifest. Supply at least one `--recommend` value. The optional `--prototype` takes a relative path to an existing item in the repository. You can repeat either option.

### Verify and read a report

`project report show 3.A` checks the manifest and report digest before displaying the metadata and text. Save the `sha256` value to identify the version you read.

### Remove reports after human approval

```sh
project report close 3 --read "3.A=DIGEST_A" --read "3.B=DIGEST_B"
```

Replace each digest with the `sha256` value recorded when you read the report. Supply `--read` once per assignment for at least one assignment in the same phase. The command checks all versions before **deleting the specified reports and manifests**. It keeps the prototypes.
