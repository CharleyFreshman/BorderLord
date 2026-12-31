import unittest
from poker_game.engine import Game, GameConfig, Tile

class EngineTests(unittest.TestCase):
    def setup_game(self, variant="v2"):
        cfg=GameConfig.preset(variant, rows=4, cols=4, numeric_max=2, seed=7)
        g=Game.new(cfg)
        g.tiles={(1,1):Tile("spades",5, revealed=(variant=="face_up")),
                 (1,2):Tile("hearts",7, revealed=(variant=="face_up")),
                 (2,1):Tile("clubs",3, revealed=(variant=="face_up")),
                 (2,2):Tile("diamonds",9, revealed=(variant=="face_up"))}
        for i,pos in enumerate([(0,1),(0,2),(3,1),(3,2)]):
            g.players[i].position=pos
        return g

    def actions(self, p0):
        return {0:p0,1:{"type":"move","to":(0,1)},2:{"type":"move","to":(3,0)},3:{"type":"move","to":(3,3)}}

    def test_v2_mismatch_reveals_zero_and_remains(self):
        g=self.setup_game("v2"); g.players[0].position=(1,2)
        g.resolve_round(self.actions({"type":"explore","to":(1,2)}))
        t=g.tiles[(1,2)]
        self.assertTrue(t.revealed); self.assertIsNone(t.claimed_by); self.assertEqual(g.players[0].score,0)

    def test_v2_match_scores_one_and_claims(self):
        g=self.setup_game("v2"); g.players[0].position=(1,1)
        g.resolve_round(self.actions({"type":"explore","to":(1,1)}))
        self.assertEqual(g.players[0].score,5); self.assertEqual(g.tiles[(1,1)].claimed_by,0)

    def test_v4_mismatch_scores_one_multiplier_and_remains(self):
        g=self.setup_game("v4"); g.players[0].position=(1,2)
        g.resolve_round(self.actions({"type":"explore","to":(1,2)}))
        self.assertEqual(g.players[0].score,7); self.assertIsNone(g.tiles[(1,2)].claimed_by)

    def test_v4_match_scores_three_multiplier_and_claims(self):
        g=self.setup_game("v4"); g.players[0].position=(1,1)
        g.resolve_round(self.actions({"type":"explore","to":(1,1)}))
        self.assertEqual(g.players[0].score,15); self.assertEqual(g.tiles[(1,1)].claimed_by,0)

    def test_face_up_variant_reveals_all_tiles(self):
        cfg=GameConfig.preset("face_up", rows=4, cols=4, numeric_max=2, seed=2)
        g=Game.new(cfg); self.assertTrue(all(t.revealed for t in g.tiles.values()))

    def test_claimed_tile_passable_after_owner_leaves(self):
        g=self.setup_game("v2")
        g.tiles[(1,1)].claimed_by=0
        g.players[0].position=(1,1); g.players[1].position=(1,2)
        g.players[0].score=0; g.players[1].score=10
        # Player 0 leaves first; player 1's submitted move into the same tile resolves second.
        submitted={0:{"type":"move","to":(2,1)},1:{"type":"move","to":(1,1)},
                   2:{"type":"move","to":(3,1)},3:{"type":"move","to":(3,2)}}
        g.resolve_round(submitted)
        self.assertEqual(g.players[0].position,(2,1))
        self.assertEqual(g.players[1].position,(1,1))

    def test_move_succeeds_into_occupied_cell_and_cooccupies(self):
        g=self.setup_game("v2")
        g.players[0].position=(1,1); g.players[1].position=(1,2)
        g.players[0].score=0; g.players[1].score=10
        # Validated at submission: the move applies even though the occupant never left.
        submitted={0:{"type":"move","to":(1,2)},1:{"type":"explore","to":(1,2)},
                   2:{"type":"move","to":(3,1)},3:{"type":"move","to":(3,2)}}
        g.resolve_round(submitted)
        self.assertEqual(g.players[0].position,(1,2))
        self.assertEqual(g.players[1].position,(1,2))

    def test_spawn_collision_rejected(self):
        g=self.setup_game()
        with self.assertRaises(ValueError): g.place_spawn(0,g.players[1].position)

if __name__=="__main__": unittest.main()
