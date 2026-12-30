import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import api
import parser
from scout import (AmbiguousReferencePlayerError, ReferencePlayerNotFoundError,
                   all_seasons_df, resolve_reference_player)


class ReferenceNames(unittest.TestCase):
    def test_unique_partial_and_accents(self):
        for query, expected in [(' SALAH ', 'Mohamed Salah'), ('mohamed salah', 'Mohamed Salah'),
                                ('Arda Guler', 'Arda Güler'), ('De Bruy', 'Kevin De Bruyne')]:
            with self.subTest(query=query):
                row = resolve_reference_player(query, all_seasons_df)
                self.assertEqual(row.player, expected)
                self.assertEqual(row.season, all_seasons_df.loc[all_seasons_df.player == expected, 'season'].max())

    def test_exact_priority(self):
        frame = pd.DataFrame({'player': ['José', 'Jose', 'Jose Silva'], 'season': [2425, 2526, 2526]})
        self.assertEqual(resolve_reference_player('Jose', frame).player, 'Jose')
        self.assertEqual(resolve_reference_player('JOSÉ', frame).player, 'José')
        self.assertEqual(resolve_reference_player('José', frame).season, 2425)
        with self.assertRaises(AmbiguousReferencePlayerError):
            resolve_reference_player('Jos', frame)

    def test_missing(self):
        for query in ('   ', 'Nonexistent Footballer', '.*'):
            with self.assertRaises(ReferencePlayerNotFoundError):
                resolve_reference_player(query, all_seasons_df)

    def test_expanded_surname_does_not_override_ambiguity(self):
        model = parser.ScoutRequest(role='creative_midfielder', player_reference='Bernardo Silva')
        with patch.object(parser, '_parse', return_value=model), self.assertRaises(api.HTTPException) as error:
            api.scout(api.ScoutInput(request='Find someone like Silva'))
        self.assertEqual(error.exception.status_code, 409)
        for name in ('Bernardo Silva', 'Fábio Silva'):
            self.assertIn(name, error.exception.detail)

    def test_partial_reference_excluded(self):
        model = parser.ScoutRequest(role='winger', player_reference='Mohamed Salah')
        with patch.object(parser, '_parse', return_value=model):
            data = api.scout(api.ScoutInput(request='Find players like Salah'))
        self.assertEqual(data['parsed_request']['player_reference'], 'Salah')
        self.assertEqual(data['reference_player']['player'], 'Mohamed Salah')
        self.assertTrue(data['rankings'])
        self.assertNotIn('Mohamed Salah', [row['player'] for row in data['rankings']])
