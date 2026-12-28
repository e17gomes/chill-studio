extends "res://blocos.gd"
# Mundo de blocos com textura de pixel. O boneco tem 32 pixels de altura e cada bloco, 16.
const PX := .0875
const B := PX * 16
const SIDES = ["front", "back", "right", "left", "top", "bottom"]
var acting := false
var density := 5.0
var blocks := {}
var textures := {}

# ---------- texturas ----------
func grain(x: int, y: int, id := 0) -> float:
    return fposmod(sin(x * 12.9898 + y * 78.233 + id * 37.719) * 43758.5453, 1.0)

func plain(image: Image) -> StandardMaterial3D:
    var m := StandardMaterial3D.new()
    m.albedo_texture = ImageTexture.create_from_image(image)
    m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
    m.roughness = 1.0
    m.metallic_specular = 0.0
    return m

# Um quadro 16x16 de cada material; `side` muda grama e tronco.
func tile(kind: String, c: Color, side: String) -> Image:
    var image := Image.create(16, 16, false, Image.FORMAT_RGBA8)
    var dirt := Color("8a6242")
    for y in range(16):
        for x in range(16):
            var g := grain(x, y, kind.length())
            var k := c * (.9 + .2 * g)
            match kind:
                "grama", "neve":
                    var fringe := 3 + int(grain(x, 0, 5) * 3)
                    if side == "bottom" or side == "side" and y >= fringe:
                        k = dirt * (.82 + .3 * floorf(grain(x, y, 9) * 4) / 4)
                    else:
                        k = c * ((.84 if kind == "grama" else .95) + (.28 if kind == "grama" else .06) * floorf(g * 4) / 4)
                "pedra":
                    k = c * (.9 + .16 * floorf(grain(x / 3, y, 3) * 3) / 3)
                "pedregulho":
                    var row := y / 5
                    var edge := y % 5 == 0 or (x + row * 3) % 6 == 0
                    k = c * (.66 if edge else .9 + .22 * g)
                "tijolo":
                    var row := y / 4
                    k = c * (.72 if y % 4 == 3 or (x + (row % 2) * 4) % 8 == 7 else .95 + .1 * g)
                "tabua":
                    var row := y / 4
                    k = c * (.68 if y % 4 == 3 or x == (row * 7 + 3) % 16 else .92 + .12 * grain(x / 4, y, 2))
                "tronco":
                    if side == "side":
                        k = c * (.72 + .4 * floorf(grain(x, y / 5, 4) * 3) / 3)
                    else:
                        var d := maxi(absi(x * 2 - 15), absi(y * 2 - 15))
                        k = c * .8 if d > 13 else Color("b8935a") * (.85 if (d / 2) % 2 else 1.0)
                "folha": k = c * (.5 if g < .22 else .75 + .4 * floorf(g * 4) / 4)
                "areia": k = c * (.93 + .1 * floorf(g * 3) / 3)
                "agua": k = c * (.92 + .16 * grain((x + y / 3) / 4, y / 2, 6))
                "lava": k = c.lerp(Color("ffd84a"), floorf(grain(x / 3, y / 3, 8) * 3) / 3)
                "minerio":
                    var gem := grain(x / 3, y / 3, 11) > .72 and g > .2
                    k = c if gem else Color("84848c") * (.88 + .16 * g)
                "cacto": k = c * (.7 if x % 4 == 0 and side == "side" else .92 + .14 * g)
                "vidro":
                    k = Color("4a5566") if x in [0, 15] or y in [0, 15] else c * (1.12 if absi(x - y) < 2 else 1.0)
            k.a = 1
            image.set_pixel(x, y, k.clamp())
    return image

func cube(parts: Array) -> ArrayMesh:
    # parts: [tamanho, [[u0, v0, u1, v1] por face na ordem de SIDES]]; uma superfície por face se vier "split".
    var half: Vector3 = parts[0] * .5
    var made := ArrayMesh.new()
    var st := SurfaceTool.new()
    var axes := [[Vector3(1, 0, 0), Vector3(0, 0, 1)], [Vector3(-1, 0, 0), Vector3(0, 0, -1)], [Vector3(0, 0, -1), Vector3(1, 0, 0)],
        [Vector3(0, 0, 1), Vector3(-1, 0, 0)], [Vector3(1, 0, 0), Vector3(0, 1, 0)], [Vector3(1, 0, 0), Vector3(0, -1, 0)]]
    var split: bool = parts.size() > 2
    if not split:
        st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for f in range(6):
        if split:
            st.begin(Mesh.PRIMITIVE_TRIANGLES)
        var across: Vector3 = axes[f][0]
        var out: Vector3 = axes[f][1]
        var up := out.cross(across)
        var r: Array = parts[1][f]
        for k in [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]:
            st.set_normal(out)
            st.set_uv(Vector2(lerpf(r[0], r[2], k[0]), lerpf(r[1], r[3], k[1])))
            st.add_vertex((across * (k[0] * 2 - 1) + up * (1 - k[1] * 2) + out) * half)
        if split:
            st.commit(made)
    if not split:
        st.commit(made)
    return made

func block(kind: String, c: String, x: int, y: int, z: int, sink := 0.0):
    var key := kind + "|" + c
    if not blocks.has(key):
        blocks[key] = {}
    blocks[key][Vector3i(x, y, z)] = Transform3D(Basis(), Vector3(x * B, (y + .5) * B - sink, z * B))

func build_blocks():
    if not unit.has("block"):
        var side := [0.0, 0.0, 1 / 3.0, 1.0]
        unit["block"] = cube([Vector3.ONE * B, [side, side, side, side, [1 / 3.0, 0.0, 2 / 3.0, 1.0], [2 / 3.0, 0.0, 1.0, 1.0]]])
    for key in blocks:
        if not textures.has(key):
            var name: PackedStringArray = key.split("|")
            var sheet := Image.create(48, 16, false, Image.FORMAT_RGBA8)
            for k in range(3):
                sheet.blit_rect(tile(name[0], Color(name[1]), ["side", "top", "bottom"][k]), Rect2i(0, 0, 16, 16), Vector2i(k * 16, 0))
            textures[key] = plain(sheet)
            if name[0] in ["lava", "luz"]:
                glowing(textures[key])
        var many := MultiMesh.new()
        many.transform_format = MultiMesh.TRANSFORM_3D
        many.mesh = unit["block"]
        many.instance_count = blocks[key].size()
        var k := 0
        for at in blocks[key].values():
            many.set_instance_transform(k, at)
            k += 1
        var n := MultiMeshInstance3D.new()
        n.multimesh = many
        n.material_override = textures[key]
        place.add_child(n)
    blocks.clear()

func glowing(m: StandardMaterial3D):
    m.emission_enabled = true
    m.emission_texture = m.albedo_texture
    m.emission_energy_multiplier = .9

# ---------- formas ----------
func world(c: String, glow: bool, kind := "liso") -> StandardMaterial3D:
    var key := "mundo " + kind + c + str(glow)
    if not mats.has(key):
        var m := plain(tile(kind, Color.WHITE * .95, "side"))
        m.albedo_color = Color(c)
        m.uv1_triplanar = true
        m.uv1_world_triplanar = true
        m.uv1_scale = Vector3.ONE / B
        if glow:
            m.emission_enabled = true
            m.emission = Color(c)
            m.emission_energy_multiplier = .75
        mats[key] = m
    return mats[key]

func shape(parent, kind: String, pos: Vector3, size: Vector3, c: String, glow := false) -> MeshInstance3D:
    if acting:
        var box := size.abs()
        if kind == "ring":
            box.y *= .16
        elif kind == "cone":
            box *= Vector3(.62, 1, .62)
        var tint := Color(c)
        var n := part(parent, pos, Vector3i((box * density).round()).max(Vector3i.ONE), func(_f, _x, _y, _w, _h): return tint, box)
        if glow:
            for k in range(6):
                glowing(n.mesh.surface_get_material(k))
        return n
    var n := MeshInstance3D.new()
    parent.add_child(n)
    n.position = pos
    n.scale = size
    # Bola e cone viram degraus; o resto é caixa.
    var big := size.abs()[size.abs().max_axis_index()] > .55
    var steps := [[0.0, 1.0, 1.0]]
    if kind == "ball":
        steps = [[0.0, .56, 1.0], [0.0, 1.0, .64]] if big else [[0.0, .84, .84]]
    elif kind == "cone":
        steps = [[-.375, .25, .92], [-.125, .25, .68], [.125, .25, .44], [.375, .25, .2]]
    elif kind == "ring":
        steps = [[0.0, .12, 1.0]]
    for s in steps:
        var piece := MeshInstance3D.new()
        n.add_child(piece)
        piece.mesh = mesh_for("box")
        piece.position.y = s[0]
        piece.scale = Vector3(s[2], s[1], s[2])
        piece.material_override = world(c, glow)
    return n

# Caixa do boneco: cada face tem a própria textura, um pixel de tinta por pixel do corpo.
func part(parent, pos: Vector3, px: Vector3i, painter: Callable, size := Vector3.ZERO) -> MeshInstance3D:
    var n := MeshInstance3D.new()
    parent.add_child(n)
    n.position = pos
    var full := [0.0, 0.0, 1.0, 1.0]
    n.mesh = cube([size if size != Vector3.ZERO else Vector3(px) * PX, [full, full, full, full, full, full], "split"])
    for f in range(6):
        var side: String = SIDES[f]
        var w: int = px.z if side in ["left", "right"] else px.x
        var h: int = px.z if side in ["top", "bottom"] else px.y
        var image := Image.create(w, h, false, Image.FORMAT_RGBA8)
        for y in range(h):
            for x in range(w):
                var c: Color = painter.call(side, x, y, w, h)
                var edge := .95 if w > 3 and x in [0, w - 1] or h > 3 and y == h - 1 else 1.0
                image.set_pixel(x, y, Color(c * (edge * (.94 + .1 * grain(x, y, f + w))), 1).clamp())
        n.mesh.surface_set_material(f, plain(image))
    return n

# ---------- elenco ----------
func prop(parent, pos: Vector3, size: Vector3, c: String) -> Node3D:
    acting = true
    density = 8.0
    var n := super(parent, pos, size, c)
    acting = false
    return n

func quad_head(h: Node3D, p: Dictionary) -> Dictionary:
    density = 5.0
    var face := build_skull(h, p)
    density = 9.0
    return face

func build_quad(p: Dictionary) -> Dictionary:
    acting = true
    density = 10.0
    var a := super(p)
    acting = false
    return a

func build_actor(p: Dictionary) -> Dictionary:
    acting = true
    var root := group(self, 0, 0, 0)
    root.scale = Vector3.ONE * float(p.altura) * 1.08
    var hips := group(root, 0, 0, 0)
    var skin := Color(p.pele)
    var suit := Color(p.roupa_cor) if p.roupa != "nenhum" else skin
    var pants := Color(p.calca) if p.roupa in ["camisa", "terno", "jaqueta", "armadura"] else suit if p.roupa in ["robe", "macacao"] else skin
    var shoe := Color(p.sapato) if p.roupa != "nenhum" else skin.darkened(.12)
    var cloth: String = p.roupa
    var cream := Color("f7f3ea")
    var body := func(f, x, y, w, _h) -> Color:
        var mid: bool = f == "front" and x in [3, 4]
        match cloth:
            "camisa":
                if f == "front" and (y == 0 and x > 1 and x < 6 or y == 1 and mid): return skin
                if y == 11: return pants
            "vestido":
                if f in ["front", "back"] and y == 0 and x > 1 and x < 6: return skin
                if y == 8: return suit.lightened(.35)
            "robe":
                if mid and y < 8: return suit.lightened(.25)
                if y == 8: return suit.lightened(.4)
            "terno":
                if mid: return Color("dd2540") if y > 0 and y < 7 else cream
                if f == "front" and (x == 2 or x == 5): return cream if y < 5 else suit.lightened(.14) if y < 7 else suit
            "jaqueta":
                if mid: return cream
                if f == "front" and (x == 2 or x == 5) or y == 0 or y == 11: return suit.darkened(.25)
            "macacao":
                if y < 5 and not (f in ["front", "back"] and (x == 1 or x == 6)): return Color("fff1cf")
                if f == "front" and y == 5 and (x == 1 or x == 6): return Color("f0b92e")
            "armadura":
                if y in [0, 5, 11] or mid and y < 5: return suit.lightened(.35)
        return suit
    part(hips, Vector3(0, 18 * PX, 0), Vector3i(8, 12, 4), body).scale.x = clampf(p.largura, .92, 1.15)
    var legs := []
    var arms := []
    var sleeve := 0 if cloth == "nenhum" else 5 if cloth in ["camisa", "vestido"] else 10
    for s in [-1, 1]:
        var leg := group(hips, s * 2 * PX, 12 * PX, 0)
        part(leg, Vector3(0, -6 * PX, 0), Vector3i(4, 12, 4), func(f, _x, y, _w, _h) -> Color:
            return shoe if f == "bottom" or f != "top" and y >= 10 else pants, Vector3(4, 12, 4) * PX * .995)
        legs.append(leg)
        var arm := group(hips, s * 6 * PX, 22 * PX, 0)
        part(arm, Vector3(0, -4 * PX, 0), Vector3i(4, 12, 4), func(f, _x, y, _w, _h) -> Color:
            if f == "bottom" or f != "top" and y >= sleeve: return skin
            return Color("fff1cf") if cloth == "macacao" else suit.darkened(.2) if y == sleeve - 1 and f != "top" else suit)
        arms.append(arm)
    if cloth in ["vestido", "robe"]:
        var hem := 6 if cloth == "vestido" else 10
        part(hips, Vector3(0, (13 - hem * .5) * PX, 0), Vector3i(9, hem, 6), func(f, x, y, _w, h) -> Color:
            return suit.lightened(.3) if y == h - 1 and f != "top" else suit.darkened(.08) if x % 3 == 0 else suit)
    var head := group(hips, 0, 28 * PX, 0)
    head.scale = Vector3.ONE * (8 * PX / 1.6)
    density = 5.0
    var face := build_skull(head, p)
    # Os acessórios foram medidos para o corpo do 3D comum; este grupo converte.
    var gear := group(hips, 0, .42, 0)
    gear.scale = Vector3(.72, 1, .5)
    density = 9.0
    for item in p.acessorios:
        var c: String = item.cor if item.cor != "" else p.cabelo_cor
        var on_body: bool = item.tipo in ["gravata", "cachecol", "mochila", "capa", "asas", "avental"]
        density = 9.0 if on_body else 5.0
        accessory(gear, head, arms, item.tipo, c, 1.0)
    pixel_tail(hips, p.especie, skin)
    acting = false
    return {"root": root, "hips": hips, "head": head, "legs": legs, "arms": arms, "face": face, "tall": float(p.altura)}

# Caixa medida em pixels do rosto (8x8), a partir do centro da cabeça.
func bit(h: Node3D, x: float, y: float, z: float, w: float, tall: float, d: float, c: Color) -> MeshInstance3D:
    return part(h, Vector3(x, y, z) * .2, Vector3i(ceili(w), ceili(tall), ceili(d)), func(_f, _x, _y, _w, _h): return c, Vector3(w, tall, d) * .2)

func build_skull(h: Node3D, p: Dictionary) -> Dictionary:
    var skin := Color(p.pele)
    var dark := skin.darkened(.22)
    var hair_color := Color(p.cabelo_cor)
    var style: String = p.cabelo
    var bald := style == "nenhum"
    var long: bool = style in ["longo", "ondulado", "trancas", "rabo"]
    var kind: String = p.especie
    var pattern := func(x: int, y: int) -> Color:
        match kind:
            "morango", "framboesa": return Color("ffe28a") if (x * 3 + y * 5) % 11 == 0 else skin
            "melancia": return dark if x % 3 == 0 else skin
            "abacaxi": return dark if (x + y) % 3 == 0 else skin
            "uva": return skin.lightened(.18) if (x + y * 2) % 4 == 0 else skin
        return skin
    var paint_head := func(f, x, y, w, _h) -> Color:
        if bald:
            return pattern.call(x, y) if f != "front" else skin
        if f == "top" or f == "back" and y < (8 if long else 6): return hair_color
        if f in ["left", "right"]:
            var behind: int = x if f == "left" else w - 1 - x
            if y < 2 or behind < (5 if long else 3) and y < (8 if long else 5): return hair_color
        if f == "front" and (y == 0 or y == 1 and x not in [3, 4, 5] or long and x in [0, 7] and y < 7): return hair_color
        return skin
    var skull := part(h, Vector3.ZERO, Vector3i(8, 8, 8), paint_head, Vector3.ONE * 1.6)
    if not bald:
        pixel_hair(h, style, hair_color)
    match kind:
        "gato", "raposa":
            for s in [-1, 1]:
                bit(h, s * 2.5, 5, 0, 2.6, 2, 1.2, skin)
                bit(h, s * 2.5, 4.8, .5, 1.2, 1.2, .5, Color("ffb3bd") if kind == "gato" else Color("2b2740"))
        "cachorro":
            for s in [-1, 1]: bit(h, s * 4.5, 1, 0, 1.2, 5, 3, dark)
        "coelho":
            for s in [-1, 1]:
                bit(h, s * 1.8, 7, -.5, 2, 6, 1.2, skin)
                bit(h, s * 1.8, 7, .1, 1, 4.6, .4, Color("ffb3bd"))
        "urso", "rato", "leao":
            if kind == "leao": bit(h, 0, 0, -1.4, 12, 11.4, 3.4, Color("a8551f"))
            var ear := 4.0 if kind == "rato" else 2.4
            for s in [-1, 1]: bit(h, s * 3.4, 4.6, 0, ear, ear, 1.1, skin if kind != "rato" else dark)
        "porco":
            bit(h, 0, -1, 4.3, 4, 3, 1, dark)
            for s in [-1, 1]:
                bit(h, s * 1.2, -1, 4.7, 1, 1, .5, Color("8c3d52"))
                bit(h, s * 3, 4.6, 1, 2, 1.6, 1.2, dark)
        "sapo":
            for s in [-1, 1]: bit(h, s * 2.4, 4.6, 2, 2.6, 2, 2.6, skin)
        "passaro":
            bit(h, 0, -1, 4.8, 4, 2, 2, Color("ffab2e"))
            bit(h, 0, 5, -.5, 1.2, 2.4, 3, dark)
        "dragao":
            for s in [-1, 1]: bit(h, s * 2.4, 5.2, -1, 1.2, 3, 1.2, Color("fff1cf"))
            bit(h, 0, -1.7, 4.5, 5, 2.6, 1.4, skin.lightened(.25))
            for k in range(3): bit(h, 0, 4 - k * 3, -4.5, 1.2, 2, 1.4, Color("ffb43b"))
        "unicornio":
            bit(h, 0, 6, 2.6, 1.1, 4.4, 1.1, Color("ffd866"))
            for k in range(4): bit(h, 0, 3.8 - k * 2.2, -4.4, 3, 2.2, 1.6, [Color("f673ad"), Color("b69aee"), Color("8fd0ff")][k % 3])
        "robo":
            bit(h, 0, 5.5, 0, .8, 3, .8, Color("2b2740"))
            bit(h, 0, 7.4, 0, 1.8, 1.6, 1.8, Color("ff5a5a"))
            for s in [-1, 1]: bit(h, s * 4.4, 0, 0, 1, 3, 3, dark)
        "alien":
            for s in [-1, 1]:
                bit(h, s * 2, 5.4, 0, .7, 3, .7, dark)
                bit(h, s * 2, 7.4, 0, 1.6, 1.6, 1.6, Color("ffe066"))
        "monstro":
            for s in [-1, 1]: bit(h, s * 3.4, 5, 0, 1.4, 3, 1.4, Color("fff1cf"))
    if p.fruta:
        bit(h, 0, 4.8, 0, .9, 2.4, .9, Color("65372c"))
        if kind == "abacaxi":
            for k in range(5): bit(h, (k - 2) * 1.2, 5.6 - absf(k - 2) * .5, 0, 1.2, 4, 1.4, Color("3aa454") if k % 2 else Color("2c7a44"))
        elif kind in ["morango", "framboesa", "tomate"]: bit(h, 0, 4.2, 0, 6, .6, 6, Color("2f8a48"))
        else: bit(h, 1.9, 5.4, 0, 3, .7, 1.8, Color("3aa454"))
    var skin_material: StandardMaterial3D = skull.mesh.surface_get_material(0)
    var white := Color("ffffff") if kind != "robo" else Color("23283c")
    var snout := {"gato": "ef7d8f", "raposa": "2b2740", "cachorro": "2b2740", "coelho": "ef7d8f", "urso": "2b2740", "leao": "2b2740", "rato": "ef7d8f", "unicornio": "c77c9c"}
    return {"tex": skin_material.albedo_texture, "base": skin_material.albedo_texture.get_image(), "skin": skin, "white": white, "robot": kind == "robo", "bone": kind == "esqueleto",
        "iris": Color(p.olhos) if p.olhos != "281935" else Color("7df0ff") if kind == "robo" else Color("3f3a9c"), "brow": hair_color.darkened(.3) if not bald else skin.darkened(.5),
        "nose": Color(snout[kind]) if snout.has(kind) else null, "beard": p.acessorios.filter(func(a): return a.tipo in ["barba", "bigode"]), "hair": hair_color, "seen": ""}

func pixel_hair(h: Node3D, style: String, c: Color):
    match style:
        "longo", "ondulado":
            bit(h, 0, -1.6, -4.2, 8.6, 12, 1.2, c)
            for s in [-1, 1]: bit(h, s * 4.2, -1.5, -1.6, .9, 10.4, 4.4, c)
            if style == "ondulado":
                for s in [-1, 1]:
                    for k in range(3): bit(h, s * 4.7, 1.5 - k * 3, .4, 1.2, 1.6, 1.8, c)
        "trancas":
            for s in [-1, 1]:
                for k in range(3): bit(h, s * 4.9, -1.2 - k * 2.2, 0, 1.8 - k * .2, 2, 1.8, c if k % 2 == 0 else c.lightened(.14))
                bit(h, s * 4.9, -7.2, 0, 1.4, .8, 1.4, Color("ffd059"))
        "coque": bit(h, 0, 5.4, -1.4, 4, 3, 4, c)
        "rabo":
            bit(h, 0, 2, -5, 2.4, 2, 2, c)
            bit(h, 0, -2.4, -5.6, 2, 7.4, 1.6, c)
        "cacheado":
            for k in range(26):
                var x := roundf(grain(k, 1) * 8 - 4)
                var z := roundf(grain(k, 2) * 8 - 4)
                if z > 2.5 and absf(x) < 3: continue
                bit(h, x, 3.6 + grain(k, 3) * 1.2 if absf(x) < 3.5 and absf(z) < 3.5 else 1.0 + grain(k, 3) * 3, z, 2.4, 2.4, 2.4, c if k % 3 else c.lightened(.1))
        "moicano":
            for k in range(5): bit(h, 0, 4.8 - absf(k - 1.5) * .3, 3 - k * 1.7, 1.6, 2.6, 1.6, c)
        _: bit(h, 0, 3.6, -.3, 8.6, 1.4, 8.6, c)

func pixel_tail(hips: Node3D, kind: String, skin: Color):
    if kind in ["gato", "raposa", "cachorro", "leao", "rato", "dragao"]:
        var fat := 3 if kind in ["raposa", "dragao"] else 1
        var tail := group(hips, 1.5 * PX, 13 * PX, -2 * PX)
        tail.rotation = Vector3(-.7, 0, -.5)
        part(tail, Vector3(0, -4 * PX, 0), Vector3i(fat, 8, fat), func(f, _x, y, _w, _h) -> Color:
            return Color("fff1cf") if kind == "raposa" and (y > 5 or f == "bottom") else skin)
        tail.rotation.x = 2.2
    elif kind == "coelho":
        part(hips, Vector3(0, 13 * PX, -3 * PX), Vector3i(3, 3, 2), func(_f, _x, _y, _w, _h): return Color.WHITE)

func accessory(hips: Node3D, h: Node3D, arms: Array, kind: String, c: String, wide: float):
    var k := Color(c)
    match kind:
        "oculos":
            for s in [-1, 1]:
                for y in [-1.2, 1.2]: bit(h, s * 2, y, 4.2, 3, .5, .4, k)
                for x in [-1.3, 1.3]: bit(h, s * 2 + x, 0, 4.2, .5, 2.8, .4, k)
                bit(h, s * 4.1, .4, 2, .3, .5, 4.4, k)
            bit(h, 0, .3, 4.2, 1, .5, .4, k)
        "tapa-olho":
            bit(h, 2, 0, 4.1, 3, 2.4, .4, k)
            bit(h, 0, 1.8, 0, 8.4, .6, 8.4, k)
        "cartola":
            bit(h, 0, 4.3, 0, 11, .8, 11, k)
            bit(h, 0, 7.4, 0, 7, 6, 7, k)
            bit(h, 0, 5.4, 0, 7.4, 1.2, 7.4, Color("dd2540"))
        "chapeu":
            bit(h, 0, 4, 0, 13, .8, 13, k)
            bit(h, 0, 5.6, 0, 8, 3, 8, k)
            bit(h, 0, 4.8, 0, 8.4, 1, 8.4, k.darkened(.35))
        "bone":
            bit(h, 0, 4.1, 0, 8.8, 2, 8.8, k)
            bit(h, 0, 3.5, 5.4, 7, .6, 3, k.darkened(.15))
        "coroa":
            bit(h, 0, 4.7, 0, 8.4, 1.4, 8.4, k)
            for x in [-3.6, 0, 3.6]:
                for z in [-3.6, 3.6]: bit(h, x, 6, z, 1.2, 1.6, 1.2, k)
            bit(h, 0, 4.7, 4.3, 1.2, 1, .4, Color("dd2540"))
        "laco":
            for s in [-1, 1]: bit(h, 2.4 + s * 1.5, 4.7, 1.5, 2, 2.2, 1.2, k)
            bit(h, 2.4, 4.7, 1.6, 1.1, 1.2, 1.4, k.darkened(.25))
        "barba": bit(h, 0, -4, 3.4, 6, 3, 2, k)
        "bigode": pass
        _: super(hips, h, arms, kind, c, wide)

# O rosto é redesenhado nos próprios 8x8 pixels, só quando muda.
func expression(f: Dictionary, mood: String, key: String, t: float, i: int):
    var mien := mimic(mood, key, t, i)
    var tall: float = 0.0 if mien.open.is_empty() else mien.open[1]
    var mouth := 0 if tall < .1 else 1 if tall < .5 else 2 if tall < .85 else 3
    var look := 0 if absf(mien.look) < .03 else 1
    var state := "%s %d %s %d %d" % [mood, mouth, mien.blink, look, int(t * 2) % 3 if mood == "triste" else 0]
    if state == f.seen:
        return
    f.seen = state
    var image: Image = f.base.duplicate()
    var skin: Color = f.skin
    var dot := func(x: int, y: int, c: Color): image.set_pixel(x, y, c)
    if f.robot:
        image.fill_rect(Rect2i(1, 2, 6, 5), Color("23283c"))
    if f.nose != null:
        image.fill_rect(Rect2i(2, 5, 4, 3), skin.lightened(.5))
        image.fill_rect(Rect2i(3, 5, 2, 1), f.nose)
    elif not f.robot and not f.bone:
        image.fill_rect(Rect2i(3, 5, 2, 1), skin.darkened(.14))
    for hairy in f.beard:
        var c := Color(hairy.cor) if hairy.cor != "" else Color(f.hair)
        if hairy.tipo == "barba":
            image.fill_rect(Rect2i(1, 6, 6, 2), c)
        image.fill_rect(Rect2i(2, 5, 4, 1), c)
    for s in [0, 1]:
        var outer := 1 if s == 0 else 6
        var inner := 2 if s == 0 else 5
        if f.bone:
            image.fill_rect(Rect2i(mini(outer, inner), 3, 2, 2), Color("2b2740"))
        elif mien.blink:
            dot.call(outer, 4, skin.darkened(.3))
            dot.call(inner, 4, skin.darkened(.3))
        else:
            dot.call(outer, 4, f.white)
            dot.call(inner, 4, f.iris)
            if mien.scared:
                dot.call(outer, 3, f.white)
                dot.call(inner, 3, f.white)
        var brow: Color = Color("ffffff") if f.robot else f.brow
        match mood:
            "bravo":
                dot.call(inner, 3, brow)
                dot.call(outer, 2, brow)
            "triste", "medo":
                dot.call(inner, 2, brow)
                dot.call(outer, 3 if mood == "triste" else 2, brow)
            "surpreso":
                dot.call(inner, 2, brow)
                dot.call(outer, 2, brow)
        if mood == "triste":
            dot.call(outer, 5 + int(t * 2) % 3, Color("7fd0ff"))
    var ink := Color("7df0ff") if f.robot else Color("4a1a22")
    match mouth:
        0:
            if mood in ["triste", "bravo", "medo"]:
                image.fill_rect(Rect2i(3, 6, 2, 1), ink)
                dot.call(2, 7, ink)
                dot.call(5, 7, ink)
            else:
                image.fill_rect(Rect2i(2, 6, 4, 1), ink)
                if mood in ["feliz", "animado"]:
                    dot.call(1, 5, ink)
                    dot.call(6, 5, ink)
        1: image.fill_rect(Rect2i(2, 6, 4, 1), ink.darkened(.4))
        2:
            image.fill_rect(Rect2i(3, 6, 2, 2), ink.darkened(.4))
        3:
            image.fill_rect(Rect2i(2, 6, 4, 2), ink.darkened(.4))
            image.fill_rect(Rect2i(3, 7, 2, 1), Color("e0605f"))
    f.tex.update(image)

# ---------- lugares ----------
func set_place(index: int):
    super(index)
    var p: Dictionary = data.lugares[index]
    if not p.interior and p.nome not in ["espaco", "fundo do mar"]:
        var night: bool = p.luz == "noite"
        var disc := "e9eeff" if night else "ffd27a" if p.luz == "tarde" else "fff6c4"
        shape(place, "box", Vector3(3.0, 9.4, -17), Vector3(2.0, 2.0, .1), disc, true)
        for j in range(5):
            var g := group(place, j * 4.2 - 9, 8.2 + (j % 3) * 1.1, -16)
            for k in range(3):
                shape(g, "box", Vector3((k - 1) * 1.2, (k % 2) * .35, 0), Vector3(2.2, .5, 1.6), "5d6796" if night else "ffffff", not night)
            weather.append({"node": g, "kind": "nuvem", "home": g.position, "seed": j})
    build_blocks()

func rise(x: int, z: int) -> int:
    if z > -7:
        return 0
    return clampi(roundi(.9 + 1.1 * sin(x * .8 + 1) + .5 * sin(x * 1.9)) + (1 if z < -8 else 0), 0, 3)

func ground(p: Dictionary, c: Color):
    var tint := c.to_html(false)
    if p.interior:
        var n := MeshInstance3D.new()
        place.add_child(n)
        n.mesh = mesh_for("box")
        n.position = Vector3(0, -.15, 0)
        n.scale = Vector3(44, .3, 34)
        n.material_override = world(tint, false, "pedregulho" if p.nome == "caverna" else "tabua")
        return
    var kinds := []
    for item in p.itens:
        kinds.append(item.tipo)
    var top := "neve" if "neve" in p.clima else "areia" if p.nome in ["praia", "deserto", "fundo do mar"] else "pedregulho" if p.nome in ["cidade", "feira", "cemiterio"] else "pedra" if p.nome in ["espaco", "vulcao"] else "grama"
    if top == "grama":
        # O verde da grama é mais fechado que o chão do desenho.
        tint = c.lerp(Color("5f9f3a"), .55).to_html(false)
    for x in range(-10, 11):
        for z in range(-10, 8):
            if "mar" in kinds and z <= -3:
                block("agua", "3f76e4", x, -1, z, .14)
                continue
            var high := rise(x, z) if top in ["grama", "neve", "areia"] and p.nome != "fundo do mar" and "mar" not in kinds else 0
            for y in range(-1, high):
                block(top if y == high - 1 else "pedra" if top == "areia" and y < 0 else top, tint, x, y, z)

func wall(p: Dictionary, c: Color):
    var n := MeshInstance3D.new()
    place.add_child(n)
    n.mesh = mesh_for("box")
    n.position = Vector3(0, 6, -4.0)
    n.scale = Vector3(44, 14, .5)
    var kind := "pedregulho" if p.nome == "caverna" else "tijolo" if p.nome in ["restaurante", "sala", "hospital", "laboratorio"] else "tabua"
    n.material_override = world(c.to_html(false), false, kind)
    if p.nome == "caverna":
        for x in range(-6, 7):
            for y in range(0, 7):
                var g := grain(x, y, 21)
                if g > .8:
                    block("minerio", ["4ee0dc", "f0c04a", "e0453f", "3b3b44"][int(g * 100) % 4], x, y, -3)
                elif g < .22 or absi(x) > 3 and y < 5:
                    block("pedra", c.lightened(.1).to_html(false), x, y, -3)
        for s in [-1, 1]:
            shape(place, "box", Vector3(s * 1.9, 3.4, -3.4), Vector3(.16, .7, .16), "7a4a2e")
            shape(place, "box", Vector3(s * 1.9, 3.85, -3.4), Vector3(.2, .24, .2), "ffd84a", true)
    else:
        shape(place, "box", Vector3(0, .2, -3.7), Vector3(44, .4, .14), c.darkened(.25).to_html(false))

# Planta em cruz: dois quadros recortados, como nas flores de pixel.
func plant(at: Vector3, id: int, petal: String):
    var key := "planta " + petal
    if not mats.has(key):
        var image := Image.create(16, 16, false, Image.FORMAT_RGBA8)
        for y in range(16):
            for x in range(16):
                if petal == "":
                    if grain(x, 0, 3) > .35 and y > 3 + int(grain(x, 1, 7) * 9): image.set_pixel(x, y, Color("5f9f3a") * (.75 + .4 * grain(x, y)) + Color(0, 0, 0, 1))
                elif x in [7, 8] and y > 7 or y in [11, 12] and x in [5, 6, 9, 10]: image.set_pixel(x, y, Color("3f8a3a"))
                elif absi(x * 2 - 15) + absi(y * 2 - 9) < 9: image.set_pixel(x, y, Color("f7c52b") if absi(x * 2 - 15) + absi(y * 2 - 9) < 4 else Color(petal))
        var m := plain(image)
        m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
        m.cull_mode = BaseMaterial3D.CULL_DISABLED
        mats[key] = m
    var stem := alive(group(place, at.x, 0, at.z), .05, id)
    for s in [-1, 1]:
        var n := MeshInstance3D.new()
        stem.add_child(n)
        n.mesh = QuadMesh.new()
        n.mesh.size = Vector2.ONE * B * .8
        n.position.y = B * .4
        n.rotation.y = s * PI / 4
        n.material_override = mats[key]
        n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

func tree(x: int, z: int, tall: int, leaf: String):
    var low := rise(x, z)
    for dy in range(4):
        var r := 2 if dy < 2 else 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if absi(dx) == r and absi(dz) == r and (dy == 3 or grain(x + dx, z + dz, dy) < .5): continue
                block("folha", leaf, x + dx, low + tall - 2 + dy, z + dz)
    for y in range(tall): block("tronco", "6b4e2e", x, low + y, z)

func scenery(kind: String, c: String, night: bool, inside: bool):
    if inside:
        super(kind, c, night, inside)
        return
    match kind:
        "arvore":
            for spot in [[-3, -6, 4], [4, -7, 5], [-7, -8, 5], [8, -8, 4]]:
                tree(spot[0], spot[1], spot[2], has(c, "4a8a2c"))
            for j in range(12): plant(Vector3(fmod(j * 2.9, 10.0) - 5, 0, -1.8 - fmod(j * 1.7, 4.0)), j, "")
        "pinheiro":
            for x in [-7, -3, 3, 7]:
                var z: int = -9 - absi(x) % 2
                var low := rise(x, z)
                for y in range(6):
                    block("tronco", "4a3420", x, low + y, z)
                    var r := [0, 2, 1, 2, 1, 1][y] as int
                    for dx in range(-r, r + 1):
                        for dz in range(-r, r + 1):
                            if absi(dx) + absi(dz) <= r and (dx or dz): block("folha", has(c, "2f5f3c"), x + dx, low + y, z + dz)
                block("folha", has(c, "2f5f3c"), x, low + 6, z)
        "palmeira":
            for s in [-1, 1]:
                for y in range(4): block("tronco", "9a7440", s * 2, y, -3)
                for d in [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [2, 0], [-2, 0]]:
                    block("folha", has(c, "3f9a3a"), s * 2 + d[0], 4 if absi(d[0]) < 2 else 3, -3 + d[1])
        "predio":
            for j in range(4):
                var tall := 5 + (j * 3 + 1) % 4
                var wall_color := has(c, ["8f9aa8", "a86f5a", "c8c0ae", "6f8a94"][j])
                for x in range(3):
                    for y in range(tall):
                        var pane := x == 1 and y % 2 == 1 or x != 1 and y % 3 == 2
                        var on := night and grain(x + j * 3, y, 2) > .4
                        block("luz" if pane and on else "vidro" if pane else "tijolo" if j % 2 else "pedra", "ffd889" if pane and on else "8fd0ea" if pane and not night else "39415f" if pane else wall_color, j * 4 - 7 + x, y, -6)
        "casa":
            var wood := has(c, "b88a54")
            for x in range(1, 6):
                for y in range(3):
                    var door := x == 3 and y < 2
                    var pane := x in [2, 4] and y == 1
                    block("tabua" if not pane else "vidro", "6b4426" if door else ("ffd889" if night else "9fd8ee") if pane else wood, x - 1, y, -6)
            for y in range(3):
                for x in range(y, 7 - y): block("tabua", "7a3f30", x - 1, 3 + y, -6)
        "montanha":
            for x in range(-10, 11):
                var tall := roundi(4.5 + 2.4 * sin(x * .62 + .6) + 1.2 * sin(x * 1.7))
                for y in range(maxi(tall, 1)):
                    block("areia" if y >= 5 and y >= tall - 2 else "pedra", "f6fafc" if y >= 5 and y >= tall - 2 else has(c, "8a8c92"), x, y, -11)
        "castelo":
            var stone := has(c, "a9a9ae")
            for x in range(-4, 5):
                var tower := absi(x) >= 3
                for y in range(7 if tower else 4):
                    var gate := absi(x) < 2 and y < 2
                    block("tabua" if gate else "tijolo", "5f3f26" if gate else stone, x, y, -7)
                if x % 2 == 0: block("tijolo", stone, x, 7 if tower else 4, -7)
        "nuvem": pass
        "flor":
            for j in range(16): plant(Vector3(fmod(j * 2.37, 9.0) - 4.5, 0, -1.5 - fmod(j * 1.71, 4.2)), j, has(c, ["e0403a", "ffd84f", "f4f4f4", "9a7be0"][j % 4]))
        "pedra":
            for spot in [[-2, -3], [3, -4], [-3, -4], [4, -3]]: block("pedregulho", has(c, "8b8d94"), spot[0], 0, spot[1])
            block("pedregulho", has(c, "8b8d94"), -3, 1, -4)
        "mar":
            for j in range(5):
                var wave := shape(place, "box", Vector3(0, -.1, -5.4 - j * 1.3), Vector3(2.2, .05, .18), "9fc2ff")
                weather.append({"node": wave, "kind": "onda", "home": Vector3((j % 3 - 1) * 2.6, -.1, wave.position.z), "seed": j})
        "vulcao":
            for x in range(-7, 8):
                for y in range(maxi(0, 7 - absi(x))):
                    var hot := y == 6 or x in [0, 1] and y > 1 or x == -1 and y > 3
                    block("lava" if hot else "pedra", "f0641e" if hot else has(c, "4c4046"), x, y, -8)
        "cacto":
            for spot in [[-2, -3, 3], [2, -4, 2], [4, -5, 3]]:
                for y in range(spot[2]): block("cacto", has(c, "3f8a3a"), spot[0], y, spot[1])
        "arcoiris":
            for k in range(6):
                for a in range(25):
                    var turn := a * PI / 24
                    var r := 8.5 - k * .42
                    shape(place, "box", Vector3(cos(turn) * r, sin(turn) * r, -15.4), Vector3(.5, .5, .1), ["f0504f", "ff9a3c", "ffdf4f", "5cc46c", "4b9be8", "9a6be0"][k])
        _: super(kind, c, night, inside)
