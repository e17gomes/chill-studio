extends "res://blocos.gd"
# Bonecos de plástico: tronco e membros em blocos, cabeça cilíndrica e rosto de adesivo.
const FACE = "
shader_type spatial;
render_mode depth_draw_never, specular_disabled;
uniform vec3 ink : source_color = vec3(.06, .05, .09);
uniform vec3 patch : source_color = vec3(1.0);
uniform vec3 nose : source_color = vec3(.1);
uniform vec3 blush : source_color = vec3(1.0, .5, .5);
uniform float muzzle = 0.0;
uniform float eye = 1.0;
uniform float big = 1.0;
uniform float look = 0.0;
uniform float curve = .07;
uniform vec2 open = vec2(0.0);
uniform vec2 brow = vec2(0.0);
uniform float brows = 0.0;
uniform float tears = 0.0;
uniform float light_eyes = 0.0;
float cover(float d) { float w = fwidth(d) + .0001; return 1.0 - smoothstep(-w, w, d); }
float oval(vec2 p, vec2 c, vec2 r) { return (length((p - c) / r) - 1.0) * min(r.x, r.y); }
void fragment() {
    vec2 p = vec2(UV.x - .5, .5 - UV.y) * vec2(1.9, 1.5);
    vec4 o = vec4(0.0);
    float m = muzzle * cover(oval(p, vec2(0.0, -.27), vec2(.42, .27)));
    o = mix(o, vec4(patch, 1.0), m);
    for (float s = -1.0; s < 2.0; s += 2.0) {
        vec2 c = vec2(s * .27 + look, .12);
        float e = cover(oval(p, c, vec2(.088 * big, .17 * big * max(eye, .09))));
        o = mix(o, vec4(ink, 1.0), e);
        float g = cover(oval(p, c + vec2(-.024, .075 * eye), vec2(.03, .042))) * step(.5, eye) * (1.0 - light_eyes);
        o = mix(o, vec4(1.0), g);
        vec2 b = p - vec2(s * .27, .4 + brow.x);
        float a = s * brow.y;
        b = vec2(b.x * cos(a) + b.y * sin(a), b.y * cos(a) - b.x * sin(a));
        o = mix(o, vec4(ink, 1.0), brows * cover(max(abs(b.x) - .14, abs(b.y) - .028)));
        o = mix(o, vec4(.45, .8, 1.0, 1.0), tears * cover(oval(p, vec2(s * .3, -.1 - .1 * tears), vec2(.045, .075))));
    }
    o = mix(o, vec4(nose, 1.0), muzzle * cover(oval(p, vec2(0.0, -.13), vec2(.1, .065))));
    if (open.y > .01) {
        vec2 c = vec2(0.0, -.33);
        float hole = cover(oval(p, c, vec2(.23 * open.x, .2 * open.y)));
        o = mix(o, vec4(.2, .03, .07, 1.0), hole);
        o = mix(o, vec4(.95, .36, .4, 1.0), hole * cover(oval(p, c - vec2(0.0, .15 * open.y), vec2(.15 * open.x, .1 * open.y))));
        o = mix(o, vec4(1.0), hole * cover(max(abs(p.x) - .15 * open.x, abs(p.y - c.y - .17 * open.y) - .05 * open.y)));
    } else {
        float u = clamp(p.x / .27, -1.0, 1.0);
        vec2 q = vec2(u * .27, -.32 + curve * 1.5 * (u * u - .5));
        o = mix(o, vec4(ink, 1.0), cover(length(p - q) - .026));
    }
    ALBEDO = o.rgb;
    ALPHA = o.a;
    ROUGHNESS = .6;
}"
var building := false
var decal := Shader.new()
var snout := []

func _init():
    slots = [[0.0], [-1.22, 1.22], [-2.2, 0.0, 2.2], [-3.3, -1.1, 1.1, 3.3]]
    span = [10.2, 13.0, 17.2, 22.4]
    decal.code = FACE

func paint(c: String, glow := false) -> StandardMaterial3D:
    var m := super(c, glow)
    m.roughness = .32
    m.metallic_specular = .45
    return m

# ---------- malhas ----------
# Caixa com quinas arredondadas: só a quina curva, as faces ficam planas.
func brick(size: Vector3, r: float) -> ArrayMesh:
    var key := "%.3f %.3f %.3f %.3f" % [size.x, size.y, size.z, r]
    if unit.has(key):
        return unit[key]
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var half := size * .5
    for axis in range(3):
        var u := (axis + 1) % 3
        var w := (axis + 2) % 3
        for s in [-1.0, 1.0]:
            var us := cuts(half[u], r)
            var ws := cuts(half[w], r)
            for a in range(us.size() - 1):
                for b in range(ws.size() - 1):
                    var quad := []
                    for step in [[0, 0], [1, 0], [1, 1], [0, 1]]:
                        var p := Vector3.ZERO
                        p[axis] = half[axis] * s
                        p[u] = us[a + step[0]]
                        p[w] = ws[b + step[1]]
                        quad.append(p)
                    var order := [0, 2, 1, 0, 3, 2] if s > 0 else [0, 1, 2, 0, 2, 3]
                    for k in order:
                        var q: Vector3 = quad[k].clamp(-half + Vector3.ONE * r, half - Vector3.ONE * r)
                        var n: Vector3 = (quad[k] - q).normalized()
                        st.set_normal(n)
                        st.add_vertex(q + n * r)
    unit[key] = st.commit()
    return unit[key]

func cuts(h: float, r: float) -> Array:
    return [-h, -h + r * .35, -h + r * .7, -h + r, h - r, h - r * .7, h - r * .35, h]

# Cilindro de topo arredondado, com diâmetro e altura 1. De frente, `arc` recorta só o pedaço do rosto.
func barrel(arc := TAU) -> ArrayMesh:
    var key := "barrel%.2f" % arc
    if unit.has(key):
        return unit[key]
    var rim := [[0.0, .5, 0.0, 1.0]]
    for k in range(7):
        var a := k * PI / 12
        rim.append([.34 + .16 * sin(a), .34 + .16 * cos(a), sin(a), cos(a)])
    for k in range(7):
        var a := PI / 2 + k * PI / 12
        rim.append([.34 + .16 * sin(a), -.34 + .16 * cos(a), sin(a), cos(a)])
    rim.append([0.0, -.5, 0.0, -1.0])
    if arc < TAU:
        rim = [[.5, .5, 1.0, 0.0], [.5, -.5, 1.0, 0.0]]
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var sides := 40
    for i in range(sides):
        for j in range(rim.size() - 1):
            for k in [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]:
                var u: float = (i + k[0]) / float(sides)
                var a := (u - .5) * arc
                var ring: Array = rim[j + k[1]]
                st.set_normal(Vector3(sin(a) * ring[2], ring[3], cos(a) * ring[2]).normalized())
                st.set_uv(Vector2(u, .5 - ring[1]))
                st.add_vertex(Vector3(sin(a) * ring[0], ring[1], cos(a) * ring[0]))
    unit[key] = st.commit()
    return unit[key]

func shape(parent, kind: String, pos: Vector3, size: Vector3, c: String, glow := false) -> MeshInstance3D:
    var n := super(parent, kind, pos, size, c, glow)
    if kind == "head":
        n.mesh = barrel()
    elif kind == "box" or (kind == "ball" and not building and size.y > .45 and size.x > .45):
        var box := size.abs() * (1.0 if kind == "box" else .88)
        var least := minf(box.x, minf(box.y, box.z))
        n.mesh = brick(box, minf(least * .3, .05 if kind == "box" else .16))
        n.scale = Vector3.ONE
    return n

# ---------- elenco ----------
func build_actor(p: Dictionary) -> Dictionary:
    building = true
    var root := group(self, 0, 0, 0)
    root.scale = Vector3.ONE * float(p.altura)
    var hips := group(root, 0, 0, 0)
    var skin: String = p.pele
    var suit: String = p.roupa_cor if p.roupa != "nenhum" else skin
    var wide := clampf(p.largura, .9, 1.15)
    var skirt: bool = p.roupa in ["vestido", "robe"]
    var pants: String = skin if p.roupa in ["vestido", "nenhum"] else suit if p.roupa in ["robe", "macacao"] else p.calca
    shape(hips, "box", Vector3(0, 1.5, 0), Vector3(wide, 1.0, .5), suit)
    outfit(hips, p, suit, wide)
    var legs := []
    var arms := []
    for s in [-1, 1]:
        var leg := group(hips, s * .25 * wide, 1.0, 0)
        shape(leg, "box", Vector3(0, -.4, 0), Vector3(.485 * wide, .8, .49), pants)
        shape(leg, "box", Vector3(0, -.89, .015), Vector3(.5 * wide, .22, .53), p.sapato if p.roupa != "nenhum" else tone(skin, -.12))
        legs.append(leg)
        var arm := group(hips, s * (.5 * wide + .245), 1.86, 0)
        var sleeve := .98 if p.roupa == "nenhum" else .42 if p.roupa in ["camisa", "vestido", "macacao"] else .76
        shape(arm, "box", Vector3(0, .13 - .49, 0), Vector3(.47, .98, .47), skin)
        if p.roupa != "nenhum":
            shape(arm, "box", Vector3(0, .14 - sleeve * .5, 0), Vector3(.49, sleeve, .49), "fff1cf" if p.roupa == "macacao" else suit)
        arms.append(arm)
    if skirt:
        var hem := .95 if p.roupa == "robe" else .55
        var cone := shape(hips, "tube", Vector3(0, 1.08 - hem * .5, 0), Vector3(1.3 * wide, hem, .92), suit)
        cone.mesh = CylinderMesh.new()
        cone.mesh.height = 1.0
        cone.mesh.top_radius = .4
    var head := group(hips, 0, 2.35, 0)
    head.scale = Vector3.ONE * .47
    snout = []
    var square: bool = p.bloco or p.especie == "robo"
    build_head(head, p, "box" if square else "head")
    var face := build_face(head, p)
    # Os acessórios foram medidos para o corpo do 3D comum; este grupo converte.
    var gear := group(hips, 0, .34, 0)
    gear.scale = Vector3(1, 1, .74)
    for item in p.acessorios:
        accessory(gear, head, arms, item.tipo, item.cor if item.cor != "" else p.cabelo_cor, wide)
    tail(group(hips, 0, .3, .16), p.especie, skin)
    building = false
    return {"root": root, "hips": hips, "head": head, "legs": legs, "arms": arms, "face": face, "tall": float(p.altura)}

func outfit(hips: Node3D, p: Dictionary, suit: String, wide: float):
    var z := .255
    match p.roupa:
        "camisa":
            shape(hips, "box", Vector3(0, 1.93, 0), Vector3(.5, .16, .53), tone(suit, .3))
            shape(hips, "box", Vector3(0, 1.05, 0), Vector3(wide * 1.012, .12, .515), tone(p.calca, -.25))
        "terno":
            shape(hips, "box", Vector3(0, 1.72, z), Vector3(.34, .56, .03), "f7f3ea")
            shape(hips, "box", Vector3(0, 1.7, z + .02), Vector3(.1, .5, .03), "dd2540")
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * .2, 1.72, z + .01), Vector3(.13, .6, .04), tone(suit, .18)).rotation.z = s * -.22
        "jaqueta":
            shape(hips, "box", Vector3(0, 1.5, z), Vector3(.28, .99, .03), "f7f3ea")
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * .19, 1.5, z + .01), Vector3(.07, .99, .04), tone(suit, -.25))
            shape(hips, "box", Vector3(0, 1.95, -.02), Vector3(.72, .16, .54), tone(suit, -.25))
        "macacao":
            shape(hips, "box", Vector3(0, 1.78, 0), Vector3(wide * 1.012, .45, .512), "fff1cf")
            shape(hips, "box", Vector3(0, 1.6, z + .01), Vector3(.56, .42, .03), suit)
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * .28, 1.8, 0), Vector3(.12, .42, .56), suit)
                shape(hips, "tube", Vector3(s * .22, 1.74, z + .03), Vector3(.08, .02, .08), "f0b92e").rotation.x = PI / 2
        "armadura":
            shape(hips, "box", Vector3(0, 1.62, .02), Vector3(wide * .86, .62, .54), tone(suit, .28))
            for s in [-1, 1]:
                shape(hips, "box", Vector3(s * (.5 * wide + .25), 1.92, 0), Vector3(.6, .3, .6), tone(suit, .2))
        "vestido", "robe":
            shape(hips, "box", Vector3(0, 1.1, 0), Vector3(wide * 1.015, .12, .52), tone(suit, .35))

func quad_head(h: Node3D, p: Dictionary) -> Dictionary:
    snout = []
    return super(h, p)

func build_quad(p: Dictionary) -> Dictionary:
    building = true
    var a := super(p)
    building = false
    return a

func build_head(h: Node3D, p: Dictionary, solid: String):
    if p.especie in ["humano", "esqueleto"]:
        shape(h, solid, Vector3.ZERO, Vector3(1.66, 1.5, 1.6), p.pele)
        hair(h, p, solid)
    else:
        super(h, p, solid)

func hair(h: Node3D, p: Dictionary, solid: String):
    super(h, p, "ball")
    if p.cabelo in ["nenhum", "moicano"]:
        return
    # O corte comum só cobre topo e testa; de costas faltava a nuca.
    if solid == "box":
        shape(h, "box", Vector3(0, .12, -.74), Vector3(1.72, 1.3, .3), p.cabelo_cor)
        shape(h, "box", Vector3(0, .58, -.14), Vector3(1.74, .5, 1.5), p.cabelo_cor)
    else:
        shape(h, "head", Vector3(0, .17, -.07), Vector3(1.7, 1.22, 1.62), p.cabelo_cor)

func muzzle(_h: Node3D, c: String, nose: String, _w: float):
    snout = [c, nose]

func build_face(h: Node3D, p: Dictionary) -> Dictionary:
    var base: MeshInstance3D = h.get_child(0)
    var square: bool = p.bloco or p.especie == "robo"
    var m := ShaderMaterial.new()
    m.shader = decal
    var n := MeshInstance3D.new()
    h.add_child(n)
    n.material_override = m
    n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    if square:
        n.mesh = QuadMesh.new()
        n.mesh.size = Vector2(1.9, 1.5)
        # Um fio à frente da caixa (ou da tela do robô), senão o rosto fica dentro da cabeça.
        n.position = Vector3(0, -.02, maxf(base.mesh.get_aabb().size.z * .5, .75 if p.especie == "robo" else 0.0) + .02)
    else:
        n.mesh = barrel(2.3)
        n.scale = base.scale * Vector3(1.012, 0, 1.012) + Vector3(0, 1.5, 0)
    if p.especie == "robo":
        m.set_shader_parameter("ink", Color("7df0ff"))
        m.set_shader_parameter("light_eyes", 1.0)
    elif p.olhos != "281935":
        m.set_shader_parameter("ink", Color(p.olhos).darkened(.25))
    if p.especie in ["alien", "esqueleto"]:
        m.set_shader_parameter("big", 1.5)
    if not snout.is_empty():
        m.set_shader_parameter("muzzle", 1.0)
        m.set_shader_parameter("patch", Color(snout[0]))
        m.set_shader_parameter("nose", Color(snout[1]))
    return {"skin": m}

func expression(f: Dictionary, mood: String, key: String, t: float, i: int):
    var mien := mimic(mood, key, t, i)
    var m: ShaderMaterial = f.skin
    m.set_shader_parameter("eye", .08 if mien.blink else mien.wide)
    m.set_shader_parameter("look", mien.look * .6)
    m.set_shader_parameter("curve", mien.curve * 1.15)
    m.set_shader_parameter("open", Vector2.ZERO if mien.open.is_empty() else Vector2(mien.open[0], mien.open[1]))
    m.set_shader_parameter("brow", Vector2(mien.brow[0], mien.brow[1]))
    m.set_shader_parameter("brows", 1.0 if mood in ["bravo", "triste", "medo", "surpreso"] else 0.0)
    m.set_shader_parameter("tears", .3 + fmod(t * .6, 1.0) if mood == "triste" else 0.0)

# ---------- lugares ----------
func pins(area: Rect2, y: float, c: String, gap := .5):
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.mesh = mesh_for("pin")
    var cols := int(area.size.x / gap)
    var rows := int(area.size.y / gap)
    many.instance_count = cols * rows
    for k in range(cols * rows):
        many.set_instance_transform(k, Transform3D(Basis(), Vector3(area.position.x + (k % cols + .5) * gap, y, area.position.y + (k / cols + .5) * gap)))
    var n := MultiMeshInstance3D.new()
    n.multimesh = many
    n.material_override = paint(c)
    place.add_child(n)

func mesh_for(kind: String) -> Mesh:
    if kind == "pin" and not unit.has(kind):
        var pin := CylinderMesh.new()
        pin.top_radius = .15
        pin.bottom_radius = .15
        pin.height = .09
        pin.radial_segments = 14
        pin.rings = 0
        unit[kind] = pin
    return super(kind)

func ground(p: Dictionary, c: Color):
    super(p, c)
    if not p.interior:
        pins(Rect2(-9, -11, 18, 25), .045, c.lightened(.04).to_html(false))

# Bloco com pinos em cima, como peça de montar.
func piece(at: Vector3, size: Vector3, c: String):
    shape(place, "box", at, size, c)
    pins(Rect2(at.x - size.x / 2, at.z - size.z / 2, size.x, size.z), at.y + size.y / 2 + .04, c)

func scenery(kind: String, c: String, night: bool, inside: bool):
    var back := -3.2 if inside else -5.5
    match kind:
        "arvore":
            for j in range(-3, 4):
                var x := j * 2.5 + .4 * sin(j * 5.0)
                var z := back - 1.3 * (absi(j) % 2)
                var tall := 2.5 + .5 * (absi(j * 3) % 3)
                var leaf := tone(has(c, "4bab4f"), [0.0, .1, -.1][absi(j) % 3])
                shape(place, "box", Vector3(x, tall / 2, z), Vector3(.6, tall, .6), "7a4a2e")
                piece(Vector3(x, tall + .4, z), Vector3(2.5, .9, 2.0), leaf)
                piece(Vector3(x, tall + 1.25, z), Vector3(2.0, .8, 1.5), tone(leaf, .07))
                piece(Vector3(x, tall + 1.95, z), Vector3(1.0, .6, 1.0), tone(leaf, .14))
        "pinheiro":
            for j in range(-3, 4):
                var x := j * 2.3 + 1.1
                shape(place, "box", Vector3(x, .5, back - 2.4), Vector3(.45, 1.0, .45), "6b4632")
                for k in range(4):
                    shape(place, "box", Vector3(x, 1.3 + k * .85, back - 2.4), Vector3(2.0 - k * .5, .85, 1.6 - k * .35), tone(has(c, "2f7a45"), k * .06))
        "montanha":
            for j in range(-2, 3):
                for k in range(5):
                    var w := 6.0 - k * 1.2
                    shape(place, "box", Vector3(j * 4.4 + 1 + .3 * (k % 2), .6 + k * 1.2, -11), Vector3(w, 1.2, 3.4 - k * .4), "ffffff" if k == 4 else tone(has(c, "7f8fb5"), -.05 * ((j + k + 4) % 3)))
        "flor":
            for j in range(18):
                var at := Vector3(fmod(j * 2.37, 9.0) - 4.5, 0, -1.6 - fmod(j * 1.71, 3.2))
                shape(place, "box", at + Vector3(0, .17, 0), Vector3(.07, .34, .07), "3c8a4c")
                shape(place, "box", at + Vector3(0, .4, 0), Vector3(.28, .16, .28), has(c, ["ff8fb8", "ffd84f", "ffffff", "b69aee"][j % 4]))
        _:
            super(kind, c, night, inside)
