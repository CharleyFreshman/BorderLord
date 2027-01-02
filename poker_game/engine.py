""" Border Lord (边境领主) configurable game engine. Standard library only."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import random

SUITS = ("spades", "hearts", "clubs", "diamonds")
SUIT_SYMBOLS = {"spades":"♠", "hearts":"♥", "clubs":"♣", "diamonds":"♦"}
RANKS = ("J", "Q", "K")
RANK_VALUES = {"J":0, "Q":0, "K":0}

@dataclass
class GameConfig:
    rows: int = 8
    cols: int = 8
    numeric_max: int = 10                 # each suit holds numeric cards 1..numeric_max
    rounds: int = 30
    player_count: int = 4
    variant: str = "v2"
    same_suit_multiplier: int = 1
    different_suit_multiplier: int = 0
    reveal_on_explore: bool = True
    mismatch_land_remains: bool = True
    matching_land_claimed: bool = True
    per_player_attempt_once: bool = True
    simultaneous_submission: bool = True
    score_order_resolution: bool = True
    occupied_cells_block_movement: bool = True
    character_rank_values: dict = field(default_factory=lambda: dict(RANK_VALUES))
    skill_charges: int = 2               # starting role charges and charges per matching character land
    seed: Optional[int] = None

    def __post_init__(self):
        if self.variant not in {"v2", "face_up", "v4"}:
            raise ValueError("variant must be v2, face_up, or v4")
        if self.rows < 2 or self.cols < 2: raise ValueError("board dimensions must be at least 2")
        if not 1 <= self.numeric_max <= 10: raise ValueError("numeric_max must be 1..10")
        if not 1 <= self.player_count <= 4: raise ValueError("player_count must be 1..4")
        if self.land_count + self.character_land_count > self.rows * self.cols: raise ValueError("all land cards must fit on the board")
        if self.rounds < 1: raise ValueError("rounds must be positive")
        if min(self.same_suit_multiplier, self.different_suit_multiplier) < 0: raise ValueError("multipliers cannot be negative")
        if self.skill_charges < 0: raise ValueError("skill charges cannot be negative")
        if set(self.character_rank_values) != set(RANKS): raise ValueError("character_rank_values must define J, Q and K")

    @property
    def land_count(self) -> int:
        """Numeric land cards: four suits of 1..numeric_max."""
        return 4 * self.numeric_max

    @property
    def character_land_count(self) -> int:
        """One J/Q/K card per player becomes their role; the rest enter the land deck."""
        return 12 - self.player_count

    @classmethod
    def preset(cls, variant: str, **overrides):
        presets = {
            "v2": dict(same_suit_multiplier=1, different_suit_multiplier=0, reveal_on_explore=True, mismatch_land_remains=True),
            "face_up": dict(same_suit_multiplier=1, different_suit_multiplier=0, reveal_on_explore=False, mismatch_land_remains=True),
            "v4": dict(same_suit_multiplier=2, different_suit_multiplier=1, reveal_on_explore=True, mismatch_land_remains=True),
        }
        if variant not in presets: raise ValueError(f"unknown variant: {variant}")
        return cls(variant=variant, **(presets[variant] | overrides))

@dataclass
class Tile:
    suit: str
    value: Optional[int] = None
    rank: Optional[str] = None
    revealed: bool = False
    claimed_by: Optional[int] = None
    explorers: set[int] = field(default_factory=set)

    @property
    def is_character(self): return self.rank is not None
    @property
    def face(self): return self.rank if self.is_character else str(self.value)

@dataclass
class Player:
    player_id: int
    suit: str
    position: Optional[tuple[int,int]] = None
    score: int = 0
    role_rank: Optional[str] = None
    skill_charges: dict[str,int] = field(default_factory=lambda: {r:0 for r in RANKS})

@dataclass
class Game:
    config: GameConfig
    tiles: dict[tuple[int,int], Tile]
    players: list[Player]
    round_no: int = 0
    rng: random.Random = field(default_factory=random.Random)
    log: list[dict] = field(default_factory=list)

    @classmethod
    def new(cls, config: Optional[GameConfig] = None, role_choices: Optional[dict[int, str]] = None,
            suit_choices: Optional[dict[int, str]] = None):
        config = config or GameConfig()
        role_choices = role_choices or {i: "J" for i in range(config.player_count)}
        suits = suit_choices or {i: SUITS[i] for i in range(config.player_count)}
        if set(role_choices) != set(range(config.player_count)) or any(r not in RANKS for r in role_choices.values()):
            raise ValueError("role_choices must assign J/Q/K to every player")
        if set(suits) != set(range(config.player_count)) or len(set(suits.values())) != config.player_count:
            raise ValueError("suit_choices must assign a distinct suit to every player")
        rng = random.Random(config.seed)
        count = config.land_count + config.character_land_count
        cells = generate_connected_cells(config.rows, config.cols, count, rng)
        deck = [Tile(suit=s, value=v, revealed=(config.variant == "face_up")) for s in SUITS for v in range(1, config.numeric_max + 1)]
        chars = [Tile(suit=s, rank=r, revealed=(config.variant == "face_up")) for s in SUITS for r in RANKS]
        rng.shuffle(deck); rng.shuffle(chars)
        # One J/Q/K card per player suit becomes that player's role; the rest enter the land deck.
        role_by_suit = {suits[i]: role_choices[i] for i in range(config.player_count)}
        land_chars = [t for t in chars if t.rank != role_by_suit.get(t.suit)]
        land_deck = deck + land_chars
        rng.shuffle(land_deck)
        tiles = {p:t for p,t in zip(cells,land_deck)}
        players = [Player(i, suits[i], role_rank=role_choices[i],
                          skill_charges={r:(config.skill_charges if r == role_choices[i] else 0) for r in RANKS})
                   for i in range(config.player_count)]
        return cls(config, tiles, players, rng=rng)

    def neighbors(self, pos):
        r,c=pos
        return [(rr,cc) for rr,cc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)) if (rr,cc) in self.tiles]

    def occupied_by(self, pos, except_player=None):
        if not self.config.occupied_cells_block_movement: return None
        for p in self.players:
            if p.player_id != except_player and p.position == pos: return p.player_id
        return None

    def choose_role(self, player_id: int, rank: str):
        if rank not in RANKS: raise ValueError("role must be J, Q or K")
        player=self.players[player_id]
        if player.role_rank is not None: raise ValueError("role already selected")
        player.role_rank=rank
        player.skill_charges[rank] += self.config.skill_charges
        return player.skill_charges[rank]

    def place_spawn(self, player_id, pos):
        if pos not in self.tiles: raise ValueError("spawn must be on a land cell")
        if self.occupied_by(pos) is not None: raise ValueError("spawn cell already occupied")
        self.players[player_id].position=pos

    def all_spawned(self): return all(p.position is not None for p in self.players)
    def all_roles_chosen(self): return all(p.role_rank is not None for p in self.players)

    def legal_actions(self, player_id):
        p=self.players[player_id]
        if p.position is None: return []
        acts=[{"type":"explore","to":p.position}]
        acts += [{"type":"move","to":q} for q in self.neighbors(p.position) if self.occupied_by(q) is None]
        for rank,charges in p.skill_charges.items():
            if charges <= 0: continue
            for dr,dc in ((-1,0),(1,0),(0,-1),(0,1)):
                paths = self.skill_path(p.position, rank, (dr,dc))
                for path in paths:
                    acts.append({"type":"skill_move","skill":rank,"direction":(dr,dc),"path":path,"to":path[-1]})
        return acts

    def skill_path(self, start, rank, direction):
        dr,dc=direction
        if abs(dr)+abs(dc)!=1 or rank not in RANKS: return []
        if rank in ("J","Q"):
            first=(start[0]+dr,start[1]+dc)
            if first not in self.tiles or self.occupied_by(first) is not None: return []
            if rank=="J":
                second=(first[0]+dr,first[1]+dc)
                return [(first,second)] if second in self.tiles and self.occupied_by(second) is None else []
            paths=[]
            for tr,tc in ((-dc,dr),(dc,-dr)):
                second=(first[0]+tr,first[1]+tc)
                if second in self.tiles and self.occupied_by(second) is None:
                    paths.append((first,second))
            return paths
        # K jumps over a consecutive run of players, void cells, or claimed land,
        # landing on the first unclaimed, unoccupied land cell (revealed-but-unclaimed
        # counts as landable). No obstacle, no jump.
        r, c = start[0]+dr, start[1]+dc
        run = []
        while 0 <= r < self.config.rows and 0 <= c < self.config.cols:
            pos = (r, c)
            tile = self.tiles.get(pos)
            if tile is not None and tile.claimed_by is None and self.occupied_by(pos) is None:
                return [tuple(run+[pos])] if run else []
            run.append(pos)
            r += dr; c += dc
        return []

    def resolve_round(self, submitted: dict[int,dict]):
        if not self.all_roles_chosen(): raise ValueError("all players must choose a role")
        if not self.all_spawned(): raise ValueError("all players must choose spawn cells")
        if self.round_no >= self.config.rounds: raise ValueError("round limit reached")
        if set(submitted) != set(range(len(self.players))): raise ValueError("submit exactly one action for every player")
        start_scores=[p.score for p in self.players]
        order=list(range(len(self.players)))
        if self.config.score_order_resolution:
            self.rng.shuffle(order); order.sort(key=lambda i:start_scores[i])
        events=[]
        for i in order:
            action=submitted[i]; kind=action.get("type"); player=self.players[i]
            if kind=="move":
                target=tuple(action.get("to",()))
                if target not in self.neighbors(player.position):
                    events.append({"player":i,"type":"move_failed","reason":"not_adjacent"}); continue
                # Validated at submission: occupancy is never re-checked (conflicts co-occupy).
                old=player.position; player.position=target
                events.append({"player":i,"type":"moved","from":old,"to":target})
            elif kind=="skill_move":
                rank=action.get("skill"); path=tuple(tuple(x) for x in action.get("path",()))
                if rank not in RANKS or not path:
                    events.append({"player":i,"type":"skill_failed","reason":"invalid_action"}); continue
                # Validated at submission: the submitted path is applied as-is, charge always consumed.
                player.skill_charges[rank]-=1
                old=player.position; player.position=path[-1]
                events.append({"player":i,"type":"skill_moved","skill":rank,"from":old,"path":path,"to":player.position,"remaining":player.skill_charges[rank]})
                # 技能落地自动开荒：该格未被占领且本人未开荒过时自动翻开结算
                tile=self.tiles.get(player.position)
                if tile is not None and tile.claimed_by is None and i not in tile.explorers:
                    tile.explorers.add(i)
                    if self.config.reveal_on_explore: tile.revealed=True
                    match=tile.suit==player.suit
                    face_value=tile.value if tile.value is not None else self.config.character_rank_values[tile.rank]
                    multiplier=self.config.same_suit_multiplier if match else self.config.different_suit_multiplier
                    points=face_value*multiplier
                    player.score+=points
                    if match:
                        if self.config.matching_land_claimed: tile.claimed_by=i
                        if tile.is_character:
                            gained=self.config.skill_charges
                            player.skill_charges[tile.rank]+=gained
                        else: gained=0
                        events.append({"player":i,"type":"auto_match","at":player.position,"suit":tile.suit,"value":face_value,"rank":tile.rank,"points":points,"claimed":tile.claimed_by is not None,"skill_gained":tile.rank if tile.is_character else None,"charges_gained":gained})
                    else:
                        if not self.config.mismatch_land_remains: tile.claimed_by=i
                        events.append({"player":i,"type":"auto_mismatch","at":player.position,"suit":tile.suit,"value":face_value,"rank":tile.rank,"points":points,"claimed":tile.claimed_by is not None})
            elif kind=="explore":
                target=tuple(action.get("to",player.position))
                if target!=player.position or target not in self.tiles:
                    events.append({"player":i,"type":"explore_failed","reason":"must_explore_current_land"}); continue
                tile=self.tiles[target]
                if tile.claimed_by is not None:
                    events.append({"player":i,"type":"explore_failed","reason":"claimed"}); continue
                if self.config.per_player_attempt_once and i in tile.explorers:
                    events.append({"player":i,"type":"explore_failed","reason":"already_tried"}); continue
                tile.explorers.add(i)
                if self.config.reveal_on_explore: tile.revealed=True
                match=tile.suit==player.suit
                face_value=tile.value if tile.value is not None else self.config.character_rank_values[tile.rank]
                multiplier=self.config.same_suit_multiplier if match else self.config.different_suit_multiplier
                points=face_value*multiplier
                player.score+=points
                if match:
                    if self.config.matching_land_claimed: tile.claimed_by=i
                    if tile.is_character:
                        gained=self.config.skill_charges
                        player.skill_charges[tile.rank]+=gained
                    else: gained=0
                    events.append({"player":i,"type":"match","at":target,"suit":tile.suit,"value":face_value,"rank":tile.rank,"points":points,"claimed":tile.claimed_by is not None,"skill_gained":tile.rank if tile.is_character else None,"charges_gained":gained})
                else:
                    if not self.config.mismatch_land_remains: tile.claimed_by=i
                    events.append({"player":i,"type":"mismatch","at":target,"suit":tile.suit,"value":face_value,"rank":tile.rank,"points":points,"claimed":tile.claimed_by is not None})
            else: events.append({"player":i,"type":"action_failed","reason":"unknown_action"})
        self.round_no+=1
        self.log.append({"round":self.round_no,"order":order,"events":events,"scores":[p.score for p in self.players]})
        return events

    def snapshot(self):
        return {"config":self.config.__dict__,"round":self.round_no,
                "tiles":{f"{r},{c}":{"revealed":t.revealed,"suit":t.suit if t.revealed else None,"value":t.value if t.revealed and not t.is_character else None,"rank":t.rank if t.revealed else None,"claimed_by":t.claimed_by,"explorers":sorted(t.explorers)} for (r,c),t in self.tiles.items()},
                "players":[{"id":p.player_id,"suit":p.suit,"position":p.position,"score":p.score,"role_rank":p.role_rank,"skill_charges":p.skill_charges.copy()} for p in self.players],"log":self.log}

def generate_connected_cells(rows,cols,count,rng):
    start=(rng.randrange(rows),rng.randrange(cols)); cells={start}
    while len(cells)<count:
        frontier=set()
        for r,c in cells:
            for q in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
                if 0<=q[0]<rows and 0<=q[1]<cols and q not in cells: frontier.add(q)
        if not frontier: raise ValueError("cannot generate connected land set")
        cells.add(rng.choice(sorted(frontier)))
    return sorted(cells)
