extends Node3D
# Palco montado a partir das descrições: elenco, lugares e cenas vêm prontos no palco.json.
var slots := [[0.0], [-1.08, 1.08], [-1.75, 0.0, 1.75], [-2.4, -.8, .8, 2.4]]
var span := [9.6, 11.8, 15.2, 19.5]
const FADE = .22
const HEAD_QUAD = .56
const Desenho = preload("res://desenho.gd")
var data: Dictionary
var tick := 0
var offset := 0.0
var cam := Camera3D.new()
var env := Environment.new()
var sun := DirectionalLight3D.new()
var place := Node3D.new()
var curtain := ColorRect.new()
var cast: Array = []
var weather: Array = []
var mats := {}
var unit := {}
var active_place := -1
var flat := false
var veil := ColorRect.new()

func _ready():
    offset = float(data.get("quadro", 0.0))
    flat = data.get("visual") == "2d"
    var world := WorldEnvironment.new()
    world.environment = env
    add_child(world)
    env.background_mode = Environment.BG_COLOR
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    add_child(sun)
    sun.rotation_degrees = Vector3(-44, -32, 0)
    sun.shadow_enabled = true
    var rim := DirectionalLight3D.new()
    add_child(rim)
    rim.rotation_degrees = Vector3(-25, 150, 0)
    rim.light_color = Color("ffdb8c")
    rim.light_energy = .5
    add_child(place)
    var paper := CanvasLayer.new()
    add_child(paper)
    for person in data.elenco:
        if not flat:
            cast.append(build_quad(person) if person.get("quatro", false) else build_actor(person))
            continue
        # No 2D o personagem é desenho puro; o nó 3D só guarda onde ele está.
        var doll: Node2D = Desenho.new()
        doll.setup(person)
        paper.add_child(doll)
        cast.append({"root": group(self, 0, 0, 0), "doll": doll, "tall": float(person.altura) * (.68 if person.get("quatro", false) else 1.0)})
    add_child(cam)
    cam.fov = 38
    if flat:
        cam.projection = Camera3D.PROJECTION_ORTHOGONAL
    var layer := CanvasLayer.new()
    layer.layer = 2
    add_child(layer)
    layer.add_child(veil)
    veil.size = Vector2(720, 1280)
    layer.add_child(curtain)
    curtain.size = Vector2(720, 1280)
    curtain.color = Color(0, 0, 0, 0)
    pose(offset)

func _process(_delta):
    var t := offset + tick / 24.0
    pose(floorf(t * 12 + .001) / 12.0 if flat else t) # desenho 2D anda a 12 quadros
    tick += 1

# ---------- formas ----------
func group(parent, x, y, z) -> Node3D:
    var n := Node3D.new()
    parent.add_child(n)
    n.position = Vector3(x, y, z)
    return n

func paint(c: String, glow := false) -> StandardMaterial3D:
    var key := c + str(glow)
    if not mats.has(key):
        var m := StandardMaterial3D.new()
        m.albedo_color = Color(c)
        m.roughness = .5
        if flat:
            m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
        elif glow:
            m.emission_enabled = true
            m.emission = Color(c)
            m.emission_energy_multiplier = .8
        mats[key] = m
    return mats[key]

func mesh_for(kind: String) -> Mesh:
    if not unit.has(kind):
        match kind:
            "box": unit[kind] = BoxMesh.new()
            "tube":
                unit[kind] = CylinderMesh.new()
                unit[kind].top_radius = .5
                unit[kind].height = 1.0
            "cone":
                unit[kind] = CylinderMesh.new()
                unit[kind].top_radius = 0.0
                unit[kind].height = 1.0
            "ring":
                unit[kind] = TorusMesh.new()
                unit[kind].inner_radius = .39
                unit[kind].outer_radius = .5
            _:
                unit[kind] = SphereMesh.new()
                unit[kind].radial_segments = 28
                unit[kind].rings = 14
    return unit[kind]

func shape(parent, kind: String, pos: Vector3, size: Vector3, c: String, glow := false) -> MeshInstance3D:
    var n := MeshInstance3D.new()
    parent.add_child(n)
    n.mesh = mesh_for(kind)
    n.position = pos
    n.scale = size
    n.material_override = paint(c, glow)
    return n

func tone(c: String, amount: float) -> String:
    var k := Color(c)
    return (k.lightened(amount) if amount > 0 else k.darkened(-amount)).to_html(false)

# ---------- elenco ----------
func build_actor(p: Dictionary) -> Dictionary:
    var root := group(self, 0, 0, 0)
    root.scale = Vector3.ONE * float(p.altura)
    var hips := group(root, 0, 0, 0)
    var solid := "box" if p.bloco or p.especie == "robo" else "ball"
    var skin: String = p.pele
    var suit: String = p.roupa_cor if p.roupa != "nenhum" else skin
    var wide := float(p.largura)
    var ghost: bool = p.especie == "fantasma"
    # tronco
    shape(hips, solid, Vector3(0, 1.16, 0), Vector3(1.02 * wide, 1.07, .68 * wide), suit)
    shape(hips, "tube", Vector3(0, 1.62, 0), Vector3(.4, .36, .4), skin)
    match p.roupa:
        "vestido", "robe":
            shape(hips, "cone", Vector3(0, .92, 0), Vector3(1.55 * wide, 1.35, 1.2 * wide), suit)
            shape(hips, "ring", Vector3(0, 1.06, 0), Vector3(1.02 * wide, .6, .78 * wide), tone(suit, .3))
        "terno":
            shape(hips, "box", Vector3(0, 1.36, .3 * wide), Vector3(.3, .42, .1), "f7f3ea")
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * .19, 1.36, .33 * wide), Vector3(.13, .46, .08), tone(suit, -.35)).rotation.z = s * -.3
            shape(hips, "box", Vector3(0, 1.3, .37 * wide), Vector3(.09, .32, .05), "dd2540")
        "macacao":
            shape(hips, "ball", Vector3(0, 1.38, .02), Vector3(.96 * wide, .66, .72 * wide), "fff1cf")
            shape(hips, "box", Vector3(0, 1.22, .34 * wide), Vector3(.5, .34, .08), suit)
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * .22, 1.45, .3 * wide), Vector3(.1, .34, .08), suit)
                shape(hips, "ball", Vector3(s * .22, 1.36, .4 * wide), Vector3(.09, .09, .06), "f0b92e")
        "jaqueta":
            shape(hips, "box", Vector3(0, 1.2, .335 * wide), Vector3(.2, .74, .06), "f7f3ea")
            for s in [-1, 1]:
                shape(hips, "ball", Vector3(s * .2, 1.58, .2), Vector3(.38, .2, .34), tone(suit, -.25))
        "armadura":
            shape(hips, "box", Vector3(0, 1.3, .3 * wide), Vector3(.55, .5, .14), tone(suit, .3))
            for s in [-1, 1]:
                shape(hips, "ball", Vector3(s * .56 * wide, 1.5, 0), Vector3(.46, .4, .46), tone(suit, .2))
        "camisa":
            shape(hips, "ring", Vector3(0, 1.6, 0), Vector3(.6, .5, .54), tone(suit, .35))
    # pernas e braços
    var legs: Array = []
    var arms: Array = []
    for s in [-1, 1]:
        var leg := group(hips, s * .27 * wide, .82, 0)
        if not ghost:
            shape(leg, "box" if p.bloco else "tube", Vector3(0, -.3, 0), Vector3(.32, .64, .32), p.calca if p.roupa not in ["vestido", "robe", "nenhum"] else skin)
            shape(leg, solid, Vector3(0, -.66, .1), Vector3(.42, .28, .62), p.sapato)
            shape(leg, solid, Vector3(0, -.74, .1), Vector3(.44, .13, .64), "2b2740")
        legs.append(leg)
        var arm := group(hips, s * .5 * wide, 1.46, 0)
        shape(arm, solid, Vector3(0, -.3, 0), Vector3(.32, .76, .34), "fff1cf" if p.roupa == "macacao" else suit)
        shape(arm, solid, Vector3(0, -.68, 0), Vector3(.31, .32, .31), skin)
        arms.append(arm)
    if ghost:
        shape(hips, "cone", Vector3(0, .62, 0), Vector3(1.3, -1.1, 1.0), skin)
    # cabeça
    var head := group(hips, 0, 2.34, 0)
    head.scale = Vector3.ONE * .8
    build_head(head, p, solid)
    var face := build_face(head, p)
    var gear := {"mochila": null}
    for item in p.acessorios:
        accessory(hips, head, arms, item.tipo, item.cor if item.cor != "" else p.cabelo_cor, wide)
    tail(hips, p.especie, skin)
    return {"root": root, "hips": hips, "head": head, "legs": legs, "arms": arms, "face": face, "slot": 0.0, "tall": float(p.altura), "gear": gear}

# Bicho em quatro patas: braços e pernas viram as patas da frente e de trás.
func build_quad(p: Dictionary) -> Dictionary:
    var root := group(self, 0, 0, 0)
    root.scale = Vector3.ONE * float(p.altura)
    var hips := group(root, 0, 0, 0)
    var skin: String = p.pele
    var coat: String = p.roupa_cor if p.roupa != "nenhum" else skin
    var wide := float(p.largura)
    var solid := "box" if p.bloco else "ball"
    shape(hips, solid, Vector3(0, .98, -.3), Vector3(.82 * wide, .8, 1.6), coat)
    var legs := []
    var arms := []
    for z in [.2, -.8]:
        for s in [-1, 1]:
            var leg := group(hips, s * .25 * wide, .8, z)
            shape(leg, "box" if p.bloco else "tube", Vector3(0, -.36, 0), Vector3(.24, .76, .24), skin)
            shape(leg, "box", Vector3(0, -.71, .05), Vector3(.28, .18, .36), tone(skin, -.14))
            (arms if z > 0 else legs).append(leg)
    var neck := group(hips, 0, 1.58, .5)
    var head := group(neck, 0, 0, 0)
    head.scale = Vector3.ONE * HEAD_QUAD
    var face := quad_head(head, p)
    # Deitado: o que ia nas costas fica em cima do corpo, e o cachecol, no pescoço.
    var gear := group(hips, 0, .98, -1.45)
    gear.rotation.x = PI / 2
    for item in p.acessorios:
        accessory(gear, head, arms, item.tipo, item.cor if item.cor != "" else p.cabelo_cor, wide)
    tail(group(hips, -.3, .25, -.62), p.especie, skin)
    return {"root": root, "hips": hips, "neck": neck, "head": head, "legs": legs, "arms": arms, "face": face, "tall": float(p.altura) * .68}

func quad_head(h: Node3D, p: Dictionary) -> Dictionary:
    build_head(h, p, "box" if p.bloco else "ball")
    return build_face(h, p)

func prop(parent, pos: Vector3, size: Vector3, c: String) -> Node3D:
    return shape(parent, "box", pos, size, c)

func front(p: Dictionary) -> float:
    return .76 if p.bloco or p.especie == "robo" else .7

func build_head(h: Node3D, p: Dictionary, solid: String):
    var skin: String = p.pele
    var dark := tone(skin, -.22)
    var light := tone(skin, .35)
    var size := Vector3(1.66, 1.8, 1.5)
    match p.especie:
        "banana": size = Vector3(1.4, 2.3, 1.45)
        "abacaxi": size = Vector3(1.55, 2.0, 1.48)
        "tomate", "laranja", "maca": size = Vector3(1.85, 1.68, 1.55)
        "melancia": size = Vector3(1.95, 1.75, 1.55)
        "limao": size = Vector3(1.6, 1.9, 1.48)
        "sapo", "monstro": size = Vector3(1.95, 1.55, 1.5)
        "robo": size = Vector3(1.66, 1.5, 1.45)
        "alien": size = Vector3(1.9, 1.75, 1.5)
    shape(h, solid, Vector3.ZERO, size, skin)
    if p.fruta:
        fruit(h, p.especie, skin, size)
    match p.especie:
        "gato", "raposa":
            for s in [-1, 1]:
                shape(h, "cone", Vector3(s * .54, .92, 0), Vector3(.62, .8, .36), skin).rotation.z = -s * .3
                shape(h, "cone", Vector3(s * .53, .89, .1), Vector3(.36, .52, .24), "ffb3bd" if p.especie == "gato" else "2b2740").rotation.z = -s * .3
                for k in [-1, 0, 1]:
                    shape(h, "box", Vector3(s * .78, -.28 + k * .1, .52), Vector3(.5, .025, .025), "f7f3ea").rotation.z = s * k * .2
            muzzle(h, "f7f3ea", "ef7d8f" if p.especie == "gato" else "2b2740", .72)
        "cachorro":
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .86, .1, 0), Vector3(.42, 1.15, .6), dark).rotation.z = s * .2
            muzzle(h, light, "2b2740", .9)
        "coelho":
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .36, 1.42, 0), Vector3(.4, 1.4, .3), skin).rotation.z = -s * .16
                shape(h, "ball", Vector3(s * .36, 1.42, .1), Vector3(.2, 1.05, .2), "ffb3bd").rotation.z = -s * .16
            muzzle(h, "ffffff", "ef7d8f", .62)
        "urso", "leao", "rato":
            if p.especie == "leao":
                for k in range(14):
                    var a := k * TAU / 14
                    shape(h, "ball", Vector3(cos(a) * .92, sin(a) * .95, -.2), Vector3(.62, .62, .6), "a8551f")
            var ear := .85 if p.especie == "rato" else .52
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .68, .8, 0), Vector3(ear, ear, .3), skin)
                shape(h, "ball", Vector3(s * .68, .8, .1), Vector3(ear * .6, ear * .6, .2), "ffb3bd" if p.especie == "rato" else light)
            muzzle(h, light, "2b2740" if p.especie != "rato" else "ef7d8f", .8)
        "porco":
            for s in [-1, 1]:
                shape(h, "cone", Vector3(s * .58, .86, .1), Vector3(.5, .5, .26), dark).rotation.z = -s * .5
            shape(h, "tube", Vector3(0, -.08, .8), Vector3(.52, .26, .4), dark).rotation.x = PI / 2
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .11, -.08, .93), Vector3(.1, .15, .06), "8c3d52")
        "sapo":
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .48, .66, .22), Vector3(.72, .7, .7), skin)
        "passaro":
            shape(h, "cone", Vector3(0, -.06, .95), Vector3(.44, .55, .34), "ffab2e").rotation.x = PI / 2
            for k in [-1, 0, 1]:
                shape(h, "ball", Vector3(k * .14, 1.02 - abs(k) * .08, 0), Vector3(.18, .55, .18), dark).rotation.z = -k * .4
        "dragao":
            for s in [-1, 1]:
                shape(h, "cone", Vector3(s * .5, 1.02, -.1), Vector3(.28, .66, .28), "fff1cf").rotation.z = -s * .35
                shape(h, "ball", Vector3(s * .14, -.02, 1.02), Vector3(.09, .09, .06), dark)
            for k in range(4):
                shape(h, "cone", Vector3(0, .95 - k * .3, -.4 - k * .13), Vector3(.3, .46, .3), "ffb43b")
            shape(h, "ball", Vector3(0, -.14, .68), Vector3(.85, .44, .74), light)
        "unicornio":
            shape(h, "cone", Vector3(0, 1.2, .35), Vector3(.28, .95, .28), "ffd866").rotation.x = .3
            for k in range(6):
                shape(h, "ball", Vector3(.12 * sin(k), 1.0 - k * .28, -.55), Vector3(.52, .5, .5), ["f673ad", "b69aee", "8fd0ff"][k % 3])
            muzzle(h, "ffdbe8", "c77c9c", .66)
        "robo":
            shape(h, "box", Vector3(0, -.02, .7), Vector3(1.45, 1.12, .1), "23283c")
            shape(h, "tube", Vector3(0, .95, 0), Vector3(.08, .5, .08), "2b2740")
            shape(h, "ball", Vector3(0, 1.25, 0), Vector3(.26, .26, .26), "ff5a5a", true)
            for s in [-1, 1]:
                shape(h, "tube", Vector3(s * .88, 0, 0), Vector3(.44, .18, .44), dark).rotation.z = PI / 2
        "alien":
            for s in [-1, 1]:
                shape(h, "tube", Vector3(s * .35, 1.05, 0), Vector3(.07, .6, .07), dark).rotation.z = -s * .35
                shape(h, "ball", Vector3(s * .46, 1.36, 0), Vector3(.24, .24, .24), "ffe066", true)
        "monstro":
            for s in [-1, 1]:
                shape(h, "cone", Vector3(s * .62, .82, 0), Vector3(.3, .62, .3), "fff1cf").rotation.z = -s * .5
                shape(h, "cone", Vector3(s * .16, -.43, .72), Vector3(.12, -.2, .08), "ffffff")
            for k in range(7):
                shape(h, "ball", Vector3(cos(k * .9) * .8, .2 + sin(k * 1.7) * .5, -.35), Vector3(.45, .45, .45), dark)
        "esqueleto":
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .3, .14, .62), Vector3(.56, .66, .3), "2b2740")
        "humano":
            for s in [-1, 1]:
                shape(h, solid, Vector3(s * .82, -.08, 0), Vector3(.24, .34, .2), skin)
            shape(h, "ball", Vector3(0, -.06, front(p) + .05), Vector3(.17, .15, .16), dark)
    hair(h, p, solid)

func muzzle(h: Node3D, c: String, nose: String, w: float):
    shape(h, "ball", Vector3(0, -.26, .58), Vector3(w, .52, .44), c)
    shape(h, "ball", Vector3(0, -.07, .8), Vector3(.2, .14, .12), nose)

func fruit(h: Node3D, kind: String, skin: String, size: Vector3):
    var dark := tone(skin, -.2)
    if kind in ["framboesa", "uva", "morango", "abacaxi", "laranja"]:
        for k in range(110):
            var y := 1.0 - 2.0 * (k + .5) / 110
            var a := k * 2.39996
            var v := Vector3(cos(a) * sqrt(1 - y * y), y, sin(a) * sqrt(1 - y * y))
            # o rosto fica liso para olhos e boca aparecerem
            if v.z > .72 or (v.z > .35 and absf(v.x) < .72 and absf(v.y) < .55):
                continue
            var at := v * size * .5
            if kind in ["framboesa", "uva"]:
                shape(h, "ball", at * .97, Vector3.ONE * (.34 if kind == "uva" else .27), skin if k % 3 else tone(skin, .14))
            elif kind == "morango":
                shape(h, "ball", at, Vector3(.07, .12, .07), "ffe28a")
            elif kind == "abacaxi":
                shape(h, "cone", at, Vector3(.16, .16, .16), dark)
            elif k % 2:
                shape(h, "ball", at, Vector3(.045, .045, .045), dark)
    if kind == "pera":
        shape(h, "ball", Vector3(0, -.32, -.03), Vector3(1.95, 1.35, 1.5), skin)
        shape(h, "ball", Vector3(0, .62, 0), Vector3(1.1, 1.15, 1.0), skin)
    if kind == "melancia":
        for k in range(9):
            var a := PI * .15 + k * PI * 1.7 / 9 + PI * .5
            shape(h, "ball", Vector3(sin(a) * .42, 0, cos(a) * .32), Vector3(.8, 1.66, .8), dark if k % 2 else skin)
    if kind == "banana":
        shape(h, "tube", Vector3(.08, 1.22, 0), Vector3(.24, .4, .24), "7a6a2c").rotation.z = -.3
        return
    if kind == "abacaxi":
        for k in range(12):
            var a := k * TAU / 6
            var up := .3 if k > 5 else .0
            shape(h, "cone", Vector3(cos(a) * .24, 1.2 + up, sin(a) * .24), Vector3(.3, .9, .16), "3aa454" if k % 2 else "2c7a44").rotation = Vector3(sin(a) * .5, 0, -cos(a) * .5)
        return
    shape(h, "tube", Vector3(0, size.y * .5 + .1, 0), Vector3(.12, .42, .12), "65372c").rotation.z = -.2
    if kind in ["morango", "framboesa", "tomate"]:
        for k in range(6):
            var a := k * TAU / 6
            shape(h, "ball", Vector3(cos(a) * .36, size.y * .5 - .04, sin(a) * .36), Vector3(.62, .1, .26), "2f8a48").rotation = Vector3(0, -a, -.35)
    else:
        shape(h, "ball", Vector3(.32, size.y * .5 + .16, 0), Vector3(.62, .14, .32), "3aa454").rotation.z = .4

func hair(h: Node3D, p: Dictionary, solid: String):
    if p.cabelo == "nenhum":
        return
    var c: String = p.cabelo_cor
    var z := -.12
    shape(h, solid, Vector3(0, .5, z - .06), Vector3(1.8, 1.12, 1.52), c)
    if p.cabelo != "moicano":
        for k in range(5):
            shape(h, solid, Vector3((k - 2) * .33, .72 + .1 * cos((k - 2) * .8), .5 - absf(k - 2) * .06), Vector3(.46, .36, .42), c).rotation.z = (k - 2) * -.16 + .15
    match p.cabelo:
        "longo":
            for s in [-1, 1]:
                shape(h, solid, Vector3(s * .76, -.22, z), Vector3(.44, 1.75, 1.0), c)
            shape(h, solid, Vector3(0, -.25, -.52), Vector3(1.6, 1.9, .55), c)
        "ondulado":
            for s in [-1, 1]:
                for k in range(5):
                    shape(h, "ball", Vector3(s * (.8 + .1 * sin(k * 2.1)), .42 - k * .33, z + .05 * cos(k * 2.0)), Vector3(.5, .5, .82), c)
            shape(h, solid, Vector3(0, -.25, -.52), Vector3(1.6, 1.9, .55), c)
        "trancas":
            for s in [-1, 1]:
                for k in range(5):
                    shape(h, "ball", Vector3(s * (.86 + k * .035), .05 - k * .27, .05), Vector3(.34 - k * .02, .34, .34), c if k % 2 == 0 else tone(c, .12))
                shape(h, "ball", Vector3(s * 1.02, -1.27, .05), Vector3(.24, .16, .24), "ffd059")
        "coque":
            shape(h, "ball", Vector3(0, 1.2, -.2), Vector3(.72, .66, .7), c)
        "rabo":
            for k in range(5):
                shape(h, "ball", Vector3(.1 * sin(k), .72 - k * .33, -.85 - .08 * k), Vector3(.52 - k * .05, .5, .48), c)
        "cacheado":
            for k in range(44):
                var y := 1.0 - 1.25 * (k + .5) / 44
                var a := k * 2.39996
                var v := Vector3(cos(a) * sqrt(1 - y * y), y, sin(a) * sqrt(1 - y * y))
                if v.z > .25 and v.y < .62:
                    continue
                shape(h, "ball", Vector3(v.x * .95, v.y * 1.02 + .05, v.z * .84 - .06), Vector3(.46, .46, .46), c)
        "moicano":
            for k in range(6):
                shape(h, "cone", Vector3(0, 1.12 - absf(k - 2) * .09, .5 - k * .22), Vector3(.3, .72, .32), c).rotation.x = .5 - k * .22

func build_face(h: Node3D, p: Dictionary) -> Dictionary:
    var z := front(p)
    var robot: bool = p.especie == "robo"
    var lift := .56 if p.especie == "sapo" else .14
    var eyes: Array = []
    var brows: Array = []
    var tears: Array = []
    for s in [-1, 1]:
        var eye := group(h, s * (.46 if p.especie == "sapo" else .3), lift, z - (.14 if p.especie == "sapo" else .1) + (.04 if robot else 0.0))
        shape(eye, "ball", Vector3.ZERO, Vector3(.48, .58, .3), "ffffff", robot)
        var pupil := group(eye, 0, 0, .12)
        shape(pupil, "ball", Vector3.ZERO, Vector3(.29, .39, .14), "1b1430")
        if p.olhos != "281935":
            shape(pupil, "ball", Vector3(0, -.02, .02), Vector3(.24, .32, .12), p.olhos)
            shape(pupil, "ball", Vector3(0, -.02, .05), Vector3(.13, .18, .1), "1b1430")
        shape(pupil, "ball", Vector3(-.05, .09, .075), Vector3(.09, .1, .03), "ffffff", true)
        eyes.append([eye, pupil])
        brows.append(shape(h, "ball", Vector3(s * .32, lift + .4, z), Vector3(.38, .085, .12), "ffffff" if robot else tone(p.cabelo_cor, -.2)))
        shape(h, "ball", Vector3(s * .54, -.17, z - .15), Vector3(.24, .13, .1), "ff8983")
        tears.append(shape(h, "ball", Vector3(s * .36, -.1, z), Vector3(.1, .15, .07), "7fd0ff", true))
    var snout: bool = p.especie in ["gato", "raposa", "cachorro", "coelho", "urso", "leao", "rato", "unicornio", "dragao"]
    var at := Vector3(0, -.36, z + (.13 if snout else .04))
    if p.especie == "passaro":
        at = Vector3(0, -.4, z)
    var mouth := group(h, at.x, at.y, at.z)
    shape(mouth, "ball", Vector3.ZERO, Vector3(.42, .36, .1), "43152c")
    shape(mouth, "ball", Vector3(0, -.09, .035), Vector3(.25, .12, .05), "ff7187")
    shape(mouth, "ball", Vector3(0, .1, .035), Vector3(.28, .08, .05), "ffffff")
    var smile: Array = []
    for k in range(17):
        smile.append(shape(h, "ball", at, Vector3(.075, .07, .07), "ffffff" if robot else "43152c"))
    return {"eyes": eyes, "brows": brows, "tears": tears, "mouth": mouth, "smile": smile, "at": at, "lift": lift}

func accessory(hips: Node3D, h: Node3D, arms: Array, kind: String, c: String, wide: float):
    match kind:
        "oculos":
            for s in [-1, 1]:
                shape(h, "ring", Vector3(s * .31, .14, .86), Vector3(.7, .8, .74), c).rotation.x = PI / 2
                shape(h, "box", Vector3(s * .74, .16, .5), Vector3(.05, .07, .72), c)
            shape(h, "box", Vector3(0, .18, .88), Vector3(.16, .06, .06), c)
        "tapa-olho":
            shape(h, "ball", Vector3(.3, .14, .84), Vector3(.52, .56, .16), c)
            shape(h, "box", Vector3(0, .45, .72), Vector3(1.4, .06, .06), c).rotation.z = -.35
        "cartola":
            shape(h, "tube", Vector3(0, .98, 0), Vector3(1.7, .09, 1.6), c)
            shape(h, "tube", Vector3(0, 1.4, 0), Vector3(1.05, .85, 1.0), c)
            shape(h, "tube", Vector3(0, 1.1, 0), Vector3(1.08, .17, 1.03), "dd2540")
        "chapeu":
            shape(h, "tube", Vector3(0, .92, 0), Vector3(2.15, .08, 2.0), c)
            shape(h, "ball", Vector3(0, 1.02, 0), Vector3(1.25, .9, 1.2), c)
            shape(h, "tube", Vector3(0, 1.0, 0), Vector3(1.28, .13, 1.22), tone(c, -.35))
        "bone":
            shape(h, "ball", Vector3(0, .74, -.02), Vector3(1.74, 1.02, 1.6), c)
            shape(h, "ball", Vector3(0, .74, .82), Vector3(1.25, .13, .95), tone(c, -.15))
        "coroa":
            shape(h, "tube", Vector3(0, 1.0, 0), Vector3(1.02, .26, .98), c)
            for k in range(8):
                var a := k * TAU / 8
                shape(h, "cone", Vector3(cos(a) * .45, 1.26, sin(a) * .43), Vector3(.26, .36, .2), c)
                shape(h, "ball", Vector3(cos(a) * .5, 1.0, sin(a) * .48), Vector3(.12, .12, .12), ["dd2540", "2f74dd"][k % 2])
        "laco":
            for s in [-1, 1]:
                shape(h, "cone", Vector3(.5 + s * .24, .95, .3), Vector3(.42, .44, .22), c).rotation.z = s * PI / 2
            shape(h, "ball", Vector3(.5, .95, .33), Vector3(.2, .2, .2), tone(c, -.2))
        "chifres":
            for s in [-1, 1]:
                shape(h, "cone", Vector3(s * .55, 1.0, .05), Vector3(.28, .68, .28), c).rotation.z = -s * .4
        "antenas":
            for s in [-1, 1]:
                shape(h, "tube", Vector3(s * .32, 1.15, 0), Vector3(.06, .65, .06), c).rotation.z = -s * .3
                shape(h, "ball", Vector3(s * .42, 1.48, 0), Vector3(.2, .2, .2), c)
        "brincos":
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .86, -.42, .12), Vector3(.17, .24, .17), c)
        "barba":
            for k in range(9):
                var a := PI + k * PI / 8
                shape(h, "ball", Vector3(cos(a) * .62, -.25 + sin(a) * .5, .42 + .1 * sin(k)), Vector3(.42, .46, .4), c)
        "bigode":
            for s in [-1, 1]:
                shape(h, "ball", Vector3(s * .19, -.21, .78), Vector3(.42, .14, .14), c).rotation.z = s * -.25
        "gravata":
            shape(hips, "box", Vector3(0, 1.28, .38 * wide), Vector3(.15, .5, .06), c)
            shape(hips, "ball", Vector3(0, 1.54, .34 * wide), Vector3(.18, .14, .12), tone(c, -.2))
        "cachecol":
            shape(hips, "ring", Vector3(0, 1.64, 0), Vector3(1.0, 1.4, .92), c)
            shape(hips, "box", Vector3(.24, 1.34, .4 * wide), Vector3(.22, .58, .09), c)
        "mochila":
            shape(hips, "box", Vector3(0, 1.22, -.48 * wide), Vector3(.92, .95, .42), c)
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * .33, 1.34, .3 * wide), Vector3(.12, .56, .1), c)
        "capa":
            shape(hips, "box", Vector3(0, .98, -.45 * wide), Vector3(1.35 * wide, 1.45, .07), c).rotation.x = .16
            shape(hips, "ring", Vector3(0, 1.62, 0), Vector3(.86, .9, .8), c)
        "asas":
            for s in [-1, 1]:
                for k in range(3):
                    shape(hips, "ball", Vector3(s * (.72 + k * .2), 1.55 - k * .22, -.45), Vector3(.95 - k * .15, .42, .1), c).rotation.z = s * (.6 - k * .35)
        "avental":
            shape(hips, "box", Vector3(0, 1.0, .4 * wide), Vector3(.62, .85, .06), c)

func tail(hips: Node3D, kind: String, skin: String):
    if kind in ["gato", "raposa", "cachorro", "leao", "rato", "dragao"]:
        var fat := .42 if kind in ["raposa", "dragao"] else .17
        for j in range(22):
            var k := j / 3.0
            shape(hips, "ball", Vector3(.3 + k * .1, .85 + k * k * .017, -.45 - .03 * k), Vector3.ONE * (fat * (1.0 - k * .07 if kind == "dragao" else 1.0)), "fff1cf" if kind == "raposa" and k > 5 else skin)
    elif kind == "coelho":
        shape(hips, "ball", Vector3(0, .85, -.45), Vector3(.36, .36, .36), "ffffff")

# ---------- lugares ----------
func set_place(index: int):
    active_place = index
    weather.clear()
    for part in place.get_children():
        part.free()
    var p: Dictionary = data.lugares[index]
    var night: bool = p.luz == "noite"
    var dim: bool = p.luz == "penumbra"
    var sky := Color(p.ceu)
    var floor_color := Color(p.chao)
    if night and not p.interior:
        sky = sky.lerp(Color("10163c"), .8)
        floor_color = floor_color.lerp(Color("1d2750"), .4)
    elif p.luz == "tarde" and not p.interior:
        sky = sky.lerp(Color("ff9a62"), .65)
    elif night or dim:
        sky = sky.lerp(Color("1c1d40"), .4)
    env.background_color = sky
    env.ambient_light_color = Color("a9b8ff") if night else Color("c2a8d8") if dim else Color("ffe0c8") if p.luz == "tarde" else Color("fff0ea")
    env.ambient_light_energy = .48 if night or dim else .52
    sun.light_energy = .42 if night or dim else .74
    sun.light_color = Color("b4c7ff") if night else Color("ffb27a") if p.luz == "tarde" else Color("ffd9a8") if dim else Color("fff4df")
    # Sem luz no 2D, a hora do dia vem de um véu de cor sobre o desenho.
    veil.color = Color(0, 0, 0, 0) if not flat else Color(.05, .08, .32, .3) if night or dim else Color(1, .45, .2, .12) if p.luz == "tarde" else Color(0, 0, 0, 0)
    ground(p, floor_color)
    if p.interior:
        wall(p, sky)
    var on_floor := [-2.15, 2.15, 0.0, -1.1, 1.1, -3.3, 3.3]
    var on_wall := [0.0, -1.75, 1.75, -3.4, 3.4]
    var outside := [-1.9, 1.9, 0.0, -3.4, 3.4]
    for item in p.itens:
        var kind: String = item.tipo
        if kind in ["janela", "quadro", "lousa", "luminaria"]:
            if not on_wall.is_empty():
                furniture(kind, on_wall.pop_front(), item.cor, night)
                if kind == "lousa":
                    on_wall = [-3.4, 3.4]
        elif kind in ["mesa", "sofa", "cama", "estante", "porta", "fogao", "geladeira", "computador", "planta"]:
            if not on_floor.is_empty():
                furniture(kind, on_floor.pop_front(), item.cor, night)
        elif kind in ["carro", "barco", "foguete", "bau", "poste", "ponte"]:
            if not outside.is_empty():
                single(kind, outside.pop_front(), item.cor, night)
        else:
            scenery(kind, item.cor, night, p.interior)
    for kind in p.clima:
        fall(kind)

func ground(_p: Dictionary, c: Color):
    shape(place, "box", Vector3(0, -.15, 19 if flat else 0), Vector3(44, .3, 62 if flat else 34), c.to_html(false))

func wall(p: Dictionary, c: Color):
    shape(place, "box", Vector3(0, 6, -3.9), Vector3(44, 14, .3), c.to_html(false))
    if p.nome != "caverna":
        shape(place, "box", Vector3(0, .22, -3.7), Vector3(44, .44, .14), c.lightened(.3).to_html(false))
        for k in range(-9, 10):
            shape(place, "box", Vector3(k * 1.25, 6, -3.74), Vector3(.05, 12, .02), c.darkened(.07).to_html(false))

func has(c: String, fallback: String) -> String:
    return c if c != "" else fallback

# Peça que balança presa pela base (ou pelo teto), como planta ao vento.
func alive(node: Node3D, amount: float, id: float, kind := "balanca") -> Node3D:
    weather.append({"node": node, "kind": kind, "home": node.position, "seed": id, "amount": amount})
    return node

func scenery(kind: String, c: String, night: bool, inside: bool):
    var back := -3.2 if inside else -5.5
    match kind:
        "arvore":
            var leaf := has(c, "4e9c5c")
            for j in range(-4, 5):
                var x := j * 1.9 + .3 * sin(j * 5.0)
                var tall := 2.6 + .7 * absf(sin(j * 2.3))
                var tree := alive(group(place, x, 0, back - .8 * (j % 2)), .022, j)
                shape(tree, "tube", Vector3(0, tall * .5, 0), Vector3(.4, tall, .4), "795039")
                for k in range(4):
                    shape(tree, "ball", Vector3([-.6, .6, 0, 0][k], tall + [.1, .15, .75, .1][k], [0, 0, 0, .5][k]), Vector3(1.7, 1.5, 1.4), tone(leaf, [0.0, -.1, .1, .05][k]))
        "pinheiro":
            for j in range(-5, 6):
                var x := j * 1.7 + .85
                var tree := alive(group(place, x, 0, back - 1.4), .018, j)
                for k in range(3):
                    shape(tree, "cone", Vector3(0, 1.5 + k * .95, 0), Vector3(2.1 - k * .5, 1.6, 2.1 - k * .5), tone(has(c, "2f7a55"), k * .07))
                shape(tree, "tube", Vector3(0, .4, 0), Vector3(.3, .9, .3), "6b4632")
        "palmeira":
            for s in [-1, 1]:
                for k in range(7):
                    shape(place, "tube", Vector3(s * (2.5 - k * .09), .35 + k * .62, -3.6), Vector3(.34 - k * .015, .7, .34), "9a6a42" if k % 2 else "85573a")
                var crown := alive(group(place, s * 1.95, 4.55, -3.6), .05, s)
                for k in range(7):
                    var a := k * TAU / 7
                    shape(crown, "ball", Vector3(cos(a) * .85, -.18 * absf(cos(a)), sin(a) * .7), Vector3(1.8, .16, .5), has(c, "2f9a58") if k % 2 else "43b56c").rotation = Vector3(0, -a, -.35)
        "predio":
            for j in range(-5, 6):
                var floors := 4 + (j * j + 5) % 5
                var tall := floors * .8 + .5
                var x := j * 1.8
                shape(place, "box", Vector3(x, tall / 2, back - 1), Vector3(1.55, tall, 1.2), tone(has(c, ["5f7fa8", "a86f6a", "6b9a92", "8a77a8"][(j + 8) % 4]), -.35 if night else 0.0))
                for k in range(floors):
                    for s in [-1, 1]:
                        var pane := shape(place, "box", Vector3(x + s * .36, .75 + k * .8, back - .38), Vector3(.36, .42, .05), ("ffd889" if (j + k + s) % 3 else "39415f") if night else "d3f0f5", night and (j + k + s) % 3 != 0)
                        if night and (j * 3 + k + s) % 5 == 0:
                            alive(pane, 0, j * 2.3 + k, "luz")
        "casa":
            for j in range(3):
                var x: float = [-2.5, 2.5, 0.0][j]
                var z := back - (1.6 if j == 2 else 0.0)
                shape(place, "box", Vector3(x, 1.1, z), Vector3(2.2, 2.2, 1.6), has(c, ["fff1cf", "f6b6a0", "bfe0e8"][j]))
                for s in [-1, 1]:
                    shape(place, "box", Vector3(x + s * .66, 2.66, z), Vector3(1.75, .2, 2.0), "b8483f").rotation.z = -s * .72
                    shape(place, "box", Vector3(x + s * .66, 1.35, z + .82), Vector3(.46, .5, .06), "ffd889" if night else "8fd0ff", night)
                shape(place, "box", Vector3(x, .65, z + .82), Vector3(.5, 1.3, .08), "74462c")
        "montanha":
            for j in range(-2, 3):
                var tall := 5.2 + 1.8 * absf(sin(j * 1.9))
                shape(place, "cone", Vector3(j * 3.6 + 1, tall / 2 - .2, -10), Vector3(6.4, tall, 4), tone(has(c, "7f8fb5"), -.06 * (j % 2)))
                shape(place, "cone", Vector3(j * 3.6 + 1, tall * .86 - .2, -9.96), Vector3(1.85, tall * .285, 1.2), "ffffff")
        "castelo":
            var stone := has(c, "c9bfd8")
            shape(place, "box", Vector3(0, 1.9, -7), Vector3(5, 3.8, 1.5), stone)
            for s in [-1, 0, 1]:
                var tall := 6.6 if s == 0 else 5.0
                shape(place, "tube", Vector3(s * 2.5, tall / 2, -6.8), Vector3(1.6, tall, 1.6), tone(stone, .12))
                shape(place, "cone", Vector3(s * 2.5, tall + .8, -6.8), Vector3(2.1, 1.7, 2.1), "7d5fd0")
                shape(place, "box", Vector3(s * 2.5, tall - 1, -5.98), Vector3(.36, .7, .06), "ffd889", true)
            for k in range(-4, 5):
                shape(place, "box", Vector3(k * .6, 3.95, -6.4), Vector3(.32, .4, .4), stone)
        "nuvem":
            for j in range(5):
                var g := group(place, j * 3.1 - 6, 6.2 + (j % 3) * .8, -9)
                for k in range(4):
                    shape(g, "ball", Vector3((k - 1.5) * .7, .2 * (k % 2), 0), Vector3(1.3, .95, .7), has(c, "8088b8" if night else "ffffff"))
                weather.append({"node": g, "kind": "nuvem", "home": g.position, "seed": j})
        "flor":
            for j in range(26):
                var x := fmod(j * 2.37, 9.0) - 4.5
                var z := -1.0 - fmod(j * 1.71, 3.6)
                var stem := alive(group(place, x, 0, z), .14, j)
                shape(stem, "tube", Vector3(0, .16, 0), Vector3(.05, .34, .05), "3c8a4c")
                for k in range(5):
                    shape(stem, "ball", Vector3(cos(k * TAU / 5) * .1, .38 + sin(k * TAU / 5) * .1, 0), Vector3(.14, .14, .08), has(c, ["ff8fb8", "ffd84f", "ffffff", "b69aee"][j % 4]))
                shape(stem, "ball", Vector3(0, .38, .04), Vector3(.1, .1, .08), "f7a42b")
        "pedra":
            for j in range(9):
                var size := .5 + .5 * absf(sin(j * 3.1))
                shape(place, "ball", Vector3(j * 1.15 - 4.6, size * .25, -2.4 - .9 * (j % 3)), Vector3(size * 1.5, size, size), tone(has(c, "8b8fa3"), -.08 * (j % 3)))
        "cogumelo":
            for j in range(8):
                var size := .6 + .5 * absf(sin(j * 2.2))
                var at := Vector3(j * 1.2 - 4.2, 0, -2.2 - (j % 3) * .7)
                shape(place, "tube", at + Vector3(0, size * .3, 0), Vector3(.24, .65, .24) * size, "fff1cf")
                shape(place, "ball", at + Vector3(0, size * .66, 0), Vector3(.85, .52, .85) * size, has(c, "e2463f"))
                for k in range(3):
                    shape(place, "ball", at + Vector3((k - 1) * .22, .8 - absf(k - 1) * .1, .3) * size, Vector3(.13, .1, .1) * size, "ffffff")
        "cerca":
            for j in range(-10, 11):
                shape(place, "box", Vector3(j * .55, .5, -3), Vector3(.24, 1.0, .1), has(c, "f7f3ea"))
            for y in [.32, .72]:
                shape(place, "box", Vector3(0, y, -3.06), Vector3(12, .12, .07), has(c, "f7f3ea"))
        "mar":
            shape(place, "box", Vector3(0, .5, -10), Vector3(44, 3.4, 9), has(c, "2f9fc4"))
            for j in range(6):
                var wave := shape(place, "ball", Vector3(0, .5 + j * .26, -5.46), Vector3(5.5, .08, .1), "d8f6f2")
                weather.append({"node": wave, "kind": "onda", "home": Vector3((j % 3 - 1) * 3.2, wave.position.y, wave.position.z), "seed": j})
        "planeta":
            shape(place, "ball", Vector3(-1.7, 6.3, -9), Vector3(2.5, 2.5, 2.5), has(c, "e08a5a"))
            shape(place, "ring", Vector3(-1.7, 6.3, -9), Vector3(4.6, 1.2, 4.6), "f3d9a0").rotation = Vector3(.35, 0, .3)
            shape(place, "ball", Vector3(2.4, 7.8, -10), Vector3(1.2, 1.2, 1.2), "7fb4ee")
        "vulcao":
            shape(place, "cone", Vector3(0, 2.6, -9), Vector3(10, 6.4, 6), has(c, "5a4348"))
            shape(place, "ball", Vector3(0, 5.2, -8.7), Vector3(1.9, .8, 1.4), "ff7a2e", true)
            for k in range(3):
                shape(place, "ball", Vector3((k - 1) * .75, 3.9 - absf(k - 1) * .4, -7.7 + absf(k - 1) * .2), Vector3(.35, 2.3, .4), "ff7a2e", true).rotation.z = (k - 1) * .5
        "cristal":
            for j in range(9):
                shape(place, "cone", Vector3(j * 1.1 - 4.4, .6, -2.9 - .3 * (j % 2)), Vector3(.45, 1.3 + .7 * absf(sin(j * 2.0)), .45), has(c, ["7fe3f0", "c79bff", "ff9ed2"][j % 3]), true).rotation.z = sin(j * 3.0) * .3
        "barraca":
            for j in range(-2, 3):
                var x := j * 2.4
                for k in range(6):
                    shape(place, "box", Vector3(x - .92 + k * .37, 3.3, -3.6), Vector3(.37, .14, 1.8), (has(c, ["d8394c", "2f8fc4", "3aa454"][(j + 6) % 3]) if k % 2 else "fff1cf")).rotation.x = .35
                shape(place, "box", Vector3(x, .6, -3.4), Vector3(2.0, 1.2, 1.1), "9b5a3b")
                for s in [-1, 1]:
                    shape(place, "tube", Vector3(x + s * .95, 1.7, -3.2), Vector3(.1, 3.2, .1), "74462c")
                for k in range(6):
                    shape(place, "ball", Vector3(x - .75 + k * .3, 1.32, -2.95), Vector3(.34, .34, .34), ["ffab17", "adce39", "f04f3e"][(j + k + 12) % 3])
        "cacto":
            for s in [-1, 1]:
                shape(place, "ball", Vector3(s * 2.3, 1.4, -3.6), Vector3(.75, 3.2, .75), has(c, "3f9a5a"))
                shape(place, "ball", Vector3(s * 2.3 + .55, 1.7, -3.6), Vector3(.4, 1.2, .4), has(c, "3f9a5a"))
        "arcoiris":
            for k in range(6):
                var arc := shape(place, "ring", Vector3(0, 1.0, -11 - k * .05), Vector3(15 - k * .9, 6, 15 - k * .9), ["f0504f", "ff9a3c", "ffdf4f", "5cc46c", "4b9be8", "9a6be0"][k])
                arc.rotation.x = PI / 2
        "tumulo":
            for j in range(5):
                shape(place, "box", Vector3(j * 1.7 - 3.4, .55, -2.6 - (j % 2)), Vector3(.85, 1.1, .25), has(c, "9095a6"))
                shape(place, "ball", Vector3(j * 1.7 - 3.4, 1.1, -2.6 - (j % 2)), Vector3(.85, .8, .25), has(c, "9095a6"))

func furniture(kind: String, x: float, c: String, night: bool):
    var g := group(place, x, 0, -3.1)
    match kind:
        "janela":
            g.position = Vector3(x, 4.4, -3.7)
            shape(g, "box", Vector3.ZERO, Vector3(1.5, 1.8, .1), has(c, "fff5e4"))
            shape(g, "box", Vector3(0, 0, .04), Vector3(1.26, 1.55, .08), "232c5c" if night else "9fe0ff", true)
            shape(g, "box", Vector3(0, 0, .09), Vector3(.08, 1.6, .05), has(c, "fff5e4"))
            shape(g, "box", Vector3(0, 0, .09), Vector3(1.3, .08, .05), has(c, "fff5e4"))
            for s in [-1, 1]:
                var cloth := alive(group(g, s * .66, .98, .14), .05, x + s)
                shape(cloth, "box", Vector3(0, -1.0, 0), Vector3(.4, 2.0, .05), "e39a86")
                shape(cloth, "box", Vector3(s * -.06, -1.0, .03), Vector3(.05, 2.0, .03), "c97f6d")
            shape(g, "box", Vector3(0, 1.0, .18), Vector3(1.9, .08, .06), "8a5638")
            if night:
                shape(g, "ball", Vector3(.3, .4, .09), Vector3(.36, .36, .05), "fff6d0", true)
        "quadro":
            g.position = Vector3(x, 4.5, -3.7)
            shape(g, "box", Vector3.ZERO, Vector3(1.2, 1.4, .1), "b9853c")
            shape(g, "box", Vector3(0, 0, .04), Vector3(1.0, 1.2, .06), has(c, "8fc7c0"))
            shape(g, "ball", Vector3(0, .1, .07), Vector3(.4, .45, .04), "ffd8b8")
            shape(g, "ball", Vector3(0, -.38, .07), Vector3(.72, .42, .04), "7b4a86")
        "lousa":
            g.position = Vector3(x, 4.3, -3.7)
            shape(g, "box", Vector3.ZERO, Vector3(4.2, 2.1, .1), "a9743f")
            shape(g, "box", Vector3(0, 0, .04), Vector3(3.95, 1.85, .06), has(c, "2f6b52"))
            for k in range(3):
                shape(g, "box", Vector3(-.5 + k * .3, .5 - k * .42, .08), Vector3(2.0 - k * .4, .06, .02), "eaf5ea")
        "luminaria":
            g.position = Vector3(x, 9.3, -2)
            alive(g, .035, x)
            shape(g, "tube", Vector3(0, -1.3, 0), Vector3(.05, 2.6, .05), "2b2740")
            shape(g, "cone", Vector3(0, -2.7, 0), Vector3(1.0, .6, 1.0), has(c, "f0b92e"))
            shape(g, "ball", Vector3(0, -3.02, 0), Vector3(.36, .32, .36), "fff3c4", true)
        "mesa":
            shape(g, "box", Vector3(0, 1.2, 0), Vector3(2.2, .14, 1.0), has(c, "a9683f"))
            for s in [-1, 1]:
                shape(g, "box", Vector3(s * .95, .6, .3), Vector3(.14, 1.2, .14), "7c482c")
            shape(g, "tube", Vector3(.3, 1.45, 0), Vector3(.26, .4, .26), "ef7d5a")
        "sofa":
            var cloth := has(c, "3f7f8c")
            shape(g, "box", Vector3(0, .55, 0), Vector3(2.9, .7, 1.1), cloth)
            shape(g, "box", Vector3(0, 1.3, -.4), Vector3(2.9, 1.3, .4), tone(cloth, -.1))
            for s in [-1, 1]:
                shape(g, "box", Vector3(s * 1.4, .85, 0), Vector3(.36, .95, 1.15), tone(cloth, .1))
        "cama":
            shape(g, "box", Vector3(0, .55, .1), Vector3(2.4, .6, 1.5), "8a5638")
            shape(g, "box", Vector3(0, .95, .1), Vector3(2.3, .35, 1.45), has(c, "6f8fe0"))
            shape(g, "box", Vector3(-1.2, 1.2, .1), Vector3(.16, 2.0, 1.5), "74462c")
            shape(g, "ball", Vector3(-.75, 1.22, .1), Vector3(.8, .36, 1.0), "ffffff")
        "estante":
            shape(g, "box", Vector3(0, 1.9, -.2), Vector3(1.7, 3.8, .5), has(c, "8a5638"))
            for r in range(4):
                shape(g, "box", Vector3(0, .6 + r * .9, .04), Vector3(1.5, .76, .1), "4b2e22")
                for k in range(7):
                    shape(g, "box", Vector3(-.6 + k * .2, .55 + r * .9, .1), Vector3(.15, .45 + .15 * absf(sin(k * 2.0 + r)), .16), ["d8394c", "2f8fc4", "f0b92e", "3aa454", "b69aee"][(k * 2 + r) % 5])
        "porta":
            shape(g, "box", Vector3(0, 1.9, -.55), Vector3(1.75, 3.8, .16), "f7f3ea")
            shape(g, "box", Vector3(0, 1.85, -.48), Vector3(1.45, 3.6, .16), has(c, "8a5638"))
            shape(g, "ball", Vector3(.5, 1.75, -.36), Vector3(.17, .17, .14), "f0b92e")
        "fogao":
            shape(g, "box", Vector3(0, .85, 0), Vector3(1.4, 1.7, .9), has(c, "e9edf2"))
            shape(g, "box", Vector3(0, .7, .46), Vector3(1.05, .75, .04), "2b2740")
            shape(g, "tube", Vector3(-.25, 1.92, 0), Vector3(.6, .4, .6), "d8394c")
            for k in range(3):
                alive(shape(g, "ball", Vector3(-.25, 2.2, 0), Vector3.ONE * .2, "ffffff"), 0, k / 3.0, "vapor")
        "geladeira":
            shape(g, "box", Vector3(0, 1.8, -.1), Vector3(1.5, 3.6, .95), has(c, "d9ecef"))
            shape(g, "box", Vector3(0, 2.45, .39), Vector3(1.5, .04, .03), "8fa3ad")
            for y in [1.7, 2.95]:
                shape(g, "box", Vector3(-.55, y, .43), Vector3(.08, .6, .08), "8fa3ad")
        "computador":
            shape(g, "box", Vector3(0, 1.1, 0), Vector3(2.0, .12, .9), "6b7280")
            shape(g, "box", Vector3(0, .55, 0), Vector3(1.8, 1.1, .7), "565d6b")
            shape(g, "box", Vector3(0, 1.9, -.1), Vector3(1.5, 1.05, .1), "2b2740")
            shape(g, "box", Vector3(0, 1.9, -.04), Vector3(1.35, .9, .04), has(c, "5ce0d0"), true)
        "planta":
            shape(g, "tube", Vector3(0, .35, 0), Vector3(.65, .7, .65), "c96f4f")
            var leaves := alive(group(g, 0, .6, 0), .05, x)
            for k in range(9):
                var a := k * TAU / 9
                shape(leaves, "ball", Vector3(cos(a) * .32, .6 + .3 * (k % 3), sin(a) * .25), Vector3(.28, 1.0, .16), has(c, "3f9a5a") if k % 2 else "5cb874").rotation.z = -cos(a) * .7

func single(kind: String, x: float, c: String, night: bool):
    var g := group(place, x, 0, -3.3)
    match kind:
        "carro":
            shape(g, "box", Vector3(0, .65, 0), Vector3(2.6, .65, 1.2), has(c, "e2463f"))
            shape(g, "box", Vector3(-.1, 1.2, 0), Vector3(1.5, .6, 1.05), "bfe9f5")
            shape(g, "box", Vector3(-.1, 1.52, 0), Vector3(1.55, .1, 1.1), has(c, "e2463f"))
            for s in [-1, 1]:
                shape(g, "tube", Vector3(s * .8, .32, .6), Vector3(.62, .2, .62), "26222f").rotation.x = PI / 2
        "barco":
            g.position.z = -5.2
            alive(g, .05, x, "boia")
            shape(g, "ball", Vector3(0, 1.6, 0), Vector3(3.0, 1.1, 1.0), has(c, "a9683f"))
            shape(g, "tube", Vector3(0, 3.2, 0), Vector3(.12, 3.0, .12), "74462c")
            shape(g, "cone", Vector3(.55, 3.3, 0), Vector3(1.6, 2.2, .1), "fff5e4")
        "foguete":
            g.position.z = -4.6
            shape(g, "tube", Vector3(0, 2.6, 0), Vector3(1.3, 3.6, 1.3), has(c, "eef2f7"))
            shape(g, "cone", Vector3(0, 5.1, 0), Vector3(1.3, 1.5, 1.3), "e2463f")
            shape(g, "ball", Vector3(0, 3.3, .6), Vector3(.62, .62, .2), "7fd0ff", true)
            for s in [-1, 0, 1]:
                shape(g, "cone", Vector3(s * .75, 1.0, .2 if s == 0 else 0.0), Vector3(.6, 1.6, .3), "e2463f")
        "bau":
            g.position = Vector3(x, 0, -1.9)
            shape(g, "box", Vector3(0, .4, 0), Vector3(1.3, .8, .8), has(c, "8a5638"))
            shape(g, "ball", Vector3(0, .82, 0), Vector3(1.2, .5, .7), "ffd34d", true)
            shape(g, "box", Vector3(0, .42, .42), Vector3(.24, .3, .05), "f0b92e")
        "poste":
            shape(g, "tube", Vector3(0, 2.6, 0), Vector3(.14, 5.2, .14), has(c, "3b4058"))
            shape(g, "ball", Vector3(0, 5.3, 0), Vector3(.56, .62, .56), "ffeeb0", night)
        "ponte":
            for k in range(13):
                var u := (k - 6) / 6.0
                shape(g, "box", Vector3(u * 3.4, 1.1 - u * u * .8, 0), Vector3(.5, .16, 1.3), has(c, "a9683f")).rotation.z = -u * .4

func fall(kind: String):
    var amount: int = {"chuva": 130, "neve": 90, "estrelas": 60, "bolhas": 30, "vagalumes": 28, "folhas": 26}.get(kind, 0)
    for j in range(amount):
        var home := Vector3(fmod(j * 2.37, 11.0) - 5.5, fmod(j * 1.73, 9.0), 1.6 - fmod(j * 1.13, 5.0))
        var node: MeshInstance3D
        match kind:
            "chuva": node = shape(place, "box", home, Vector3(.025, .5, .025), "bfdcff")
            "neve": node = shape(place, "ball", home, Vector3.ONE * (.08 + .05 * (j % 3)), "ffffff", true)
            "bolhas": node = shape(place, "ball", home, Vector3.ONE * (.12 + .07 * (j % 4)), "c8f1ff", true)
            "vagalumes": node = shape(place, "ball", home, Vector3.ONE * .09, "fff28a", true)
            "folhas": node = shape(place, "ball", home, Vector3(.24, .05, .14), ["e08a3a", "d8553a", "f0b92e"][j % 3])
            _:
                home = Vector3(fmod(j * 3.37, 18.0) - 9, 4.5 + fmod(j * 1.93, 7.0), -11.5)
                node = shape(place, "ball", home, Vector3.ONE * (.07 + .04 * (j % 3)), "fff6cf", true)
        weather.append({"node": node, "kind": kind, "home": home, "seed": j})

func blow(t: float):
    for w in weather:
        var home: Vector3 = w.home
        var s := float(w.seed)
        var at := home
        match w.kind:
            "chuva": at.y = fposmod(home.y - t * 13, 9.0)
            "neve": at = Vector3(home.x + sin(t + s) * .35, fposmod(home.y - t * 1.1, 9.0), home.z)
            "bolhas": at = Vector3(home.x + sin(t * 1.6 + s) * .25, fposmod(home.y + t * 1.0, 9.0), home.z)
            "vagalumes": at = home * Vector3(1, .6, 1) + Vector3(sin(t * .8 + s), sin(t * 1.3 + s * 2) * .6, 0) * .6
            "folhas":
                at = Vector3(fposmod(home.x + 5.5 + t * 1.2, 11.0) - 5.5, fposmod(home.y - t * .9 + sin(t * 2 + s) * .2, 9.0), home.z)
                w.node.rotation = Vector3(t * 2 + s, t + s, 0)
            "nuvem": at.x = fposmod(home.x + 9 + t * .22, 18.0) - 9
            "onda": at.x = home.x + sin(t * .9 + s * 1.7) * 1.1
            "balanca": w.node.rotation.z = w.amount * (sin(t * 1.5 + s) + .4 * sin(t * 2.7 + s * 2))
            "boia":
                at.y += .1 * sin(t * 1.4)
                w.node.rotation.z = w.amount * sin(t * 1.1)
            "vapor":
                var up := fposmod(t * .45 + s, 1.0)
                at += Vector3(sin(t * 2 + s * 6) * .08, up * .9, 0)
                w.node.scale = Vector3.ONE * .24 * sin(up * PI) + Vector3.ONE * .001
            "luz": w.node.visible = fposmod(t * .13 + s * .37, 1.0) > .3
            "estrelas": w.node.visible = fmod(t * .7 + s * .37, 3.0) > .12
        w.node.position = at

# ---------- atuação ----------
func ease_out(x: float) -> float:
    var k := clampf(x, 0, 1)
    return 1 - pow(1 - k, 3)

func pose(t: float):
    var n := 0
    for j in range(data.lines.size()):
        if data.lines[j].inicio <= t + .001:
            n = j
    var c: Dictionary = data.lines[n]
    if int(c.lugar) != active_place:
        set_place(int(c.lugar))
    var e: float = t - c.inicio
    var left: float = c.fim - t
    var fade := 0.0
    if n > 0 and int(data.lines[n - 1].lugar) != active_place:
        fade = maxf(fade, 1 - e / FADE)
    if n + 1 < data.lines.size() and int(data.lines[n + 1].lugar) != active_place:
        fade = maxf(fade, 1 - left / FADE)
    curtain.color.a = clampf(fade, 0, 1)
    blow(t)
    var key := "X"
    for cue in c.cues:
        if t - c.start >= cue.start and t - c.start < cue.end:
            key = cue.value
            break
    var here: Array = c.cast
    var before: Array = data.lines[n - 1].cast if n > 0 and int(data.lines[n - 1].lugar) == active_place else []
    var seen := [] # quem fala e quem age: o close precisa mostrar todos
    for i in range(cast.size()):
        var a: Dictionary = cast[i]
        var spot := -1
        for k in range(here.size()):
            if int(here[k]) == i:
                spot = k
        a.root.visible = spot >= 0
        if flat:
            a.doll.visible = spot >= 0
            a.doll.z_index = 1 if i == int(c.who) else 0
        if spot < 0:
            continue
        var goal: float = slots[here.size() - 1][spot]
        var start := goal
        for k in range(before.size()):
            if int(before[k]) == i:
                start = slots[before.size() - 1][k]
        act(a, i, spot, here.size(), lerpf(start, goal, ease_out(e / .6)), e, left, c, t, key if i == int(c.who) else "X")
        var move: String = c.moves.get(str(i), "parado")
        if not flat:
            grip(a, i, c, move, e, t)
        if i == int(c.who) or move not in ["parado", "sai"]:
            seen.append(Vector3(a.root.position.x if move == "anda" else goal, 2.34 * a.tall, 0))
    shoot(c.camera, here.size(), seen, e, c.fim - c.inicio)
    if flat:
        # O fundo anda menos que a frente quando a câmera vai para o lado.
        place.transform.basis.z.x = -cam.position.x * .04
        var view := cam.global_transform.affine_inverse()
        var px := 1280.0 / cam.size
        for a in cast:
            if a.doll.visible:
                var spot: Vector3 = view * Vector3(a.root.position.x, 0, 0)
                a.doll.show_pose(a.state, Vector2(360 + spot.x * px, 640 - spot.y * px), px)

func act(a: Dictionary, i: int, spot: int, count: int, x: float, e: float, left: float, c: Dictionary, t: float, key: String):
    var speaking: bool = i == int(c.who) and t >= c.start and t < c.end
    var move: String = c.moves.get(str(i), "")
    var mood: String = c.moods.get(str(i), "")
    if mood == "" and i == int(c.who) and "!" in c.line:
        mood = "animado"
    var side := -1.0 if x < -.05 else 1.0 if x > .05 else 0.0
    var edge := side if side != 0 else 1.0
    var y := .02 * sin(t * 3 + i)
    var turn := -side * (.2 if speaking else .42)
    var tilt := .025 * sin(t * 3.4 + i)
    var lean := 0.0
    var walk := 0.0
    var lift := [.2 + .05 * sin(t * 3 + i), .2 + .05 * sin(t * 3 + i + 1)]
    var reach := 0.0
    var depth := 0.0
    if speaking:
        lift[spot % 2] = .75 + .4 * sin(t * 5.3)
        lift[1 - spot % 2] = .35 + .18 * sin(t * 4.1)
        reach = .5
    match move:
        "entra", "corre":
            var pace := 1.1 if move == "entra" else .65
            var u := ease_out(e / pace)
            x += edge * 6.5 * (1 - u)
            if u < .985:
                walk = 1.0
                turn = -edge * 1.2 * (1 - u * u)
                lean = .25 if move == "corre" else 0.0
            elif move == "corre":
                tilt += .04 * sin(t * 14)
        "sai":
            if left < 1.0:
                var u := pow(1 - left, 2)
                x += edge * 7 * u
                walk = 1.0
                turn = edge * 1.2
        "anda":
            # Atravessa o quadro, por trás de quem estiver parado.
            var u := clampf(e / clampf(e + left, 1, 5), 0, 1)
            x = edge * (.194 * span[count - 1] - .5) * (1 - 2 * u)
            depth = -1.1 if count > 1 else 0.0
            if u < 1:
                walk = 1.0
                turn = -edge * 1.2
        "pula": y += absf(sin(e * 5)) * .75
        "comemora":
            y += absf(sin(e * 6)) * .45
            lift = [2.5 + .25 * sin(t * 12), 2.5 - .25 * sin(t * 12)]
        "danca":
            y += absf(sin(e * 6)) * .16
            tilt = .2 * sin(e * 6)
            turn += .55 * sin(e * 3)
            lift = [1.5 + .8 * sin(e * 6), 1.5 - .8 * sin(e * 6)]
        "treme":
            x += .035 * sin(t * 55)
            lift = [.75, .75]
            reach = 1.0
        "acena": lift[1 if side <= 0 else 0] = 2.45 + .4 * sin(t * 11)
        "aponta":
            lift[1 if side <= 0 else 0] = 1.62
            reach = .15
        "segura", "entrega", "encaixa":
            lift = [.9, .9]
            reach = 6.0 + (1.5 * sin(e * 3) if move != "segura" else 0.0)
        "martela": lift = [.3, 1.1 + 1.3 * absf(sin(e * 5))]
        "cheira": lean = .16
        "nega": turn += .45 * sin(e * 9) * clampf(2.0 - e, .25, 1)
        "rodopia": turn += TAU * ease_out(e / 1.4)
        "voa":
            y += .95 * ease_out(e) + .2 * sin(t * 2.4)
            lift = [1.5 + .5 * sin(t * 9), 1.5 + .5 * sin(t * 9)]
    var fallen := ease_out((e - .5) / .45) if move == "cai" and e > .5 else 0.0
    a.root.position = Vector3(x, y + fallen * .45, depth)
    a.root.rotation = Vector3(lean, turn * (1 - fallen), tilt - edge * fallen * 1.45)
    if walk > 0:
        a.root.position.y += absf(sin(t * 11)) * .1 * walk
        lift = [.3, .3]
    if flat:
        var nod: float = (.05 if speaking else .025) * sin(t * (6.5 if speaking else 2.0) + i)
        var mien := mimic(mood, key, t, i)
        if move in ["morde", "cheira"]:
            nod += .1 * sin(t * 12)
        mien.merge({"move": move, "held": c.get("objetos", {}).get(str(i), ""), "way": edge if move == "sai" else -edge, "t": t, "y": a.root.position.y, "turn": turn, "spin": move == "rodopia", "tilt": a.root.rotation.z - lean * signf(sin(turn)), "head": nod, "mood": mood, "reach": reach, "lift": lift,
            "legs": [sin(t * 11) * .75 * walk, -sin(t * 11) * .75 * walk], "arms": [-sin(t * 11) * .75 * walk, sin(t * 11) * .75 * walk]})
        a.state = mien
        return
    for j in range(2):
        var swing := sin(t * 11 + j * PI) * .75 * walk
        a.legs[j].rotation.x = swing
        a.arms[j].rotation = Vector3(-swing - reach * .8, 0, (2 * j - 1) * lift[j])
    var head: Node3D = a.head
    head.rotation = Vector3(.05 * sin(t * 6.5) if speaking else .02 * sin(t * 1.7), .06 * sin(t * 1.3 + i), .05 * sin(t * 2.2 + i))
    if mood == "triste":
        head.rotation.x += .22
    elif mood == "medo":
        head.rotation.z += .02 * sin(t * 40)
    expression(a.face, mood, key, t, i)

# Ações com as mãos, e a pose de quem anda em quatro patas. Vem depois de `act`, que cada estilo ajusta.
func grip(a: Dictionary, i: int, c: Dictionary, move: String, e: float, t: float):
    var quad: bool = a.has("neck")
    var mouth: bool = quad or move == "morde"
    var held: String = c.get("objetos", {}).get(str(i), "")
    if a.get("scene", -1.0) != c.inicio:
        a.scene = c.inicio
        if a.has("prop"):
            a.prop.free()
            a.erase("prop")
        if move == "martela" and not quad:
            a.prop = group(a.arms[1], 0, -.76, 0)
            prop(a.prop, Vector3(0, 0, .3), Vector3(.1, .1, .85), "a9683f")
            prop(a.prop, Vector3(0, 0, .72), Vector3(.24, .56, .26), "6b7280")
        elif held != "":
            a.prop = group(a.head if mouth else a.hips, 0, 0, 0)
            prop(a.prop, Vector3(0, -.66, 1.05) if mouth else Vector3(0, a.arms[0].position.y - .12, .8), Vector3.ONE * (.8 if mouth else .6), held)
    a.hips.position = Vector3.ZERO
    if quad:
        var x: float = a.root.position.x
        var way := 1.0 if x < -.05 else -1.0
        if move in ["entra", "corre", "anda", "sai"] and absf(a.root.rotation.y) > .9:
            way = signf(a.root.rotation.y)
        var yaw: float = way * (.85 if move in ["rodopia", "danca", "nega"] else 1.15) - (0.0 if move in ["rodopia", "danca", "nega"] else a.root.rotation.y)
        a.hips.rotation.y = yaw
        a.hips.position = Vector3(sin(yaw), 0, cos(yaw)) * .3
        a.neck.rotation.y = -way * .85
        for j in range(2):
            a.arms[j].rotation = Vector3(-a.legs[j].rotation.x, 0, 0)
        if move in ["acena", "aponta"]:
            a.arms[0].rotation.x = -1.1 + (.3 * sin(t * 10) if move == "acena" else 0.0)
    match move:
        "segura", "entrega", "encaixa":
            if not quad:
                var push := .16 * sin(e * 3) if move != "segura" else 0.0
                a.prop.position.z = push if a.has("prop") else 0.0
                for j in range(2):
                    a.arms[j].rotation = Vector3(-1.38 - push * .6, 0, (2 * j - 1) * -.1)
        "martela":
            if not quad:
                a.arms[1].rotation = Vector3(-2.2 + 1.3 * pow(absf(sin(e * 5)), 2), 0, .5)
        "morde": a.head.rotation.x += .16 * sin(t * 12)
        "cheira":
            a.head.rotation.x += .4 + .07 * sin(t * 14)
            if quad:
                a.neck.position.y = 1.2
        "agacha":
            var down := ease_out(e / .5)
            a.hips.position.y = (-.22 if quad else -.5) * down
            for j in range(2):
                a.legs[j].rotation = Vector3(-1.25 * down, 0, (2 * j - 1) * .3 * down)
                a.arms[j].rotation.x = -1.0 * down
    if quad and move != "cheira":
        a.neck.position.y = 1.58

func mimic(mood: String, key: String, t: float, i: int) -> Dictionary:
    var blink := fmod(t + i * .83, 2.7) < .12 and t > .3
    var wide: float = {"surpreso": 1.22, "medo": 1.18, "bravo": .8, "triste": .84}.get(mood, 1.0)
    var brow: Array = {"bravo": [-.07, .42], "triste": [.03, -.42], "medo": [.1, -.34], "surpreso": [.17, -.1], "feliz": [.06, -.12], "animado": [.08, -.1]}.get(mood, [0.0, -.05])
    var curve: float = {"feliz": .15, "animado": .14, "bravo": -.1, "triste": -.12, "medo": -.07, "surpreso": 0.0}.get(mood, .07)
    var open: Array = {"A": [.8, .16], "B": [1, .32], "C": [1, .69], "D": [1.05, 1.16], "E": [.68, .8], "F": [.41, .56], "G": [.87, .36], "H": [.94, .52]}.get(key, [])
    if open.is_empty() and mood == "surpreso":
        open = [.6, .9]
    return {"blink": blink, "wide": wide, "brow": brow, "curve": curve, "open": open, "scared": mood in ["medo", "surpreso"], "look": .05 * sin(floorf(t * .7 + i) * 2.4)}

func expression(f: Dictionary, mood: String, key: String, t: float, i: int):
    var mien := mimic(mood, key, t, i)
    var open: Array = mien.open
    for k in range(2):
        var s := 2 * k - 1
        f.eyes[k][0].scale = Vector3(1, .07 if mien.blink else mien.wide, 1)
        f.eyes[k][1].scale = Vector3.ONE * (.72 if mien.scared else 1.0)
        f.eyes[k][1].position.x = mien.look
        f.brows[k].position.y = f.lift + .42 + mien.brow[0]
        f.brows[k].rotation.z = s * mien.brow[1]
        f.tears[k].visible = mood == "triste"
        f.tears[k].position.y = -.05 - fmod(t * .5 + k * .4, 1.0) * .6
    f.mouth.visible = not open.is_empty()
    if not open.is_empty():
        f.mouth.scale = Vector3(open[0], open[1], 1)
    for k in range(17):
        var u := (k - 8) / 8.0
        f.smile[k].visible = open.is_empty()
        f.smile[k].position = f.at + Vector3(u * .23, mien.curve * (u * u - .5), -.035 * u * u)

func shoot(kind: String, count: int, seen: Array, e: float, length: float):
    var u := clampf(e / maxf(length, .1), 0, 1)
    var s := u * u * (3 - 2 * u)
    var wide: float = span[count - 1]
    var middle := Vector3(0, 2.0 + .09 * (wide - 9), 0)
    var tight := Vector3(0, 2.05, 0)
    var near := wide * .72
    if not seen.is_empty():
        var low: Vector3 = seen[0]
        var high: Vector3 = seen[0]
        for at in seen:
            low = low.min(at)
            high = high.max(at)
        tight = (low + high) * .5 + Vector3(0, -.28, 0)
        # A largura visível é .387 da distância; sobra um ombro de cada lado.
        near = clampf((high.x - low.x + 1.7) / .387, 6.4, wide)
    var target := middle
    var dist := wide - .5 * s
    var swing := 0.0
    match kind:
        "close":
            target = tight
            dist = near - .35 * s
        "aproxima":
            target = middle.lerp(tight, s)
            dist = lerpf(wide, near, s)
        "afasta":
            target = tight.lerp(middle, s)
            dist = lerpf(near, wide, s)
        "lateral":
            target = middle + Vector3(lerpf(-.7, .7, s), 0, 0)
            swing = lerpf(-.3, .3, s)
        "orbita": swing = lerpf(-.62, .62, s)
        "treme":
            target += Vector3(sin(e * 47), sin(e * 39), 0) * .05
    if flat:
        cam.size = dist * .69
        cam.position = target + Vector3(0, 10, 60)
    else:
        cam.position = target + Vector3(sin(swing) * dist, .45, cos(swing) * dist)
    cam.look_at(target)
