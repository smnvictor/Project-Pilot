<details name="language" open>
<summary><strong>Storage and maintenance</strong></summary>

<a id="en"></a>

<h3 align="center"><a href="#user-content-en">English</a> &nbsp;·&nbsp; <a href="#user-content-fr">Français</a></h3>

[Commands](commandes.md) · [VPS setup](setup.md)

## Close a phase

Run these commands as the project owner in the main checkout. Replace 3 and 3.A with your phase and assignment.

- `project scratch 3.A` reserves or renews a private directory under `.worktrees/PROJECT/.scratch`. Use the printed path for disposable intermediates only. Keep the hidden marker. Never store credentials, original data or deliverables there.
- `project cleanup 3` previews local candidates. After the owner closes the whole phase, stop its workers, preserve outputs and finish report handoffs. Check the list, then run `project cleanup 3 --apply`. This declares closure for that phase. No extra prompt.
- The tool checks the checkout and worker branch, locks, mounts, visible processes of the same user, Git status and ignored files. Only recognized generated paths are eligible. The commit must be in local dev and origin/dev, verified against the live remote. A stale remote ref requires a fetch and another review. Branches survive. Review retained items individually. A nonzero exit can mean partial cleanup.

Linux can hide open files of protected processes. Project Pilot warns once per invocation and checks visible paths and explicit references in the protected process arguments without logging them. For a user manager with restricted links under the same UID, the tool checks its PID against the system unit `user@UID.service`. A failed identification blocks removal. Child services are checked independently. A protected process using a relative path can escape detection. Stop workers before closure. For ongoing work, run `git worktree lock PATH` from the main checkout and unlock it with `git worktree unlock PATH` when done.

## Scheduled maintenance

`project maintain` previews the daily pass. Add `--monthly` for the separate cache pass. Add `--apply` to execute either pass. The daily pass retries interrupted or busy closures only after the delay with the same worktree identity and commit. Age alone never authorizes worktree removal. Registered scratch without a worktree expires after the delay since the last reservation or file modification. Open or uncertain items stay. Receipts live in `~/.local/share/project-pilot/maintenance`. No global /tmp sweep, branch deletion, Codex history deletion or package removal.

Override `[maintenance]` in `~/.config/project-pilot/config.toml`. Defaults are `ttl_days = 10`, `disk_alert_percent = 75`, `disk_alert = true` and `monthly_caches = true`. With Telegram enabled and paired, the daily pass sends a single disk alert at the threshold and rearms below 70% by default. The monthly pass purges the user's pip cache and verifies npm's cache, skipping missing tools or busy caches.

## Optional installation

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

## Clôturer une phase

Depuis la racine principale, utilise le compte du projet. Remplace 3 et 3.A par la phase et la mission concernées.

- `project scratch 3.A` réserve ou renouvelle un dossier privé sous `.worktrees/PROJET/.scratch`. Utilise le chemin affiché uniquement pour des fichiers jetables. Préserve le marqueur caché. Garde secrets, originaux et livrables ailleurs.
- `project cleanup 3` simule le retrait local. Après clôture de la phase entière par le propriétaire, arrête ses workers, conserve les résultats et termine les transmissions de rapports. Vérifie la liste puis lance `project cleanup 3 --apply`. Cette commande déclare la clôture sans confirmation supplémentaire.
- L’outil vérifie le dépôt et la branche du worker, les verrous, les montages, les processus visibles du même utilisateur, l’état Git et les fichiers ignorés. Seuls les chemins générés reconnus sont admis. Le commit doit être intégré dans dev local et origin/dev, vérifié sur le distant. Si la référence locale est périmée, actualise-la puis vérifie à nouveau. Les branches restent intactes. Examine chaque mission conservée. Un code de sortie non nul peut signaler un nettoyage partiel.

Linux peut masquer les fichiers ouverts des processus protégés. Project Pilot avertit une fois par commande et vérifie les chemins visibles et les références explicites dans les arguments du processus protégé sans les journaliser. Pour un gestionnaire utilisateur du même UID dont les liens sont protégés, l’outil vérifie son PID auprès de l’unité système `user@UID.service`. Si l’identification échoue, le retrait est bloqué. Chaque service enfant reste contrôlé séparément. Un processus protégé utilisant un chemin relatif peut passer inaperçu. Arrête les workers avant la clôture. Pour protéger un travail en cours, utilise `git worktree lock CHEMIN` depuis le dépôt principal puis `git worktree unlock CHEMIN` une fois terminé.

## Entretien périodique

`project maintain` simule le passage quotidien. Ajoute `--monthly` pour simuler séparément l’entretien des caches. Ajoute `--apply` pour exécuter le passage choisi. Après le délai, une clôture interrompue ou un worktree occupé peuvent être repris si l’identité et le commit correspondent toujours. L’âge seul ne suffit jamais pour retirer un worktree. Les temporaires enregistrés sans worktree expirent après le délai depuis la dernière réservation ou modification. En cas de doute ou d’activité détectée, les fichiers restent en place. Les reçus sont sous `~/.local/share/project-pilot/maintenance`. Aucun nettoyage global de /tmp ni retrait de branches, d’historique ou de versions de Codex.

Dans `~/.config/project-pilot/config.toml`, la section `[maintenance]` permet de modifier les valeurs par défaut `ttl_days = 10`, `disk_alert_percent = 75`, `disk_alert = true` et `monthly_caches = true`. Si Telegram est activé et associé, le passage quotidien émet une seule alerte au seuil et la réarme sous 70 % par défaut. Le passage mensuel purge le cache pip et vérifie le cache npm du compte, sauf outil absent ou cache occupé.

## Installation facultative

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
