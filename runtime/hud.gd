extends Control
var stick=-1
var origin=Vector2.ZERO
var axis=Vector2.ZERO
var jump=false
var quality=1
var levels=["LOW","MID","HIGH","ULTRA"]
var score=0
var total=0
var title=""
signal restart
signal settings
func _input(e):
    if e is InputEventScreenTouch:
        if not e.pressed:
            if e.index==stick:
                stick=-1
                axis=Vector2.ZERO
        elif e.position.y<100 and e.position.x>size.x-170:
            quality=(quality+1)%4
            settings.emit()
        elif e.position.y<100 and e.position.x<260:
            restart.emit()
        elif e.position.x<size.x*.55 and stick==-1:
            stick=e.index
            origin=e.position
        else:jump=true
    if e is InputEventScreenDrag and stick==e.index:
        axis=((e.position-origin)/68.).limit_length()
    if e is InputEventKey and e.pressed and not e.echo:
        if e.keycode==KEY_SPACE:jump=true
        if e.keycode==KEY_R:restart.emit()
        if e.keycode==KEY_Q:
            quality=(quality+1)%4
            settings.emit()
func _notification(what):
    if what==NOTIFICATION_APPLICATION_FOCUS_OUT:
        axis=Vector2.ZERO
        stick=-1
        jump=false
func word(pos,s,n,c=Color.WHITE):
    draw_string(ThemeDB.fallback_font,pos,s,HORIZONTAL_ALIGNMENT_LEFT,-1,n,c)
func panel(x,w):
    var b=StyleBoxFlat.new()
    b.bg_color=Color("102331df")
    b.set_corner_radius_all(17)
    draw_style_box(b,Rect2(x,28,w,58))
func _draw():
    var mint=Color("99ffdb")
    panel(36,215)
    word(Vector2(55,64),"VEYRA    /    "+str(score)+"  ·  "+str(total),21,mint)
    panel(size.x-212,176)
    word(Vector2(size.x-193,64),"V E Y R A   0.1" if OS.get_cmdline_user_args().has("--photo") else levels[quality]+"    "+str(Engine.get_frames_per_second())+" FPS",19)
    var a=origin if stick>=0 else Vector2(122,size.y-122)
    var b=Vector2(size.x-122,size.y-122)
    for p in [a,b]:
        draw_circle(p,71,Color("0d253984"))
        draw_arc(p,70,0,TAU,60,Color("d6fffbb0"),2,true)
    draw_circle(a+axis*54,25,mint)
    word(b+Vector2(-30,8),"JUMP",21)
    if score==total:
        panel(size.x*.5-150,300)
        word(Vector2(size.x*.5-125,65),"COMPLETE   /   R · RESET",20,mint)
    else:
        var w=ThemeDB.fallback_font.get_string_size(title,HORIZONTAL_ALIGNMENT_LEFT,-1,24).x
        draw_rect(Rect2((size.x-w)*.5-17,size.y-72,w+34,40),Color("102331cc"))
        word(Vector2((size.x-w)*.5,size.y-43),title,24)
