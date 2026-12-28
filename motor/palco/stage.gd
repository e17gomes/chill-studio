extends Node3D

func _ready():
    var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
    var kind = {"roblox": preload("res://plastico.gd"), "minecraft": preload("res://pixel.gd")}.get(data.get("visual"), preload("res://estudio.gd"))
    var estudio = kind.new()
    estudio.data = data
    add_child(estudio)
