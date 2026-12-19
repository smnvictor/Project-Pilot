#!/usr/bin/env bash
# Installation utilisateur, sans changement de sshd, pare-feu, compte ni secrets.
set -euo pipefail
cd "$(dirname "$0")/.."
for tool in python3 git tmux; do
    command -v "$tool" >/dev/null || { echo "Commande manquante : $tool" >&2; exit 1; }
done
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else "Python 3.11+ requis")'
./project sync
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo 'Ajouter à votre shell : export PATH="$HOME/.local/bin:$PATH"' ;;
esac
