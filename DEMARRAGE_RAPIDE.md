# Démarrage rapide — agenda jeunesse Paris Centre

## Sur ton ordinateur, dans le terminal VS Code

**1.** Décompresse l’archive, puis ouvre le dossier `agenda-jeunesse-paris-centre` avec VS Code. Installe l’extension Python (Microsoft). Il faut Python 3.11+ et Git.

**2.** Crée un environnement Python (une seule fois) :

Windows :

```powershell
py -m venv .venv
```

Mac ou Linux :

```bash
python3 -m venv .venv
```

Dans VS Code : **Python: Select Interpreter** → `.venv` ; ouvre un nouveau terminal. Si `python` ne fonctionne pas, voir le dépannage dans `README.md`.

**3.** Installe la dépendance de fuseau horaire :

```bash
python -m pip install -r requirements.txt
```

**4.** Apprends à lire le fichier de données (ça ne modifie rien) :

```bash
python decouvrir_agenda.py
```

**5.** Vérifie et actualise l’agenda :

```bash
python -m unittest discover -s tests -v
```

```bash
python collect.py
```

```bash
python collect.py --check
```

**6.** Lance le site local :

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Ouvre **http://127.0.0.1:8000** dans ton navigateur. `Ctrl+C` arrête le serveur.

## Mise en ligne sur GitHub (une fois)

Crée un dépôt GitHub vide et public, nommé `agenda-jeunesse-paris-centre`. Puis suis les mini-blocs du chapitre 6 de `README.md` pour envoyer les fichiers du dossier (dont `.github/workflows/agenda.yml`). Ne publie pas ton fichier de contacts Excel.

Sur GitHub : **Settings → Pages → GitHub Actions**, puis **Actions → Actualiser et publier l’agenda → Run workflow**. L’adresse de GitHub Pages apparaît ensuite dans Settings → Pages.

La collecte se relance automatiquement lundi, mercredi et vendredi. Le code `IFRAME_MAIRIE.html` contient le bloc à transférer au webmaster avec l’adresse HTTPS réelle. Le CMS de la mairie doit accepter le domaine et l’iframe. Attention : les workflows programmés des dépôts publics peuvent être désactivés après 60 jours sans activité du dépôt ; vérifier régulièrement le workflow.

**Pour aller plus loin :** `GUIDE_CODE.md` explique les petits exercices Python, `COUVERTURE.md` recense les partenaires et leurs sources. Les 78 partenaires sont configurés, six sources actives ont été testées. La collecte est strictement limitée à 75001, 75002, 75003 et 75004.
