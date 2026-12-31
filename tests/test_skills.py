import unittest
from poker_game.engine import Game, GameConfig, Tile

class SkillTests(unittest.TestCase):
    def game(self, roles=None):
        cfg=GameConfig.preset('v2', rows=5, cols=5, numeric_max=1, seed=11)
        g=Game.new(cfg, role_choices=roles or {0:'J',1:'Q',2:'K',3:'J'})
        g.tiles={(r,c):Tile('spades',5) for r in range(5) for c in range(5)}
        for i,p in enumerate([(2,0),(4,4),(0,4),(4,0)]): g.players[i].position=p
        return g

    def test_roles_start_with_two_matching_skill_uses(self):
        g=self.game()
        self.assertEqual(g.players[0].skill_charges, {'J':2,'Q':0,'K':0})
        self.assertEqual(g.players[1].skill_charges, {'J':0,'Q':2,'K':0})
        self.assertEqual(g.players[2].skill_charges, {'J':0,'Q':0,'K':2})

    def test_exactly_eight_character_lands_and_role_cards_removed(self):
        cfg=GameConfig.preset('v2', rows=5, cols=5, numeric_max=1, seed=11)
        g=Game.new(cfg, role_choices={0:'J',1:'Q',2:'K',3:'J'})
        chars=[t for t in g.tiles.values() if t.is_character]
        self.assertEqual(len(chars),8)
        self.assertFalse(any(t.suit=='spades' and t.rank=='J' for t in chars))
        self.assertEqual(sum(t.suit=='spades' for t in chars),2)

    def test_j_straight_two_cells_and_consumes_one_charge(self):
        g=self.game(); p=g.players[0]; p.position=(2,0)
        g.tiles={(r,c):Tile('spades',5) for r in range(5) for c in range(5)}
        action={'type':'skill_move','skill':'J','direction':(0,1),'path':((2,1),(2,2))}
        submitted={0:action,1:{'type':'move','to':(4,3)},2:{'type':'move','to':(0,3)},3:{'type':'move','to':(4,1)}}
        g.resolve_round(submitted)
        self.assertEqual(p.position,(2,2)); self.assertEqual(p.skill_charges['J'],1)

    def test_q_must_turn_and_cannot_be_straight(self):
        g=self.game(); p=g.players[1]; p.position=(2,2); p.skill_charges['Q']=1
        g.tiles={(r,c):Tile('spades',5) for r in range(5) for c in range(5)}
        # First step east, second step north: valid 90-degree turn.
        action={'type':'skill_move','skill':'Q','direction':(0,1),'path':((2,3),(1,3))}
        submitted={1:action,0:{'type':'move','to':(2,1)},2:{'type':'move','to':(0,3)},3:{'type':'move','to':(4,1)}}
        g.resolve_round(submitted)
        self.assertEqual(p.position,(1,3)); self.assertEqual(p.skill_charges['Q'],0)

    def test_k_can_jump_over_void_or_occupied_cell(self):
        g=self.game(); p=g.players[2]; p.position=(2,0); p.skill_charges['K']=1
        g.tiles={(2,0):Tile('spades',5),(2,2):Tile('hearts',4)}
        g.players[0].position=(2,1) # occupied intermediate cell
        action={'type':'skill_move','skill':'K','direction':(0,1),'path':((2,1),(2,2))}
        submitted={2:action,0:{'type':'move','to':(1,1)},1:{'type':'move','to':(4,3)},3:{'type':'move','to':(4,1)}}
        g.resolve_round(submitted)
        self.assertEqual(p.position,(2,2)); self.assertEqual(p.skill_charges['K'],0)


    def test_j_and_q_skill_paths_are_listed_as_distinct_legal_actions(self):
        g=self.game(); p=g.players[0]; p.position=(2,1); p.skill_charges={'J':1,'Q':1,'K':1}
        g.tiles[(2,2)].claimed_by=1  # claimed land ahead makes a K jump possible
        actions=g.legal_actions(0)
        skill=[a for a in actions if a['type']=='skill_move']
        self.assertTrue(any(a['skill']=='J' and a['to']==(2,3) for a in skill))
        self.assertTrue(any(a['skill']=='Q' and a['to']==(1,2) for a in skill))
        self.assertTrue(any(a['skill']=='K' and a['to']==(2,3) for a in skill))

    def test_k_jumps_over_players_void_and_claimed_land_only(self):
        g=self.game(); g.players[2].position=(2,0)
        g.tiles={(2,0):Tile('spades',5),(2,1):Tile('hearts',4),(2,2):Tile('clubs',6),(2,3):Tile('diamonds',7)}
        # Revealed but unclaimed land is landable: nothing to jump.
        g.tiles[(2,1)].revealed=True; g.tiles[(2,1)].explorers.add(1)
        self.assertEqual(g.skill_path((2,0),'K',(0,1)),[])
        # Claimed land is an obstacle: land on the next unclaimed cell.
        g.tiles[(2,1)].claimed_by=1
        self.assertEqual(g.skill_path((2,0),'K',(0,1)),[((2,1),(2,2))])
        # Claimed cell plus an occupied cell: jump the whole run.
        g.players[0].position=(2,2)
        self.assertEqual(g.skill_path((2,0),'K',(0,1)),[((2,1),(2,2),(2,3))])

    def test_j_path_blocked_by_other_character(self):
        g=self.game(); g.players[0].position=(2,0); g.players[1].position=(2,1)
        self.assertEqual(g.skill_path((2,0),'J',(0,1)), [])

    def test_q_cannot_use_straight_second_step(self):
        g=self.game()
        # Q only offers perpendicular second steps; a straight path is never returned.
        paths=g.skill_path((2,1),'Q',(0,1))
        self.assertTrue(paths)
        self.assertTrue(all(path[1][0] != 2 for path in paths))

    def test_matching_character_land_grants_two_charges(self):
        g=self.game(); p=g.players[0]; p.position=(1,1)
        g.tiles={(1,1):Tile('spades',rank='Q')}
        submitted={0:{'type':'explore','to':(1,1)},1:{'type':'move','to':(4,3)},2:{'type':'move','to':(0,3)},3:{'type':'move','to':(4,1)}}
        g.resolve_round(submitted)
        self.assertEqual(p.skill_charges['Q'],2)
        self.assertEqual(p.score,0)  # character ranks score 0 by default

if __name__=='__main__': unittest.main()
