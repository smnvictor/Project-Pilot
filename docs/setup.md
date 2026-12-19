# Installer Project Pilot sur un VPS Oracle — Ubuntu 24.04, Arch Linux et iPhone

## 1. PC — Se connecter au VPS avec le compte `ubuntu`

### Si l’alias `vps` manque, ajouter ce bloc à `~/.ssh/config` avec l’adresse du serveur et le chemin de la clé Oracle

```sshconfig
Host vps
    HostName ADRESSE_DU_VPS
    User ubuntu
    IdentityFile ~/.ssh/CLE_ORACLE
    IdentitiesOnly yes
```

### Ouvrir la session administrateur

```bash
ssh vps
```

## 2. VPS · ubuntu — Installer les outils système

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git gh python3 tmux util-linux openssh-server nano zsh
```

## 3. VPS · ubuntu — Créer le compte pilot et préparer SSH

```bash
sudo adduser --disabled-password --gecos "" pilot
sudo install -d -m 700 -o pilot -g pilot /home/pilot/.ssh
sudo -u pilot touch /home/pilot/.ssh/authorized_keys
sudo chmod 600 /home/pilot/.ssh/authorized_keys
```

## 4. PC · deuxième terminal — Créer une clé SSH dédiée à Project Pilot

```bash
mkdir -p ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/pilot_vps -C "pilot-pc"
```

## 5. PC — Ajouter la clé publique au compte pilot

```bash
ssh vps 'sudo -u pilot tee -a /home/pilot/.ssh/authorized_keys >/dev/null' < ~/.ssh/pilot_vps.pub
```

## 6. VPS · ubuntu — Installer Tailscale et ouvrir le lien de connexion

```bash
curl -fsSL https://tailscale.com/install.sh -o install-tailscale.sh
sudo sh install-tailscale.sh
sudo tailscale up
```

### VPS · ubuntu — Relever l’adresse à utiliser à la place de `IP_TAILSCALE_DU_VPS`

```bash
tailscale ip -4
```

## 7. PC · Arch Linux — Installer Tailscale

```bash
sudo pacman -Syu --needed tailscale micro
```

### Si le noyau a été mis à jour, enregistrer son travail et redémarrer le PC

```bash
sudo systemctl reboot
```

### PC — Activer Tailscale et ouvrir le lien avec le même compte que sur le VPS

```bash
sudo systemctl enable --now tailscaled
sudo tailscale up
```

## 8. Connecter le PC au VPS via Tailscale

### PC — Récupérer l’empreinte SSH du serveur via la connexion administrateur

```bash
ssh vps 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub'
```

### PC — Remplacer `IP_TAILSCALE_DU_VPS` par l’adresse de l’étape 6 et accepter uniquement l’empreinte ED25519 du VPS

```bash
ssh -o IdentitiesOnly=yes -o HostKeyAlgorithms=ssh-ed25519 -i ~/.ssh/pilot_vps pilot@IP_TAILSCALE_DU_VPS
```

## 9. PC — Créer le raccourci SSH `pilot`

### Revenir au terminal du PC

```bash
exit
```

### Ouvrir la configuration SSH

```bash
micro ~/.ssh/config
```

### Ajouter ce bloc en haut du fichier en remplaçant `IP_TAILSCALE_DU_VPS`

```sshconfig
Host pilot
    HostName IP_TAILSCALE_DU_VPS
    User pilot
    IdentityFile ~/.ssh/pilot_vps
    IdentitiesOnly yes
```

### Enregistrer avec Ctrl + S et quitter avec Ctrl + Q

### Se connecter au VPS

```bash
ssh pilot
```

## 10. VPS · pilot — Connecter GitHub en HTTPS

```bash
gh auth login --hostname github.com --git-protocol https --web
```

### Accepter la connexion de Git si demandé, puis appuyer sur Entrée

### PC — Saisir le code sur [github.com/login/device](https://github.com/login/device) et autoriser GitHub CLI avec le compte qui a accès à Project Pilot

### VPS · pilot — Configurer Git pour GitHub

```bash
gh auth setup-git --hostname github.com
```

## 11. VPS · pilot — Configurer les commits Git avec le pseudo et l’adresse noreply GitHub

```bash
login=$(gh api user --jq .login) &&
id_github=$(gh api user --jq .id) &&
git config --global user.name "$login" &&
git config --global user.email "${id_github}+${login}@users.noreply.github.com"
```

## 12. VPS · pilot — Cloner Project Pilot et sélectionner la branche `dev`

```bash
mkdir -p ~/tools
gh repo clone smnvictor/Project-Pilot ~/tools/project-pilot
cd ~/tools/project-pilot
git switch dev
```

## 13. VPS · pilot — Installer Codex CLI

```bash
export PATH="$HOME/.local/bin:$PATH"
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

## 14. Connecter Codex CLI au compte ChatGPT

### PC — Activer la connexion par code d’appareil pour Codex dans les [paramètres de sécurité ChatGPT](https://chatgpt.com/#settings/Security)

### VPS · pilot — Générer le code à usage unique

```bash
codex login --device-auth
```

### PC — Ouvrir le lien affiché par Codex et saisir le code à usage unique

## 15. VPS · pilot — Installer Project Pilot, les skills et le profil worker

```bash
cd ~/tools/project-pilot
./scripts/install.sh
```

## 16. VPS · pilot — Activer le mode YOLO pour les lancements Codex via `project` et leurs sous-agents

**À exécuter sur un VPS isolé.** Les agents pourront lire les secrets de `pilot`, modifier ses fichiers et accéder au réseau sans confirmation de commande.

```bash
mkdir -p ~/.config/project-pilot
(set -C; printf '%s\n' 'codex.yolo = true' > ~/.config/project-pilot/config.toml)
```

## Choisir son accès depuis l’iPhone

- [Termius](#termius) pour utiliser le même terminal tmux que sur PC. Suivre les étapes 17 à 23.
- [Codex Remote](#codex-remote) pour piloter Codex dans l’app ChatGPT. Passer directement à la section B. La configuration se fait depuis le PC ou une session SSH déjà ouverte.

Garder un seul orchestrateur actif par projet.

<a id="termius"></a>

## A. Termius et Tailscale

## 17. VPS · pilot — Remplacer `MonProjet` par le nom du projet et lancer le cadrage

```bash
project new MonProjet
```

## 18. PC — Détacher la session avec `Ctrl+B` puis `D` et fermer la connexion SSH

```bash
exit
```

### Se reconnecter au VPS

```bash
ssh pilot
```

### Reprendre la conversation

```bash
project open MonProjet
```

## 19. iPhone — Installer [Tailscale](https://apps.apple.com/app/tailscale/id1470499037)

### Autoriser l’ajout de la configuration VPN et se connecter avec le même compte que sur le VPS

## 20. iPhone — Installer la version gratuite de [Termius](https://apps.apple.com/fr/app/termius-modern-ssh-client/id549039908) et créer une clé SSH dédiée

### Dans Keychain, générer une clé Ed25519 nommée `pilot-iphone`, définir une phrase secrète et enregistrer

## 21. VPS · pilot — Autoriser la clé SSH de l’iPhone

### iPhone · Termius — Keychain → pilot-iphone → Export → Copy Public Key

### Transférer uniquement la ligne publique commençant par `ssh-ed25519` vers le PC

### PC · nouveau terminal — Se connecter au VPS

```bash
ssh pilot
```

### VPS · pilot — Ouvrir les clés autorisées

```bash
nano ~/.ssh/authorized_keys
```

### Ajouter la clé publique sur une nouvelle ligne à la fin du fichier en conservant la clé du PC

### Enregistrer avec Ctrl + O, Entrée puis quitter avec Ctrl + X

## 22. iPhone — Se connecter au VPS avec Termius

### Activer Tailscale, puis ouvrir Termius → Hosts → + → New Host

| Champ | Valeur |
|---|---|
| Label | `Project Pilot` |
| Address | IP Tailscale du VPS |
| Port | `22` |
| Username | `pilot` |
| Password | Laisser vide |
| Key | `pilot-iphone` |

### Enregistrer et ouvrir Project Pilot, puis accepter uniquement l’empreinte connue du VPS

## 23. iPhone · Termius — Reprendre la conversation du projet

```bash
project open MonProjet
```

### Si Termius propose les notifications de fin de tâche, les autoriser sur l’iPhone

<a id="codex-remote"></a>

## B. Codex Remote dans l’app ChatGPT sur iPhone

### B1. VPS · pilot — Configurer les permissions de Codex pour le compte dédié

**Sur un VPS isolé, pour des dépôts de confiance uniquement.** Ce réglage donne par défaut à Codex accès aux fichiers, aux secrets et au réseau de `pilot` sans confirmation de commande. Il concerne aussi les autres sessions Codex du compte qui utilisent ces valeurs par défaut. Les validations de la méthode restent nécessaires.

```bash
nano ~/.codex/config.toml
```

### Avant la première section `[...]`, ajouter ou modifier ces deux lignes sans les dupliquer

```toml
approval_policy = "never"
sandbox_mode = "danger-full-access"
```

### Enregistrer avec Ctrl + O, Entrée puis quitter avec Ctrl + X

### VPS · pilot — Démarrer Codex Remote (expérimental sur Linux)

```bash
codex remote-control start
```

### B2. Associer l’iPhone avec l’une des deux méthodes

**Garder le code et le lien privés.** Ne les envoyer dans aucune conversation. Utiliser le même compte et le même espace de travail qu’à l’étape 14.

### Depuis le PC connecté au VPS · pilot — Générer un code temporaire

```bash
codex remote-control pair
```

### iPhone — Ouvrir ChatGPT → Codex → Connecter un ordinateur → Saisir le code manuellement

### Autre méthode sur iPhone · Termius — Générer un lien temporaire à la place du code

```bash
codex remote-control pair --json | python3 -c 'import json,sys,urllib.parse; print("https://chatgpt.com/codex/pair?" + urllib.parse.urlencode({"pairing_code":json.load(sys.stdin)["pairingCode"]}))'
```

### iPhone — Coller le lien dans une note locale, passer à la ligne, maintenir le doigt sur le lien, choisir « Ouvrir dans ChatGPT » et supprimer la note

### B3. VPS · pilot — Créer le dossier uniquement pour un nouveau projet

```bash
mkdir -p ~/projects/MonProjet
```

### B4. iPhone · ChatGPT → Codex — Sélectionner le VPS et ouvrir `~/projects/MonProjet` ou le dossier du dépôt existant

### Avant de déléguer, sélectionner le modèle et l’effort du projet (par défaut GPT-6.3 Astra High), puis « Custom (config.toml) » dans le menu des permissions si disponible

Avec la configuration de B1, ce choix applique l’accès complet. Si le menu propose uniquement les modes prédéfinis, choisir « Full access ». Les workers héritent des permissions du fil parent à leur lancement. Le réglage `codex.yolo` de l’étape 16 concerne uniquement le lanceur `project`.

### B5. Envoyer un seul des deux messages dans le dossier du projet

| Situation | Premier message |
|---|---|
| Nouveau projet ou dépôt à cadrer | `$project-init` |
| Projet déjà cadré | `$orchestrator` |

Continuer dans ce fil pour le projet. Pour retrouver un terminal tmux déjà actif, utiliser `project open MonProjet` dans Termius.

## 24. Thème du terminal · VPS · ubuntu — Reprendre le thème Powerlevel10k si `ubuntu` l’utilise déjà et si `pilot` n’a pas de configuration Zsh

### PC · nouveau terminal — Ouvrir la session administrateur

```bash
ssh vps
```

### VPS · ubuntu — Copier uniquement le thème et sa configuration

```bash
cd ~
tar --exclude=.git --exclude='*.zwc' -cf - .powerlevel10k .p10k.zsh | sudo -u pilot tar -C /home/pilot -xkf -
```

### Créer le fichier `.zshrc` de `pilot` en conservant les commandes locales

```bash
sudo -H -u pilot sh -c 'set -C; cat > "$HOME/.zshrc"' <<'ZSH'
export PATH="$HOME/.local/bin:$PATH"
source ~/.powerlevel10k/powerlevel10k.zsh-theme
source ~/.p10k.zsh
ZSH
```

### Utiliser Zsh à la prochaine connexion de `pilot`

```bash
sudo chsh -s /usr/bin/zsh pilot
```
