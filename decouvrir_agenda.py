"""Mini-cours : apprendre à lire les données du projet, sans réseau.

Exécuter le fichier dans VS Code ou taper : python decouvrir_agenda.py
Les marqueurs # %% séparent quatre petites étapes. Avec l'extension Jupyter
facultative de VS Code, on peut aussi les lancer une par une (Run Cell).
Ce fichier ne scrape rien et ne modifie aucun fichier.
"""

# %% 1. Charger la configuration JSON et découvrir Python.
from collections import Counter
from collect import charger_configuration, lire_export

config = charger_configuration()
print('\n1 — LA CONFIGURATION')
print('Les codes postaux autorisés :', config['postal_codes'])
print('Nombre de partenaires :', len(config['partners']))
print('Nombre de jours à venir :', config['horizon_days'])
# config est un dictionnaire : on accède à une valeur avec son nom entre crochets.

# %% 2. Lire l'export de démonstration (déjà présent dans le dossier).
donnees = lire_export()
evenements = donnees['events']
print('\n2 — UNE FICHE ÉVÉNEMENT')
if evenements:
    premier = evenements[0]
    print('Titre :', premier['title'])
    print('Lieu :', premier['place'])
    print('Adresse postale :', premier['zipcode'])
    print('Lien officiel :', premier['url'])
# evenements est une liste de dictionnaires. [0] désigne le premier élément.

# %% 3. Faire un filtre simple soi-même.
print('\n3 — LES ÉVÉNEMENTS À QJ')
qj = [e for e in evenements if e['partner'] == 'Quartier Jeunes'
      or 'Quartier Jeunes' in e.get('related_partners', [])]
for fiche in qj[:5]:
    print('-', fiche['title'])
print('Total dans le filtre QJ :', len(qj))
# La condition « if » décide quelles fiches garder ; la boucle for les affiche.

# %% 4. Compter les événements arrondissement par arrondissement.
print('\n4 — LE PÉRIMÈTRE PARIS CENTRE')
par_arrondissement = Counter(e['zipcode'] for e in evenements)
for code in config['postal_codes']:
    print(code, ':', par_arrondissement[code], 'événement(s)')
assert set(par_arrondissement).issubset(set(config['postal_codes']))
print('Aucun événement hors Paris Centre dans le fichier de démonstration.')
