# Toutes les commandes de Project Pilot

[<kbd>English</kbd>](commandes.md) [<kbd>**Français**</kbd>](commandes.fr.md)

[Retour au README](../README.fr.md) · [Installation sur le VPS](setup.fr.md)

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

## Préparer les missions

`project split 3.A 3.B` crée deux branches Git, `worker/3.A` et `worker/3.B`, avec un répertoire de travail distinct pour chacune. L’orchestrateur lance cette commande depuis la racine du projet sur une branche `dev` propre. Les deux missions partent du même commit.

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
