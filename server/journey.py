"""One persistent world. Every attempt starts at the entrance to the current map."""

from math import pi

from .program import Project

# The spine joins consecutive rooms at (8*i, 0). Side routes are walkable too.
STORY = [
    (
        "Schrottplatz",
        "Pip",
        "Hier liegt ein kleiner Roboter im Schrott. Sein Antrieb flackert. Ergänze einen Schritt bis zum gelben Ladekern!",
        "Befehle",
        "robot.move()\nrobot.move()",
        "Jedes move() fährt einen Schritt nach vorn.",
        3,
        0,
    ),
    (
        "Alte Presse",
        "Pip",
        "Der Ring ist wieder hell. In der alten Presse steckt ein Sender. Folge dem Weg um die Ecke.",
        "Drehen",
        "robot.move(2)\nrobot.turn_left()\nrobot.move(2)\n# Drehe dich nach Osten und fahre weiter.",
        "Links ist relativ zu deiner Blickrichtung.",
        8,
        -2,
    ),
    (
        "Solardach",
        "Lux",
        "Sammle die Solarzellen ein. Die letzte versorgt unseren Aufzug.",
        "Schleifen",
        "for i in range(3):\n    robot.move()",
        "range(3) wiederholt den eingerückten Befehl dreimal. Folge danach den Zellen.",
        16,
        0,
    ),
    (
        "Flutkanal",
        "Lux",
        "Der Schleusenwart ist verschwunden. Finde den Nothebel hinter dem Knick.",
        "Sensoren",
        "while robot.front_is_clear():\n    robot.move()",
        "Die Schleife endet vor der Wand. Drehe dich dann zum offenen Weg.",
        24,
        0,
    ),
    (
        "Nordpol",
        "Kira",
        "Ein Funkruf führt ins Eis. Die Wächterin bewacht die Brücke. Sie lässt uns nur nach einer Probe durch.",
        "Bedingungen",
        "if robot.front_is_clear():\n    robot.move()\nelse:\n    robot.turn_left()",
        "Teste vor der Bewegung, ob der Weg frei ist.",
        32,
        0,
    ),
    (
        "Kristallmine",
        "Kira",
        "Die Kristalle speichern die Karte des Netzes. Verbinde die beiden Leitungen.",
        "Variablen",
        "schritte = 2\nrobot.move(schritte)",
        "Ändere schritte oder verwende die Variable mehrfach.",
        40,
        0,
    ),
    (
        "Neonmarkt",
        "Ada",
        "Der Markt ist dunkel. Baue einen wiederverwendbaren Weg zum Umspannwerk.",
        "Funktionen",
        "def fahre(n):\n    robot.move(n)\n\nfahre(2)",
        "Rufe fahre mit der passenden Länge je Teilstück auf.",
        48,
        0,
    ),
    (
        "Orbitalhafen",
        "Ada",
        "Der letzte Frachter wartet. Übermittle deine Route und gewinne das Duell gegen den Lotsen.",
        "Listen",
        "wege = [2, 2, 4]\nfor n in wege:\n    robot.move(n)\n    robot.turn_right()",
        "Eine Liste merkt sich mehrere Längen. Prüfe auch die Drehrichtung.",
        56,
        0,
    ),
    (
        "Relais",
        "Echo",
        "Hinter jedem Knick sitzt ein Relais. Nutze Richtungen als Schlüssel für deine Strecke.",
        "Dictionaries",
        'wege = {"O": 2, "S": 2}\nrobot.move(wege["O"])',
        'In wege["O"] findest du die Länge für Osten.',
        64,
        0,
    ),
    (
        "Sternentor",
        "Echo",
        "Die letzte Verbindung fehlt. Programmiere Bolt so, dass er selbst auf den Weg reagiert.",
        "Autonomie",
        "def update(robot):\n    if robot.front_is_clear():\n        robot.move()\n    else:\n        robot.turn_right()",
        "update wird nach jeder Entscheidung neu aufgerufen. Teste an einer Wand auch eine Linksdrehung.",
        72,
        0,
    ),
    (
        "Weltmeisterschaft",
        "Pip",
        "Das Finale! Fahre ins Stadion und besiege mit deinem Team den Titanen.",
        "Strategie",
        "def update(robot):\n    if robot.front_is_clear():\n        robot.move()\n    else:\n        robot.turn_left()",
        "Du kannst Entscheidungen über mehrere Aufrufe mit global speichern.",
        80,
        0,
    ),
]
BOSSES = {0: "Funkmaus", 4: "Wächterin", 7: "Lotse", 10: "Titan"}
DIR = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def initial():
    return dict(
        pos=[0, 0, 0],
        checkpoint=[0, 0, 0],
        stage=0,
        pending=False,
        steps=0,
        taken=[],
        complete=False,
    )


def layout(stage):
    cells = {(x, 0) for x in range(4)}
    for i in range(1, stage + 1):
        a, b = STORY[i - 1][-2:]
        tx, ty = STORY[i][-2:]
        offset = (-2 if i % 2 else 2) if i != 2 else -2
        start = a + 2
        end = tx - 2
        if i >= 3:
            start = a + [1, 2, 3][i % 3]
            end = tx - [1, 2][i % 2]
        corners = [
            (a, b),
            (start, b),
            (start, offset),
            (end, offset),
            (end, ty),
            (tx, ty),
        ]
        if i in (6, 8, 10):
            corners = [
                (a, b),
                (a + 1, b),
                (a + 1, -2),
                (a + 4, -2),
                (a + 4, 2),
                (a + 7, 2),
                (a + 7, ty),
                (tx, ty),
            ]
        for (x, y), (u, v) in zip(corners, corners[1:]):
            for cx in range(min(x, u), max(x, u) + 1):
                for cy in range(min(y, v), max(y, v) + 1):
                    cells.add((cx, cy))
    return cells


def pickups(stage):
    cells = layout(stage)
    # Place one chip at each bend. Rewards are tracked separately from visibility.
    return sorted(
        [x, y]
        for x, y in cells
        if y
        and any((x + dx, y) in cells for dx in (-1, 1))
        and any((x, y + dy) in cells for dy in (-1, 1))
        and (x, y) not in [s[-2:] for s in STORY]
    )


class Halt(BaseException):
    pass


def map_start(world):
    stage = world["stage"]
    if not stage:
        return [0, 0, 0]
    x, y = STORY[stage - 1][-2:]
    checkpoint = world["checkpoint"]
    # Older completed saves point at the final goal instead of its entrance.
    direction = checkpoint[2] if checkpoint[:2] == [x, y] else 0
    return [x, y, direction]


def map_chips(world):
    # A sensor must see the same chips on retries, even after a partial run.
    stage = world["stage"]
    earlier = pickups(stage - 1) if stage else []
    return [p for p in pickups(stage) if p not in earlier or p not in world["taken"]]


def travel(world, files, debug=False):
    stage = world["stage"]
    goal = STORY[stage][-2:]
    cells = layout(stage)
    left = map_chips(world)
    previously_taken = len(world["taken"])
    pos = map_start(world)
    world["steps"] = 0
    program = Project(files, 0, debug)
    frames = []
    error = None
    arrived = False

    def frame():
        frames.append(
            dict(
                t=len(frames) * 0.32,
                bots=[[pos[0], pos[1], pos[2] * pi / 2, 100, 100, False, False]],
                at=program.line,
                output=program.output[:],
                trace=len(program.trace),
                events=[],
                chips=left[:],
            )
        )

    class Walker:
        @property
        def x(self):
            return pos[0]

        @property
        def y(self):
            return pos[1]

        @property
        def direction(self):
            return "OSWN"[pos[2]]

        def front_is_clear(self):
            dx, dy = DIR[pos[2]]
            return (pos[0] + dx, pos[1] + dy) in cells

        def at_goal(self):
            return tuple(pos[:2]) == goal

        def chip_ahead(self):
            dx, dy = DIR[pos[2]]
            return [pos[0] + dx, pos[1] + dy] in left

        def move(self, n=1):
            nonlocal arrived
            if type(n) is not int or not 1 <= n <= 100:
                raise ValueError("Wähle eine ganze Strecke von 1 bis 100.")
            for _ in range(n):
                if not self.front_is_clear():
                    raise ValueError(
                        "Hier endet der Weg. Prüfe die Blickrichtung oder drehe dich."
                    )
                dx, dy = DIR[pos[2]]
                pos[0] += dx
                pos[1] += dy
                world["steps"] += 1
                if pos[:2] in left:
                    left.remove(pos[:2])
                    if pos[:2] not in world["taken"]:
                        world["taken"].append(pos[:2])
                frame()
                if self.at_goal() and not world["pending"] and not world["complete"]:
                    arrived = True
                    raise Halt()
                if len(frames) >= 160:
                    raise Halt()

        def turn_left(self):
            self.turn_right(-1)

        def turn_right(self, amount=1):
            if type(amount) is not int:
                raise ValueError("Ganze Vierteldrehungen verwenden.")
            pos[2] = (pos[2] + amount) % 4
            frame()
            if len(frames) >= 160:
                raise Halt()

    frame()
    pilot = Walker()
    try:
        for _ in range(160):
            program.call(pilot, required=False)
            if program.error or not program.callback or len(frames) >= 160:
                break
    except Halt:
        pass
    world["pos"] = pos
    if arrived:
        if stage < len(STORY) - 1:
            world["checkpoint"] = pos[:]
        world["pending"] = stage in BOSSES
        if not world["pending"]:
            advance(world)
    elif program.error:
        error = program.error
    elif len(frames) >= 160:
        error = dict(
            at=program.line, message="Pause nach 160 Schritten. Prüfe deine Schleife."
        )
    return dict(
        world=world,
        arrived=arrived,
        frames=frames,
        trace=program.trace,
        error=error,
        mode="story",
        collected=len(world["taken"]) - previously_taken,
        goal=goal,
        cells=sorted(cells),
        stage=stage,
    )


def advance(world):
    world["pending"] = False
    world["steps"] = 0
    if world["stage"] == len(STORY) - 1:
        world["complete"] = True
    else:
        world["stage"] += 1
