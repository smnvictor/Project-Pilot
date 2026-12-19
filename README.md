# Project Pilot

Un projet, une conversation principale, plusieurs missions en parallèle. Le VPS héberge les dépôts et les terminaux. Depuis ton PC ou ton iPhone, connecte-toi au même compte Linux par SSH via Tailscale. Tu peux reprendre le travail sans laisser le PC allumé.

**Codex CLI** utilise par défaut GPT-6.3 Astra High pour l’orchestrateur et tous les workers. **Claude Code** est une alternative avec un accès Anthropic et des modèles distincts. Les deux utilisent les mêmes instructions. Tout se règle dans [config.toml](config.toml).

[Installer Project Pilot et tester la reprise PC → iPhone](docs/setup.md)

## Boucle d’une étape

```mermaid
flowchart TD
    A["Planification étape X"] --> B{"Validation du propriétaire"}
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

## Commandes sur le VPS

| Commande | Effet |
|---|---|
| `project new Atlas` | Créer un dossier, ouvrir le dialogue de cadrage puis proposer les quatre documents et le plan |
| `project new AtlasBis --engine claude` | Démarrer avec Claude Code |
| `project list` | Voir les dossiers et terminaux actifs |
| `project open Atlas` | Retrouver le terminal actif ou reprendre le dernier fil du moteur dans le dossier |
| `project start Atlas` | Créer un nouveau fil d’orchestration pour un dépôt déjà cloné, si la session est fermée |
| `project split 3.A 3.B` | Depuis la racine sur dev propre, préparer les worktrees de deux missions validées |
| `project report` | Transmettre, vérifier et retirer les rapports de recherche. L’orchestrateur pilote ces opérations |
| `project sync` | Actualiser les liens des skills et le profil Codex du worker après modification |

**Pour quitter sans arrêter le travail**, presse Ctrl+B puis D. Sur l’autre appareil, reconnecte-toi en SSH et lance `project open Atlas`. Pour plusieurs projets, utilise plusieurs connexions ou détache le terminal avant de changer de projet.

<details>
<summary>Modifier une étape, ajouter un skill ou un plugin</summary>

- [Cadrage](skills/project-init/SKILL.md) et [itération](skills/orchestrator/SKILL.md) sont indépendants. Le premier prépare `docs/setup.md`, `docs/agents.md`, `docs/roadmap.md` et `docs/northstar.md` après validation. Les modifications documentaires exigent un accord précis. Le nettoyage des rapports temporaires du protocole est préautorisé après leur lecture et la clôture de l’étape. Aucun historique d’itération dans ces références.
- [Règles](workflow/rules.md), [délégation](workflow/dispatch.md), [intégration](workflow/integration.md) et [worker unique](agents/worker.md) peuvent évoluer séparément. [engines.py](engines.py) adapte les options des deux clients. Les modules sont des instructions, sans service supplémentaire à exploiter.
- Ajuste `model`, `effort`, `worker_model` et `worker_effort` par moteur dans [config.toml](config.toml). Le moteur par défaut sert aux nouveaux projets. Aucune bascule automatique. Exécute `project sync` puis relance les clients concernés après avoir terminé le travail en cours. Les modèles et capacités réellement utilisables dépendent du client et du compte.
- Ajoute un dossier `skills/nom/SKILL.md` puis lance `project sync`. Pour un plugin, utilise le gestionnaire natif du moteur. Conserve les instructions partagées ici et les identifiants hors Git. Les plugins spécifiques à un client ne se convertissent pas automatiquement.
- Les profils et skills guident le modèle. Les permissions natives restent applicables, y compris pour Git et le réseau. Les worktrees isolent les écritures Git, pas les secrets du compte Linux. Fais confiance seulement aux dépôts et extensions vérifiés.

</details>

<details>
<summary>Notifications iPhone facultatives</summary>

Avec un accès [Pushover](https://pushover.net/api), crée hors Git `~/.config/project-pilot/pushover.json` avec les champs JSON `user` et `token`, lisible uniquement par toi (mode 600). Active `notifications = true` dans config.toml et relance le client. Le script [notify.py](scripts/notify.py) filtre les fins de tour Codex et les hooks Stop de Claude. Il transmet uniquement un libellé générique, sans nom de dépôt ni extrait de réponse.

Un marqueur final isolé déclenche l’alerte correspondante. `[REVIEW]` indique le bilan, `[CONSENT]` un accord à donner, `[BLOCKED]` un blocage et `[DONE]` la clôture du projet. Les demandes natives du terminal en milieu de tour ne sont pas couvertes. Une alerte manquée ne vaut jamais accord. L’activation remplace le réglage notify Codex pour les sessions lancées par cet outil.

</details>
