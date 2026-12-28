extends Node3D

func _ready():
    var estudio = preload("res://estudio.gd").new()
    estudio.data = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
    add_child(estudio)
