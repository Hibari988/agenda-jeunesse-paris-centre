# Agenda jeunesse • Paris Centre

**Dossier pour débuter dans VS Code, tester le collecteur Python, puis publier l’agenda sur GitHub Pages et l’intégrer au site de la mairie.**

Pressé ? Commence par [DEMARRAGE_RAPIDE.md](DEMARRAGE_RAPIDE.md) : les commandes essentielles sont réunies en six étapes.

Il ne faut pas connaître Python pour démarrer. Suis les étapes ci-dessous dans l’ordre et exécute les commandes une par une dans le terminal de VS Code. Le projet comprend déjà un instantané de vrais événements du 21 décembre 2026 pour effectuer les premiers essais sans Internet.

## 0. Comprendre le projet en 30 secondes

```text
Sites des partenaires et Paris Data
                ↓
collect.py : programme Python qui récupère et filtre les événements
                ↓
site/events.js : fichier de données généré automatiquement
                ↓
site/index.html : agenda consultable dans un navigateur
                ↓
GitHub Pages : URL HTTPS publique
                ↓
iframe sur le site de la mairie de Paris Centre
```

Python fait la collecte. HTML, CSS et JavaScript font seulement l’affichage et les filtres dans le navigateur. **Le script tourne sur GitHub Actions, et non pas sur ton ordinateur ou dans ChatGPT.** Après installation initiale, il peut être relancé automatiquement chaque lundi, mercredi et vendredi. Le périmètre est strictement constitué des événements ayant lieu dans les 1er, 2e, 3e et 4e arrondissements (75001–75004). Les 78 institutions et équipements du registre sont définis dans `sources.json` ; toutes ne disposent pas encore d'un agenda exploitable.

## 1. Ouvrir le dossier dans VS Code

Installe ces logiciels si nécessaire :

- [Visual Studio Code](https://code.visualstudio.com/)
- [Python](https://www.python.org/downloads/) 3.11 ou plus récent (projet testé avec Python 3.12)
- [Git](https://git-scm.com/downloads) pour envoyer le projet sur GitHub
- l’extension **Python** de Microsoft dans VS Code (onglet Extensions ; les recommandations du projet sont incluses).

Décompresse l’archive. Dans VS Code, choisis **File → Open Folder** (Fichier → Ouvrir le dossier) et sélectionne le dossier `agenda-jeunesse-paris-centre` extrait. Tu dois voir `collect.py`, `README.md`, `sources.json`, les dossiers `agenda` et `site`, ainsi que les dossiers cachés `.github` et `.vscode`.

Ouvre le terminal avec **Terminal → New Terminal** (Terminal → Nouveau terminal).

### Vérifier Python

Sur Windows, tape :

```powershell
py --version
```

Sur Mac ou Linux :

```bash
python3 --version
```

Tu dois voir une version 3.11 ou ultérieure. Ensuite on crée un environnement Python propre au projet (un dossier `.venv`).

### Créer l’environnement du projet

**Windows (PowerShell)** :

```powershell
py -m venv .venv
```

**Mac / Linux** :

```bash
python3 -m venv .venv
```

Dans VS Code, ouvre la palette de commandes (`Ctrl+Shift+P` sous Windows/Linux ; `Cmd+Shift+P` sur Mac), choisis **Python: Select Interpreter**, puis l’environnement `.venv` que tu viens de créer. Ferme l’ancien terminal et ouvre un nouveau terminal. Il devrait afficher `(.venv)`.

Si l’environnement n’est pas activé automatiquement :

Mac / Linux :

```bash
source .venv/bin/activate
```

Windows : si PowerShell bloque l’activation, inutile de modifier les paramètres de sécurité. Dans les commandes suivantes, remplace simplement `python` par `.\.venv\Scripts\python.exe` (par exemple `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`). Ou sélectionne l'interpréteur Python dans VS Code et utilise les tâches intégrées décrites plus bas.

### Installer la petite dépendance de fuseau horaire

Une fois l’environnement sélectionné/activé :

```bash
python -m pip install -r requirements.txt
```

Toutes les autres bibliothèques nécessaires au collecteur sont incluses dans Python. Le paquet `tzdata` fournit les fuseaux horaires sur Windows et les systèmes qui n’en disposent pas.

## 2. Découvrir les données sans modifier le projet

Le dossier contient déjà un export de démonstration. Essaie d’abord ce mini-programme pédagogique :

```bash
python decouvrir_agenda.py
```

Tu verras les quatre codes postaux, le nombre de partenaires, une fiche événement et quelques événements à QJ. Tu peux ensuite lire `decouvrir_agenda.py` : les commentaires expliquent les listes, les dictionnaires, les filtres et les boucles Python.

Vérifie le périmètre du fichier livré :

```bash
python collect.py --check
```

Cette commande **ne contacte aucun site et n’écrit aucun fichier**. Elle affiche le nombre d’événements dans chaque arrondissement, puis un contrôle géographique. Une ancienne date de collecte indique simplement que tu consultes l’instantané sauvegardé.

## 3. Afficher l’agenda sur ton ordinateur

Dans le terminal :

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Python lance un mini-serveur **sur ton ordinateur uniquement**, pour visualiser le site sans GitHub. Ouvre cette adresse dans ton navigateur :

[http://127.0.0.1:8000](http://127.0.0.1:8000)

Tu peux utiliser la recherche et les filtres. En cas de port occupé, remplace `8000` par `8001` dans la commande et dans l’adresse. Pour arrêter le serveur, appuie sur `Ctrl+C` dans le terminal. Tu peux aussi garder le serveur ouvert et créer **un deuxième terminal** pour les autres commandes.

> Le site masque les événements terminés selon la date du jour. Si tu ouvres un instantané ancien, il peut sembler vide : actualise les données avec l’étape 4.

## 4. Essayer le Python avec une vraie source

Visualise les sources actuellement configurées :

```bash
python collect.py --list-sources
```

Teste uniquement Paris Data (c’est le plus simple à comprendre) :

```bash
python collect.py --source paris-data
```

Ce test nécessite une connexion Internet, récupère les événements et les écrit dans `local/essai_paris-data.js`. Il **n’écrase pas le site**. Le dossier `local/` est ignoré par Git.

Tu peux vérifier le résultat du test :

```bash
python collect.py --check --out local/essai_paris-data.js
```

Autre exemple : test du scraper de La Place uniquement.

```bash
python collect.py --source la-place
```

> Les sites partenaires peuvent changer ou ne rien proposer à une date donnée. Le programme ignore les dates/lieux ambigus ; aucun événement fictif n’est injecté. Les erreurs sont affichées dans le terminal.

### Actualiser l’agenda complet

Après le test individuel, lance les vrais collecteurs :

```bash
python collect.py
```

Le programme contacte automatiquement les six sources. La collecte peut prendre plusieurs minutes selon les sites. Elle met à jour `site/events.js` après validation. Recharge la page locale pour voir les nouvelles données.

```bash
python collect.py --check
```

Si Paris Data (source obligatoire) est en panne ou le contrôle global échoue, l'ancien fichier est conservé. Si un agenda partenaire indépendant échoue, les autres sources continuent ; la page indique que le résultat est incomplet. Les fiches de la source indisponible ne sont pas reprises dans le nouvel export.

## 5. Vérifier les tests

```bash
python -m unittest discover -s tests -v
```

Les tests fonctionnent **sans Internet**. Ils vérifient notamment :

- le filtre de Paris Centre et l’exclusion des codes postaux hors périmètre ;
- le rejet des événements sans lieu vérifiable ou annoncés en ligne uniquement ;
- les dates, les publics et le dédoublonnage ;
- l’apparition d’un atelier CIDJ organisé à QJ dans les deux filtres ;
- les comportements en cas de panne d’une source.

Le message `OK` confirme que les tests ont réussi. Les messages sur une source fictivement indisponible sont normaux : ils testent la gestion des pannes.

### Bonus : les commandes déjà prêtes dans VS Code

Après sélection de l’interpréteur Python `.venv`, ouvre la palette de commandes, tape **Tasks: Run Task** et sélectionne une tâche `Agenda : ...`. Les quatre tâches correspondent aux étapes « découvrir », « tester », « actualiser » et « afficher le site ». Si ta version de VS Code ne résout pas le chemin de l’interpréteur, utilise les commandes du terminal ci-dessus, qui font exactement le même travail.

## 6. Mettre le projet sur GitHub

Cette étape est à effectuer une seule fois.

### A. Créer le dépôt

1. Connecte-toi sur [github.com](https://github.com).
2. Clique sur **New repository** (nouveau dépôt).
3. Nom : `agenda-jeunesse-paris-centre`.
4. Choisis **Public** pour GitHub Pages avec le plan Free. Pour le véritable service municipal, utilise de préférence un compte ou une organisation de la Ville, autorisée par le service numérique.
5. Crée un dépôt **vide** (ne coche pas l’ajout d’un README, d’un `.gitignore` ou d’une licence : ils sont à gérer dans le dossier du projet ; aucune licence de code institutionnelle n’est présumée).

Ne transfère jamais le fichier de contacts Excel, un mot de passe, un jeton GitHub, les dossiers d'essai ou tes données privées. Le `.gitignore` est déjà configuré pour écarter notamment les fichiers Excel et `.venv`. L’ensemble du dépôt public reste consultable par tous, même ce qui n’est pas affiché dans l’agenda.

### B. Envoyer le dossier à GitHub depuis le terminal de VS Code

Vérifie d’abord Git :

```bash
git --version
```

Initialise Git dans le dossier que tu as ouvert :

```bash
git init -b main
```

Prépare les fichiers :

```bash
git add .
```

Contrôle la liste des fichiers (tu dois notamment voir `.github/workflows/agenda.yml` et ne pas voir de fichier Excel ou `.venv`) :

```bash
git status --short
```

Crée la première version :

```bash
git commit -m "Initialisation de l'agenda jeunesse"
```

Si Git demande ton identité, configure ton nom et l’adresse que tu veux associer à ce dépôt (tu peux utiliser l'adresse `noreply` fournie par GitHub dans **Settings → Emails** pour ne pas exposer ton adresse privée) :

```bash
git config user.name "Ton nom ou celui du service"
```

```bash
git config user.email "TON_ADRESSE_NOREPLY_GITHUB"
```

Puis relance le `git commit` précédent. Remplace `TON_ADRESSE_NOREPLY_GITHUB` par la vraie adresse, sans inventer de données.

Relie maintenant le dépôt local au dépôt GitHub : **remplace `TON_COMPTE` par le nom réel du compte ou de l’organisation**.

```bash
git remote add origin https://github.com/TON_COMPTE/agenda-jeunesse-paris-centre.git
```

Envoie le projet :

```bash
git push -u origin main
```

Si GitHub demande une connexion, utilise la fenêtre de connexion GitHub/VS Code prévue à cet effet. Ne colle jamais de jeton dans un fichier du projet. Si `origin` existe déjà, contrôle son adresse avec `git remote -v` avant de continuer. Si le serveur refuse le push parce que le dépôt n'était pas vide, ne force pas l'écrasement : crée un dépôt vide ou demande de l'aide pour fusionner les fichiers.

## 7. Activer GitHub Pages et l’automatisation

Dans ton nouveau dépôt sur GitHub :

1. Ouvre **Settings → Pages**.
2. Dans **Build and deployment**, sélectionne **Source: GitHub Actions**. Si la page n’apparaît pas encore, attends que le premier push ait abouti.
3. Ouvre l’onglet **Actions** puis le workflow **Actualiser et publier l’agenda**.
4. Clique sur **Run workflow** et choisis la branche `main` si nécessaire.
5. Attends que les étapes `build` et `deploy` soient vertes. Le premier lancement automatique peut avoir échoué si Pages n’était pas encore activé ; relance-le après avoir activé Pages.
6. Récupère l’adresse HTTPS affichée dans **Settings → Pages** (ou dans le déploiement `github-pages`). Ouvre le lien, vérifie les événements, les filtres et la mention de dernière actualisation.

L’adresse aura généralement cette forme (ne pas utiliser l’exemple littéralement) :

```text
https://TON_COMPTE.github.io/agenda-jeunesse-paris-centre/
```

Le fichier `.github/workflows/agenda.yml` contient déjà le planning : **lundi, mercredi et vendredi à 06:17 UTC** (07:17 en hiver, 08:17 en été en France). GitHub lance Python, teste les données et déploie automatiquement le dossier `site/`. Le site ne dépend ni de ton ordinateur ni de ChatGPT. Le fichier `site/events.js` dans le dépôt Git reste l’instantané que tu y as poussé ; le site public est actualisé via les artefacts Pages du workflow.

**Limite importante de GitHub Free pour les dépôts publics :** les tâches planifiées peuvent être désactivées automatiquement après 60 jours sans activité du dépôt ; les exécutions peuvent aussi prendre du retard. Prévoir un contrôle mensuel de l’onglet Actions, des notifications d’échec et, pour une exploitation municipale durable, un hébergement approuvé et une surveillance de la fraîcheur. Voir la [documentation GitHub sur le planning](https://docs.github.com/fr/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## 8. Intégrer le site à la mairie avec une iframe

Lorsque le site public est accessible, envoie son adresse réelle au webmaster de la mairie. Il pourra intégrer ce bloc, en remplaçant le lien d’exemple :

```html
<iframe
  title="Agenda jeunesse de Paris Centre"
  src="https://TON_COMPTE.github.io/agenda-jeunesse-paris-centre/"
  width="100%"
  height="1000"
  loading="lazy"
  style="border: 0; width: 100%; min-height: 650px;">
</iframe>
```

Prévoyez aussi un lien accessible « Ouvrir l’agenda dans un nouvel onglet ». Le lien doit rester identique après chaque actualisation, ce qui évite de modifier la page mairie.

**À valider avec le webmaster** : le CMS Paris.fr doit autoriser les iframes et le domaine d'hébergement ; les en-têtes de sécurité des deux sites (`frame-src`, `frame-ancestors`, `X-Frame-Options`) doivent être compatibles. La hauteur fixe de l’exemple peut provoquer un défilement interne ; optimiser l’intégration sur mobile et réaliser un contrôle d’accessibilité avant publication institutionnelle. L’iframe sur le vrai site de la mairie n’est pas encore testée ni autorisée par le service web.

## 9. Modifier le projet plus tard

Exemple : tu modifies un alias dans `sources.json`. Vérifie d’abord que tout fonctionne :

```bash
python -m unittest discover -s tests -v
```

```bash
python collect.py
```

Puis envoie la nouvelle version :

```bash
git status
```

```bash
git add .
```

```bash
git commit -m "Mettre à jour les sources jeunesse"
```

```bash
git push
```

Le workflow est lancé par la nouvelle version. Tu n’as pas à recopier l’iframe sur le site de la mairie.

## 10. Les fichiers à connaître

| Fichier | Sert à… |
|---|---|
| `README.md` | suivre ce guide pas à pas |
| `GUIDE_CODE.md` | lire et comprendre les différentes parties du code Python |
| `decouvrir_agenda.py` | s’entraîner sur les données sans modifier le site |
| `collect.py` | lancer et coordonner la collecte |
| `sources.json` | déclarer les 78 structures, les alias et les sources actives |
| `agenda/outils.py` | lire les sites et les dates, créer les fiches |
| `agenda/sources.py` | une fonction de collecte par source |
| `agenda/traitement.py` | filtrer le périmètre, dédoublonner, relier les lieux |
| `site/index.html` / `style.css` / `app.js` | modifier l’apparence ou les filtres de la page |
| `site/events.js` | données générées automatiquement, ne pas éditer à la main |
| `tests/test_agenda.py` | vérifier les règles |
| `.github/workflows/agenda.yml` | planning automatique et déploiement GitHub |
| `COUVERTURE.md` | état des organismes et des sources, instantané du test indiqué |

## 11. Périmètre et limites de ce prototype

- 71 structures/entités identifiées dans la liste, six équipements publics cités dans les fonctions, plus l'Académie du Climat conservée du prototype : 78 entrées.
- Six sources actives : Paris Data, La Place, CIDJ, Mission Locale, Centre LGBTQI+ et Forum des Images. Les autres partenaires sont recherchés via les alias de Paris Data ou restent à qualifier. Une entrée au registre ne veut pas dire qu’un scraper indépendant existe déjà. Voir `COUVERTURE.md`.
- Offre jeunesse d’environ 12–30 ans (y compris offres tout public), 120 jours à venir. Les catégories et l’appréciation de l’âge sont des règles approximatives ; une validation métier reste nécessaire.
- Le code accepte uniquement les lieux du 1er au 4e arrondissement ayant une localisation vérifiable. Les événements en ligne uniquement et ceux qui ne permettent pas d’établir le lieu sont écartés. Le code postal est demandé à la source ou connu pour un équipement fixe identifié.
- Les dates et les liens vers l’organisateur sont publiés, mais aucune photo, description longue, coordonnée personnelle ou donnée de participant n'est récupérée pour être affichée. Certains événements peuvent être réservés à un public admissible ; vérifier les modalités sur la source.
- Paris Data est sous licence ODbL. Les données sont adaptées/filtrées et la source est attribuée. Vérifier les conditions de réutilisation et les droits des agendas partenaires avant publication officielle ; robots.txt n'est pas une licence de republication. Aucun accord institutionnel n'est présumé.
- Prévoir une supervision, surtout en cas de modification des sites des partenaires. La solution ne comporte pas encore de gestion éditoriale ou de formulaire d'ajout de fiches.

## Dépannage

| Problème | À essayer |
|---|---|
| `python` introuvable | Sélectionner l’interpréteur `.venv` dans VS Code et ouvrir un nouveau terminal. |
| `ZoneInfoNotFoundError` | Exécuter `python -m pip install -r requirements.txt`. |
| Aucun événement affiché | Vérifier les filtres et la date de collecte ; lancer `python collect.py`. |
| `Address already in use` | Remplacer le port 8000 par 8001. |
| Une source est indisponible | Lire le journal du terminal ou de GitHub Actions. Ne pas contourner les interdictions de scraping. |
| Le workflow n’apparaît pas | Vérifier que `.github/workflows/agenda.yml` est bien présent dans le dépôt `main`. |
| Le déploiement échoue | Vérifier Settings → Pages → GitHub Actions, puis relancer le workflow. |
| L’iframe ne s’affiche pas | Vérifier l’URL exacte et solliciter le webmaster pour les autorisations du CMS. |
| Le site semble ancien | Ouvrir la rubrique « Sources et dernière actualisation » et contrôler le dernier workflow GitHub. |

Documentation officielle : [VS Code et Python](https://code.visualstudio.com/docs/python/python-tutorial), [GitHub Pages et configuration](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site), [workflows Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages), [Paris Data](https://opendata.paris.fr/explore/dataset/que-faire-a-paris-/information/).
