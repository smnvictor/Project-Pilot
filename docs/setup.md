# Installer Project Pilot sur un VPS

Ce guide vise Ubuntu 24.04 sur ARM64 ou x86-64, un PC personnel et un iPhone. Les commandes `project` s’exécutent sur le VPS. Les deux appareils ouvrent une session SSH vers le même compte Linux. Le VPS doit rester disponible et connecté.

Il faut un accès administrateur pour les paquets système, un compte Linux ordinaire pour les agents, un compte GitHub ayant accès aux dépôts et un accès à Codex ou à Claude Code. Les deux clients sont indépendants. Les limites du compte et les demandes de permission des clients restent applicables.

## 1. Récupérer le dépôt

**Si tu viens de GitHub**, conserve le nom `propriétaire/project-pilot` et passe directement à l’étape 2. Ton ami doit t’inviter si le dépôt est privé.

**Si tu as reçu l’archive**, extrais-la sous Linux, macOS ou WSL dans un dossier vide pour conserver les liens symboliques, les droits et l’historique Git. Sur le PC, dans le dossier du téléchargement, lance les commandes suivantes.

```bash
tar -xzf project-pilot.tar.gz
cd project-pilot
git status -sb
git log -1 --oneline
git branch
```

Le dépôt contient déjà `main` et `dev`. Ne relance pas `git init`. Pour le publier, utilise [GitHub CLI](https://cli.github.com/) depuis ton PC. Vérifie le compte avant de créer le dépôt.

```bash
gh auth login --web --git-protocol https
gh auth setup-git
gh auth status
gh repo create project-pilot --private --source=. --remote=origin --push
git push -u origin dev
gh repo view --json nameWithOwner
```

Si tu as déjà créé un dépôt **vide** dans le navigateur, remplace la commande de création par `git remote add origin https://github.com/TON_COMPTE/project-pilot.git` puis `git push -u origin main`. Pousse ensuite `dev` comme indiqué. Si le distant contient déjà des commits, compare les historiques avant toute intégration. Ne force pas le push.

## 2. Préparer Ubuntu et le compte de travail

Garde ta connexion SSH d’administration ouverte jusqu’à la fin des tests. Sur le VPS, avec ton compte administrateur, installe les outils.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git gh python3 tmux util-linux openssh-server nano less
sudo systemctl enable --now ssh
python3 --version
tmux -V
```

Python 3.11 ou plus récent est nécessaire. Si tu disposes déjà d’un compte de travail sans privilèges, réutilise-le. Sinon, crée par exemple `pilot` et prépare son répertoire SSH.

```bash
sudo adduser --disabled-password --gecos "" pilot
sudo install -d -m 700 -o pilot -g pilot /home/pilot/.ssh
sudo -u pilot touch /home/pilot/.ssh/authorized_keys
sudo chmod 600 /home/pilot/.ssh/authorized_keys
sudo -u pilot nano /home/pilot/.ssh/authorized_keys
```

Si `nano` manque, utilise ton éditeur. Ajoute une **clé publique** par appareil, une ligne par clé, en conservant les lignes existantes. Sur le PC, tu peux récupérer ta clé publique avec `cat ~/.ssh/id_ed25519.pub` ou en générer une dédiée avec `ssh-keygen -t ed25519 -f ~/.ssh/pilot_vps` si ce nom est libre. Sur iPhone, crée une clé dans ton client SSH, par exemple Termius, et exporte uniquement la partie publique. Chaque clé privée reste sur son appareil.

Relève l’empreinte publique du serveur depuis la connexion d’administration de confiance avec `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. Compare-la à celle affichée lors de la première connexion avec cette clé d’hôte.

## 3. Relier le VPS, le PC et l’iPhone

Installe [Tailscale sur Linux](https://tailscale.com/docs/install/linux). Si le VPS est déjà connecté au bon réseau, conserve sa configuration. Sinon, sur le VPS administrateur, télécharge et inspecte le script officiel avant de l’exécuter.

```bash
curl -fsSL https://tailscale.com/install.sh -o install-tailscale.sh
less install-tailscale.sh
sudo sh install-tailscale.sh
sudo tailscale up
tailscale ip -4
```

Ouvre le lien de connexion proposé. Installe ensuite [Tailscale](https://tailscale.com/download) sur le PC et l’iPhone, connecte les trois appareils au même réseau privé et vérifie que ton offre couvre ton usage. Autorise uniquement les appareils souhaités à joindre le VPS en TCP sur le port 22. Ce guide conserve OpenSSH avec tes clés.

Sur le PC, remplace l’adresse d’exemple par celle du VPS et adapte le nom de la clé.

```bash
ssh -i ~/.ssh/pilot_vps pilot@100.64.0.10
```

Sur iPhone, active Tailscale, crée un hôte dans ton client SSH avec la même IP, le port 22, l’utilisateur `pilot` et sa clé iPhone. Teste aussi en 4G ou 5G. Vérifie les empreintes avant acceptation. Sur les deux appareils, `whoami` et `hostname` doivent désigner le même compte et le même VPS.

N’ouvre aucun port Codex. L’installation de Tailscale ne ferme pas un SSH public préexistant. Avant toute modification du pare-feu, vérifie les accès de secours du fournisseur et les deux connexions privées.

## 4. Authentifier Git et cloner Project Pilot

Pour la suite, travaille en SSH sous le compte de travail sur le VPS, sans sudo. Si Git n’est pas encore configuré, remplace le nom et l’adresse d’exemple par ton identité de commit.

```bash
git config --global user.name "Mon nom"
git config --global user.email "mon-adresse@example.org"
gh auth login --web --git-protocol https
gh auth setup-git
gh auth status
mkdir -p ~/tools
gh repo clone TON_COMPTE/project-pilot ~/tools/project-pilot
cd ~/tools/project-pilot
```

Utilise le propriétaire réel du dépôt. Si tu as déjà une authentification SSH GitHub, garde-la et authentifie `gh` pour les PR. Limite les droits aux dépôts nécessaires. Protège `main` côté GitHub avec les règles de PR et de CI adaptées à ton organisation.

Sans GitHub, tu peux aussi transférer l’archive par SCP, créer `~/tools` puis l’extraire dans ce dossier. Le lancement local fonctionne. Les push et PR des projets nécessitent leurs propres dépôts distants.

## 5. Installer le moteur choisi

Ajoute `export PATH="$HOME/.local/bin:$PATH"` une seule fois à `~/.bashrc` ou `~/.zshrc` si le chemin manque. Exécute aussi cette ligne dans la session courante.

### Codex par défaut

Suis [l’installation officielle du CLI](https://learn.chatgpt.com/docs/cli). Avec une installation existante, commence par vérifier la version.

```bash
export PATH="$HOME/.local/bin:$PATH"
installeur="$(mktemp)"
curl -fsSL https://chatgpt.com/codex/install.sh -o "$installeur"
less "$installeur"
sh "$installeur"
codex --version
codex login --device-auth
codex login status
```

Ouvre le lien sur ton appareil personnel et saisis le code sur la page officielle. Si nécessaire, active la connexion par code dans les paramètres de sécurité ChatGPT. Ne partage jamais les codes ou le cache d’authentification. Vérifie que le modèle configuré est disponible sur ton compte.

### Claude Code en option

Avec un accès Anthropic, suis [le guide Claude Code](https://code.claude.com/docs/en/setup). Tu peux aussi installer uniquement ce moteur.

```bash
installeur="$(mktemp)"
curl -fsSL https://claude.ai/install.sh -o "$installeur"
less "$installeur"
bash "$installeur"
claude --version
claude
```

Connecte-toi puis ferme le client. Si tu utilises uniquement Claude, règle `engine = "claude"` dans [config.toml](../config.toml) ou ajoute `--engine claude` à `project new` ou `project start`. Les historiques des deux moteurs sont distincts.

## 6. Installer les skills et tester

```bash
cd ~/tools/project-pilot
./scripts/install.sh
command -v project
python3 -m unittest discover -s tests -v
project list
```

Le script installe des liens vers le lanceur et les skills. Il refuse d’écraser un profil existant. Conserve le clone à cet emplacement. Le rôle `worker` du compte est personnalisé. Les tests utilisent des projets temporaires, un dépôt distant local et des CLI simulés, sans requête payante. Vérifie notamment que `test_real_tmux` passe sur ta machine. Un test marqué `skipped` n’a pas validé la fonctionnalité.

## 7. Créer ou reprendre un projet

Pour un nouveau projet, lance `project new Atlas` depuis la session SSH. Commence par exemple par « Je veux suivre mes dépenses hors ligne. Cadre le MVP avec moi. » Le skill `project-init` pose les questions utiles et propose les fichiers à créer avant écriture.

| Après accord | Fonction |
|---|---|
| `docs/setup.md` | Reproduire l’installation et la vérifier |
| `docs/agents.md` | Définir les règles, les permissions et les contrôles |
| `docs/roadmap.md` | Décrire les étapes et critères de clôture du MVP |
| `docs/northstar.md` | Conserver la vision à long terme et les invariants |

Pour un dépôt existant, utilise plutôt les commandes suivantes, avec un nom disponible et un dépôt auquel tu as accès.

```bash
mkdir -p ~/projects
gh repo clone TON_COMPTE/Atlas ~/projects/Atlas
project start Atlas
```

Si ce dépôt n’est pas encore cadré, appelle `$project-init` dans Codex ou `/project-init` dans Claude. Vérifie le plan et les autorisations avant le GO. Un fichier racine `AGENTS.md` peut renvoyer vers les règles de `docs/` après accord. Pour les rapports, l’orchestrateur prépare les [exclusions dédiées](../workflow/rules.md). Seuls les rapports de recherche transmis par ce protocole et leurs marqueurs sont supprimés après lecture et clôture de l’étape.

## 8. Vérifier la reprise PC et iPhone

1. Sur le PC, laisse le client ouvert. Presse Ctrl+B, relâche, puis D pour détacher tmux. Ferme la connexion SSH.
2. Sur l’iPhone, reconnecte-toi en SSH via Tailscale. Lance `project list` puis `project open Atlas`. Vérifie que le dernier message est visible.
3. Détache à nouveau, puis reprends depuis le PC. Tu peux conserver plusieurs projets actifs. Chaque projet utilise une session nommée distincte.

Après un redémarrage du VPS, les processus tmux sont arrêtés. `project open` utilise le dernier fil du moteur dans le dossier. Vérifie le fil, la branche et les tâches déjà terminées avant de continuer. Le seul réglage de reprise enregistré par Project Pilot par projet est le nom du moteur. Git, les documents et le client conservent le contexte. Prévois une sauvegarde privée des données nécessaires.

## 9. Mettre à jour et diagnostiquer

- Après modification de [config.toml](../config.toml), d’un skill ou du worker, exécute `project sync`. Quitte proprement les clients une fois leurs travaux terminés pour les relancer avec les nouveaux paramètres. Détacher tmux laisse les anciens processus actifs.
- Si `project` manque, vérifie `echo "$PATH"`, l’utilisateur connecté et `ls -l ~/.local/bin/project`.
- Si une session disparaît à la déconnexion, vérifie `tmux -L project-pilot list-sessions` et la politique de fermeture des processus de l’hôte. Vérifie aussi que le CLI reste ouvert.
- Si une PR échoue, vérifie `gh auth status`, `git remote -v`, la CI et les protections du dépôt. Ne désactive pas les protections pour faire passer un test.
- Pour les alertes facultatives, consulte [la configuration Pushover](../README.md). Place les secrets hors du dépôt. Les notifications ne remplacent jamais une validation.
