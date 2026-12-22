# Comprendre le code à ton rythme

**Aucun fichier à modifier pour démarrer.** Lis d’abord `README.md`, qui contient les commandes de démarrage et le déploiement. Ce guide sert à comprendre ce qui se passe.

## 1 — Une liste de partenaires ressemble à ceci

Dans `sources.json`, le JSON est une configuration : le programme lit les valeurs entre guillemets. Voici un extrait simplifié, pas un bloc à recopier dans le fichier existant :

```json
{
  "horizon_days": 120,
  "postal_codes": ["75001", "75002", "75003", "75004"],
  "partners": [
    {
      "name": "Quartier Jeunes",
      "aliases": ["quartier jeunes", "quartier jeune"]
    }
  ]
}
```

- `horizon_days` : nombre de jours à venir à collecter (entre 1 et 365).
- `postal_codes` : le filtre géographique, impérativement dans Paris Centre.
- `name` : nom public utilisé dans l’agenda.
- `aliases` : variantes auxquelles les données peuvent faire référence.
- `sources` : liste des lieux de collecte (API ou agenda public).

**Essai sans risque :** affiche la configuration existante sans la modifier.

```bash
python collect.py --list-sources
```

Pour ajouter un alias, modifie uniquement le tableau `aliases` de l'organisme concerné. N'ajoute ni contacts privés ni acronymes trop larges. Un alias ne crée pas un nouveau scraper : il permet au flux Paris Data d’identifier la structure lorsqu’elle y publie.

## 2 — Lancer un fichier Python

Exécute le fichier pédagogique qui se lit comme un petit exercice :

```bash
python decouvrir_agenda.py
```

Les quatre blocs commencent par `# %%`. Si tu installes facultativement l'extension Jupyter de VS Code, tu peux cliquer sur **Run Cell** pour les exécuter dans l'ordre. Sinon, lance simplement le fichier. Les commentaires commençant par `#` ne sont pas exécutés.

Le premier bloc fait appel à une fonction déjà définie dans le projet :

```python
from collect import charger_configuration

config = charger_configuration()
print(config["postal_codes"])
```

`import` rend disponible une fonction d’un autre fichier. `print` affiche quelque chose dans le terminal. `config` est un dictionnaire qui associe des clés à des valeurs.

## 3 — À quoi ressemble une fiche événement ?

Exemple explicatif fictif, jamais injecté dans l'agenda :

```python
exemple = {
    "title": "Atelier de démonstration",
    "partner": "Quartier Jeunes",
    "place": "Quartier Jeunes",
    "zipcode": "75001",
    "category": "Ateliers & loisirs",
    "price": "Gratuit"
}

print(exemple["title"])
```

Tous les collecteurs préparent des fiches de même forme. Chaque fiche réelle comprend également un lien d'origine et une ou plusieurs dates. C'est pour cela qu’une seule page web peut afficher toutes les sources sans changer sa structure.

## 4 — Ce que fait `collect.py`

C’est le fichier à lancer. Ouvre-le dans VS Code : les commentaires numérotés suivent les quatre étapes du programme.

1. Lire `sources.json` et appeler le bon collecteur.
2. Contrôler le lieu et la présence du partenaire.
3. Dédoublonner les fiches et rattacher le lieu d’accueil (par exemple QJ).
4. Générer `site/events.js` pour l’interface web.

Tu peux tester une seule source (aucune modification de l'agenda public) :

```bash
python collect.py --source paris-data
```

Puis toutes les sources à la fois :

```bash
python collect.py
```

## 5 — Ce que fait un contrôleur géographique

La sécurité du périmètre se trouve dans `agenda/traitement.py`. Voici l'idée centrale, sous une forme très simplifiée :

```python
PARIS_CENTRE = {"75001", "75002", "75003", "75004"}

code_postal = "75018"
if code_postal in PARIS_CENTRE:
    print("On garde l'événement")
else:
    print("On le refuse")
```

Le vrai contrôleur exige également un lieu identifié, écarte les lieux indiqués comme exclusivement en ligne et vérifie que le partenaire est au registre. Les tests simulent notamment un mauvais code postal.

Exécute le contrôle sur l’export réel :

```bash
python collect.py --check
```

## 6 — Ce que fait un scraper

Le module `agenda/sources.py` comporte une fonction par source. Une API renvoie du JSON déjà structuré, contrairement à un site HTML qui doit être analysé. Chaque scraper vérifie d'abord robots.txt pour les sources HTML et recherche les parties utiles : titre, date, lien et lieu. Il s'arrête en cas de structure inconnue ou ignore les fiches ambiguës.

Exemple de la logique (sans contacter de site) :

```python
def dire_bonjour(nom):
    return "Bonjour " + nom

print(dire_bonjour("Paris Centre"))
```

Une fonction reçoit des paramètres et renvoie (`return`) un résultat. Les fonctions de collecte ont quatre paramètres : `source`, `cfg`, `now` et `until`. Elles renvoient une liste de fiches normalisées. Tout le reste de l'application utilise cette liste.

### Les six fonctions de collecte actives

| Fonction | Site | Méthode |
|---|---|---|
| `paris_api` | Paris Data | API officielle, codes postaux et aliases |
| `la_place_html` | La Place | Cartes de l'agenda, lieu et date explicites |
| `cidj_agenda` | CIDJ | Listing, puis dates/lieux JSON-LD des détails |
| `mission_html` | Mission Locale | Tableau public, lieux de Paris Centre |
| `lgbt_html` | Centre LGBTQI+ | Événements jeunesse au Centre |
| `forum_html` | Forum des Images | Calendrier et programmation adaptée |

Pour les adapter à une nouvelle structure, ne change pas les classes CSS à l'aveugle. Identifie d'abord un flux API/RSS/ICS ou des données structurées. Si un scraper HTML est nécessaire, respecte les conditions du site, crée une nouvelle fonction qui renvoie les fiches avec `base_event`, enregistre-la dans le dictionnaire `ADAPTERS`, puis déclare la source dans `sources.json`. Le filtre géographique final s'applique à toutes les sources, y compris les futures.

## 7 — Ce que fait le site

Le Python enregistre un objet de données dans `site/events.js`. Le navigateur charge ensuite :

- `index.html` : la structure de la page (titre, filtres, cartes d'événements) ;
- `style.css` : couleurs, tailles et mise en page mobile/ordinateur ;
- `app.js` : lit les données, supprime les événements passés de la vue et applique les filtres.

Ce sont les seuls fichiers servis par GitHub Pages. Aucun serveur Python en continu n’est nécessaire.

## 8 — Ce que fait le planning GitHub

Dans `.github/workflows/agenda.yml`, la ligne :

```yaml
- cron: '17 6 * * 1,3,5'
```

signifie : minute 17, heure 6, n'importe quel jour du mois, n'importe quel mois, lundi (1), mercredi (3) et vendredi (5), en UTC. GitHub exécute les commandes de la rubrique `steps`, puis déploie le dossier `site/` si le test final réussit.

On peut lancer manuellement **Actions → Run workflow** à n'importe quelle heure. GitHub peut retarder le lancement planifié ou désactiver une tâche après 60 jours sans activité sur un dépôt public : contrôler régulièrement l’état.
