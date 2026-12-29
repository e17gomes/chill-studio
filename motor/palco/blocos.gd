extends "res://estudio.gd"
# Base dos estilos de blocos: braços e pernas retos, que giram no ombro e no quadril.

func set_place(index: int):
    super(index)
    # Cor chapada e clara estoura fácil: menos sol que no 3D comum.
    sun.light_energy *= .8
    env.ambient_light_energy *= .88

func act(a: Dictionary, i: int, spot: int, count: int, x: float, e: float, left: float, c: Dictionary, t: float, key: String):
    super(a, i, spot, count, x, e, left, c, t, key)
    for j in range(2):
        var arm: Node3D = a.arms[j]
        var lift := absf(arm.rotation.z)
        var side := 2 * j - 1
        # O palco abre os braços para o lado; boneco de bloco levanta para a frente.
        arm.rotation = Vector3(arm.rotation.x * .5 - maxf(lift - .28, 0) * 1.12, 0, side * (.03 + .05 * minf(lift, 1.0)))
