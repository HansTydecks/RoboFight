BUILD = {
    "chassis": "scout",
    "weapons": ["laser"],
    "modules": ["radar", "turbo"],
}


def update(robot):
    ziel = robot.nearest_enemy()
    if not ziel:
        return robot.turn_left()
    if robot.enemy_ahead():
        return robot.shoot()
    if ziel["richtung"]:
        return robot.face(ziel["richtung"])

    weg = robot.path_to(ziel["x"], ziel["y"])
    if weg and weg != robot.dir:
        return robot.face(weg)
    if ziel["distanz"] > 4 and robot.ready("dash"):
        return robot.dash()
    robot.move()
