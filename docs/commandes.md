<details name="language" open>
<summary><strong>Project Pilot command reference</strong></summary>

<a id="en"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

[Back to the README](https://github.com/smnvictor/Project-Pilot#readme) · [VPS setup](setup.md)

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

Codex 0.180.0 uses the shared user configuration in `$CODEX_HOME/config.toml` (default `~/.codex`). Sync backs up any changed file as a private `config.toml.pilot-*`. It sets `agents.max_concurrent_threads_per_session = 20`, migrates the old `max_threads` alias and sets `max_depth = 1`. An existing V2 override counts the root and is set to 21. V2 ignores depth, so the worker and dispatch instructions prohibit recursion. The user file affects fresh Codex sessions on this account, including Remote. Check optional profiles and project overrides. Existing sessions keep their own settings. To roll back, restore the saved configuration with the matching launcher version and sync its worker before starting a new session.

## Autonomous roadmap

In Codex, send this single command for a scoped project. Adapt the mandate before sending it.

```text
/goal $autonomous-roadmap Read and apply this skill. Complete docs/roadmap.md. I authorize code, tests, updating docs/roadmap.md, creating or updating docs/methodo.md, commits, pushing dev and one final PR to main. No costs, merge or deployment.
```

For a new project, specify the scope, acceptance criteria, allowed Git setup and exactly which documents may be created. See [project-init](../skills/project-init/SKILL.md). The [autonomous skill](../skills/autonomous-roadmap/SKILL.md) keeps the original criteria, delegates technical sign-off and asks only for indispensable decisions in the thread. Depending on the catalog, Codex may pass the command as text with the skill attached. In that case the skill runs the loop in the current thread. After interruption, return to that thread with the original mandate. Never assume automatic restart. For classic work afterwards, clear the completed goal or start a fresh conversation.

`project checkpoint` lists local runs. `project checkpoint --run mvp1` returns the revision, tasks, dependencies, ready queue and worker slots. See the [transition examples](#checkpoint) below. Only the orchestrator writes the journal. Keep the same run ID on resume. It contains no permissions and must be reconciled with Git, active workers and external receipts. Never put secrets in notes.

## Prepare assignments

`project split 3.A 3.B` creates two local Git branches, `worker/3.A` and `worker/3.B`, each with a separate worktree. The orchestrator runs this command from the project root on a clean `dev` branch. Both assignments start at the same commit.

From the main checkout, preview a finished assignment with `project cleanup 3.A`. After integration, `project cleanup 3.A --apply` checks the remote and removes the eligible worktree and its local branch. Use `3` instead of `3.A` for the whole phase after owner closure. Use `project scratch 3.A` for disposable files. See [maintenance and timers](maintenance.md) for `project maintain`.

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

</details>

<details name="language">
<summary><strong>Toutes les commandes de Project Pilot</strong></summary>

<a id="fr"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

[Retour au README](https://github.com/smnvictor/Project-Pilot#user-content-fr) · [Installation sur le VPS](setup.md#user-content-fr)

Dans le terminal SSH du VPS, remplace `Atlas` par le nom exact du projet, majuscules comprises. Pour afficher l’aide, utilise `project --help` ou ajoute `-h` ou `--help` à une commande, par exemple `project report ready --help`.

## Projets et sessions

| Commande | Quand l’utiliser |
|---|---|
| `project new Atlas` | Créer un projet et lancer le dialogue de cadrage. Le nom doit être disponible. |
| `project open Atlas` | Se rattacher à la session tmux active. Si elle est fermée, le moteur tente de reprendre la dernière conversation du dossier. |
| `project start Atlas` | Ouvrir une nouvelle conversation d’orchestration dans un dossier existant, par exemple après un clonage. La session doit être fermée. |
| `project off Atlas` | Fermer toute la session tmux du projet, y compris ses fenêtres et volets. Le dossier et le choix du moteur sont conservés. Si la session est déjà fermée, la commande indique que le projet est inactif. |
| `project list` | Afficher les dossiers de projets. ● active indique une session tmux ouverte, même détachée. ○ inactive indique qu’aucune session Project Pilot n’est ouverte pour ce dossier. |

Un nom contient de 1 à 63 caractères. Commence par une lettre ASCII ou un chiffre. Tu peux ensuite utiliser aussi `-` et `_`.

**Pour laisser le travail continuer**, presse Ctrl+B puis D. Tu reviens au terminal SSH et tu peux lancer les commandes d’un autre projet. Pour arrêter le travail, vérifie d’abord que tu peux interrompre les tâches en cours, puis lance `project off Atlas` depuis ce terminal. Les services lancés indépendamment de tmux peuvent rester actifs.

### Choisir le moteur

Seules les commandes `new` et `start` acceptent l’option `--engine`. Les valeurs possibles sont `codex` et `claude`.

- `project new Atlas --engine claude` crée Atlas avec Claude Code.
- `project start Atlas --engine codex` démarre une nouvelle conversation avec Codex après fermeture de la session.

Le choix est enregistré pour le projet. Sans option, le lanceur utilise le moteur enregistré ou, à défaut, celui de la [configuration](../config.toml). La commande `project open Atlas` reprend le moteur enregistré.

## Synchronisation

`project sync` installe ou actualise les liens du lanceur et des skills, ainsi que le profil du worker Codex. Utilise cette commande après avoir ajouté un skill ou modifié le profil. Termine les tâches en cours avant de relancer les clients concernés. Si un fichier personnalisé bloque la synchronisation, le lanceur signale le conflit et conserve ce fichier.

Avec Codex 0.180.0, la configuration commune est `$CODEX_HOME/config.toml` (par défaut `~/.codex/config.toml`). Avant modification, sync sauvegarde le fichier existant en privé sous `config.toml.pilot-*`. Il règle `agents.max_concurrent_threads_per_session = 20`, migre l’alias `max_threads` et fixe `max_depth = 1`. Une éventuelle surcharge V2 existante passe à 21, racine comprise. V2 ignore la profondeur, l’interdiction de récursion repose alors sur les consignes de délégation et du worker. Ce fichier affecte les sessions Codex neuves du compte, Remote compris. Vérifie les profils optionnels et les surcharges projet signalées. Les sessions ouvertes conservent leurs réglages. Pour revenir en arrière, restaure la sauvegarde avec la version correspondante du lanceur, puis synchronise son worker avant une nouvelle session.

## Roadmap autonome

Dans Codex, envoie cette commande unique pour un projet déjà cadré. Adapte le mandat avant envoi.

```text
/goal $autonomous-roadmap Lis et applique ce skill. Termine docs/roadmap.md. GO pour le code, les tests, la mise à jour de docs/roadmap.md, la création ou mise à jour de docs/methodo.md, les commits, le push sur dev et une PR finale vers main. Aucun coût, aucune fusion ni mise en production.
```

Pour un projet neuf, précise le cadrage, les critères, l’initialisation Git autorisée et les documents à créer selon [project-init](../skills/project-init/SKILL.md). Le [skill autonome](../skills/autonomous-roadmap/SKILL.md) conserve les critères initiaux, prend en charge les clôtures techniques et réserve les questions du fil aux décisions indispensables. Selon le catalogue, Codex peut transmettre la commande en texte avec le skill. Celui-ci conduit alors la boucle dans le fil courant. Après interruption, reprends ce même fil avec le mandat initial. La relance automatique n’est pas garantie. Pour revenir au mode classique, efface le goal achevé ou démarre une nouvelle conversation.

### Checkpoint

`project checkpoint` liste les mandats locaux. Seul l’orchestrateur écrit dans `.git/project-pilot/<mandat>.json` du dépôt principal. Conserve le même identifiant à la reprise. La file ne confère aucun droit. Recoupe-la avec Git, les workers vivants et les reçus externes. Aucun secret dans les notes.

```sh
project checkpoint --run mvp1
project checkpoint --run mvp1 queued 1.A --note "Test du lecteur" --revision 0
project checkpoint --run mvp1 running 1.A --note "Base et worktree contrôlés" --revision 1
project checkpoint --run mvp1 returned 1.A --note "SHA reçu, worker arrêté" --revision 2
project checkpoint --run mvp1 verified 1.A --note "Diff intégré, test réussi sur dev" --revision 3
project checkpoint --run mvp1 queued 2.A --after 1.A --note "Export" --revision 4
```

Utilise les révisions réelles et joins les preuves exactes. `failed` et `blocked` permettent de constater une erreur ou un blocage avant remise en `queued` motivée. Une régression rouvre une preuve par `failed`. `ready` indique les dépendances satisfaites et `free` les places restantes des missions X.L enregistrées, à vérifier avec le client. Seul le moteur démarre les agents.

## Préparer les missions

`project split 3.A 3.B` crée deux branches Git locales, `worker/3.A` et `worker/3.B`, avec un répertoire de travail distinct pour chacune. L’orchestrateur lance cette commande depuis la racine du projet sur une branche `dev` propre. Les deux missions partent du même commit.

Depuis le dépôt principal, `project cleanup 3.A` simule le nettoyage de la mission terminée. Après intégration, `project cleanup 3.A --apply` vérifie le distant et retire le worktree admissible et sa branche locale. Remplace `3.A` par `3` pour traiter toute la phase après clôture humaine. Utilise `project scratch 3.A` pour les fichiers jetables. Voir [entretien et minuteurs](maintenance.md#user-content-fr) pour `project maintain`.

Fournis une ou plusieurs missions distinctes. Chaque identifiant associe un numéro d’étape positif et une lettre majuscule, séparés par un point. Une branche ou un répertoire de mission déjà présent bloque la préparation.

## Transmettre les rapports de recherche

Lance les sous-commandes de `project report` à la racine du dépôt ou du répertoire de travail concerné. Le rapport et son manifeste doivent être ignorés par Git et accessibles sans lien symbolique.

### Publier un rapport

```sh
project report ready 3.A --recommend "Tester sur un petit échantillon" --prototype essais/demo.py
```

La commande lit le rapport non vide `docs/temp/3.A.md`, crée le manifeste `data/research/3.A/READY.json` et affiche l’empreinte SHA-256 du rapport. Elle refuse d’écraser un manifeste existant. Indique au moins une recommandation avec `--recommend`. L’option `--prototype` accepte un chemin relatif existant dans le dépôt. Les deux options peuvent être répétées.

### Vérifier et lire un rapport

`project report show 3.A` vérifie le manifeste et l’empreinte du rapport avant d’afficher les métadonnées et le texte. Conserve la valeur du champ `sha256` pour identifier la version lue.

### Retirer les rapports après validation humaine

```sh
project report close 3 --read "3.A=EMPREINTE_A" --read "3.B=EMPREINTE_B"
```

Remplace chaque empreinte par la valeur `sha256` relevée à la lecture. Indique au moins une mission avec `--read`, une seule fois par mission et pour la même étape. La commande vérifie toutes les versions avant de **supprimer les rapports et les manifestes indiqués**. Les prototypes sont conservés.

</details>
