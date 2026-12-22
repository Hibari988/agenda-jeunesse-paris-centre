"""Filtrage final, dédoublonnage et rattachement au lieu d’accueil."""
import re
from .outils import norm, select_partner


def merge(events):
    """Dédoublonne les fiches par lien ou par titre, partenaire et jour. Conserve les dates répétées d’une même fiche ; les informations de Paris Data sont prioritaires."""
    result = []

    def title(e):
        return re.sub('[^a-z0-9]+', ' ', norm(e['title'])).strip()

    def days(e):
        return {d['start'][:10] for d in e['dates']}
    for e in events:
        existing = next((x for x in result if x['url'] == e['url'] or (x['partner'] == e['partner'] and title(x) == title(e) and days(x) & days(e))), None)
        if existing:
            if e['url'] == existing['url'] and e['source_id'] == existing['source_id']:
                merged = {(d['start'], d['end']): d for d in existing['dates'] + e['dates']}
                existing['dates'] = sorted(merged.values(), key=lambda d: d['start'])
            if e['url'] != existing['url'] and e['source_id'] != existing['source_id']:
                existing['additional_url'] = e['url']
                existing['additional_source'] = e['source']
            continue
        result.append(e)
    return sorted(result, key=lambda x: (x['dates'][0]['start'], x['title']))


def related_venues(events, partners):
    """Associe aussi le lieu d’accueil reconnu au filtre de l’événement. Un atelier CIDJ organisé à QJ apparaît sous les deux filtres, sans être dupliqué."""
    for e in events:
        venue = select_partner({'address_name': e['place']}, partners)
        e['related_partners'] = [venue] if venue and venue != e['partner'] else []
    return events


# Périmètre imposé par le projet. Même une erreur dans sources.json ou dans un
# scraper ne doit pas faire apparaître un événement situé hors de Paris Centre.
PARIS_CENTRE = frozenset({'75001', '75002', '75003', '75004'})


def verifier_configuration(cfg):
    """Refuse une configuration géographique hors périmètre et les sources inconnues."""
    codes = set(cfg.get('postal_codes', []))
    if not codes or not codes.issubset(PARIS_CENTRE):
        raise ValueError('Les codes postaux doivent être compris entre 75001 et 75004.')
    horizon = cfg.get('horizon_days')
    if not isinstance(horizon, int) or not 1 <= horizon <= 365:
        raise ValueError('horizon_days doit être un nombre entier entre 1 et 365.')
    names = [p['name'] for p in cfg['partners']]
    if len(set(names)) != len(names):
        raise ValueError('Deux partenaires portent le même nom dans sources.json.')
    ids = [s['id'] for s in cfg['sources']]
    if len(set(ids)) != len(ids):
        raise ValueError('Deux sources portent le même id dans sources.json.')
    if not any(s.get('enabled') for s in cfg['sources']):
        raise ValueError('Aucune source active dans sources.json.')
    for source in cfg['sources']:
        if source.get('partner') and source['partner'] not in names:
            raise ValueError(f"Partenaire inconnu : {source['partner']}")


def filtre_geographique(events, cfg):
    """Dernier filet de sécurité : conserve uniquement le lieu physique vérifié."""
    codes = set(cfg['postal_codes']) & PARIS_CENTRE
    partenaires = {p['name'] for p in cfg['partners']}
    acceptes = []
    refuses = []
    for event in events:
        place = norm(event.get('place'))
        # Un code postal seul ne suffit pas lorsqu’une fiche annonce du distanciel.
        lieu_en_ligne = (
            place in {'en ligne', 'online', 'a distance', 'distanciel', 'internet'}
            or place.startswith(('en ligne ', 'visioconference', 'webinaire en ligne'))
        )
        if (
            str(event.get('zipcode', '')) in codes
            and event.get('partner') in partenaires
            and place
            and not lieu_en_ligne
        ):
            acceptes.append(event)
        else:
            refuses.append(event)
    return acceptes, refuses
