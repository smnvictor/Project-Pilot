# Project Pilot

[<kbd>English</kbd>](README.md) [<kbd>**Français**</kbd>](README.fr.md)

Un projet, une conversation principale, plusieurs missions en parallèle. Le code et les agents restent sur le VPS, même quand ton PC est éteint. Sur PC, utilise `ssh pilot` via Tailscale. Sur iPhone, choisis ton interface.

| Sur iPhone | Pour lancer Project Pilot |
|---|---|
| [Termius](docs/setup.fr.md#termius) · terminal SSH via Tailscale | Lance `project new Atlas` pour créer un projet ou `project open Atlas` pour retrouver son terminal tmux. |
| [Codex Remote](docs/setup.fr.md#codex-remote) · app ChatGPT | Sélectionne le VPS et le dossier du projet. Envoie `$project-init` pour le cadrage ou `$orchestrator` pour un projet déjà cadré. |

[Telegram en option](docs/setup.fr.md#telegram) reçoit les fins d’étape et de projet, les blocages et les demandes d’accord de tous les projets. Le message affiche le projet et son statut, par exemple **Atlas · Need Review 🟢**. Pour **Need Approval 🟠**, touche **ℹ️** pour lire la demande. **✅ GO** valide uniquement cette opération dans le fil Codex concerné. Claude Code prend en charge les alertes sortantes.

Dans Codex Remote, ouvre un dossier du VPS par dépôt, par exemple `~/projects/Atlas`. Les fils du dossier partagent les fichiers et gardent chacun leur historique. Inutile de créer un projet ChatGPT séparé. Garde un seul fil d’orchestration actif par dépôt. Pour retrouver le terminal du PC, utilise Termius.

**Le lanceur `project`** utilise par défaut GPT-6.3 Astra High pour l’orchestrateur et tous les workers. **Claude Code** est une alternative avec un accès Anthropic et des modèles distincts. Les deux utilisent les mêmes instructions. Les modèles, le moteur et l’affichage tmux se règlent dans [config.toml](config.toml).

[Installer Project Pilot sur le VPS et reprendre un projet sur iPhone](docs/setup.fr.md)

## De la connexion à l’orchestration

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
    K --> L["Exécution étape X+1"]
```

Chaque worker pousse sa branche depuis son worktree. L’orchestrateur intègre sur `dev`. Le GO ouvre la PR. **Fusion, déploiement et activation exigent leurs accords respectifs.** La dernière étape passe également par une PR. Ces règles guident les agents. Configure les protections GitHub sur `main` pour faire respecter les contrôles côté serveur.

## Commandes dans le terminal du VPS (PC ou Termius)

| Commande | Effet |
|---|---|
| `project new Atlas` | Créer le dossier Atlas et démarrer le cadrage du projet |
| `project open Atlas` | Retrouver la session active ou reprendre la dernière conversation |
| `project start Atlas` | Démarrer une nouvelle conversation dans un projet existant, une fois la session fermée |
| `project off Atlas` | Fermer la session tmux et interrompre le travail en cours en conservant le dossier |
| `project list` | Voir l’état de chaque projet (● active ou ○ inactive) |

Le [guide complet des commandes](docs/commandes.fr.md) explique **toutes les commandes de Project Pilot**, leurs options et leur utilisation avec des exemples.

**Pour quitter sans arrêter le travail**, presse Ctrl+B puis D. Sur l’autre appareil, reconnecte-toi en SSH et lance `project open Atlas`. Pour plusieurs projets, utilise plusieurs connexions ou détache le terminal avant de changer de projet.

<details>
<summary>Modifier une étape, ajouter un skill ou un plugin</summary>

- [Cadrage](skills/project-init/SKILL.md) et [itération](skills/orchestrator/SKILL.md) sont indépendants. Le premier prépare `docs/setup.md`, `docs/agents.md`, `docs/roadmap.md` et `docs/northstar.md` après validation. Les modifications documentaires exigent un accord précis. Le nettoyage des rapports temporaires du protocole est préautorisé après leur lecture et la clôture de l’étape. Aucun historique d’itération dans ces références.
- [Règles](workflow/rules.md), [délégation](workflow/dispatch.md), [intégration](workflow/integration.md) et [worker unique](agents/worker.md) peuvent évoluer séparément. [engines.py](engines.py) adapte les options des deux clients. Les modules sont des instructions, sans service supplémentaire à exploiter.
- Ajuste `model`, `effort`, `worker_model` et `worker_effort` par moteur dans [config.toml](config.toml). Le moteur par défaut sert aux nouveaux projets. Aucune bascule automatique. [Synchronise le profil du worker](docs/commandes.fr.md#synchronisation) puis relance les clients concernés après avoir terminé le travail en cours. Les modèles et capacités réellement utilisables dépendent du client et du compte.
- Ajoute un dossier `skills/nom/SKILL.md` puis [synchronise les liens](docs/commandes.fr.md#synchronisation). Pour un plugin, utilise le gestionnaire natif du moteur. Conserve les instructions partagées ici et les identifiants hors Git. Les plugins spécifiques à un client ne se convertissent pas automatiquement.
- Pour les lancements en terminal, le guide active le mode YOLO dans `~/.config/project-pilot/config.toml`. Dans Codex Remote, règle les permissions du fil dans l’app. Sur un VPS isolé, réserve le compte `pilot` aux projets de confiance. Les workers partagent ses droits et ont accès à ses secrets. Les accords prévus par les règles restent des consignes données aux agents.

</details>
