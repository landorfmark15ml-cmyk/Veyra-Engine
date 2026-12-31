extends SceneTree
func _initialize():
    call_deferred("test")
func test():
    change_scene_to_file("res://main.tscn")
    while current_scene==null:await process_frame
    var m=current_scene
    var h=m.hud
    var player=m.hero
    var last=0
    var jumping=false
    var gap=[-1.4,-7.5,-13.8]
    for i in 700:
        await physics_frame
        if h.score==4:
            h.axis=Vector2.ZERO
            for j in 12:await physics_frame
            if not player.is_on_floor():break
            m.reset()
            if h.score!=0:break
            for q in 4:
                h.quality=q
                h.settings.emit()
            print("PASS collected four gems, landed, reset, cycled profiles")
            quit()
            return
        if h.score>last:
            print("Gem ",h.score," at ",player.position)
            last=h.score
            jumping=false
        var d=m.gems[h.score].position-player.position
        h.axis=Vector2(d.x,d.z).limit_length()
        if h.score>0 and player.position.z<=gap[h.score-1] and not jumping and player.is_on_floor():
            h.jump=true
            jumping=true
    print("Failed at ",player.position,h.score)
    quit(1)
