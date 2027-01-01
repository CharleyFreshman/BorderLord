import unittest
from poker_game.engine import Game, GameConfig

class ConfigTests(unittest.TestCase):
    def test_presets_are_configurable(self):
        self.assertEqual(GameConfig.preset('v2').same_suit_multiplier, 1)
        self.assertEqual(GameConfig.preset('face_up').different_suit_multiplier, 0)
        self.assertEqual(GameConfig.preset('v4').same_suit_multiplier, 2)
        self.assertEqual(GameConfig.preset('v4').different_suit_multiplier, 1)
        custom=GameConfig.preset('v4', same_suit_multiplier=4, different_suit_multiplier=2, rounds=40)
        self.assertEqual((custom.same_suit_multiplier,custom.different_suit_multiplier,custom.rounds),(4,2,40))

    def test_numeric_max_and_player_count_drive_deck_size(self):
        four=GameConfig.preset('v2', numeric_max=8, player_count=4)
        self.assertEqual((four.land_count,four.character_land_count),(32,8))
        three=GameConfig.preset('v2', numeric_max=10, player_count=3)
        self.assertEqual((three.land_count,three.character_land_count),(40,9))

    def test_skill_charges_apply_to_role_and_character_land(self):
        cfg=GameConfig.preset('v2', rows=5, cols=5, numeric_max=1, player_count=2, skill_charges=3, seed=5)
        g=Game.new(cfg, role_choices={0:'J',1:'Q'})
        self.assertEqual(g.players[0].skill_charges,{'J':3,'Q':0,'K':0})
        self.assertEqual(len([t for t in g.tiles.values() if t.is_character]),10)

if __name__=='__main__': unittest.main()
