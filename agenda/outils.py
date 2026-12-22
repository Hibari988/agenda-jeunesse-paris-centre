"""Petits outils réutilisés par tous les collecteurs.

À lire après collect.py : ces fonctions résolvent les détails techniques.
"""
import datetime as dt
import html
import json
import re
import unicodedata
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

# Fuseau horaire de référence, y compris les changements d’heure.
TZ = ZoneInfo('Europe/Paris')
AGENT = 'AgendaJeunesseParisCentre/0.3 (prototype; collecte de donnees publiques)'
MONTHS = {'janvier': 1, 'janv': 1, 'fevrier': 2, 'fevr': 2, 'fev': 2, 'mars': 3, 'avril': 4, 'avr': 4, 'mai': 5, 'juin': 6, 'juillet': 7, 'juil': 7, 'aout': 8, 'septembre': 9, 'sept': 9, 'sep': 9, 'octobre': 10, 'oct': 10, 'novembre': 11, 'nov': 11, 'decembre': 12, 'dec': 12}


class Node:
    """Représente un élément HTML : une balise, ses attributs et ses enfants. Le scraper peut ainsi lire une carte événement sans navigateur."""

    def __init__(self, tag='', attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []

    def text(self):
        return ' '.join((x.text() if isinstance(x, Node) else x for x in self.children))

    def has(self, name):
        return name in self.attrs.get('class', '').split()

    def find(self, pred):
        for ch in self.children:
            if isinstance(ch, Node):
                if pred(ch):
                    yield ch
                yield from ch.find(pred)


class Tree(HTMLParser):
    """Transforme le HTML téléchargé en arbre de balises. La bibliothèque HTMLParser est incluse dans Python."""
    void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs)
        self.stack[-1].children.append(n)
        if tag not in self.void:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                self.stack = self.stack[:i]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def clean(x):
    """Nettoie espaces, entités HTML et caractères invisibles avant affichage."""
    return ' '.join(html.unescape(str(x or '')).replace('\ufeff', '').split())


def norm(x):
    """Normalise le texte pour comparer les noms sans tenir compte des majuscules ni des accents."""
    return ''.join((c for c in unicodedata.normalize('NFKD', clean(x).casefold()) if not unicodedata.combining(c)))


def safe_url(x):
    """Accepte uniquement des liens HTTP(S) et retire le fragment. Empêche notamment de publier un lien javascript:."""
    u = urlsplit(str(x or ''))
    if u.scheme not in ('http', 'https') or not u.hostname:
        return ''
    return urlunsplit((u.scheme, u.netloc, u.path.rstrip('/') or '/', u.query, ''))


def datetime_parse(s):
    """Lit une date ISO et la convertit en heure de Paris, en conservant le fuseau été/hiver."""
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d.replace(tzinfo=TZ) if d.tzinfo is None else d.astimezone(TZ)
    except (ValueError, TypeError):
        return None


def intervals(rec, now, until):
    """Extrait les séances et élimine les séances terminées ou trop éloignées. Ne crée pas de séances imaginaires."""
    items = []
    raw = rec.get('occurrences') or ''
    if isinstance(raw, str):
        for pair in raw.split(';'):
            if '_' not in pair:
                continue
            a, b = map(datetime_parse, pair.split('_', 1))
            if not a or not b:
                continue
            if b < a and a.date() == b.date():
                b += dt.timedelta(days=1)
            if b >= a and b >= now and (a <= until):
                items.append((a, b))
    if raw and (not items):
        return []
    if not raw:
        a, b = (datetime_parse(rec.get('date_start')), datetime_parse(rec.get('date_end')))
        if a and b and (b >= a) and (b >= now) and (a <= until):
            items = [(a, b)]
    return [{'start': a.isoformat(), 'end': b.isoformat(), 'all_day': False} for a, b in sorted(set(items))]


def category(tags, title=''):
    """Attribue une thématique depuis les mots-clés du titre et des catégories de la source. C’est une heuristique, pas une décision éditoriale."""
    s = norm(tags + ' ' + title)
    rules = [('Emploi & études', '\\b(emploi|orientation|formation|recrutement|cv|metiers|etudes|alternance|stage professionnel)\\b'), ('Santé & solidarité', '\\b(sante|solidarite|precarite|bien-etre|handicap|benevolat|droits)\\b'), ('Écologie', '\\b(climat|ecologie|environnement|biodiversite|recyclage|climopoly)\\b'), ('Sport', '\\b(sport|esport|e-sport|yoga|fitness|gym|running|foot|basket|natation)\\b'), ('Culture', '\\b(concert|danse|art|arts|exposition|cinema|spectacle|theatre|musique|hip-hop|festival|photo|film|cabaret)\\b'), ('Ateliers & loisirs', '\\b(atelier|loisirs|jeu|jeux|cuisine|ecriture|stage)\\b')]
    return next((name for name, pattern in rules if re.search(pattern, s)), 'Autres sorties')


def fetch(url, limit=8000000):
    """Télécharge un document avec délai maximal, taille plafonnée et nom du collecteur. N’utilise aucun compte privé."""
    with urlopen(Request(url, headers={'User-Agent': AGENT, 'Accept': 'application/json,text/html,text/plain;q=0.9,*/*;q=0.1'}), timeout=30) as resp:
        data = resp.read(limit + 1)
        if len(data) > limit:
            raise RuntimeError('Réponse trop volumineuse')
        return data.decode(resp.headers.get_content_charset() or 'utf-8', errors='replace')


@lru_cache(maxsize=64)
def robot_rules(robot):
    """Lit robots.txt une seule fois par site pendant le lancement grâce au cache."""
    p = RobotFileParser()
    p.set_url(robot)
    p.parse(fetch(robot, 500000).splitlines())
    return p


def allowed(url):
    """Vérifie robots.txt. Si le fichier est inaccessible, le collecteur s’abstient ; ce contrôle n’est pas une autorisation de republier."""
    base = urlsplit(url)
    robot = urlunsplit((base.scheme, base.netloc, '/robots.txt', '', ''))
    try:
        return robot_rules(robot).can_fetch(AGENT, url)
    except Exception:
        return False


def words(x):
    """Normalise aussi la ponctuation afin de comparer les noms institutionnels."""
    return re.sub('[^a-z0-9]+', ' ', norm(x)).strip()


def select_partner(rec, partners):
    """Identifie un partenaire parmi les aliases configurés. L’organisateur est prioritaire sur le lieu ; les noms courts sont traités avec prudence."""
    matches = []
    # Priorité 2 = organisateur ; priorité 1 = lieu d’accueil reconnu.
    for key, priority in [('contact_organisation_name', 2), ('address_name', 1)]:
        value = words(rec.get(key))
        if not value:
            continue
        for p in partners:
            for raw in p['aliases']:
                a = words(raw)
                if a == 'la place':
                    matched = value in ('la place', 'la place paris', 'centre hip hop la place', 'le centre hip hop la place') or value.startswith(('la place salle', 'la place grand studio'))
                elif a in ('cerise', 'cidj', 'ciej', 'ajsm', 'mije', 'la vigie', 'article 1', 'l ascenseur', 'rev elles'):
                    matched = value == a or (a not in ('cerise', 'la vigie') and (value.startswith(a + ' ') or value.endswith(' ' + a)))
                else:
                    matched = ' ' + a + ' ' in ' ' + value + ' '
                if matched:
                    matches.append((priority, len(a), p['name']))
    return max(matches)[2] if matches else None


def eligible(audience):
    """Retient les publics jeunes, adultes ou tout public, sauf âge annoncé incompatible avec la cible 12–30 ans."""
    s = norm(audience)
    if not s:
        return False
    if 'jeunes' in s or 'tout public' in s or 'adultes' in s:
        minimum = re.search('a partir de (\\d+) ans', s)
        maximum = re.search("jusqu['’]a (\\d+) ans", s)
        return not (minimum and int(minimum[1]) > 30 or (maximum and int(maximum[1]) < 12))
    return False


def base_event(title, partner, place, zipcode, source, url, dates, cat, price, audience='', notes=''):
    """Transforme les données de chaque source en une fiche commune. Aucune adresse de contact personnel ni description longue n’est exportée."""
    if not title or not safe_url(url) or (not dates):
        return None
    return {'title': clean(title), 'partner': partner, 'place': clean(place), 'zipcode': clean(zipcode), 'source': source['name'], 'source_id': source['id'], 'url': safe_url(url), 'dates': dates, 'category': cat, 'price': price, 'audience': clean(audience), 'notes': clean(notes)}


def parse_french_date(raw):
    """Lit uniquement une date française avec année explicite. Ignore les intervalles ambigus au lieu de deviner."""
    s = norm(raw)
    match = re.search('\\b(\\d{1,2})\\s+([a-z]+)\\.?\\s+(20\\d{2})\\b', s)
    if not match or match[2] not in MONTHS or re.search('\\b(du|au)\\b|\\d\\s*[-–]\\s*\\d', s):
        return None
    try:
        return dt.date(int(match[3]), MONTHS[match[2]], int(match[1]))
    except ValueError:
        return None


def parse_page(url):
    """Télécharge et analyse une page seulement si robots.txt permet la collecte."""
    if not allowed(url):
        raise RuntimeError('robots.txt non accessible ou collecte non autorisée : ' + url)
    t = Tree()
    t.feed(fetch(url))
    return t.root


def first(root, pred):
    """Renvoie la première balise correspondant à un critère, ou None."""
    return next(root.find(pred), None)


def byclass(root, cls):
    """Recherche une balise par sa classe CSS."""
    return first(root, lambda x: x.has(cls))


def contents(root):
    """Renvoie le texte nettoyé de la balise ; gère aussi une balise absente."""
    return clean(root.text()) if root else ''


def dmy(x):
    """Interprète les dates au format jour/mois/année."""
    try:
        return dt.datetime.strptime(clean(x), '%d/%m/%Y').date()
    except ValueError:
        return None


def day_interval(a, b=None):
    """Crée un intervalle sur un jour entier lorsque l’horaire manque : il sera indiqué « à vérifier »."""
    start = dt.datetime.combine(a, dt.time.min, TZ)
    end = dt.datetime.combine(b or a, dt.time.max, TZ).replace(microsecond=0)
    return {'start': start.isoformat(), 'end': end.isoformat(), 'all_day': True}


def jsonld_events(root):
    """Recherche les objets Event dans les données JSON-LD d’une page. Ce format structuré est souvent plus fiable que le HTML visuel."""

    def walk(x):
        if isinstance(x, list):
            for y in x:
                yield from walk(y)
        elif isinstance(x, dict):
            types = x.get('@type', [])
            types = [types] if isinstance(types, str) else types
            if any((isinstance(t, str) and t.endswith('Event') for t in types)) and x.get('startDate'):
                yield x
            for k, v in x.items():
                if isinstance(v, (dict, list)):
                    yield from walk(v)
    for script in root.find(lambda x: x.tag == 'script' and x.attrs.get('type') == 'application/ld+json'):
        try:
            yield from walk(json.loads(script.text()))
        except (ValueError, TypeError):
            continue
