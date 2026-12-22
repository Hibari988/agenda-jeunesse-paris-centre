#!/usr/bin/env python3
"""POINT DE DÉPART — collecte de l'agenda jeunesse de Paris Centre.

Dans le terminal de VS Code :
  python collect.py --list-sources       # afficher les sources, sans téléchargement
  python collect.py --check             # vérifier les données déjà disponibles
  python collect.py --source paris-data # essayer une seule source (fichier local)
  python collect.py                     # produire le véritable agenda

Le site GitHub Pages sert uniquement le dossier site/. Il ne lance pas Python.
C'est GitHub Actions qui lance ce fichier à intervalles réguliers.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import sys

from agenda.outils import TZ, datetime_parse
from agenda.sources import ADAPTERS
from agenda.traitement import (
    filtre_geographique,
    merge,
    related_venues,
    verifier_configuration,
)

# Les chemins sont relatifs à ce fichier, pas au dossier de ton ordinateur.
ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / 'sources.json'
PUBLIC_OUTPUT = ROOT / 'site' / 'events.js'


def charger_configuration(path=CONFIG):
    """sources.json = la liste des partenaires et des sites à interroger."""
    cfg = json.loads(Path(path).read_text(encoding='utf-8'))
    verifier_configuration(cfg)
    for source in cfg['sources']:
        if source.get('enabled') and source['kind'] not in ADAPTERS:
            raise ValueError(f"Type de source inconnu : {source['kind']}")
    return cfg


def lire_export(path=PUBLIC_OUTPUT):
    """Lit le fichier de données généré sans avoir besoin d'Internet."""
    texte = Path(path).read_text(encoding='utf-8').strip()
    prefixe = 'window.AGENDA_DATA = '
    if not texte.startswith(prefixe) or not texte.endswith(';'):
        raise ValueError('Le fichier events.js ne ressemble pas à un export agenda.')
    return json.loads(texte[len(prefixe):-1])


def ecrire_export(payload, path):
    """Enregistre les données. Un fichier temporaire protège le dernier export."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporaire = path.with_suffix('.tmp')
    texte = 'window.AGENDA_DATA = ' + json.dumps(
        payload, ensure_ascii=True, separators=(',', ':')
    ) + ';\n'
    temporaire.write_text(texte, encoding='utf-8')
    temporaire.replace(path)


def collecter(cfg, maintenant, source_id=None):
    """Exécute les adaptateurs, traite leurs résultats, produit un dictionnaire."""
    fin = maintenant + dt.timedelta(days=cfg['horizon_days'])
    toutes_les_fiches = []
    etats = []
    sources = [s for s in cfg['sources'] if s.get('enabled')]

    # Pour apprendre, on peut tester UNE source sans toucher au site officiel.
    if source_id:
        sources = [s for s in sources if s['id'] == source_id]
        if not sources:
            raise ValueError(f'Source active introuvable : {source_id}')

    # 1. Appeler une fonction Python différente pour chaque source active.
    for source in sources:
        print(f"\nCollecte : {source['name']}", flush=True)
        fonction = ADAPTERS[source['kind']]
        try:
            fiches = fonction(source, cfg, maintenant, fin)
        except Exception as exc:
            # Paris Data est indispensable. En cas d'échec, ne pas republier.
            # Les autres sources peuvent être temporairement indisponibles :
            # l'interface signale clairement que la collecte est incomplète.
            if source['kind'] == 'paris_api' or source_id:
                raise
            print(f'  Source indisponible : {exc}', file=sys.stderr, flush=True)
            etats.append({**source_etat(source), 'count': 0, 'status': 'indisponible'})
            continue

        # 2. Contrôler le lieu après CHAQUE source, pas seulement dans son scraper.
        bonnes, rejetees = filtre_geographique(fiches, cfg)
        if rejetees:
            print(f'  {len(rejetees)} fiche(s) hors périmètre ou non vérifiable(s) écartée(s).')
        toutes_les_fiches.extend(bonnes)
        etats.append({**source_etat(source), 'count': len(bonnes), 'status': 'ok'})
        print(f'  {len(bonnes)} événement(s) retenu(s).', flush=True)

    # 3. Supprimer les doublons, puis rattacher les activités à leur lieu (ex. QJ).
    evenements = related_venues(merge(toutes_les_fiches), cfg['partners'])
    _, rejetees = filtre_geographique(evenements, cfg)
    if rejetees:
        raise RuntimeError('Le contrôleur final a détecté une fiche hors Paris Centre.')
    if not evenements and not source_id:
        raise RuntimeError('Aucun événement : publication suspendue par précaution.')

    # 4. Restreindre les données du navigateur au nécessaire. Les aliases internes
    # restent dans sources.json, et aucune coordonnée privée n'est copiée.
    partenaires_publics = [
        {'name': p['name'], 'category': p['category']}
        for p in cfg['partners']
    ]
    return {
        'updated_at': maintenant.isoformat(),
        'horizon_days': cfg['horizon_days'],
        'partners': partenaires_publics,
        'sources': etats,
        'events': evenements,
    }


def source_etat(source):
    """Seuls le nom public et le lien de la source sont nécessaires au site."""
    return {'name': source['name'], 'url': source['url']}


def verifier_export(cfg, path=PUBLIC_OUTPUT):
    """Contrôle hors ligne : aucune nouvelle requête, aucune modification."""
    data = lire_export(path)
    events = data.get('events')
    if not isinstance(events, list):
        raise ValueError('Export invalide : liste events manquante.')
    _, rejetees = filtre_geographique(events, cfg)
    if rejetees:
        raise ValueError(f'{len(rejetees)} fiche(s) invalide(s) dans l’export.')
    comptes = {code: 0 for code in sorted(cfg['postal_codes'])}
    for evenement in events:
        comptes[str(evenement['zipcode'])] += 1
    print(f"Export du {data['updated_at']} : {len(events)} événement(s).")
    for code, nombre in comptes.items():
        print(f'  {code} : {nombre}')
    print('Contrôle géographique : OK (aucun événement hors Paris Centre).')
    return data


def main():
    """Les options permettent de lancer uniquement ce dont on a besoin."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--out', type=Path, help='Fichier de sortie personnalisé.')
    choix = parser.add_mutually_exclusive_group()
    choix.add_argument('--list-sources', action='store_true', help='Afficher les sources.')
    choix.add_argument('--check', action='store_true', help='Vérifier le dernier export.')
    choix.add_argument('--source', help='Tester une seule source active, hors site public.')
    parser.add_argument('--now', help='Date ISO pour tests seulement, pas en production.')
    args = parser.parse_args()

    cfg = charger_configuration(args.config)
    if args.list_sources:
        print(f"{len(cfg['partners'])} partenaires au registre.")
        for source in cfg['sources']:
            print(f"  {source['id']:16} {'active' if source.get('enabled') else 'inactive'} — {source['name']}")
        return
    if args.check:
        verifier_export(cfg, args.out or PUBLIC_OUTPUT)
        return

    instant = datetime_parse(args.now) if args.now else dt.datetime.now(TZ)
    if instant is None:
        parser.error('Date invalide pour --now.')
    if args.source:
        # Les essais ne peuvent pas écraser le fichier de production par accident.
        sortie = args.out or ROOT / 'local' / f'essai_{args.source}.js'
        if Path(sortie).resolve() == PUBLIC_OUTPUT.resolve():
            parser.error('Un test de source unique ne peut pas écraser le site public.')
    else:
        sortie = args.out or PUBLIC_OUTPUT

    data = collecter(cfg, instant, args.source)
    ecrire_export(data, sortie)
    print(f"\n{len(data['events'])} événement(s) unique(s) → {sortie}", flush=True)


if __name__ == '__main__':
    # Python renvoie un code non nul à GitHub Actions en cas d'erreur.
    # Ainsi, le dernier site publié n'est pas remplacé par un export incomplet
    # lorsque la source obligatoire ou le contrôle final échoue.
    try:
        main()
    except Exception as erreur:
        print(f'ERREUR — aucune publication : {erreur}', file=sys.stderr)
        sys.exit(1)
