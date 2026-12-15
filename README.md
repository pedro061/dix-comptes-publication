# Publication automatique des 10 comptes

Dépôt **privé**. Comptes branchés : Argent Malin, IA Décodée, Psycho Facts, Histoire Folle
(Instagram + Page Facebook de chacun).

`planifier.py <compte> "AAAA-MM-JJ HH:MM" reel.mp4 legende.txt couverture.jpg` dépose la vidéo et
la couverture dans une **Release** et ajoute le créneau à `planning.json`. Toutes les 5 min de 17:00 à 20:55 (Paris),
cron-job.org (tâche 9082126) lance GitHub Actions (`.github/workflows/publier.yml`), `publier_du.py` publie les créneaux dus : reel Instagram
(avec couverture), reel Facebook (avec miniature), story Instagram, story Facebook. Le résultat va
dans `planning.json` et la Release est supprimée.

Les jetons des Pages sont dans le secret `META_PAGES` (jamais dans les fichiers). Rien n'est
programmé sans l'accord explicite de l'utilisateur.
