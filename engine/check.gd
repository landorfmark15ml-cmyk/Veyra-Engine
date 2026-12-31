extends SceneTree

func _initialize() -> void:
	var env := Environment.new()
	env.tonemap_mode = Environment.TONE_MAPPER_VEYRA
	if env.tonemap_mode != 5 or RenderingServer.ENV_TONE_MAPPER_VEYRA != 5:
		quit(1)
		return
	print("VEYRA API PASS")
	quit()
