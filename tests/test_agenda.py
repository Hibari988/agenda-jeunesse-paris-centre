"""Tests automatiques sans Internet : vérifier les règles importantes.

Lancer avec : python -m unittest discover -s tests -v
"""
import datetime as dt
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agenda.outils import (
    TZ, Tree, category, eligible, intervals, jsonld_events, parse_french_date,
    select_partner,
)
from agenda.traitement import filtre_geographique, merge, related_venues, verifier_configuration
from collect import collecter, charger_configuration, ecrire_export, lire_export, verifier_export


# Les fiches ci-dessous sont de petites données fictives uniquement pour les tests ;
# elles ne sont jamais affichées dans l'agenda public.
def fiche(title='Atelier fictif', zipcode='75001', partenaire='Quartier Jeunes',
          place='Quartier Jeunes', url='https://example.org/a'):
    return {
        'title': title,
        'partner': partenaire,
        'place': place,
        'zipcode': zipcode,
        'source_id': 'paris-data',
        'source': 'Test',
        'url': url,
        'dates': [{'start': '2027-01-03T10:00:00+01:00', 'end': '2027-01-03T11:00:00+01:00', 'all_day': False}],
        'category': 'Ateliers & loisirs',
        'price': 'Gratuit',
        'audience': 'Tout public',
    }


class TestDates(unittest.TestCase):
    def test_explicit_date(self):
        self.assertEqual(parse_french_date('Ven 18 Déc 2026'), dt.date(2026, 12, 18))
        self.assertIsNone(parse_french_date('Du 13 janv. au 16 janv.'))
        self.assertIsNone(parse_french_date('31 fév 2027'))

    def test_occurrences_futures(self):
        now = dt.datetime(2026, 12, 17, tzinfo=TZ)
        rec = {'occurrences': '2026-12-01T10:00:00+01:00_2026-12-01T12:00:00+01:00;2026-12-18T21:00:00+01:00_2026-12-18T01:00:00+01:00'}
        result = intervals(rec, now, now + dt.timedelta(days=10))
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]['end'].startswith('2026-12-19'))

    def test_age(self):
        self.assertTrue(eligible('Public jeunes. A partir de 12 ans.'))
        self.assertFalse(eligible('Public enfants. Jusqu’à 11 ans.'))
        self.assertFalse(eligible('Public adultes. A partir de 35 ans.'))

    def test_category(self):
        self.assertEqual(category('Sports', 'Yoga'), 'Sport')


class TestRegistre(unittest.TestCase):
    def setUp(self):
        self.cfg = charger_configuration()

    def test_config_pour_paris_centre(self):
        noms = [p['name'] for p in self.cfg['partners']]
        self.assertTrue(noms)
        self.assertEqual(len(noms), len(set(noms)))
        self.assertEqual(set(self.cfg['postal_codes']), {'75001', '75002', '75003', '75004'})

    def test_config_refuse_hors_paris_centre(self):
        copie = {**self.cfg, 'postal_codes': ['75001', '75005']}
        with self.assertRaises(ValueError):
            verifier_configuration(copie)

    def test_match_organisateur_et_lieu(self):
        partners = [{'name': 'La Place', 'aliases': ['la place']},
                    {'name': 'Quartier Jeunes', 'aliases': ['quartier jeunes']},
                    {'name': 'CIDJ', 'aliases': ['cidj']}]
        self.assertEqual(select_partner({'contact_organisation_name': 'CIDJ Eurodesk', 'address_name': 'QJ - Quartier Jeunes'}, partners), 'CIDJ')
        self.assertEqual(select_partner({'address_name': 'La Place, salle de concert'}, partners), 'La Place')
        self.assertIsNone(select_partner({'address_name': 'Jardin de la place Jean-Paul II'}, partners))

    def test_geo_filtre_strict(self):
        bons, rejetes = filtre_geographique([
            fiche(), fiche(zipcode='75018'), fiche(zipcode=''),
            fiche(place='En ligne'), fiche(partenaire='Organisateur inconnu'),
        ], self.cfg)
        self.assertEqual(len(bons), 1)
        self.assertEqual(len(rejetes), 4)

    def test_qj_et_cidj(self):
        e = fiche(partenaire='CIDJ')
        self.assertEqual(related_venues([e], self.cfg['partners'])[0]['related_partners'], ['Quartier Jeunes'])


class TestTraitement(unittest.TestCase):
    def test_merge(self):
        a = fiche(title='Ramos', partenaire='La Place')
        b = {**a, 'url': 'https://example.org/b', 'source_id': 'html', 'source': 'HTML'}
        result = merge([a, b])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['additional_url'], b['url'])

    def test_repeat_dates_not_lost(self):
        e = fiche()
        f = {**e, 'dates': [{'start': '2027-01-04T10:00:00+01:00', 'end': '2027-01-04T11:00:00+01:00'}]}
        self.assertEqual(len(merge([e, f])[0]['dates']), 2)

    def test_jsonld_dates_and_location(self):
        tree = Tree()
        tree.feed('<script type="application/ld+json">{"@graph":[{"@type":"Event","name":"Atelier","startDate":"2027-01-01","location":{"address":{"postalCode":"75001"}}}]}</script>')
        self.assertEqual(list(jsonld_events(tree.root))[0]['name'], 'Atelier')


class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.cfg = charger_configuration()
        self.now = dt.datetime(2026, 12, 21, tzinfo=TZ)

    def test_filtre_apres_collecte_et_export(self):
        # Remplacer temporairement la vraie API par une petite liste connue.
        with patch.dict('collect.ADAPTERS', {'paris_api': lambda *_: [fiche(), fiche(zipcode='75015')]}):
            data = collecter(self.cfg, self.now, 'paris-data')
        self.assertEqual(len(data['events']), 1)
        self.assertEqual(data['events'][0]['zipcode'], '75001')
        with TemporaryDirectory() as dossier:
            path = Path(dossier) / 'events.js'
            ecrire_export(data, path)
            self.assertEqual(lire_export(path), data)
            self.assertEqual(len(verifier_export(self.cfg, path)['events']), 1)

    def test_export_rejete_une_fiche_erronee(self):
        with TemporaryDirectory() as dossier:
            path = Path(dossier) / 'events.js'
            ecrire_export({'updated_at': self.now.isoformat(), 'events': [fiche(zipcode='75019')]}, path)
            with self.assertRaises(ValueError):
                verifier_export(self.cfg, path)

    def test_erreur_source_obligatoire(self):
        def err(*_):
            raise RuntimeError('API fictivement en panne')
        with patch.dict('collect.ADAPTERS', {'paris_api': err}):
            with self.assertRaises(RuntimeError):
                collecter(self.cfg, self.now)

    def test_erreur_source_facultative_visible(self):
        def err(*_):
            raise RuntimeError('Site fictivement indisponible')
        # Config réduite pour ne pas interroger les vraies sources.
        cfg = {**self.cfg, 'sources': self.cfg['sources'][:2]}
        with patch.dict('collect.ADAPTERS', {'paris_api': lambda *_: [fiche()], 'la_place_html': err}):
            data = collecter(cfg, self.now)
        self.assertEqual(len(data['events']), 1)
        self.assertEqual(data['sources'][1]['status'], 'indisponible')


if __name__ == '__main__':
    unittest.main()
