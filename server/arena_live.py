"""Continuous arena. Decisions see the same snapshot at 8 Hz; no rendering clocks."""

from math import atan2, cos, hypot, isfinite, pi, sin
from random import Random
from types import SimpleNamespace

from .program import Project

HZ = 8
DT = 1 / HZ
LIMIT = 36
EXTRA = 10
CENTER = (9, 6)
MODES = {
    "duel": ["Duell", "Schalte den anderen Bot aus."],
    "zone": ["Kernzone", "Halte die Mitte allein für insgesamt 10 Sekunden."],
    "crystals": ["Kristalljagd", "Sammle zuerst 5 Kristalle."],
    "race": ["Rennen", "Erreiche die 4 Leuchttore in Reihenfolge."],
    "base": ["Basiswache", "Zerstöre den Energiekern der Gegenseite."],
    "survival": ["Überleben", "Weiche den Plasmastürmen aus und überlebe am längsten."],
    "team": ["Teamduell", "Besiege im Zweierteam das gegnerische Duo."],
    "boss": ["Titan-Raid", "Besiegt gemeinsam den Titanen vor dem Zeitlimit."],
}
TERRAIN = [
    ("Sonnenwerft", [(5, 3), (13, 9), (5, 9), (13, 3)]),
    ("Polarhafen", [(7, 4), (11, 8), (3, 8), (15, 4)]),
    ("Neonstadt", [(4, 5), (14, 7), (9, 2), (9, 10)]),
]
ROBOTS = {
    "bolt": ["Bolt", "#ffba1f", 100, 4.0, "Basis", 0],
    "nova": ["Nova", "#42ddff", 80, 5.2, "Selten", 80],
    "atlas": ["Atlas", "#f06f4e", 135, 3.2, "Episch", 165],
    "io": ["Io", "#ac83ff", 95, 4.6, "Legendär", 260],
}
# Dependencies are checked at purchase time. Equipment in the programming league
# comes exclusively from the challenge, independent of player inventory.
TREE = {
    "motor": ["Servos", 40, "", "+10 % Tempo"],
    "boost": ["Impulsdüsen", 85, "motor", "robot.boost() · kurz 75 % schneller"],
    "armor": ["Panzerung", 50, "", "+15 Struktur"],
    "repair": ["Werkzeugarm", 100, "armor", "robot.repair() · repariert 12 HP"],
    "cell": ["Solarzelle", 45, "", "+50 % Energie pro Sekunde"],
    "beam": ["Präzisionslinse", 95, "cell", "+2 Laserschaden"],
}
SKINS = {
    "aurora": ["Polarlicht", "#69faff", 0],
    "mint": ["Minze", "#50f3bb", 35],
    "coral": ["Koralle", "#ff5265", 55],
    "pearl": ["Perlmutt", "#e7eeff", 100],
    "cosmos": ["Kosmos", "#ab77ff", 125],
    "sun": ["Sonnensturm", "#ffdf51", 0],
}
HATS = {"ears": ["Funkohren", 45], "halo": ["Lichtring", 80], "crown": ["Krone", 200]}

START = """def update(robot):
    ziel = robot.target()
    robot.move_towards(ziel)
    if robot.enemy_ahead():
        robot.shoot()
"""
INTRO = """def update(robot):
    robot.move_forward()
    if robot.enemy_ahead():
        # Welcher Befehl trifft den Gegner?
        pass
"""
RIVAL = """def update(robot):
    robot.move_towards(robot.target())
    if robot.time > 2 and robot.enemy_ahead():
        robot.shoot()
    if robot.hp < 40:
        robot.shield()
"""
TITAN = """def update(robot):
    robot.move_towards(robot.nearest_enemy())
    if robot.tick % 12 == 0:
        robot.shoot()
"""
DUMMY = """def update(robot):
    robot.stop()
    if robot.time > 5 and robot.tick % 16 == 0:
        robot.shoot()
"""


ORBIT = """def update(robot):
    foe = robot.nearest_enemy()
    if not foe:
        return
    dx, dy = foe.x-robot.x, foe.y-robot.y
    if robot.mode != 'duel' or robot.sudden_death:
        robot.move_towards(robot.target())
    elif robot.enemy_ahead() and dx*dx+dy*dy < 34:
        side = 1 if robot.tick//12 % 2 else -1
        robot.set_velocity(side*dy-dx*.42, -side*dx-dy*.42)
    else:
        robot.move_towards(foe)
    if robot.enemy_ahead():
        if robot.ready('shoot'):
            robot.shoot()
        elif robot.ready('shield'):
            robot.shield()
"""
GUARD = """def update(robot):
    if robot.mode == "duel" and robot.enemy_ahead() and not robot.sudden_death:
        robot.stop()
    else:
        robot.move_towards(robot.target())
    if robot.ready("shoot") and robot.enemy_ahead():
        robot.shoot()
    elif robot.ready("shield") and robot.hp < 60:
        robot.shield()
"""
COACHES = {
    "pixel": ("Pixel", "nova", RIVAL, "Verfolgt das Ziel und schießt verzögert."),
    "guard": (
        "Bunker",
        "bolt",
        GUARD,
        "Hält Abstand und schützt sich bei wenig Struktur.",
    ),
    "orbit": (
        "Orbit",
        "io",
        ORBIT,
        "Umkreist Gegner und nutzt Schusspausen für den Schild.",
    ),
    "dummy": ("Funkmaus", "nova", DUMMY, "Bleibt stehen und feuert selten."),
}


def spec(model="bolt", code=START, upgrades=(), skin="", hat="", name=None):
    return dict(
        model=model,
        files={"main.py": code},
        upgrades=list(upgrades),
        skin=skin,
        hat=hat,
        name=name or ROBOTS[model][0],
    )


def point(x, y):
    return SimpleNamespace(x=x, y=y)


def unit(x, y):
    length = hypot(x, y)
    if not isfinite(length):
        raise ValueError("Nutze endliche Koordinaten.")
    return (x / length, y / length) if length > 0.0001 else (0, 0)


def distance(a, b):
    return hypot(a.x - b.x, a.y - b.y)


def segment(a, b, x, y):
    dx, dy = b.x - a.x, b.y - a.y
    u = min(1, max(0, ((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy or 1)))
    return hypot(a.x + dx * u - x, a.y + dy * u - y)


class Pilot:
    """Only snapshots and queued commands cross the student API."""

    def __init__(self):
        self._velocity = None
        self._ability = None
        self._turn = 0

    def stop(self):
        self.set_velocity(0, 0)

    def set_velocity(self, x, y):
        length = hypot(x, y)
        if not isfinite(length):
            raise ValueError("Ungültiges Tempo.")
        self._velocity = (x / max(1, length), y / max(1, length))

    def move_forward(self):
        self.set_velocity(cos(self.direction), sin(self.direction))

    def turn_left(self):
        self._turn = -pi / 2

    def turn_right(self):
        self._turn = pi / 2

    def move_towards(self, target):
        if not target:
            return self.stop()
        dx, dy = target.x - self.x, target.y - self.y
        vx, vy = unit(dx, dy)
        # Simple local steering. Expert code can bypass this via set_velocity.
        for x, y in self.walls:
            along = (x - self.x) * vx + (y - self.y) * vy
            across = (x - self.x) * vy - (y - self.y) * vx
            if 0 < along < min(hypot(dx, dy), 2.25) and abs(across) < 1.12:
                sign = 1 if across > 0 else -1
                vx, vy = -vy * sign, vx * sign
                break
        if hypot(dx, dy) < 0.24:
            return self.stop()
        self.set_velocity(vx, vy)

    def front_is_clear(self):
        x, y = self.x + cos(self.direction), self.y + sin(self.direction)
        return (
            0.4 < x < 17.6
            and 0.4 < y < 11.6
            and all(hypot(x - a, y - b) > 1 for a, b in self.walls)
        )

    def nearest_enemy(self):
        return min(self.enemies, key=lambda a: distance(self, a), default=None)

    def enemy_ahead(self):
        return self._clear

    def nearest_charger(self):
        return self.charger

    def target(self):
        return self._target

    def installed(self, ability):
        return ability in self.modules

    def plasma(self):
        self._ability = "plasma"

    def ready(self, ability):
        return ability in self.available

    def shoot(self, target=None):
        self._aim = None if target is None else int(target.id)
        self._ability = "shoot"

    def shield(self):
        self._ability = "shield"

    def boost(self):
        self._ability = "boost"

    def repair(self):
        self._ability = "repair"


COST = {
    "plasma": (16, 9),
    "shoot": (7, 5),
    "shield": (18, 30),
    "boost": (13, 22),
    "repair": (21, 40),
}


class Body:
    def __init__(self, i, team, design, start, seed, debug):
        self.id, self.team = i, team
        self.model = design["model"]
        self.upgrades = set(design["upgrades"])
        self.x, self.y = self.start = start
        self.angle = 0 if self.x < 9 else pi
        self.vx = self.vy = 0
        self.hp, self.speed = ROBOTS[self.model][2:4]
        self.hp += 15 * ("armor" in self.upgrades)
        self.parts = design.get("parts", {})
        self.mass = design.get("mass", 40)
        self.power = design.get("power", 40)
        self.capacity = design.get("capacity", 100)
        self.hp += design.get("hull", 0)
        self.mx = self.my = 0
        self.max_hp = self.hp
        self.speed *= 1.1 if "motor" in self.upgrades else 1
        self.speed *= (self.power / self.mass) ** 0.5
        self.energy = self.capacity
        self.shield = self.boost = self.respawn = 0
        self.cool = {}
        self.actions = {"shoot", "shield"} | ({"boost", "repair"} & self.upgrades)
        if "weapon" in self.parts:
            self.actions.remove("shoot")
            self.actions.add("plasma")
        if design.get("expert"):
            self.actions.add("boost")
        self.program = Project(design["files"], seed, debug)
        self.pilot = Pilot()
        self.travel = self.damage = self.spent = self.collected = 0

    def public(self):
        return SimpleNamespace(
            x=self.x, y=self.y, hp=self.hp, id=self.id, team=self.team
        )

    def frame(self):
        return [
            round(self.x, 3),
            round(self.y, 3),
            round(self.angle, 3),
            max(0, self.hp),
            int(self.energy),
            self.shield > 0,
            self.boost > 0,
        ]


class Battle:
    def __init__(
        self,
        designs,
        mode="duel",
        arena=0,
        seed=1,
        intro=False,
        debug=False,
        limit=LIMIT,
        reverse=False,
    ):
        self.mode, self.arena, self.seed = mode, arena, seed
        self.designs = list(designs)
        if mode == "team":
            self.designs += [
                spec("nova", RIVAL, name="Echo"),
                spec("nova", RIVAL, name="Pixel"),
            ]
        if mode == "boss":
            self.designs.insert(1, spec("atlas", TITAN, name="Titan"))
        self.intro = intro
        self.rng = Random(seed)
        self.t = 0
        self.limit = limit * HZ
        self.overtime_reset = False
        self.hazard = (0, 0)
        self.charge = (9, 3)
        self.gate = 2
        self.radius = 11
        self.track = [(5, 2), (14, 2), (12, 10), (4, 10)]
        self.gems = [(3, 3), (15, 9), (9, 6), (15, 3), (3, 9)]
        self.score = [0, 0]
        self.cores = [point(1, 6), point(17, 6)]
        self.health = [100, 100]
        self.events = []
        self.frames = []
        self.winner = None
        self.ended = False
        starts = [(2, 6), (16, 6), (2, 9), (16, 9)]
        if mode == "race":
            starts[0], starts[1] = (3, 6), (7, 6)
        if reverse and mode != "boss":
            starts[0], starts[1] = starts[1], starts[0]
            starts[2], starts[3] = starts[3], starts[2]
            if mode == "base":
                self.cores.reverse()
        self.bots = [
            Body(i, i % 2, d, starts[i], seed, debug and i == 0)
            for i, d in enumerate(self.designs)
        ]
        if mode == "boss":
            self.bots[1].hp = self.bots[1].max_hp = 270
        self.roll()
        self.record()

    def roll(self):
        rng = self.rng
        self.gate = rng.choice([2, 4, 8, 10])
        self.charge = (rng.choice([3, 6, 12, 15]), rng.choice([2, 6, 10]))
        self.hazard = (rng.uniform(3, 15), rng.uniform(2, 10))
        if self.mode == "survival":
            alive = [b for b in self.bots if b.hp > 0]
            if alive:
                b = rng.choice(alive)
                self.hazard = (b.x, b.y)
        if self.intro:
            self.gate = 2
        self.next_roll = self.t + rng.randint(12, 30)

    @property
    def walls(self):
        return list(TERRAIN[self.arena][1]) + [(9, self.gate + 0.58 * sin(self.t / 5))]

    def objective(self, b):
        if self.t >= self.limit:
            return point(*CENTER)
        if self.mode == "zone":
            return point(*CENTER)
        if self.mode == "race":
            return point(*self.track[min(3, self.score[b.team])])
        if self.mode == "base":
            core = self.cores[1 - b.team]
            return point(core.x, core.y)
        if self.mode == "crystals":
            return min((point(*g) for g in self.gems), key=lambda p: distance(p, b))
        if self.mode == "survival":
            x, y = unit(b.x - self.hazard[0], b.y - self.hazard[1])
            return point(9 + x * 4, 6 + y * 3)
        return b.pilot.nearest_enemy()

    def aim(self, b, selected=None):
        candidates = [p for p in self.bots if p.team != b.team and p.hp > 0]
        if self.mode == "base" and self.t < self.limit:
            candidates.insert(0, self.cores[1 - b.team])
        if selected is not None:
            candidates = [o for o in candidates if getattr(o, "id", -1) == selected]
        for o in sorted(candidates, key=lambda x: distance(x, b)):
            if distance(o, b) <= 7 and all(
                segment(b, o, x, y) > 0.57 for x, y in self.walls
            ):
                return o

    def decide(self, b):
        p = b.pilot
        p._velocity = p._ability = p._aim = None
        p._turn = 0
        p.time, p.tick, p.mode = self.t * DT, self.t, self.mode
        p.x, p.y, p.direction, p.hp, p.max_hp, p.energy = (
            b.x,
            b.y,
            b.angle,
            b.hp,
            b.max_hp,
            b.energy,
        )
        p.sudden_death = self.t >= self.limit
        p.radius = self.radius
        p.remaining = max(0, (self.limit - self.t) * DT)
        p.walls = self.walls
        p.crystals = (
            [point(x, y) for x, y in self.gems] if self.mode == "crystals" else []
        )
        p.gates = [point(x, y) for x, y in self.track] if self.mode == "race" else []
        p.speed, p.team, p.id = b.speed, b.team, b.id
        p.enemies = [o.public() for o in self.bots if o.hp > 0 and b.team != o.team]
        p.allies = [
            o.public()
            for o in self.bots
            if o is not b and o.hp > 0 and b.team == o.team
        ]
        p.charger, p.storm = point(*self.charge), point(*self.hazard)
        p.score, p.other_score = self.score[b.team], self.score[1 - b.team]
        p._clear = self.aim(b) is not None
        p._target = self.objective(b)
        p.modules = tuple(sorted(b.actions))
        p.mass, p.capacity = b.mass, b.capacity
        p.radar = (
            [
                point(o.x + o.vx * 0.5, o.y + o.vy * 0.5)
                for o in self.bots
                if o.team != b.team and o.hp > 0
            ]
            if "head" in b.parts
            else []
        )
        p.available = tuple(
            a
            for a in sorted(b.actions)
            if b.energy >= COST[a][0] and self.t >= b.cool.get(a, 0)
        )
        b.program.call(p)
        if b.program.error:
            p._velocity, p._turn, p._ability = (0, 0), 0, None

    def move(self, b):
        p = b.pilot
        if p._velocity is not None:
            b.vx, b.vy = p._velocity
            if b.vx or b.vy:
                b.angle = atan2(b.vy, b.vx)
        if p._turn:
            b.angle += p._turn
            b.vx, b.vy = -b.vy * sin(p._turn), b.vx * sin(p._turn)
        step = b.speed * DT * (1.75 if b.boost else 1)
        ox, oy = b.x, b.y
        response = min(1, 0.68 * b.power / b.mass)
        b.mx += (b.vx - b.mx) * response
        b.my += (b.vy - b.my) * response
        drain = hypot(b.mx, b.my) * 0.35 * (b.power / 40) ** 2
        if drain > b.energy:
            step = 0
        else:
            b.energy -= drain
        x, y = ox + b.mx * step, oy + b.my * step
        for wx, wy in self.walls:
            if hypot(x - wx, y - wy) < 0.98:
                vx, vy = unit(x - wx, y - wy)
                x, y = wx + vx * 0.98, wy + vy * 0.98
        b.x, b.y = min(17.5, max(0.5, x)), min(11.5, max(0.5, y))
        b.travel += distance(b, point(ox, oy))

    def ability(self, b, damage):
        a = b.pilot._ability
        if a not in b.pilot.available:
            return
        cost, cool = COST[a]
        if a in ("shoot", "plasma"):
            target = self.aim(b, b.pilot._aim)
            if not target:
                return
            amount = (22 if a == "plasma" else 10) + 2 * ("beam" in b.upgrades)
            if isinstance(target, Body):
                damage[target.id].append((amount, b))
            else:
                self.health[1 - b.team] = max(0, self.health[1 - b.team] - amount)
                b.damage += amount
            self.events.append(["shot", b.id, target.x, target.y])
        elif a == "repair":
            b.hp = min(b.max_hp, b.hp + 12)
        elif a == "boost":
            b.boost = 5
        elif a == "shield":
            b.shield = 9
        b.energy -= cost
        b.spent += cost
        b.cool[a] = self.t + cool

    def lead(self, values):
        if values[0] != values[1]:
            self.winner = int(values[1] > values[0])
            self.ended = True

    def resolve(self):
        alive = [b for b in self.bots if b.hp > 0]
        teams = {b.team for b in alive}
        mode = self.mode
        if self.t >= self.limit or mode in ("duel", "team", "survival", "boss"):
            if not teams and self.t < self.limit and mode != "boss":
                # A double knockout starts overtime instead of deciding by update order.
                self.limit = self.t + 1
                self.overtime_reset = True
                return
            if len(teams) < 2:
                self.ended = True
                self.winner = next(iter(teams), None)
                return
        elif mode == "zone":
            here = {b.team for b in alive if distance(b, point(*CENTER)) < 2}
            if len(here) == 1:
                self.score[here.pop()] += DT
            if max(self.score) >= 10:
                self.lead(self.score)
        elif mode == "race":
            for b in alive:
                if distance(b, self.objective(b)) < 1:
                    self.score[b.team] += 1
                    b.collected += 1
            if max(self.score) >= 4:
                self.lead(self.score)
                if not self.ended:
                    self.limit = self.t + 1
        elif mode == "crystals":
            for g in self.gems[:]:
                near = [b for b in alive if distance(b, point(*g)) < 0.8]
                if len(near) == 1:
                    self.score[near[0].team] += 1
                    near[0].collected += 1
                    self.gems.remove(g)
                    choices = [
                        (x, y)
                        for x in range(2, 17, 2)
                        for y in range(2, 11, 2)
                        if all(
                            hypot(x - i, y - j) > 1.3
                            for i, j in self.walls + self.gems + [g]
                        )
                    ]
                    self.gems.append(self.rng.choice(choices))
            if max(self.score) >= 5:
                self.lead(self.score)
                if not self.ended:
                    self.limit = self.t + 1
        elif mode == "base":
            self.score = [100 - h for h in self.health[::-1]]
            if min(self.health) <= 0:
                self.lead(self.score)
                if not self.ended:
                    self.limit = self.t + 1
        if self.t == self.limit - 1:
            if mode == "boss":
                self.winner = 1
                self.ended = True
            else:
                self.lead(self.score)
        if self.t + 1 >= self.limit + EXTRA * HZ:
            self.lead([sum(b.hp for b in alive if b.team == i) for i in range(2)])
            self.ended = True

    def record(self):
        p = self.bots[0].program
        self.frames.append(
            dict(
                t=len(self.frames) * DT,
                bots=[b.frame() for b in self.bots],
                gate=round(self.walls[-1][1], 3),
                charge=self.charge,
                storm=self.hazard,
                radius=round(self.radius, 3),
                score=self.score[:],
                gems=self.gems[:] if self.mode == "crystals" else [],
                events=self.events,
                at=p.line,
                output=p.output[:],
                trace=len(p.trace),
            )
        )
        self.events = []

    def run(self):
        while not self.ended:
            if self.t >= self.next_roll:
                self.roll()
            if self.t >= self.limit:
                self.radius = max(
                    0.7, 11 - 10.3 * (self.t - self.limit + 1) / (EXTRA * HZ)
                )
            if self.overtime_reset:
                for b in self.bots:
                    b.hp = b.max_hp
                    b.energy = b.capacity
                    b.mx = b.my = 0
                    b.cool.clear()
                    b.x, b.y = b.start
                    b.shield = b.boost = b.vx = b.vy = 0
                self.overtime_reset = False
            active = []
            for b in self.bots:
                if (
                    b.hp <= 0
                    and b.respawn
                    and self.t == b.respawn
                    and self.t < self.limit
                ):
                    b.hp = b.max_hp
                    b.x, b.y = b.start
                    b.mx = b.my = b.vx = b.vy = b.respawn = 0
                if b.hp > 0:
                    active.append(b)
                    self.decide(b)
            damage = [[] for b in self.bots]
            for b in active:
                self.move(b)
            # Keep chassis apart, including head-on contacts at identical coordinates.
            for i, b in enumerate(active):
                for other in active[i + 1 :]:
                    gap = distance(b, other)
                    if gap < 1.24:
                        dx, dy = unit(other.x - b.x, other.y - b.y) if gap else (1, 0)
                        for body, sign in ((b, -1), (other, 1)):
                            push = sign * (1.24 - gap) / 2
                            body.x = max(0.5, min(17.5, body.x + dx * push))
                            body.y = max(0.5, min(11.5, body.y + dy * push))
            for b in active:
                self.ability(b, damage)
            for b in active:
                for amount, source in damage[b.id]:
                    if not b.shield:
                        b.hp -= amount
                        source.damage += amount
                if self.t >= self.limit and distance(b, point(*CENTER)) > self.radius:
                    b.hp -= 4
                if (
                    not self.intro
                    and distance(b, point(*self.hazard)) < 1.6
                    and not b.shield
                ):
                    b.hp -= 5 if self.mode == "survival" else 1
                if distance(b, point(*self.charge)) < 1:
                    b.energy = min(b.capacity, b.energy + 6)
                b.energy = min(
                    b.capacity, b.energy + (1.5 if "cell" in b.upgrades else 1)
                )
                b.shield = max(0, b.shield - 1)
                b.boost = max(0, b.boost - 1)
                if b.hp <= 0 and self.mode in ("base", "crystals", "zone", "race"):
                    b.respawn = self.t + 16
            self.resolve()
            if any(b.program.error for b in active):
                self.ended = True
                failed = {b.team for b in active if b.program.error}
                self.winner = 1 - failed.pop() if len(failed) == 1 else None
            self.record()
            self.t += 1
        mine = self.bots[0]
        return dict(
            mode=self.mode,
            arena=self.arena,
            name=TERRAIN[self.arena][0],
            seed=self.seed,
            walls=TERRAIN[self.arena][1],
            track=self.track,
            frames=self.frames,
            winner=self.winner,
            designs=[
                {k: v for k, v in d.items() if k != "files"} for d in self.designs
            ],
            trace=mine.program.trace,
            error=mine.program.error,
            faults=[bool(b.program.error) for b in self.bots],
            stats=dict(
                damage=mine.damage,
                spent=mine.spent,
                travel=round(mine.travel, 1),
                collected=mine.collected,
                points=self.score[0],
                hp=max(0, mine.hp),
            ),
        )


def play(
    designs, mode, seed, series=False, arena=0, intro=False, debug=False, limit=LIMIT
):
    wins = [0, 0]
    rounds = []
    for i in range(3 if series else 1):
        r = Battle(
            designs,
            mode,
            (arena + i) % 3,
            seed + i,
            intro,
            debug,
            limit,
            reverse=series and (seed + i) % 2 == 1,
        ).run()
        rounds.append(r)
        if r["winner"] is not None:
            wins[r["winner"]] += 1
        if max(wins) == 2:
            break
    return dict(
        rounds=rounds,
        wins=wins,
        winner=None if wins[0] == wins[1] else int(wins[1] > wins[0]),
    )
