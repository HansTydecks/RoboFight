BUILD = {
    "chassis": "standard",
    "weapons": ["laser"],
    "modules": ["radar", "shield"],
}


def update(robot):
    ziel = robot.nearest_enemy()
    if not ziel:
        return robot.turn_right()

    if robot.enemy_ahead():
        if robot.ready("laser"):
            return robot.shoot()
        return robot.wait()

    if ziel["richtung"]:
        return robot.face(ziel["richtung"])

    weg = robot.path_to(ziel["x"], ziel["y"])
    if weg and weg != robot.dir:
        return robot.face(weg)
    if robot.front_is_clear():
        return robot.move()
    robot.turn_left()
