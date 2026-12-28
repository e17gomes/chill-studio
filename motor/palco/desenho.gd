extends Node2D
# Um personagem desenhado em 2D: só contorno e cor chapada, sem malha 3D.
# Medidas em unidades do palco, com y para cima e os pés em 0; a cabeça usa a escala HEAD.
const INK = Color("1c1329")
const TRACE = .036
const HEAD = .8
var p: Dictionary
var s := {}
var ppu := 200.0
var at := Vector2.ZERO
var m := Transform2D()
var skin: Color
var suit: Color
var hair: Color
var boxy := false
var wide := 1.0

func setup(person: Dictionary):
    p = person
    skin = Color(p.pele)
    suit = Color(p.roupa_cor) if p.roupa != "nenhum" else skin
    hair = Color(p.cabelo_cor)
    boxy = p.bloco or p.especie == "robo"
    wide = float(p.largura)

func show_pose(state: Dictionary, where: Vector2, scale_px: float):
    s = state
    at = where
    ppu = scale_px
    queue_redraw()

# ---------- traço ----------
func v(x: float, y: float) -> Vector2:
    return Vector2(x, y)

func soft(points: Array, steps := 7) -> PackedVector2Array:
    var out := PackedVector2Array()
    var n := points.size()
    for i in range(n):
        for k in range(steps):
            out.append(points[i].cubic_interpolate(points[(i + 1) % n], points[(i - 1 + n) % n], points[(i + 2) % n], k / float(steps)))
    return out

func curve(points: Array, steps := 7) -> PackedVector2Array:
    var out := PackedVector2Array()
    var n := points.size()
    for i in range(n - 1):
        for k in range(steps):
            out.append(points[i].cubic_interpolate(points[i + 1], points[maxi(i - 1, 0)], points[mini(i + 2, n - 1)], k / float(steps)))
    out.append(points[n - 1])
    return out

func oval(x: float, y: float, rx: float, ry: float, turn := 0.0) -> PackedVector2Array:
    var out := PackedVector2Array()
    for k in range(36):
        out.append(v(cos(k * TAU / 36) * rx, sin(k * TAU / 36) * ry).rotated(turn) + v(x, y))
    return out

func plate(x: float, y: float, w: float, h: float, r := .08, turn := 0.0) -> PackedVector2Array:
    var out := PackedVector2Array()
    r = minf(r, minf(w, h) * .49)
    for c in range(4):
        var mid := v([1, -1, -1, 1][c] * (w * .5 - r), [1, 1, -1, -1][c] * (h * .5 - r))
        for k in range(6):
            out.append((mid + v(r, 0).rotated((c + k / 5.0) * PI / 2)).rotated(turn) + v(x, y))
    return out

func size_px() -> float:
    return m.y.length()

func fill(points: PackedVector2Array, c: Color, edge := INK, thick := 1.0):
    var q := m * points
    var tri := Geometry2D.triangulate_polygon(q)
    if not tri.is_empty():
        RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), tri, q, PackedColorArray([c]))
    q.append(q[0])
    q.append(q[1])
    draw_polyline(q, edge, TRACE * ppu * thick, true)

# Mancha sem contorno: a borda leva a própria cor, só para suavizar.
func blot(points: PackedVector2Array, c: Color):
    fill(points, c, c, .18)

func line(points: PackedVector2Array, c := INK, w := TRACE):
    var q := m * points
    var px := w * size_px()
    draw_polyline(q, c, px, true)
    for end in [q[0], q[q.size() - 1]]:
        draw_circle(end, px * .5, c, true, -1, true)

func limb(points: PackedVector2Array, c: Color, w: float):
    line(points, INK, w + 2 * TRACE * ppu / size_px())
    line(points, c, w)

func clip(points: PackedVector2Array, mask: PackedVector2Array, c: Color):
    for part in Geometry2D.intersect_polygons(points, mask):
        if part.size() > 2:
            blot(part, c)

func inside(base: Transform2D, x: float, y: float, turn: float, sx: float, sy: float) -> Transform2D:
    return base * Transform2D(turn, v(sx, sy), 0, v(x, y))

# ---------- corpo ----------
func _draw():
    if s.is_empty():
        return
    var tall := float(p.altura)
    m = Transform2D(v(ppu, 0), v(0, -ppu), at)
    # sombra no chão, que encolhe quando ele pula
    var ground: float = clampf(1 - s.y * .5, .35, 1)
    blot(oval(0, .02, .72 * tall * wide * ground, .1 * ground), Color(.1, .07, .16, .26))
    var spin := cos(s.turn)
    var side := clampf(sin(s.turn), -1, 1)
    var back: bool = s.spin and spin < 0
    # Girar em 2D é a folha virando; olhar para o lado só desloca o desenho.
    var body := inside(m, 0, s.y, s.tilt, (signf(spin) * maxf(absf(spin), .12) if s.spin else 1.0) * tall, tall)
    if s.spin:
        side = 0.0
    var head := inside(body, side * .05, 2.34, s.head, HEAD, HEAD)
    if p.get("quatro", false):
        draw_quad(body, side)
        return
    if s.move == "agacha":
        body = body * Transform2D(0, v(1.06, .76), 0, Vector2.ZERO)
        head = inside(body, side * .05, 2.34, s.head, HEAD, HEAD / .76)
    m = body
    behind(side)
    m = head
    hair_back(side)
    m = body
    legs(side)
    torso(side)
    if s.held != "" and s.move != "morde":
        box(v(side * .1, 1.04), .64)
    for j in range(2):
        arm(j, side)
    m = head
    skull(side)
    if not back:
        face(side)
    elif p.cabelo != "nenhum":
        fill(oval(0, .1, .9, .92), hair)
    if not back:
        hair_front(side)
        eyebrows(side)
    on_head(side)
    bite(side)

func box(where: Vector2, size: float):
    var c := Color(s.held)
    fill(plate(where.x, where.y, size, size, .05), c)
    line(PackedVector2Array([v(where.x - size * .34, where.y + size * .2), v(where.x + size * .34, where.y + size * .2)]), c.darkened(.25), .04)

func bite(side: float):
    if s.held != "" and (s.move == "morde" or p.get("quatro", false)):
        box(v(side * .26, -.78), .62)

# De lado, com o rosto virado para a câmera.
func draw_quad(body: Transform2D, side: float):
    var way: float = s.way
    var low := .16 if s.move == "agacha" else 0.0
    var coat := suit
    m = inside(body, -way * .55, -low, 0, -way, 1)
    behind(0)
    m = inside(body, 0, 0, 0, way, 1)
    for far in [true, false]:
        for j in range(2):
            var swing: float = s.legs[j] * (1 if far else -1)
            if j == 1 and not far and s.move in ["acena", "aponta"]:
                swing = 1.3 + .3 * sin(s.t * 10)
            var hip := v([-.62, .38][j] + (.12 if far else 0.0), .8 - low)
            var foot := hip + v(sin(swing) * .6, -maxf(.12, cos(swing) * .68 - low))
            limb(PackedVector2Array([hip, foot]), skin.darkened(.18) if far else skin, .22)
            fill(oval(foot.x + .05, foot.y - .02, .17, .1), skin.darkened(.25) if far else skin.darkened(.1))
        if far:
            fill(oval(-.12, .98 - low, .84, .42 * wide), coat)
    for item in p.acessorios:
        if item.tipo in ["cachecol", "gravata"]:
            limb(curve([v(.36, 1.32 - low), v(.6, 1.12 - low), v(.78, .98 - low)]), tint(item), .16)
    var down := .42 if s.move == "cheira" else 0.0
    m = inside(body, way * .72, 1.55 - low - down, s.head, .62, .62)
    var look := way * .45 + side * .2
    hair_back(look)
    skull(look)
    face(look)
    hair_front(look)
    eyebrows(look)
    on_head(look)
    bite(look)

func behind(side: float):
    var kind: String = p.especie
    if kind in ["gato", "raposa", "cachorro", "leao", "rato", "dragao"]:
        var sway: float = .08 * sin(s.t * 3)
        var path := curve([v(.2, .85), v(.7, .72), v(1.0, 1.0), v(.96 + sway, 1.45), v(1.12 + sway, 1.72)])
        limb(path, skin, .34 if kind in ["raposa", "dragao"] else .15)
        if kind == "raposa":
            fill(oval(1.1 + sway, 1.72, .2, .26, -.4), Color("fff1cf"))
        elif kind == "leao":
            fill(oval(1.13 + sway, 1.76, .17, .2), Color("a8551f"))
        elif kind == "dragao":
            fill(soft([v(1.0 + sway, 1.66), v(1.36 + sway, 1.78), v(1.12 + sway, 2.06)], 4), Color("ffb43b"))
    elif kind == "coelho":
        fill(oval(.5, .95, .2, .19), Color.WHITE)
    for item in p.acessorios:
        var c := tint(item)
        match item.tipo:
            "capa":
                var w := .1 * sin(s.t * 2.4)
                fill(soft([v(-.42, 1.68), v(.42, 1.68), v(.8 * wide + w, .9), v(.86 * wide + w, .24), v(.3, .32), v(-.25, .22), v(-.84 * wide + w, .3), v(-.78 * wide + w, .9)]), c)
            "asas":
                var beat := .16 * sin(s.t * 7)
                for k in [-1, 1]:
                    fill(soft([v(k * .25, 1.5), v(k * .85, 2.0 + beat), v(k * 1.45, 1.95 + beat), v(k * 1.3, 1.55 + beat), v(k * 1.12, 1.25), v(k * .8, 1.08), v(k * .3, 1.12)]), c)
                    line(curve([v(k * .5, 1.45), v(k * .95, 1.62 + beat), v(k * 1.25, 1.68 + beat)]), c.darkened(.25), .03)
                    line(curve([v(k * .5, 1.3), v(k * .85, 1.36), v(k * 1.1, 1.4 + beat)]), c.darkened(.25), .03)
            "mochila":
                fill(plate(-side * .3, 1.24, 1.12 * wide, .98, .22), c)

func legs(side: float):
    if p.especie == "fantasma":
        return
    var bare: bool = p.roupa in ["vestido", "robe", "nenhum"]
    var c := skin if bare else Color(p.calca)
    var near := 1 - .45 * absf(side)
    for j in range(2):
        var k := 2 * j - 1
        var swing: float = s.legs[j]
        var hip := v(k * .23 * wide * near, .86)
        var foot := v(k * .25 * wide * near + sin(swing) * .62 * side, .13 + maxf(0, swing) * .16)
        var knee := (hip + foot) * .5 + v(.1 * side * absf(swing) + k * .015, .02)
        limb(curve([hip, knee, foot]), c, .27)
        var toe: float = side if absf(side) > .55 else k * .35
        fill(soft([foot + v(-.17 - .04 * toe, .08), foot + v(.02, .13), foot + v(.17 + .02 * toe, .07), foot + v(.2 + .13 * maxf(toe, 0), -.06), foot + v(.12 + .1 * maxf(toe, 0), -.13),
            foot + v(-.12 + .1 * minf(toe, 0), -.13), foot + v(-.2 + .13 * minf(toe, 0), -.06)], 5), Color(p.sapato))

func torso(side: float):
    var w := wide
    var kind: String = p.roupa
    limb(PackedVector2Array([v(side * .03, 1.5), v(side * .04, 1.78)]), skin.darkened(.1), .24)
    if p.especie == "fantasma":
        var hem: Array = [v(-.36 * w, 1.64), v(.36 * w, 1.64), v(.55 * w, 1.2), v(.72 * w, .45)]
        for k in range(7):
            hem.append(v((.58 - k * .19) * w, (.16 if k % 2 == 0 else .34) + .05 * sin(s.t * 4 + k)))
        hem.append(v(-.72 * w, .45))
        hem.append(v(-.55 * w, 1.2))
        fill(soft(hem), suit)
    elif boxy:
        fill(plate(0, 1.22, .98 * w, .92, .1), suit)
    elif kind in ["vestido", "robe"]:
        var low := .42 if kind == "vestido" else .2
        var flow: float = .04 * sin(s.t * 2.6)
        fill(soft([v(-.34 * w, 1.66), v(0, 1.7), v(.34 * w, 1.66), v(.4 * w, 1.22), v(.6 * w, .8), v(.76 * w + flow, low + .04), v(.4 * w, low - .05), v(0, low + .02), v(-.4 * w, low - .05), v(-.76 * w + flow, low + .04), v(-.6 * w, .8), v(-.4 * w, 1.22)]), suit)
    else:
        fill(soft([v(-.36 * w, 1.64), v(0, 1.7), v(.36 * w, 1.64), v(.47 * w, 1.42), v(.47 * w, 1.05), v(.44 * w, .8), v(0, .75), v(-.44 * w, .8), v(-.47 * w, 1.05), v(-.47 * w, 1.42)]), suit)
    var dx := side * .1
    match kind:
        "vestido":
            limb(curve([v(-.4 * w, 1.16), v(dx, 1.11), v(.4 * w, 1.16)]), suit.lightened(.35), .08)
            line(curve([v(-.2 * w, .95), v(-.3 * w, .6)]), suit.darkened(.25), .03)
            line(curve([v(.2 * w, .95), v(.3 * w, .6)]), suit.darkened(.25), .03)
        "robe":
            line(curve([v(-.18, 1.66), v(dx + .06, 1.25), v(dx + .08, .25)]), suit.darkened(.3), .04)
            limb(curve([v(-.41 * w, 1.12), v(dx, 1.06), v(.41 * w, 1.12)]), suit.lightened(.35), .09)
        "terno":
            fill(PackedVector2Array([v(dx - .17, 1.67), v(dx + .17, 1.67), v(dx, 1.08)]), Color("f7f3ea"), INK, .7)
            fill(PackedVector2Array([v(dx - .06, 1.6), v(dx + .06, 1.6), v(dx + .07, 1.28), v(dx, 1.18), v(dx - .07, 1.28)]), Color("dd2540"), INK, .6)
            for k in [-1, 1]:
                fill(PackedVector2Array([v(dx + k * .15, 1.69), v(dx + k * .34, 1.55), v(dx + k * .24, 1.4), v(dx + k * .02, 1.06)]), suit.darkened(.3), INK, .7)
            line(PackedVector2Array([v(dx, 1.06), v(dx, .78)]), INK, .025)
            blot(oval(dx + .07, .95, .025, .025), Color("f7f3ea"))
        "macacao":
            clip(plate(0, 1.5, 1.1 * w, .42, .02), soft([v(-.34 * w, 1.62), v(0, 1.67), v(.34 * w, 1.62), v(.44 * w, 1.42), v(.44 * w, 1.05), v(-.44 * w, 1.05), v(-.44 * w, 1.42)]), Color("fff1cf"))
            for k in [-1, 1]:
                limb(PackedVector2Array([v(dx + k * .24 * w, 1.62), v(dx + k * .2 * w, 1.36)]), suit, .09)
            fill(plate(dx, 1.22, .52 * w, .38, .06), suit)
            fill(plate(dx, 1.19, .26 * w, .16, .04), suit.lightened(.15), INK, .5)
            for k in [-1, 1]:
                fill(oval(dx + k * .2 * w, 1.36, .045, .045), Color("f0b92e"), INK, .5)
        "jaqueta":
            fill(soft([v(dx - .12, 1.68), v(dx + .12, 1.68), v(dx + .13, 1.2), v(dx + .12, .79), v(dx - .12, .79), v(dx - .13, 1.2)]), Color("f7f3ea"), INK, .8)
            for k in [-1, 1]:
                fill(soft([v(dx + k * .08, 1.72), v(dx + k * .33, 1.66), v(dx + k * .32, 1.52), v(dx + k * .13, 1.44)]), suit.darkened(.25), INK, .8)
                line(PackedVector2Array([v(dx + k * .27 * w, 1.06), v(dx + k * .36 * w, .97)]), suit.darkened(.4), .035)
        "armadura":
            fill(soft([v(-.3 * w + dx, 1.56), v(.3 * w + dx, 1.56), v(.28 * w + dx, 1.2), v(dx, 1.05), v(-.28 * w + dx, 1.2)]), suit.lightened(.3), INK, .8)
            line(PackedVector2Array([v(dx, 1.54), v(dx, 1.08)]), suit.darkened(.3), .03)
        "camisa":
            line(curve([v(dx - .2, 1.67), v(dx, 1.55), v(dx + .2, 1.67)]), suit.lightened(.4), .07)
            line(PackedVector2Array([v(-.4 * w, .86), v(.4 * w, .86)]), suit.darkened(.22), .03)
    if p.roupa == "nenhum" and not p.fruta and p.especie not in ["robo", "fantasma", "humano", "esqueleto"]:
        blot(oval(dx, 1.14, .26 * w, .32), skin.lightened(.35))
    if p.especie == "esqueleto" and p.roupa == "nenhum":
        for k in range(3):
            line(curve([v(-.28, 1.42 - k * .18), v(0, 1.36 - k * .18), v(.28, 1.42 - k * .18)]), skin.darkened(.45), .045)
    if p.especie == "robo":
        fill(plate(dx, 1.26, .48 * w, .34, .05), Color("23283c"), INK, .7)
        for k in range(3):
            blot(oval(dx - .13 + k * .13, 1.26, .04, .04), [Color("ff5a5a"), Color("ffd84f"), Color("5ce0d0")][k])
    for item in p.acessorios:
        var c := tint(item)
        match item.tipo:
            "mochila":
                for k in [-1, 1]:
                    limb(curve([v(k * .27 * w, 1.64), v(k * .31 * w, 1.35), v(k * .36 * w, 1.06)]), c, .1)
            "gravata":
                fill(PackedVector2Array([v(dx - .05, 1.56), v(dx + .05, 1.56), v(dx + .1, 1.16), v(dx, 1.02), v(dx - .1, 1.16)]), c, INK, .7)
                fill(plate(dx, 1.6, .15, .11, .03), c.darkened(.2), INK, .7)
            "avental":
                fill(soft([v(dx - .22 * w, 1.42), v(dx + .22 * w, 1.42), v(dx + .3 * w, 1.05), v(dx + .32 * w, .62), v(dx - .32 * w, .62), v(dx - .3 * w, 1.05)]), c, INK, .8)
                line(curve([v(dx - .15, .92), v(dx, .86), v(dx + .15, .92)]), c.darkened(.25), .03)
            "capa":
                limb(curve([v(-.36 * w, 1.62), v(0, 1.52), v(.36 * w, 1.62)]), c, .11)
                fill(oval(0, 1.52, .07, .07), Color("f0b92e"), INK, .7)
            "cachecol":
                fill(plate(dx + .2, 1.34, .2, .5, .05, .1), c)
                limb(curve([v(-.32, 1.68), v(dx, 1.58), v(.32, 1.68)]), c, .2)

func arm(j: int, side: float):
    var k := 2 * j - 1
    var lift: float = s.lift[j]
    var swing: float = s.arms[j]
    var top := v(k * .4 * wide * (1 - .3 * absf(side)), 1.52)
    var out := sin(lift * .55) * k + sin(swing) * .7 * side
    var elbow := top + v(out, -cos(lift * .55)).normalized() * .45
    var far := minf(lift * 1.35, 2.85)
    var hand := elbow + v(sin(far) * k + sin(swing) * side + .25 * s.reach * -k, -cos(far)).normalized() * .45
    var sleeve := Color("fff1cf") if p.roupa == "macacao" else suit
    var path := curve([top, elbow, hand], 9)
    limb(path, skin, .19)
    if p.roupa != "nenhum":
        limb(path.slice(0, 11 if p.roupa in ["camisa", "vestido", "macacao"] else 16), sleeve, .23)
    if s.move == "martela" and j == 1:
        var out_way := (hand - elbow).normalized().rotated(-1.3 * k)
        limb(PackedVector2Array([hand - out_way * .12, hand + out_way * .55]), Color("a9683f"), .08)
        fill(plate(hand.x + out_way.x * .58, hand.y + out_way.y * .58, .2, .44, .04, out_way.angle()), Color("6b7280"))
    if p.roupa == "armadura":
        fill(oval(top.x + k * .03, top.y + .03, .22, .19), suit.lightened(.2))
    var way := (hand - elbow).normalized()
    if boxy:
        fill(plate(hand.x, hand.y, .24, .24, .05, way.angle()), skin)
        return
    var thumb := way.rotated(-k * 1.1)
    limb(PackedVector2Array([hand, hand + thumb * .13]), skin, .07)
    fill(oval(hand.x + way.x * .04, hand.y + way.y * .04, .15, .125, way.angle()), skin)

func tint(item: Dictionary) -> Color:
    return Color(item.cor) if item.cor != "" else hair

# ---------- cabeça ----------
func skull(side: float):
    var kind: String = p.especie
    var dark := skin.darkened(.22)
    var light := skin.lightened(.35)
    var pink := Color("ffb3bd")
    var cream := Color("fff1cf")
    var gone := -side * .08
    match kind:
        "gato", "raposa":
            for k in [-1, 1]:
                fill(soft([v(k * .28 + gone, .72), v(k * .5 + gone, 1.12), v(k * .74 + gone, 1.4), v(k * .82 + gone, 1.0), v(k * .8 + gone, .4)], 5), skin)
                blot(soft([v(k * .45 + gone, .84), v(k * .68 + gone, 1.18), v(k * .7 + gone, .66)], 5), pink if kind == "gato" else Color("2b2740"))
        "coelho":
            for k in [-1, 1]:
                var bend: float = k * .1 + .04 * sin(s.t * 2.2 + k)
                fill(oval(k * .36 + gone + bend, 1.42, .21, .72, -k * .14), skin)
                blot(oval(k * .36 + gone + bend, 1.42, .1, .52, -k * .14), pink)
        "leao":
            for k in range(15):
                fill(oval(cos(k * TAU / 15) * .92 + gone, sin(k * TAU / 15) * .95, .32, .32), Color("a8551f"))
            fill(oval(gone, 0, 1.0, 1.02), Color("a8551f"), Color("a8551f"))
            ears(.27, gone, light)
        "urso": ears(.3, gone, light)
        "rato": ears(.46, gone, pink)
        "porco":
            for k in [-1, 1]:
                fill(soft([v(k * .3 + gone, .8), v(k * .62 + gone, 1.12), v(k * .82 + gone, .84), v(k * .74 + gone, .48)], 5), dark)
        "passaro":
            for k in [-1, 0, 1]:
                fill(oval(k * .15 + gone, 1.06 - absf(k) * .08, .1, .3, -k * .45), dark)
        "dragao":
            for k in [-1, 1]:
                fill(soft([v(k * .3 + gone, .78), v(k * .62 + gone, 1.4), v(k * .64 + gone, .66)], 5), cream)
            fill(soft([v(-.16 + gone, .85), v(gone, 1.25), v(.16 + gone, .85)], 5), Color("ffb43b"))
        "unicornio":
            for k in [-1, 1]:
                fill(soft([v(k * .4 + gone, .72), v(k * .66 + gone, 1.2), v(k * .78 + gone, .6)], 5), skin)
        "robo":
            line(PackedVector2Array([v(0, .7), v(0, 1.12)]), INK, .07)
            fill(oval(0, 1.2, .14, .14), Color("ff5a5a"))
            for k in [-1, 1]:
                fill(plate(k * .9 + gone, 0, .2, .46, .06), dark)
        "alien":
            for k in [-1, 1]:
                line(curve([v(k * .28 + gone, .8), v(k * .36 + gone, 1.1), v(k * .5 + gone, 1.3)]), INK, .06)
                fill(oval(k * .5 + gone, 1.36, .13, .13), Color("ffe066"))
        "monstro":
            for k in [-1, 1]:
                fill(soft([v(k * .42 + gone, .62), v(k * .86 + gone, 1.22), v(k * .82 + gone, .42)], 5), cream)
        "humano":
            for k in [-1, 1]:
                fill(oval(k * .84 + gone, -.08, .14, .19), skin)
                line(curve([v(k * .88 + gone, .02), v(k * .83 + gone, -.06), v(k * .88 + gone, -.15)], 5), dark, .03)
    var top := outline()
    if kind in ["framboesa", "uva"]:
        for k in range(16):
            fill(oval(cos(k * TAU / 16) * .74, sin(k * TAU / 16) * .82, .22, .22), skin)
    if kind == "sapo":
        for k in [-1, 1]:
            fill(oval(k * .46 + side * .2, .6, .4, .4), skin)
        fill(top, skin)
        for k in [-1, 1]:
            blot(oval(k * .46 + side * .2, .52, .35, .35), skin)
    elif kind in ["framboesa", "uva"]:
        blot(oval(0, 0, .78, .86), skin)
        for k in range(16):
            var q := v(cos(k * 2.4) * .72, sin(k * 2.4) * .8) * (.82 + .16 * (k % 2))
            if absf(q.y) > .42 or absf(q.x) > .6:
                line(curve([q + v(-.09, .04), q + v(0, .1), q + v(.09, .04)], 4), dark, .03)
    else:
        fill(top, skin)
    match kind:
        "cachorro":
            for k in [-1, 1]:
                fill(soft([v(k * .56 + gone, .74), v(k * .92 + gone, .62), v(k * 1.08 + gone, .1), v(k * 1.0 + gone, -.42), v(k * .8 + gone, -.4), v(k * .74 + gone, .1)]), dark)
        "melancia":
            for k in [-1, 1]:
                for j in [0, 1]:
                    clip(soft([v(k * (.5 + j * .3), 1), v(k * (.62 + j * .32), .4), v(k * (.56 + j * .32), 0), v(k * (.66 + j * .32), -.5), v(k * (.5 + j * .3), -1), v(k * (.4 + j * .3), -.5), v(k * (.46 + j * .3), 0), v(k * (.4 + j * .3), .4)]), top, dark)
            fill(top, Color(0, 0, 0, 0))
        "abacate":
            blot(soft([v(0, .78), v(.4, .4), v(.6, -.15), v(.42, -.64), v(0, -.76), v(-.42, -.64), v(-.6, -.15), v(-.4, .4)]), Color("dce98a"))
        "abacaxi":
            for k in range(-4, 5):
                for d in [-1, 1]:
                    for part in Geometry2D.intersect_polyline_with_polygon(PackedVector2Array([v(k * .36 - d, -1.2), v(k * .36 + d, 1.2)]), top):
                        line(part, dark, .025)
            blot(oval(side * .15, -.06, .6, .56), skin)
        "morango":
            for k in range(18):
                var q := v(cos(k * 2.4), sin(k * 2.4)) * (.72 + .1 * (k % 3))
                if Geometry2D.is_point_in_polygon(q * 1.08, top):
                    blot(oval(q.x, q.y, .03, .05), Color("ffe28a"))
        "laranja":
            for k in range(14):
                var q := v(cos(k * 2.4) * .72, sin(k * 2.4) * .68) * (.9 + .12 * (k % 2))
                blot(oval(q.x, q.y, .02, .02), dark)
        "monstro":
            for q in [v(-.6, .4), v(.66, .3), v(-.72, -.2), v(.62, -.42), v(.2, .6)]:
                blot(oval(q.x, q.y, .09, .07), dark)
        "robo":
            fill(plate(side * .08, -.02, 1.42, 1.08, .16), Color("23283c"), INK, .7)
        "esqueleto":
            line(curve([v(.3, .84), v(.36, .66), v(.26, .56), v(.34, .44)], 3), dark, .03)
    if p.fruta:
        stalk(kind)

func ears(size: float, gone: float, inner: Color):
    for k in [-1, 1]:
        fill(oval(k * .66 + gone, .74, size, size), skin)
        blot(oval(k * .66 + gone, .74, size * .58, size * .58), inner)

func outline() -> PackedVector2Array:
    if boxy:
        return plate(0, 0, 1.66, 1.56 if p.especie == "robo" else 1.7, .2)
    match p.especie:
        "banana": return soft([v(-.1, 1.2), v(.22, 1.14), v(.56, .7), v(.72, .05), v(.6, -.6), v(.2, -1.0), v(-.24, -1.04), v(-.6, -.7), v(-.7, -.1), v(-.54, .6)])
        "abacaxi": return oval(0, 0, .78, .98)
        "tomate", "laranja": return oval(0, 0, .93, .84)
        "maca": return soft([v(0, .74), v(.4, .88), v(.84, .6), v(.92, .0), v(.68, -.62), v(.28, -.86), v(0, -.78), v(-.28, -.86), v(-.68, -.62), v(-.92, .0), v(-.84, .6), v(-.4, .88)])
        "melancia": return oval(0, 0, .98, .87)
        "limao": return soft([v(0, 1.08), v(.24, .88), v(.7, .5), v(.82, 0), v(.68, -.55), v(.24, -.86), v(0, -1.02), v(-.24, -.86), v(-.68, -.55), v(-.82, 0), v(-.7, .5), v(-.24, .88)])
        "morango": return soft([v(0, .82), v(.55, .84), v(.9, .45), v(.8, -.1), v(.45, -.7), v(0, -1.02), v(-.45, -.7), v(-.8, -.1), v(-.9, .45), v(-.55, .84)])
        "pera", "abacate": return soft([v(0, 1.1), v(.4, .95), v(.56, .5), v(.86, .0), v(.88, -.5), v(.5, -.92), v(0, -1.0), v(-.5, -.92), v(-.88, -.5), v(-.86, .0), v(-.56, .5), v(-.4, .95)])
        "manga": return soft([v(.1, .98), v(.62, .78), v(.9, .2), v(.78, -.45), v(.3, -.9), v(-.25, -.95), v(-.72, -.55), v(-.84, .1), v(-.5, .74)])
        "sapo", "monstro": return soft([v(0, .72), v(.6, .66), v(.94, .2), v(1.0, -.25), v(.7, -.68), v(0, -.82), v(-.7, -.68), v(-1.0, -.25), v(-.94, .2), v(-.6, .66)])
        "alien": return soft([v(0, .92), v(.62, .84), v(.98, .4), v(.86, -.1), v(.42, -.66), v(0, -.9), v(-.42, -.66), v(-.86, -.1), v(-.98, .4), v(-.62, .84)])
        "esqueleto": return soft([v(0, .9), v(.6, .76), v(.86, .25), v(.74, -.25), v(.5, -.45), v(.46, -.82), v(0, -.92), v(-.46, -.82), v(-.5, -.45), v(-.74, -.25), v(-.86, .25), v(-.6, .76)])
    # rosto: testa larga, bochecha e queixo
    return soft([v(0, .9), v(.52, .78), v(.82, .34), v(.84, -.14), v(.68, -.58), v(.3, -.86), v(0, -.91), v(-.3, -.86), v(-.68, -.58), v(-.84, -.14), v(-.82, .34), v(-.52, .78)])

func stalk(kind: String):
    var leaf := Color("3aa454")
    if kind == "banana":
        fill(plate(.06, 1.24, .2, .24, .05, .2), Color("7a6a2c"))
        return
    if kind == "abacaxi":
        for k in [-2, 2, -1, 1, 0]:
            var tip := v(k * .3, 1.95 - absf(k) * .24)
            fill(soft([v(k * .1 - .14, .84), v(k * .22 - .1, 1.36), tip, v(k * .22 + .12, 1.36), v(k * .1 + .14, .84)], 5), leaf if k % 2 == 0 else Color("2c7a44"))
        return
    var y := .8 if kind not in ["pera", "abacate", "limao", "manga"] else 1.0
    limb(curve([v(0, y), v(.02, y + .16), v(.1, y + .32)], 5), Color("65372c"), .08)
    if kind in ["morango", "framboesa", "tomate"]:
        fill(soft([v(0, y + .1), v(.3, y + .16), v(.66, y - .06), v(.36, y - .1), v(.2, y - .3), v(0, y - .08), v(-.2, y - .3), v(-.36, y - .1), v(-.66, y - .06), v(-.3, y + .16)], 5), Color("2f8a48"))
    else:
        fill(soft([v(.08, y + .14), v(.3, y + .36), v(.68, y + .32), v(.44, y + .1)], 6), leaf)

# ---------- cabelo ----------
func hair_back(side: float):
    var g := -side * .1
    match p.cabelo:
        "longo":
            var w: float = .05 * sin(s.t * 1.9)
            fill(soft([v(g, 1.06), v(.72 + g, .86), v(1.02 + g, .2), v(1.06 + g + w, -.6), v(.9 + g + w, -1.18), v(.4 + g, -1.08), v(-.4 + g, -1.08), v(-.9 + g + w, -1.18), v(-1.06 + g + w, -.6), v(-1.02 + g, .2), v(-.72 + g, .86)]), hair)
        "ondulado":
            var ring: Array = [v(g, 1.08), v(.66 + g, .92)]
            for k in range(5):
                ring.append(v((1.14 if k % 2 == 0 else .94) + g, .5 - k * .36))
            ring.append(v(.45 + g, -1.2))
            ring.append(v(-.45 + g, -1.2))
            for k in range(4, -1, -1):
                ring.append(v(-(1.14 if k % 2 == 0 else .94) + g, .5 - k * .36))
            ring.append(v(-.66 + g, .92))
            fill(soft(ring), hair)
        "cacheado":
            var puff := PackedVector2Array()
            for k in range(143):
                var a := k * TAU / 143
                puff.append(v(cos(a) * 1.14 + g, sin(a) * 1.12 + .14) * (1 + .07 * absf(sin(a * 6.5))))
            fill(puff, hair)
            for k in range(9):
                var q := v(cos(k * .5 - .45) * 1.03 + g, sin(k * .5 - .45) * 1.02 + .14)
                line(curve([q + v(-.07, -.02), q + v(0, .06), q + v(.07, -.02)], 5), hair.darkened(.25), .03)
        "coque":
            fill(oval(g, 1.22, .36, .34), hair)
            line(curve([v(-.16 + g, 1.26), v(g, 1.36), v(.18 + g, 1.24)], 5), hair.lightened(.2), .035)
        "rabo":
            var w: float = .1 * sin(s.t * 2.7)
            var way := -1.0 if side > 0 else 1.0
            fill(soft([v(way * .5, .84), v(way * 1.1, .92), v(way * 1.4 + w, .3), v(way * 1.26 + w, -.62), v(way * 1.08 + w, -.3), v(way * .98, .26), v(way * .66, .4)]), hair)
        "trancas":
            for k in [-1, 1]:
                for j in range(5):
                    var sway: float = .03 * j * sin(s.t * 2.3 + k)
                    fill(oval(k * (.9 + j * .035) + g + sway, -.02 - j * .27, .2 - j * .012, .19), hair if j % 2 == 0 else hair.lightened(.12))
                fill(oval(k * 1.06 + g, -1.3, .11, .08), Color("ffd059"))

func hair_front(side: float):
    if p.cabelo == "nenhum" or p.especie == "robo":
        return
    var d := side * .16
    var shine := hair.lightened(.22)
    if p.cabelo == "moicano":
        fill(soft([v(-.3 + d, .72), v(-.36 + d, 1.16), v(-.16 + d, 1.1), v(-.06 + d, 1.52), v(.12 + d, 1.2), v(.32 + d, 1.4), v(.3 + d, .72), v(d, .6)], 5), hair)
        return
    if boxy:
        fill(PackedVector2Array([v(-.9, .2), v(-.9, .98), v(.9, .98), v(.9, .2), v(.7, .2), v(.7, .58), v(.34 + d, .58), v(.34 + d, .48), v(-.2 + d, .48), v(-.2 + d, .58), v(-.7, .58), v(-.7, .2)]), hair)
        return
    if p.cabelo == "cacheado":
        var fringe: Array = [v(-.86, .3), v(-.84, .74), v(-.5, 1.0), v(0, 1.08), v(.5, 1.0), v(.84, .74), v(.86, .3)]
        for k in range(1, 12):
            fringe.append(v(.86 - k * .143 + d * .4 * sin(k * PI / 12), .44 + .16 * sin(k * PI / 12) + (.09 if k % 2 == 0 else -.03)))
        blot(soft(fringe), hair)
        line(soft(fringe).slice(42, 126), INK)
        for k in range(4):
            var q := v(-.48 + k * .32, .86 + .06 * sin(k * PI / 3))
            line(curve([q + v(-.07, -.02), q + v(0, .06), q + v(.07, -.02)], 5), shine if k == 0 else hair.darkened(.25), .03)
        return
    var low := .02 if p.cabelo in ["longo", "ondulado"] else .16
    # a franja abre para o lado em que a pessoa olha
    var part := .22 + d
    var cap: Array = [v(-.86, low), v(-.95, .5), v(-.7, .93), v(-.2, 1.12), v(.32, 1.1), v(.76, .88), v(.95, .46), v(.86, low),
        v(.77, .34), v(.6 + d * .3, .52), v(part + .1, .66), v(part, .78), v(part - .2, .62), v(-.14 + d, .54), v(-.34 + d * .6, .64), v(-.54 + d * .3, .5), v(-.76, .36)]
    if p.cabelo == "curto":
        cap[3] = v(-.26, 1.1)
        cap[4] = v(.2, 1.2)
        cap[5] = v(.7, .96)
    fill(soft(cap), hair)
    line(curve([v(-.62, .8), v(-.36, .95), v(-.08, .99)], 6), shine, .045)
    if p.cabelo == "longo":
        for k in [-1, 1]:
            fill(soft([v(k * .82, .3), v(k * .98, .1), v(k * 1.0, -.6), v(k * .88, -.98), v(k * .76, -.5), v(k * .76, -.05)]), hair)

# ---------- rosto ----------
func eyes_at() -> Vector2:
    return v(.46, .56) if p.especie == "sapo" else v(.32, .12)

func face(side: float):
    var d := side * .24
    var robot: bool = p.especie == "robo"
    var eye := eyes_at()
    var kind: String = p.especie
    for k in [-1, 1]:
        if kind == "robo":
            break
        blot(oval(k * .56 + d * .8, -.24, .13, .075), Color(1, .42, .42, .5))
    var snout := v(d * 1.15, -.3)
    match kind:
        "gato", "raposa", "coelho":
            blot(soft([v(snout.x, -.04), v(snout.x + .4, -.3), v(snout.x + .26, -.62), v(snout.x, -.7), v(snout.x - .26, -.62), v(snout.x - .4, -.3)]), Color.WHITE if kind == "coelho" else Color("fff6e6"))
            for k in [-1, 1]:
                for j in [-1, 0, 1]:
                    line(PackedVector2Array([v(snout.x + k * .46, -.3 + j * .08), v(snout.x + k * .84, -.28 + j * .16)]), INK, .018)
        "cachorro", "urso", "leao", "rato", "unicornio", "dragao":
            fill(oval(snout.x, -.36, .46, .34), Color("ffdbe8") if kind == "unicornio" else skin.lightened(.35), INK, .6)
        "esqueleto":
            for k in [-1, 1]:
                blot(oval(k * eye.x + d, eye.y, .31, .35), Color("2b2740"))
            blot(soft([v(d, -.14), v(d + .09, -.32), v(d - .09, -.32)], 4), Color("2b2740"))
    for k in [-1, 1]:
        var squeeze := 1 - .2 * maxf(0, side * k)
        var x: float = k * eye.x + d
        if s.blink:
            line(curve([v(x - .2, eye.y), v(x, eye.y - .07), v(x + .2, eye.y)], 6), Color.WHITE if robot or kind == "esqueleto" else INK, .05)
            continue
        var ry: float = .29 * s.wide
        var white := oval(x, eye.y, .235 * squeeze, ry)
        fill(white, Color.WHITE, INK, .85)
        var px: float = x + side * .07 + s.look
        var small: float = .72 if s.scared else 1.0
        if p.olhos != "281935":
            clip(oval(px, eye.y - .02, .165 * small, .2 * small), white, Color(p.olhos))
        clip(oval(px, eye.y - .02, (.105 if p.olhos != "281935" else .145) * small, (.135 if p.olhos != "281935" else .19) * small), white, INK)
        blot(oval(px - .05, eye.y + .06, .048, .055), Color.WHITE)
        blot(oval(px + .045, eye.y - .09, .022, .025), Color.WHITE)
        # pálpebra do humor
        if s.mood in ["bravo", "triste"]:
            var slope: float = (.12 if s.mood == "bravo" else -.12) * k
            var lid := PackedVector2Array([v(x - .4, eye.y + .5), v(x + .4, eye.y + .5), v(x + .4, eye.y + ry * .5 + slope), v(x - .4, eye.y + ry * .5 - slope)])
            clip(lid, white, skin.darkened(.12) if not robot else Color("23283c"))
            line(PackedVector2Array([v(x - .22, eye.y + ry * .5 - slope * .55), v(x + .22, eye.y + ry * .5 + slope * .55)]), INK, .035)
        if String(p.get("voz", "")).begins_with("F") and not robot and kind != "esqueleto":
            for j in range(3):
                var a := .45 + j * .32
                var root := v(x + k * cos(a) * .235 * squeeze, eye.y + sin(a) * ry)
                line(PackedVector2Array([root, root + v(k * cos(a), sin(a)) * .1]), INK, .03)
    match kind:
        "gato", "raposa", "coelho", "cachorro", "urso", "leao", "rato", "unicornio":
            var nose := Color("ef7d8f") if kind in ["gato", "coelho", "rato", "unicornio"] else Color("2b2740")
            fill(soft([v(snout.x - .11, -.1), v(snout.x + .11, -.1), v(snout.x + .05, -.21), v(snout.x, -.24), v(snout.x - .05, -.21)], 5), nose, INK, .6)
        "dragao":
            for k in [-1, 1]:
                blot(oval(snout.x + k * .14, -.18, .04, .05), skin.darkened(.5))
        "porco":
            fill(oval(snout.x, -.16, .27, .18), skin.darkened(.15), INK, .8)
            for k in [-1, 1]:
                blot(oval(snout.x + k * .1, -.16, .04, .07), Color("8c3d52"))
        "humano":
            line(curve([v(d * 1.3 + (.05 if side >= 0 else -.05) - .03, -.06), v(d * 1.3 + (.1 if side >= 0 else -.1), -.17), v(d * 1.3 - .02, -.2)], 5), skin.darkened(.45), .035)
    if s.mood == "triste":
        for k in [-1, 1]:
            var y: float = -.12 - fmod(s.t * .5 + (k + 1) * .2, 1.0) * .55
            fill(soft([v(k * .38 + d, y + .13), v(k * .38 + d + .06, y - .02), v(k * .38 + d, y - .08), v(k * .38 + d - .06, y - .02)], 5), Color("7fd0ff"), INK, .45)
    mouth(side, v(d * 1.1, -.5 if kind != "sapo" else -.3), robot)

func mouth(side: float, c: Vector2, robot: bool):
    var open: Array = s.open
    if p.especie == "passaro":
        var gap: float = 0.0 if open.is_empty() else .2 * open[1]
        fill(soft([v(c.x - .2, -.3 - gap), v(c.x + .2, -.3 - gap), v(c.x + side * .1, -.5 - gap)], 6), Color("e58a1c"))
        fill(soft([v(c.x - .26, -.22), v(c.x, -.1), v(c.x + .26, -.22), v(c.x + side * .14, -.44)], 6), Color("ffab2e"))
        return
    var paint := Color.WHITE if robot else INK
    if open.is_empty():
        var bend: float = s.curve * 1.15
        var w := .2 if p.especie != "sapo" else .5
        line(curve([v(c.x - w, c.y + bend * .5), v(c.x - w * .5, c.y - bend * .35), v(c.x, c.y - bend * .6), v(c.x + w * .5, c.y - bend * .35), v(c.x + w, c.y + bend * .5)], 5), paint, .05)
        if p.especie == "monstro":
            for k in [-1, 1]:
                fill(soft([v(c.x + k * .1 - .05, c.y + .01), v(c.x + k * .1 + .05, c.y + .01), v(c.x + k * .1, c.y + .13)], 4), Color.WHITE, INK, .5)
        return
    # boca aberta: mais larga em cima quando alegre, em arco para baixo quando não
    var w: float = .25 * open[0]
    var h: float = maxf(.045, .2 * open[1])
    var up: float = clampf(s.curve * .6, -.06, .08)
    var lips := soft([v(c.x - w, c.y + up), v(c.x, c.y + h * .72), v(c.x + w, c.y + up), v(c.x + w * .62, c.y - h * .72), v(c.x, c.y - h), v(c.x - w * .62, c.y - h * .72)], 6)
    blot(lips, Color("5a1230"))
    if h > .07:
        clip(oval(c.x, c.y - h * 1.05, w * .7, h * .75), lips, Color("ff7187"))
        clip(plate(c.x, c.y + h * .85, w * 1.7, h * .8, .02), lips, Color.WHITE)
    fill(lips, Color(0, 0, 0, 0), paint, .8)

func eyebrows(side: float):
    var eye := eyes_at()
    var c := hair.darkened(.3) if p.cabelo != "nenhum" else skin.darkened(.5)
    if p.especie == "robo":
        c = Color.WHITE
    elif c.get_luminance() > .75:
        c = c.darkened(.25)
    for k in [-1, 1]:
        var mid := v(k * (eye.x + .02) + side * .24, eye.y + .37 + s.brow[0] + (s.wide - 1) * .2)
        var way := v(.18, 0).rotated(k * s.brow[1])
        line(curve([mid - way, mid + v(0, .035), mid + way], 6), c, .075)

# ---------- acessórios da cabeça ----------
func on_head(side: float):
    var d := side * .24
    var g := side * .06
    var eye := eyes_at()
    for item in p.acessorios:
        var c := tint(item)
        var dark := c.darkened(.3)
        match item.tipo:
            "oculos":
                for k in [-1, 1]:
                    var lens := oval(k * eye.x + d, eye.y, .3, .33)
                    lens.append(lens[0])
                    line(lens, c, .06)
                    line(PackedVector2Array([v(k * (eye.x + .3) + d, eye.y + .04), v(k * .84, eye.y + .1)]), c, .05)
                line(curve([v(d - .04, eye.y + .06), v(d, eye.y + .09), v(d + .04, eye.y + .06)], 4), c, .06)
            "tapa-olho":
                line(curve([v(-.84, eye.y + .02), v(d, .5), v(.8, .62)], 7), c, .05)
                fill(oval(eye.x + d, eye.y, .29, .31), c)
            "cartola":
                fill(soft([v(-.56 + g, .9), v(-.62 + g, 1.72), v(g, 1.8), v(.62 + g, 1.72), v(.56 + g, .9), v(g, .84)], 7), c)
                clip(plate(g, 1.06, 1.4, .2, .02), soft([v(-.56 + g, .9), v(-.62 + g, 1.72), v(g, 1.8), v(.62 + g, 1.72), v(.56 + g, .9), v(g, .84)], 7), Color("dd2540"))
                fill(oval(g, .88, .98, .13), c)
            "chapeu":
                fill(soft([v(-.66 + g, .82), v(-.56 + g, 1.36), v(-.16 + g, 1.5), v(g, 1.42), v(.18 + g, 1.5), v(.56 + g, 1.36), v(.66 + g, .82)], 7), c)
                limb(curve([v(-.62 + g, .96), v(g, .88), v(.62 + g, .96)]), dark, .13)
                fill(soft([v(-1.2 + g, .9), v(-.6 + g, .84), v(g, .78), v(.6 + g, .84), v(1.2 + g, .9), v(.7 + g, .68), v(g, .62), v(-.7 + g, .68)], 6), c)
            "bone":
                fill(soft([v(-.88, .56), v(-.8, 1.0), v(-.36, 1.28), v(.3, 1.28), v(.78, 1.0), v(.88, .56), v(0, .62)], 7), c)
                line(curve([v(g, 1.28), v(d * .8, 1.0), v(d, .64)], 6), dark, .03)
                fill(oval(g, 1.3, .08, .05), dark, INK, .7)
                var w := 1.0 if side >= 0 else -1.0
                fill(soft([v(-.5 * w + d, .62), v(.3 * w + d, .68), v(1.02 * w + d, .6), v(1.12 * w + d, .5), v(.4 * w + d, .48), v(-.44 * w + d, .5)], 6), c.darkened(.15))
            "coroa":
                fill(PackedVector2Array([v(-.58 + g, .84), v(-.68 + g, 1.4), v(-.36 + g, 1.14), v(g, 1.52), v(.36 + g, 1.14), v(.68 + g, 1.4), v(.58 + g, .84)]), c)
                for k in [-1, 0, 1]:
                    fill(oval(k * .32 + g, 1.0, .07, .08), [Color("dd2540"), Color("2f74dd"), Color("3aa454")][k + 1], INK, .6)
            "laco":
                for k in [-1, 1]:
                    fill(soft([v(.5 + k * .04, .96), v(.5 + k * .38, 1.2), v(.5 + k * .42, .8)], 6), c)
                fill(oval(.5, .97, .1, .11), c.darkened(.2))
            "chifres":
                for k in [-1, 1]:
                    fill(soft([v(k * .34 + g, .84), v(k * .5 + g, 1.12), v(k * .9 + g, 1.5), v(k * .84 + g, 1.0), v(k * .66 + g, .68)], 6), c)
            "antenas":
                for k in [-1, 1]:
                    line(curve([v(k * .22 + g, .92), v(k * .3 + g, 1.3), v(k * .5 + g, 1.48)]), INK, .055)
                    fill(oval(k * .5 + g, 1.52, .11, .11), c)
            "brincos":
                for k in [-1, 1]:
                    fill(oval(k * .88 - side * .08, -.4, .08, .12), c, INK, .7)
            "barba":
                # deixa a boca de fora
                var ring := soft([v(-.84, -.06), v(-.7, -.2), v(-.42 + d, -.3), v(d, -.26), v(.42 + d, -.3), v(.7, -.2), v(.84, -.06), v(.84, -.6), v(.5, -1.06), v(0, -1.22), v(-.5, -1.06), v(-.84, -.6)], 6)
                fill(ring, c)
                if s.open.is_empty() and c.get_luminance() < .25:
                    line(curve([v(d * 1.1 - .2, -.5 + s.curve * .5), v(d * 1.1, -.5 - s.curve * .6), v(d * 1.1 + .2, -.5 + s.curve * .5)]), Color("f2c9b4"), .05)
                else:
                    mouth(side, v(d * 1.1, -.5), false)
            "bigode":
                for k in [-1, 1]:
                    fill(soft([v(d * 1.15, -.24), v(d * 1.15 + k * .22, -.2), v(d * 1.15 + k * .46, -.34), v(d * 1.15 + k * .24, -.38)], 6), c, INK, .7)
