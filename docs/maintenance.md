<details name="language" open>
<summary><strong>Storage and maintenance</strong></summary>

<a id="en"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

[Commands](commandes.md) · [VPS setup](setup.md)

## Clean up an assignment or phase

Run these commands as the project owner in the main checkout. Replace 3 and 3.A with your phase and assignment.

- `project scratch 3.A` reserves or renews a private directory under `.worktrees/PROJECT/.scratch`. Use the printed path for disposable intermediates only. Keep the hidden marker. Never store credentials, original data or deliverables there.
- Once a worker has stopped and its commits are verified on `origin/dev`, preserve its outputs and preview just that assignment with `project cleanup 3.A`. Review the list and run `project cleanup 3.A --apply`. Keep any worktree needed for reports until they have been read and the owner has closed the phase.
- `project cleanup 3` previews local candidates. After the owner closes the whole phase, stop its workers, preserve outputs and finish report handoffs. Check the list, then run `project cleanup 3 --apply`. This declares closure for that phase. No extra prompt.
- The tool checks the checkout and worker branch, locks, mounts, visible processes of the same user, Git status and ignored files. Only recognized generated paths are eligible. The commit must be in local dev and origin/dev, verified against the live remote. A stale remote ref requires a fetch and another review. After worktree removal, only the matching local worker branch at the verified SHA is removed. Remote branches are never deleted. Review retained items individually. A nonzero exit can mean partial cleanup.

Linux can hide open files of protected processes. Project Pilot warns once per invocation and checks visible paths and explicit references in the protected process arguments without logging them. For a user manager with restricted links under the same UID, the tool checks its PID against the system unit `user@UID.service`. A failed identification blocks removal. Child services are checked independently. A protected process using a relative path can escape detection. Stop workers before closure. For ongoing work, run `git worktree lock PATH` from the main checkout and unlock it with `git worktree unlock PATH` when done.

## Scheduled maintenance

`project maintain` previews the daily pass. Add `--monthly` for the separate cache pass. Add `--apply` to execute either pass. The daily pass retries interrupted or busy closures only after the delay with the same worktree identity and commit. Age alone never authorizes worktree removal. Registered scratch without a worktree expires after the delay since the last reservation or file modification. Open or uncertain items stay. Receipts live in `~/.local/share/project-pilot/maintenance`. No global /tmp sweep, Codex history deletion or package removal.

Override `[maintenance]` in `~/.config/project-pilot/config.toml`. Defaults are `ttl_days = 10`, `disk_alert_percent = 75`, `disk_alert = true` and `monthly_caches = true`. With Telegram enabled and paired, the daily pass sends a single disk alert at the threshold and rearms below 70% by default. The monthly pass purges the user's pip cache and verifies npm's cache, skipping missing tools or busy caches.

## Restore the four timers

A normal reboot keeps the enabled timers. With lingering enabled, the user manager starts at boot. Running tmux sessions end at reboot. Check the installation from the project account without starting any job.

```bash
cd ~/tools/project-pilot
python3 -I scripts/restore_timers.py
```

For a **fresh VPS or a reinstalled system**, use two independent, trusted clones of the same reviewed revision containing this script. Keep the revision from `git rev-parse HEAD` off the VPS. Replace `REVISION` in both blocks with that full commit ID. On a replacement machine, follow the [setup guide](setup.md) for user accounts and tools. Use the revision you saved for recovery even if the development branch has advanced. The examples assume Ubuntu with systemd, Python 3.11+, Git, tmux, APT and a local Docker Engine. Each installation flag enables two persistent timers. Missed runs may execute on activation.

1. As the administrator, enable lingering for the project account. If you also want the two host-wide tasks, review the script and system units in your own clone. Never run the script itself with sudo or from a worker-writable checkout.

```bash
sudo loginctl enable-linger pilot
git clone https://github.com/smnvictor/Project-Pilot.git ~/pilot-admin
cd ~/pilot-admin
git switch --detach REVISION
python3 -I scripts/restore_timers.py --install-system
```

2. Log in as the project account. Replace `REVISION` in both blocks with the same full commit ID. Skip cloning if the verified checkout is already present.

```bash
mkdir -p ~/tools ~/projects
git clone https://github.com/smnvictor/Project-Pilot.git ~/tools/project-pilot
cd ~/tools/project-pilot
git switch --detach REVISION
./scripts/install.sh
python3 -I scripts/restore_timers.py --install-user
python3 -I scripts/restore_timers.py
```

Matching units are reused. The script stops on conflicting files. Review any systemd overrides before continuing. It never directly starts a cleanup service. The check compares all eight installed files and checks whether each timer is active and enabled. It cannot certify a future run.

**Recovery scope.** Git contains the code, default settings and service definitions. Keep personal overrides in `~/.config/project-pilot/config.toml` and Telegram credentials in a separate encrypted backup. Alternatively, re-pair Telegram following [section C](setup.md#user-content-telegram). Do not run two receivers for the same bot. Reconnect Codex and GitHub separately. Restore project data and databases from their own backups. Never transfer old cleanup receipts to a new filesystem. No missed worktree closure will be inferred solely from its age.

## Manual installation and deactivation

Nothing is enabled by sync. From the reviewed clone in `~/tools/project-pilot`, run `./project sync` and both previews as the owner. Reload clients when convenient. After approval, copy the user units, then enable them.

```bash
install -d ~/.config/systemd/user
install -m 0644 scripts/project-pilot-{maintenance,caches}.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now project-pilot-{maintenance,caches}.timer
systemctl --user list-timers 'project-pilot-*' --no-pager
```

Check `journalctl --user -u project-pilot-maintenance.service --no-pager -n 30`. A persistent timer may catch up immediately. To stop future runs, use `systemctl --user disable --now project-pilot-{maintenance,caches}.timer`. This cannot recover removed files.

Separately, an administrator can review and install the four fixed units in `scripts/system/` from a trusted copy as root-owned files in `/etc/systemd/system/`, reload systemd and enable the desired timers. The daily Docker timer prunes unused build cache older than 240 hours on the local daemon across projects. The monthly APT timer clears downloaded packages. Neither runs repository code as root. No image, container or volume pruning. These units are independent of user settings. Disable the selected system timers with `sudo systemctl disable --now project-pilot-{docker,apt}.timer`.

</details>

<details name="language">
<summary><strong>Stockage et entretien</strong></summary>

<a id="fr"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

[Commandes](commandes.md#user-content-fr) · [Installation](setup.md#user-content-fr)

## Nettoyer une mission ou une phase

Depuis la racine principale, utilise le compte du projet. Remplace 3 et 3.A par la phase et la mission concernées.

- `project scratch 3.A` réserve ou renouvelle un dossier privé sous `.worktrees/PROJET/.scratch`. Utilise le chemin affiché uniquement pour des fichiers jetables. Préserve le marqueur caché. Garde secrets, originaux et livrables ailleurs.
- Dès l’arrêt du worker et la vérification de ses commits sur `origin/dev`, conserve les livrables et simule le retrait de cette seule mission avec `project cleanup 3.A`. Vérifie la liste puis lance `project cleanup 3.A --apply`. Conserve tout worktree nécessaire aux rapports jusqu’à leur lecture et à la clôture humaine de la phase.
- `project cleanup 3` simule le retrait local. Après clôture de la phase entière par le propriétaire, arrête ses workers, conserve les résultats et termine les transmissions de rapports. Vérifie la liste puis lance `project cleanup 3 --apply`. Cette commande déclare la clôture sans confirmation supplémentaire.
- L’outil vérifie le dépôt et la branche du worker, les verrous, les montages, les processus visibles du même utilisateur, l’état Git et les fichiers ignorés. Seuls les chemins générés reconnus sont admis. Le commit doit être intégré dans dev local et origin/dev, vérifié sur le distant. Si la référence locale est périmée, actualise-la puis vérifie à nouveau. Après retrait du worktree, seule la branche locale du worker au SHA vérifié est supprimée. Les branches distantes restent intactes. Examine chaque mission conservée. Un code de sortie non nul peut signaler un nettoyage partiel.

Linux peut masquer les fichiers ouverts des processus protégés. Project Pilot avertit une fois par commande et vérifie les chemins visibles et les références explicites dans les arguments du processus protégé sans les journaliser. Pour un gestionnaire utilisateur du même UID dont les liens sont protégés, l’outil vérifie son PID auprès de l’unité système `user@UID.service`. Si l’identification échoue, le retrait est bloqué. Chaque service enfant reste contrôlé séparément. Un processus protégé utilisant un chemin relatif peut passer inaperçu. Arrête les workers avant la clôture. Pour protéger un travail en cours, utilise `git worktree lock CHEMIN` depuis le dépôt principal puis `git worktree unlock CHEMIN` une fois terminé.

## Entretien périodique

`project maintain` simule le passage quotidien. Ajoute `--monthly` pour simuler séparément l’entretien des caches. Ajoute `--apply` pour exécuter le passage choisi. Après le délai, une clôture interrompue ou un worktree occupé peuvent être repris si l’identité et le commit correspondent toujours. L’âge seul ne suffit jamais pour retirer un worktree. Les temporaires enregistrés sans worktree expirent après le délai depuis la dernière réservation ou modification. En cas de doute ou d’activité détectée, les fichiers restent en place. Les reçus sont sous `~/.local/share/project-pilot/maintenance`. Aucun nettoyage global de /tmp ni retrait d’historique ou de versions de Codex.

Dans `~/.config/project-pilot/config.toml`, la section `[maintenance]` permet de modifier les valeurs par défaut `ttl_days = 10`, `disk_alert_percent = 75`, `disk_alert = true` et `monthly_caches = true`. Si Telegram est activé et associé, le passage quotidien émet une seule alerte au seuil et la réarme sous 70 % par défaut. Le passage mensuel purge le cache pip et vérifie le cache npm du compte, sauf outil absent ou cache occupé.

## Restaurer les quatre minuteurs

Un redémarrage ordinaire conserve les minuteurs activés. Avec le maintien du compte, le gestionnaire utilisateur démarre dès le démarrage du VPS. Les sessions tmux en cours s’arrêtent au redémarrage. Pour contrôler l’installation sans lancer de tâche, utilise le compte du projet.

```bash
cd ~/tools/project-pilot
python3 -I scripts/restore_timers.py
```

Pour un **nouveau VPS ou une réinstallation complète**, utilise deux clones indépendants et vérifiés de la même version contenant ce script. Conserve le résultat de `git rev-parse HEAD` hors du VPS et utilise-le à la place de `REVISION` ci-dessous. Suis le [guide d’installation](setup.md#user-content-fr) pour les comptes et les outils. Choisis la version sauvegardée pour la restauration même si la branche de développement a évolué. Les exemples supposent Ubuntu avec systemd, Python 3.11+, Git, tmux, APT et Docker Engine local. Chaque option d’installation active deux minuteurs persistants. Une échéance manquée peut être rattrapée à l’activation.

1. Avec le compte administrateur, active le démarrage du gestionnaire utilisateur même sans connexion. Si tu souhaites aussi les deux tâches communes au serveur, vérifie le script et les unités système dans ton propre clone. Ne lance jamais le script lui-même avec sudo ni depuis un dossier modifiable par les workers.

```bash
sudo loginctl enable-linger pilot
git clone https://github.com/smnvictor/Project-Pilot.git ~/pilot-admin
cd ~/pilot-admin
git switch --detach REVISION
python3 -I scripts/restore_timers.py --install-system
```

2. Connecte-toi au compte du projet. Remplace `REVISION` dans les deux blocs par le même identifiant complet de commit. Saute le clonage si le dépôt vérifié est déjà en place.

```bash
mkdir -p ~/tools ~/projects
git clone https://github.com/smnvictor/Project-Pilot.git ~/tools/project-pilot
cd ~/tools/project-pilot
git switch --detach REVISION
./scripts/install.sh
python3 -I scripts/restore_timers.py --install-user
python3 -I scripts/restore_timers.py
```

Le script réutilise les unités identiques et s’arrête en cas de conflit. Examine toute surcharge systemd signalée avant de poursuivre. Il ne lance directement aucun service de nettoyage. Le contrôle compare les huit fichiers installés et vérifie que chaque minuteur est actif et activé au démarrage. Il ne garantit pas la réussite des futures exécutions.

**Périmètre de la récupération.** Git contient le code, les réglages par défaut et les définitions de services. Conserve tes réglages personnels de `~/.config/project-pilot/config.toml` et les identifiants Telegram dans une sauvegarde chiffrée séparée. Tu peux aussi réassocier Telegram en suivant la [section C](setup.md#user-content-fr-telegram). Évite de lancer deux récepteurs pour le même bot. Reconnecte Codex et GitHub séparément. Restaure les projets et les bases depuis leurs sauvegardes respectives. Ne transfère pas les anciens reçus de nettoyage vers un nouveau système de fichiers. L’ancienneté seule ne déclenche aucun retrait de worktree.

## Installation manuelle et désactivation

La synchronisation n’active aucun minuteur. Depuis le clone vérifié dans `~/tools/project-pilot`, exécute `./project sync` et les deux simulations avec le compte du projet. Relance les clients au moment opportun. Après validation, installe les unités utilisateur.

```bash
install -d ~/.config/systemd/user
install -m 0644 scripts/project-pilot-{maintenance,caches}.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now project-pilot-{maintenance,caches}.timer
systemctl --user list-timers 'project-pilot-*' --no-pager
```

Consulte `journalctl --user -u project-pilot-maintenance.service --no-pager -n 30`. Un minuteur persistant peut rattraper une échéance immédiatement. Pour arrêter les prochains passages, lance `systemctl --user disable --now project-pilot-{maintenance,caches}.timer`. Cela ne restaure aucun fichier supprimé.

À part, un administrateur peut vérifier les quatre unités fixes de `scripts/system/` dans une copie de confiance, les installer sous `/etc/systemd/system/` avec root comme propriétaire, recharger systemd et activer les minuteurs choisis. Le minuteur Docker quotidien purge le cache de construction inutilisé de plus de 240 heures pour tous les projets du démon local. Le minuteur APT mensuel vide les archives téléchargées. Aucun code du dépôt ne tourne en root. Aucune purge d’images, de conteneurs ou de volumes. Ces unités sont indépendantes de la configuration utilisateur. Pour les désactiver, utilise `sudo systemctl disable --now project-pilot-{docker,apt}.timer` selon les minuteurs choisis.

</details>
