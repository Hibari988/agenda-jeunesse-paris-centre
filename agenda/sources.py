"""Les adaptateurs : une fonction par site web.

Chaque fonction reçoit la configuration, la date actuelle et l’horizon,
et renvoie une liste de fiches ayant toutes le même format.
Ordre conseillé : API officielle, flux structuré, puis scraping HTML.
"""
import datetime as dt
import json
import re
import time
from urllib.parse import urlencode, urljoin, urlsplit

from .outils import (
    TZ, Tree, allowed, base_event, byclass, category, clean, contents,
    datetime_parse, day_interval, dmy, eligible, fetch, first, intervals,
    jsonld_events, norm, parse_french_date, parse_page, safe_url, select_partner,
)

def paris_api(source, cfg, now, until):
    """Source principale : interroge Paris Data par pages de 100 résultats. Le filtre géographique et le filtre partenaire sont appliqués avant de créer les fiches."""
    # Sélectionner uniquement les colonnes utiles. Pas de coordonnées personnelles.
    fields = 'id,title,url,date_start,date_end,occurrences,address_name,address_street,address_zipcode,audience,price_type,qfap_tags,universe_tags,contact_organisation_name'
    # Le filtre ODSQL utilise exclusivement les codes postaux de sources.json.
    allowed_zip = ', '.join((json.dumps(x) for x in cfg['postal_codes']))
    where = f'address_zipcode in ({allowed_zip}) AND date_end >= "{now.date()}" AND date_start <= "{until.date() + dt.timedelta(days=1)}"'
    out = []
    # La réponse est paginée : offset indique combien de lignes ont été lues.
    offset = 0
    limit = 100
    while True:
        q = urlencode({'where': where, 'select': fields, 'order_by': 'id asc', 'offset': offset, 'limit': limit})
        data = json.loads(fetch(source['url'] + '?' + q))
        if not isinstance(data.get('results'), list):
            raise RuntimeError('Réponse API inattendue')
        rows = data['results']
        if not rows and offset < data.get('total_count', 0):
            raise RuntimeError('Pagination interrompue')
        # On ne garde que les partenaires identifiés et les publics appropriés.
        for r in rows:
            partner = select_partner(r, cfg['partners'])
            if not partner or not eligible(r.get('audience')):
                continue
            if re.search('\\b(seniors?|retraites?|tout-petits?)\\b', norm(r.get('title'))) and 'intergeneration' not in norm(r.get('title')):
                continue
            price = norm(r.get('price_type'))
            price = 'Gratuit' if price == 'gratuit' else 'Payant' if price == 'payant' else 'Tarif à vérifier'
            cat = category(clean(r.get('qfap_tags')) + ' ' + clean(r.get('universe_tags')), clean(r.get('title')))
            e = base_event(r.get('title'), partner, r.get('address_name'), r.get('address_zipcode'), source, r.get('url'), intervals(r, now, until), cat, price, r.get('audience'))
            if e:
                out.append(e)
        offset += len(rows)
        if offset >= data.get('total_count', 0):
            break
        if offset > 5000:
            raise RuntimeError('Limite de pagination atteinte')
        time.sleep(0.15)
    return out


def la_place_html(source, cfg, now, until):
    """Source La Place : extrait titre, lien, lieu et date depuis les cartes de l’agenda officiel. Exclut les dates ambiguës et les événements hors les murs."""
    if not allowed(source['url']):
        raise RuntimeError('robots.txt non accessible ou collecte non autorisée')
    tree = Tree()
    tree.feed(fetch(source['url']))
    # Les classes CSS sont propres à ce site : si la page change, adapter ici.
    cards = list(tree.root.find(lambda n: n.has('date-agenda')))
    if not cards:
        raise RuntimeError('Structure HTML modifiée : aucune fiche trouvée')
    out = []
    ambiguous = 0
    for card in cards:
        header = next(card.find(lambda n: n.tag == 'h3'), None)
        date = next(card.find(lambda n: n.has('kl-date')), None)
        detail = next(card.find(lambda n: n.has('kl-listing-item')), None)
        link = next(header.find(lambda n: n.tag == 'a'), None) if header else None
        if not all((header, date, detail, link)):
            continue
        venue = next(detail.find(lambda n: n.tag == 'p'), None)
        # La salle de La Place est dans le 1er ; écarter les activités hors les murs.
        if not venue or not norm(venue.text()).startswith('la place'):
            continue
        date_actual = parse_french_date(date.text())
        if not date_actual:
            ambiguous += 1
            continue
        a = dt.datetime.combine(date_actual, dt.time.min, TZ)
        b = a + dt.timedelta(days=1) - dt.timedelta(seconds=1)
        if b < now or a > until:
            continue
        url = safe_url(urljoin(source['url'], link.attrs.get('href', '')))
        if urlsplit(url).hostname != urlsplit(source['url']).hostname:
            continue
        e = base_event(header.text(), source['partner'], venue.text(), '75001', source, url, [{'start': a.isoformat(), 'end': b.isoformat(), 'all_day': True}], category('Culture', header.text()), 'Tarif à vérifier', notes='Horaires et conditions sur le site organisateur.')
        if e:
            out.append(e)
    print(f'  La Place : {len(cards)} fiches, {ambiguous} dates ambiguës ignorées', flush=True)
    return out


def cidj_agenda(source, cfg, now, until):
    """Source CIDJ : parcourt le listing puis vérifie la date et le code postal dans les fiches détaillées. Aucun événement hors Paris Centre ou sans localisation vérifiable n’est retenu."""
    listings = []
    seen = set()
    out = []
    total_cards = 0
    detail_schemas = 0
    # Première étape CIDJ : trouver les liens des fiches parisiennes à venir.
    for n in range(6):
        url = source['url'] + ('?page=' + str(n) if n else '')
        root = parse_page(url)
        cards = list(root.find(lambda x: x.has('item-post-card')))
        if not cards:
            if n == 0:
                raise RuntimeError('Structure du listing CIDJ modifiée')
            break
        unseen = 0
        total_cards += len(cards)
        for c in cards:
            name = byclass(c, 'title-post-card')
            a = first(name, lambda x: x.tag == 'a') if name else None
            b = dmy(contents(byclass(c, 'date-fin-item')))
            start = dmy(contents(byclass(c, 'date-debut-item')))
            if not a:
                continue
            href = safe_url(urljoin(url, a.attrs.get('href', '')))
            if not href or urlsplit(href).hostname != urlsplit(source['url']).hostname or href in seen:
                continue
            seen.add(href)
            unseen += 1
            if not start or not b or b < now.date() or (start > until.date()):
                continue
            if 'paris (75)' not in norm(contents(byclass(c, 'adress-item-post-card'))):
                continue
            listings.append(href)
        if unseen == 0:
            break
        time.sleep(0.25)
    # Deuxième étape : le code postal de la fiche détaillée est déterminant.
    for href in listings[:35]:
        root = parse_page(href)
        time.sleep(0.25)
        for e in jsonld_events(root):
            detail_schemas += 1
            if 'Cancelled' in str(e.get('eventStatus')) or 'Postponed' in str(e.get('eventStatus')):
                continue
            if 'OnlineEventAttendanceMode' in str(e.get('eventAttendanceMode')):
                continue
            loc = e.get('location') or {}
            addr = loc.get('address') or {} if isinstance(loc, dict) else {}
            if not isinstance(addr, dict) or str(addr.get('postalCode')) not in cfg['postal_codes'] or (not isinstance(loc, dict)):
                continue
            a, b = (datetime_parse(e.get('startDate')), datetime_parse(e.get('endDate')))
            if not a or not b or b < a or (b < now) or (a > until):
                continue
            price = 'Gratuit' if e.get('isAccessibleForFree') is True else 'Tarif à vérifier'
            rec = base_event(e.get('name'), source['partner'], loc.get('name') or 'Paris Centre', addr.get('postalCode'), source, href, [{'start': a.isoformat(), 'end': b.isoformat(), 'all_day': False}], category('orientation', clean(e.get('name'))), price, 'Public et inscription à vérifier')
            if rec:
                out.append(rec)
    if listings and (not detail_schemas):
        raise RuntimeError('Aucune fiche détaillée structurée CIDJ reconnue')
    print(f'  CIDJ : {total_cards} cartes examinées, {len(listings)} fiches parisiennes à vérifier', flush=True)
    return out


def mission_html(source, cfg, now, until):
    """Source Mission Locale : lit les colonnes du tableau public ; ne reprend ni les noms de pilotes ni les événements sans lieu local identifié."""
    root = parse_page(source['url'])
    tbody = first(root, lambda x: x.tag == 'tbody')
    rows = list(tbody.find(lambda x: x.tag == 'tr')) if tbody else []
    if not tbody:
        raise RuntimeError('Tableau Mission Locale absent')
    out = []
    # Les quatre premières colonnes donnent titre, type, lieu, date.
    for row in rows:
        cells = list(row.find(lambda x: x.tag == 'td'))
        if len(cells) < 4:
            continue
        a = first(cells[0], lambda x: x.tag == 'a')
        title = contents(a)
        place = contents(cells[2])
        zipcode = next((z for z in cfg['postal_codes'] if z in place), None)
        if not zipcode and 'quartier jeune' in norm(place):
            zipcode = '75001'
        if not a or not zipcode:
            continue
        m = re.fullmatch('Le (\\d{2}\\.\\d{2}\\.\\d{4}) (\\d{2}:\\d{2}) - (\\d{2}:\\d{2})', contents(cells[3]))
        if not m:
            continue
        try:
            start = dt.datetime.strptime(m[1] + ' ' + m[2], '%d.%m.%Y %H:%M').replace(tzinfo=TZ)
            end = dt.datetime.strptime(m[1] + ' ' + m[3], '%d.%m.%Y %H:%M').replace(tzinfo=TZ)
        except ValueError:
            continue
        if end < now or start > until or end < start:
            continue
        href = safe_url(urljoin(source['url'], a.attrs.get('href', '')))
        if not href or urlsplit(href).hostname != urlsplit(source['url']).hostname:
            continue
        e = base_event(title, source['partner'], place, zipcode, source, href, [{'start': start.isoformat(), 'end': end.isoformat(), 'all_day': False}], 'Emploi & études', 'Tarif à vérifier', 'Public et conditions d’inscription à vérifier auprès de la Mission Locale')
        if e:
            out.append(e)
    return out


def lgbt_html(source, cfg, now, until):
    """Source Centre LGBTQI+ : limite la collecte aux événements publics étiquetés Jeunesse et Au Centre."""
    root = parse_page(source['url'])
    cards = list(root.find(lambda x: x.has('event-card')))
    if not cards and (not first(root, lambda x: x.has('empty-state-agenda'))):
        raise RuntimeError('Agenda LGBTQI non reconnu')
    out = []
    for c in cards:
        tags = {k: [norm(x.text()) for x in c.find(lambda a: a.attrs.get('fs-cmsfilter-field') == k)] for k in ('theme', 'lieu', 'name')}
        # Événement jeunesse explicite + lieu physique, pas les événements hors les murs.
        if 'jeunesse' not in tags['theme'] or 'au centre' not in tags['lieu']:
            continue
        a = dmy(contents(byclass(c, 'dateclass')))
        title = contents(first(c, lambda x: x.attrs.get('fs-cmsfilter-field') == 'name'))
        if not a or not now.date() <= a <= until.date():
            continue
        href = safe_url(urljoin(source['url'], c.attrs.get('href', '')))
        if not href or urlsplit(href).hostname != urlsplit(source['url']).hostname:
            continue
        price = 'Gratuit' if 'entree gratuite' in norm(c.text()) else 'Payant' if 'entree payante' in norm(c.text()) else 'Tarif à vérifier'
        item = base_event(title, source['partner'], 'Centre LGBTQI+ de Paris et d’Île-de-France', '75003', source, href, [day_interval(a)], 'Santé & solidarité', price, 'Jeunesse — conditions à vérifier')
        if item:
            out.append(item)
    return out


def forum_html(source, cfg, now, until):
    """Source Forum des Images : retient les activités jeunesse et ateliers appropriés, non la programmation de cinéma entière. Exclut notamment les cycles tout-petits."""
    root = parse_page(source['url'])
    days = list(root.find(lambda x: x.has('agenda-grid-day-content')))
    if not days:
        raise RuntimeError('Calendrier Forum des Images non reconnu')
    out = []
    # Le jour est porté par le bloc HTML (ex. day_2027-01-06).
    for day in days:
        marker = first(day, lambda x: str(x.attrs.get('id', '')).startswith('day_'))
        if not marker:
            continue
        try:
            a = dt.date.fromisoformat(marker.attrs['id'][4:])
        except ValueError:
            continue
        if not now.date() <= a <= until.date():
            continue
        for c in day.find(lambda x: x.has('session-calendar-teaser-item')):
            h = first(c, lambda x: x.tag == 'h3')
            link = first(h, lambda x: x.tag == 'a') if h else None
            if not link:
                continue
            title = contents(link)
            age = contents(byclass(c, 'age-classification'))
            cycle = contents(byclass(c, 'cycle-name'))
            kind = contents(byclass(c, 'field-type-session'))
            minage = re.search('a partir de (\\d+) ans', norm(age))
            target = bool(minage and 12 <= int(minage[1]) <= 30)
            if re.search('\\b(tout[- ]petits?|cinekids|petite enfance)\\b', norm(cycle)) and (not target):
                continue
            if not target and (not re.search('\\b(tumo|ados?|jeunes?|atelier|jeux video|creation numerique)\\b', norm(' '.join([cycle, kind])))) and (not re.search('\\b(tumo|atelier|jeux video|creation numerique)\\b', norm(title))):
                continue
            href = safe_url(urljoin(source['url'], link.attrs.get('href', '')))
            if not href or urlsplit(href).hostname != urlsplit(source['url']).hostname:
                continue
            dates = [day_interval(a)]
            item = base_event(title, source['partner'], 'Forum des Images', '75001', source, href, dates, 'Culture', 'Tarif à vérifier', age or 'Public à vérifier', notes='Voir la fiche pour les horaires de la séance.')
            if item:
                out.append(item)
    return out


# Ce dictionnaire relie le champ "kind" de sources.json à la bonne fonction.
ADAPTERS = {
    "paris_api": paris_api,
    "la_place_html": la_place_html,
    "cidj_agenda": cidj_agenda,
    "mission_html": mission_html,
    "lgbt_html": lgbt_html,
    "forum_html": forum_html,
}
