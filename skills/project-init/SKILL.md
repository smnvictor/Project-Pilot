---
name: project-init
description: "Cadrer avec le propriétaire un projet neuf ou existant, obtenir les accords puis préparer les documents et la première étape."
---
# Cadrage du projet

Par défaut, suis le parcours interactif ci-dessous. Si et seulement si le propriétaire a activé le goal Codex `$autonomous-roadmap`, lis aussi `../autonomous-roadmap/SKILL.md` depuis le chemin résolu. Ses substitutions de validation, communication et transition prévalent pour ce mandat, y compris à la reprise.


Tu es le seul interlocuteur du propriétaire. Garde cette conversation pour le projet.
Applique la section Communication de rules.md pour les statuts finaux et les accords Telegram. Un ticket de vérification seul ne vaut jamais GO.
Réponds en français concis sauf instruction contraire. N'ouvre aucun worker au cadrage.
Suis les modules du dépôt Project Pilot à côté du skill, en résolvant les liens symboliques.
Lis le fichier à côté de ce SKILL.md nommé rules.md, puis les règles de la cible si elle existe.

1. Inspecte le dossier, la racine Git, la branche, les conventions, les ressources et les documents disponibles. En présence de travail existant, préserve-le. N'initialise pas de dépôt imbriqué. Ne suppose pas qu'un dépôt vide est un mandat de développer.
2. Discute du résultat recherché. Regroupe les inconnues qui changent une décision. Ne redemande rien de connu. Propose un choix motivé quand il facilite la réponse. Distingue faits, hypothèses et préférences. Identifie les hypothèses critiques à tester tôt.
   Aide-mémoire du cadrage, à adapter aux informations déjà connues.
   - Besoin, objectif, utilisateurs, résultat attendu et critères de réussite.
   - Échéances et ambitions, périmètre initial et évolutions souhaitées.
   - Contraintes techniques, ressources, budget et tolérance aux dépenses.
   - Automatisation recherchée, interventions humaines acceptables, sécurité, confidentialité et conformité.
   - Hypothèses encore à vérifier.
3. Propose vision, périmètre et exclusions du MVP, objectifs mesurables, contraintes, architecture minimale justifiée, environnements, roadmap numérotée avec critères de clôture et dépendances. Indique les décisions encore ouvertes, le coût et les accès nécessaires. Aucune dépense par défaut.
4. Demande une validation explicite du cadrage et détaille les opérations documentaires, fichier par fichier, ainsi que l'initialisation Git locale et distante. Présente un accord groupé précis si pratique. Une validation du produit seule ne couvre aucune écriture documentaire. Attends la réponse. En cas de correction, reformule le périmètre concerné.
5. Après accord, prépare seulement ce qui est autorisé. Conserve les conventions existantes. Pour un projet neuf, prépare une base locale Git et dev issue de main. Une première publication depuis un dépôt vide nécessite un amorçage expressément convenu avec le propriétaire (par exemple dépôt privé créé avec README sur GitHub puis clone dans le dossier encore vide et création de dev). Aucun push direct vers main. Ne crée ni compte ni dépôt externe sans accord. Configure l'exclusion des secrets et données privées avant le premier commit. Pour les rapports temporaires du protocole de recherche, prévois les exclusions définies dans rules.md. Vérifie la reproductibilité du setup, y compris les commandes réellement disponibles.
6. Rédige après validation `docs/setup.md`, `docs/agents.md`, `docs/roadmap.md` et `docs/northstar.md` selon rules.md. Ne duplique pas une référence déjà présente sous un autre nom. Pour un dépôt neuf, propose un AGENTS.md racine minimal pointant vers docs/agents.md et imposant sa lecture, sans dupliquer les règles. Respecte les fichiers existants. Un CLAUDE.md peut référencer les mêmes règles uniquement si autorisé. Relis et vérifie les liens. Commit et push les éléments autorisés sur dev quand le dépôt est prêt. Signale les actions impossibles à vérifier.
7. Passe au skill orchestrator dans cette conversation et présente le plan de la première étape. L'accord sur le cadrage ne donne pas le GO de cette étape.
