extends Node2D

const SKY = {"dia":"91dfff","floresta":"b3e2ad","noite":"252c58","praia":"72deed","cidade":"b2c7ee"}
const FLOOR = {"dia":"79bc85","floresta":"548d69","noite":"404b76","praia":"f4d48d","cidade":"777f9a"}
var timeline: Array = []
var frame := 0
var line_index := 0

func _process(_delta):
    var time := frame / 24.0
    while line_index + 1 < timeline.size() and timeline[line_index + 1].start <= time:
        line_index += 1
    queue_redraw()
    frame += 1

func _draw():
    var line: Dictionary = timeline[line_index]
    var scene: String = line.get("cenario", "dia")
    var time := maxf(0, (frame - 1) / 24.0)
    draw_rect(Rect2(0, 0, 720, 1280), Color(SKY.get(scene, SKY.dia)))
    draw_circle(Vector2(550, 240), 78, Color("e8efff" if scene == "noite" else "fff1af"))
    match scene:
        "floresta":
            for i in range(7):
                var x := i * 125.0
                var y := 480.0 + sin(i * 2.0) * 75
                draw_rect(Rect2(x - 14, y, 28, 410), Color("785844"))
                draw_circle(Vector2(x, y), 107, Color("4e9c72"))
                draw_circle(Vector2(x - 36, y + 31), 65, Color("6cb380"))
        "cidade", "noite":
            for i in range(8):
                var height := 180 + (i * 137) % 350
                draw_rect(Rect2(i * 100, 850 - height, 86, height), Color("545d84"))
                for row in range(int(height / 52.0)):
                    draw_rect(Rect2(i * 100 + 18, 865 - height + row * 52, 19, 24), Color("ffd888"))
                    draw_rect(Rect2(i * 100 + 49, 865 - height + row * 52, 19, 24), Color("e5dbad"))
        "praia":
            draw_rect(Rect2(0, 530, 720, 320), Color("319faf"))
            for i in range(6):
                var x := fposmod(i * 150.0 + time * 36, 850) - 100
                draw_line(Vector2(x, 590 + i * 38), Vector2(x + 100, 590 + i * 38), Color("c4f6ee"), 7, true)
        _:
            draw_circle(Vector2(95, 835), 295, Color("76b28a"))
            draw_circle(Vector2(620, 840), 235, Color("9bc78b"))
    draw_rect(Rect2(0, 820, 720, 460), Color(FLOOR.get(scene, FLOOR.dia)))
    for i in range(2):
        var speaking: bool = int(line.who) == i and time >= line.start and time < line.end
        var mouth := 4.0
        if speaking:
            for cue in line.cues:
                if time - line.start >= cue.start and time - line.start < cue.end and cue.value != "X":
                    mouth = 14.0 if cue.value in ["D", "C", "E"] else 8.0
                    break
        actor(i, time, speaking, mouth)

func actor(index: int, time: float, speaking: bool, mouth: float):
    var x := 215.0 + index * 290
    var y := 730.0 + sin(time * (7.0 if speaking else 3.0) + index) * (12.0 if speaking else 4.0)
    var ink := Color("30304c")
    var shirt := Color("f08354" if index == 0 else "736be6")
    var face := Color("ffcb92" if index == 0 else "bd7d58")
    draw_circle(Vector2(x, 1010), 70, Color(0.15, 0.15, 0.23, 0.18))
    for side in [-1, 1]:
        draw_line(Vector2(x + side * 36, y + 145), Vector2(x + side * 49, y + 265), ink, 26, true)
        var hand := Vector2(x + side * 112, y + 158 + sin(time * 8 + side) * (36 if speaking else 6))
        draw_line(Vector2(x + side * 53, y + 97), hand, shirt, 30, true)
        draw_circle(hand, 15, face)
    draw_circle(Vector2(x, y + 108), 75, shirt)
    draw_circle(Vector2(x, y - 31), 99, ink)
    draw_circle(Vector2(x, y), 85, face)
    for side in [-1, 1]:
        var eye := Vector2(x + side * 29, y - 10)
        draw_circle(eye, 16, Color.WHITE)
        draw_circle(eye + Vector2(3, 1), 8, ink)
        draw_circle(Vector2(x + side * 52, y + 22), 11, Color("ef8c83"))
    draw_line(Vector2(x - 12, y + 34), Vector2(x + 12, y + 34), ink, mouth, true)
