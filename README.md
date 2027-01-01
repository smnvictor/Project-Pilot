# Project Pilot

<details name="language" open>
<summary><strong>Overview</strong></summary>

<a id="en"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

Run several tasks in parallel from one main conversation per project. Your code and agents stay on the VPS even when your PC is off. On a PC, connect with `ssh pilot` over Tailscale. On an iPhone, choose how you want to work.

| Codex skill | When to use it |
|---|---|
| `$project-init` | Define the project scope and prepare the roadmap. |
| `$orchestrator` | Work through the roadmap with your approval at each step (default). |
| `/goal $autonomous-roadmap …` | Complete the roadmap under [your initial instructions](docs/commandes.md#autonomous-roadmap), without approval at each step. |

| On iPhone | How to start Project Pilot |
|---|---|
| [Termius](docs/setup.md#termius) · SSH over Tailscale | Run `project new Atlas` to create a project or `project open Atlas` to return to its tmux session. |
| [Codex Remote](docs/setup.md#codex-remote) · ChatGPT app | Select the VPS and project folder. Send `$project-init` to define the scope or `$orchestrator` if the scope is already set. |

[Optional Telegram alerts](docs/setup.md#telegram) tell you when a phase or project ends, work stalls, or an agent needs approval. Each message shows the project and its status, such as **Atlas · Need Review 🟢**. For **Need Approval 🟠**, tap **ℹ️** to read the request. **✅ GO** approves only that operation in the corresponding Codex thread. Claude Code supports outgoing alerts only.

In Codex Remote, open one VPS folder per repository, such as `~/projects/Atlas`. Threads in the same folder share files and keep separate histories. You don’t need a separate ChatGPT project. Keep one orchestration thread active per repository. Use Termius to return to the terminal you used on your PC.

**The `project` launcher** defaults to GPT-6.3 Astra High for the orchestrator and all workers. **Claude Code** requires Anthropic access and uses its own models. Both engines follow the same instructions. Configure models, the engine and tmux display settings in [config.toml](config.toml).

[Install Project Pilot on your VPS and resume work on your iPhone](docs/setup.md)

## Optional autonomous mode in Codex

Interactive approval remains the default. To delegate technical closure through the roadmap, use [one /goal command](docs/commandes.md#autonomous-roadmap). The orchestrator queues independent work dynamically, up to 20 simultaneous Codex workers per session, pushes only dev and opens one final PR. Merging and deployment each require explicit authorization. With Telegram enabled, only the final completion status is sent.

## Interactive workflow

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
    K -->|Approved and merged| L["Run phase X+1"]
```

Workers test and commit locally, then return the commit SHA without pushing. The orchestrator reviews the diffs, integrates and tests on `dev`, pushes only `dev` and cleans up each finished assignment after verifying `origin/dev`. The two intended remote branches are `main` and `dev`. At each approved phase transition, the orchestrator opens a pull request from `dev` to `main`. **Merging, deploying and activating each require separate approval.** The final phase also goes through a pull request. These rules guide agents. Configure GitHub branch protection on `main` to enforce checks on the server.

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

</details>

<details name="language">
<summary><strong>Présentation</strong></summary>

<a id="fr"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

Un projet, une conversation principale, plusieurs missions en parallèle. Le code et les agents restent sur le VPS, même quand ton PC est éteint. Sur PC, utilise `ssh pilot` via Tailscale. Sur iPhone, choisis ton interface.

| Skill Codex | Quand l’utiliser |
|---|---|
| `$project-init` | Cadrer le projet et préparer la roadmap. |
| `$orchestrator` | Avancer avec ta validation à chaque étape (mode par défaut). |
| `/goal $autonomous-roadmap …` | Terminer la roadmap selon [ton mandat initial](docs/commandes.md#user-content-roadmap-autonome), sans GO intermédiaire. |

| Sur iPhone | Pour lancer Project Pilot |
|---|---|
| [Termius](docs/setup.md#user-content-fr-termius) · terminal SSH via Tailscale | Lance `project new Atlas` pour créer un projet ou `project open Atlas` pour retrouver son terminal tmux. |
| [Codex Remote](docs/setup.md#user-content-fr-codex-remote) · app ChatGPT | Sélectionne le VPS et le dossier du projet. Envoie `$project-init` pour le cadrage ou `$orchestrator` pour un projet déjà cadré. |

[Telegram en option](docs/setup.md#user-content-fr-telegram) reçoit les fins d’étape et de projet, les blocages et les demandes d’accord de tous les projets. Le message affiche le projet et son statut, par exemple **Atlas · Need Review 🟢**. Pour **Need Approval 🟠**, touche **ℹ️** pour lire la demande. **✅ GO** valide uniquement cette opération dans le fil Codex concerné. Claude Code prend en charge les alertes sortantes.

Dans Codex Remote, ouvre un dossier du VPS par dépôt, par exemple `~/projects/Atlas`. Les fils du dossier partagent les fichiers et gardent chacun leur historique. Inutile de créer un projet ChatGPT séparé. Garde un seul fil d’orchestration actif par dépôt. Pour retrouver le terminal du PC, utilise Termius.

**Le lanceur `project`** utilise par défaut GPT-6.3 Astra High pour l’orchestrateur et tous les workers. **Claude Code** est une alternative avec un accès Anthropic et des modèles distincts. Les deux utilisent les mêmes instructions. Les modèles, le moteur et l’affichage tmux se règlent dans [config.toml](config.toml).

[Installer Project Pilot sur le VPS et reprendre un projet sur iPhone](docs/setup.md#user-content-fr)

## Mode autonome facultatif dans Codex

Le parcours interactif reste le choix par défaut. Pour déléguer la clôture technique jusqu’à la fin de la roadmap, utilise [une seule commande /goal](docs/commandes.md#user-content-roadmap-autonome). L’orchestrateur répartit les tâches indépendantes selon les ressources, dans la limite de 20 workers Codex simultanés par session, pousse uniquement dev et ouvre une PR finale. Fusion et déploiement exigent chacun un mandat explicite. Avec Telegram activé, seul le statut de fin est envoyé.

## Parcours interactif

```mermaid
flowchart TD
    PC["PC · Terminal"] -->|SSH via Tailscale| HOST["VPS Oracle"]
    PHONE["iPhone"] --> SSH["Termius"]
    PHONE <-->|Alertes et GO| BOT["Bot Telegram personnel"]
    HOST <-->|API Telegram · long polling| BOT
    PHONE --> REMOTE["ChatGPT · Codex Remote"]
    SSH -->|SSH via Tailscale| HOST
    REMOTE -->|Relais sécurisé OpenAI| HOST
    HOST --> REPO["Project Pilot · Dossier du projet"]
    REPO --> A["Planification étape X"]
    A --> B{"Validation du propriétaire"}
    B -->|Correction| A
    B -->|GO| C["Orchestrateur"]
    C --> D["Worker X.A"]
    C --> E["Worker X.B"]
    C --> F["Worker X.C"]
    D --> G["Intégration et résolution des conflits"]
    E --> G
    F --> G
    G --> H["Tests et push sur dev"]
    H --> I["Synthèse critique et proposition X+1"]
    I --> J{"Validation du propriétaire"}
    J -->|Correction| I
    J -->|GO| K["PR dev vers main"]
    K -->|Fusion autorisée et effectuée| L["Exécution étape X+1"]
```

Chaque worker teste, crée ses commits locaux et renvoie le SHA sans pousser. L’orchestrateur examine les diffs, intègre et teste sur `dev`, pousse uniquement `dev` et nettoie chaque mission terminée après vérification sur `origin/dev`. Les deux branches distantes prévues sont `main` et `dev`. À chaque transition validée, l’orchestrateur ouvre une PR de `dev` vers `main`. **Fusion, déploiement et activation exigent leurs accords respectifs.** La dernière étape passe également par une PR. Ces règles guident les agents. Configure les protections GitHub sur `main` pour faire respecter les contrôles côté serveur.

## Commandes dans le terminal du VPS (PC ou Termius)

| Commande | Effet |
|---|---|
| `project new Atlas` | Créer le dossier Atlas et démarrer le cadrage du projet |
| `project open Atlas` | Retrouver la session active ou reprendre la dernière conversation |
| `project start Atlas` | Démarrer une nouvelle conversation dans un projet existant, une fois la session fermée |
| `project off Atlas` | Fermer la session tmux et interrompre le travail en cours en conservant le dossier |
| `project list` | Voir l’état de chaque projet (● active ou ○ inactive) |

Le [guide complet des commandes](docs/commandes.md#user-content-fr) explique **toutes les commandes de Project Pilot**, leurs options et leur utilisation avec des exemples.

**Pour quitter sans arrêter le travail**, presse Ctrl+B puis D. Sur l’autre appareil, reconnecte-toi en SSH et lance `project open Atlas`. Pour plusieurs projets, utilise plusieurs connexions ou détache le terminal avant de changer de projet.

<details>
<summary>Modifier une étape, ajouter un skill ou un plugin</summary>

- [Cadrage](skills/project-init/SKILL.md) et [itération](skills/orchestrator/SKILL.md) sont indépendants. Le premier prépare `docs/setup.md`, `docs/agents.md`, `docs/roadmap.md` et `docs/northstar.md` après validation. Les modifications documentaires exigent un accord précis. Le nettoyage des rapports temporaires du protocole est préautorisé après leur lecture et la clôture de l’étape. Aucun historique d’itération dans ces références.
- [Règles](workflow/rules.md), [délégation](workflow/dispatch.md), [intégration](workflow/integration.md) et [worker unique](agents/worker.md) peuvent évoluer séparément. [engines.py](engines.py) adapte les options des deux clients. Les modules sont des instructions, sans service supplémentaire à exploiter.
- Ajuste `model`, `effort`, `worker_model` et `worker_effort` par moteur dans [config.toml](config.toml). Le moteur par défaut sert aux nouveaux projets. Aucune bascule automatique. [Synchronise le profil du worker](docs/commandes.md#user-content-synchronisation) puis relance les clients concernés après avoir terminé le travail en cours. Les modèles et capacités réellement utilisables dépendent du client et du compte.
- Ajoute un dossier `skills/nom/SKILL.md` puis [synchronise les liens](docs/commandes.md#user-content-synchronisation). Pour un plugin, utilise le gestionnaire natif du moteur. Conserve les instructions partagées ici et les identifiants hors Git. Les plugins spécifiques à un client ne se convertissent pas automatiquement.
- Pour les lancements en terminal, le guide active le mode YOLO dans `~/.config/project-pilot/config.toml`. Dans Codex Remote, règle les permissions du fil dans l’app. Sur un VPS isolé, réserve le compte `pilot` aux projets de confiance. Les workers partagent ses droits et ont accès à ses secrets. Les accords prévus par les règles restent des consignes données aux agents.

</details>

</details>
