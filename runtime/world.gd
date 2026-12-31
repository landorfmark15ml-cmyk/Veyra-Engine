extends Node3D
var hero=CharacterBody3D.new()
var camera=Camera3D.new()
var sun=DirectionalLight3D.new()
var hud=preload("res://hud.gd").new()
var gems=[]
var batches={}
var rng=RandomNumberGenerator.new()
var spawn:Vector3
var ticks=0
var probe=OS.get_cmdline_user_args().has("--test")
var photo=OS.get_cmdline_user_args().has("--photo")
func vec(a):return Vector3(a[0],a[1],a[2])
func mat(c):
    var m=StandardMaterial3D.new()
    m.albedo_color=Color(c)
    m.roughness=.74
    return m
func mesh_for(kind):
    if kind=="box":return BoxMesh.new()
    var m=CylinderMesh.new()
    m.radial_segments=7
    m.rings=1
    m.height=1
    m.top_radius=0 if kind=="cone" else .46
    return m
func item(kind,col,p,s):
    var k=kind+":"+col
    if not batches.has(k):batches[k]=[]
    batches[k].append(Transform3D(Basis.from_scale(s),p))
func flush():
    var count=0
    for key in batches:
        var mm=MultiMesh.new()
        mm.transform_format=MultiMesh.TRANSFORM_3D
        mm.mesh=mesh_for(key.get_slice(":",0))
        mm.mesh.material=mat(key.get_slice(":",1))
        mm.instance_count=batches[key].size()
        for i in mm.instance_count:mm.set_instance_transform(i,batches[key][i])
        count+=mm.instance_count
        var node=MultiMeshInstance3D.new()
        node.multimesh=mm
        add_child(node)
    print("VEYRA static=",count," batches=",batches.size())
func tree(p,h):
    item("pole","704431",p+Vector3.UP*h*.32,Vector3(.22,h*.64,.22))
    for i in 3:
        item("cone",["145146","25765a","469461"][i],p+Vector3.UP*h*(.48+i*.19),Vector3(.54-i*.09,.48,.54-i*.09)*h)
func solid(body,shape,p):
    var col=CollisionShape3D.new()
    col.shape=shape
    body.add_child(col)
    add_child(body)
    body.position=p
func shore(p,s,c):
    var top=p+Vector3.UP*s.y*.5
    var edge=min(.24,s.y*.2)
    item("box","435465",p-Vector3.UP*edge*.5,s-Vector3.UP*edge)
    item("box","936646",top-Vector3.UP*edge,Vector3(s.x+.045,edge*.65,s.z+.045))
    item("box",c,top-Vector3.UP*edge*.4,Vector3(s.x+.08,edge*.8,s.z+.08))
    if min(s.x,s.z)<1.8:return
    var r=RandomNumberGenerator.new()
    r.seed=hash(p)
    for sign_x in [-1,1]:
        for i in int(min(65,s.z*7)):
            var v=top+Vector3(sign_x*(s.x*.5-r.randf_range(.02,.69)),0,r.randf_range(-.48,.48)*s.z)
            var h=r.randf_range(.16,.58)
            item("cone","507c3c" if i%2 else "8dab46",v+Vector3.UP*h*.39,Vector3(.28,h,.29))
            if i%4==0:item("pole","ffe67f",v+Vector3.UP*h*.86,Vector3(.105,.09,.105))
            if i%5==0:item("pole","627073",v-Vector3.UP*.09,Vector3(.61,.52,.55))
    for i in int(min(55,s.x*s.z*1.6)):
        var v=top+Vector3(r.randf_range(-.46,.46)*s.x,.006,r.randf_range(-.46,.46)*s.z)
        item("pole","8ba851" if i%2 else "749447",v,Vector3(.35,.012,.19))
func build(o):
    var p=vec(o.pos)
    match o.kind:
        "block":
            var s=vec(o.size)
            var shape=BoxShape3D.new()
            shape.size=s
            solid(StaticBody3D.new(),shape,p)
            if o.get("shore",false):shore(p,s,o.color)
            else:item("box",o.get("color","cfab81"),p,s)
        "rock":item("pole",o.get("color","536378"),p,vec(o.size))
        "tree":tree(p,float(o.get("height",rng.randf_range(2.7,4.7))))
        "gem":
            var g=Node3D.new()
            add_child(g)
            g.position=p
            var m=mat(o.get("color","ff9b19"))
            m.emission_enabled=true
            m.emission=Color("ed6306")*.48
            m.metallic=.38
            for sign_y in [-1,1]:
                var half=MeshInstance3D.new()
                half.mesh=mesh_for("cone")
                half.mesh.radial_segments=5
                half.mesh.material=m
                half.position.y=.25*sign_y
                half.scale=Vector3(.79,.5,.79)
                if sign_y<0:half.rotation.x=PI
                g.add_child(half)
            var halo=MeshInstance3D.new()
            halo.mesh=TorusMesh.new()
            halo.mesh.inner_radius=.58
            halo.mesh.outer_radius=.61
            halo.mesh.rings=24
            halo.mesh.ring_segments=6
            halo.mesh.material=m
            halo.rotation.x=PI/2
            g.add_child(halo)
            gems.append(g)
func settings():
    get_viewport().scaling_3d_scale=[.62,.78,.92,1.0][hud.quality]
    sun.shadow_enabled=hud.quality>0
    sun.directional_shadow_max_distance=[12,27,46,70][hud.quality]
    get_viewport().msaa_3d=Viewport.MSAA_DISABLED if hud.quality<2 else Viewport.MSAA_2X
func reset():
    hero.position=spawn
    hero.velocity=Vector3.ZERO
    camera.position=spawn+Vector3(0,4.0,7)
    for g in gems:g.visible=true
    hud.score=0
func _ready():
    var level=JSON.parse_string(FileAccess.get_file_as_string("res://level.json"))
    spawn=vec(level.spawn)
    rng.seed=int(level.seed)
    var env=Environment.new()
    if ClassDB.class_has_integer_constant("Environment", "TONE_MAPPER_VEYRA"):
        env.tonemap_mode = ClassDB.class_get_integer_constant("Environment", "TONE_MAPPER_VEYRA")
        print("VEYRA TONEMAP ", env.tonemap_mode)
    env.background_mode=Environment.BG_SKY
    env.sky=Sky.new()
    env.sky.radiance_size=Sky.RADIANCE_SIZE_64
    var sky=ProceduralSkyMaterial.new()
    sky.sky_top_color=Color(level.sky)
    sky.sky_horizon_color=Color("97cced")
    sky.sky_curve=.49
    env.sky.sky_material=sky
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color("cad9f6")
    env.ambient_light_energy=.41
    env.fog_enabled=true
    var light=level.get("light",{})
    env.fog_density=light.get("fog",.008)
    env.fog_light_color=Color("b4d8ee")
    camera.environment=env
    add_child(camera)
    camera.current=true
    sun.rotation_degrees=Vector3(-light.get("altitude",39),light.get("azimuth",-43),0)
    sun.light_color=Color(light.get("tint","ffe0ad"))
    sun.light_energy=light.get("energy",1.55)
    add_child(sun)
    var plane=PlaneMesh.new()
    plane.size=Vector2(350,350)
    plane.subdivide_width=100
    plane.subdivide_depth=100
    var w=ShaderMaterial.new()
    w.shader=preload("res://water.gdshader")
    w.set_shader_parameter("sea",Color(level.water))
    plane.material=w
    var water=MeshInstance3D.new()
    water.mesh=plane
    water.position.y=-1.15
    add_child(water)
    for o in level.objects:build(o)
    for i in range(48):
        var p=Vector3(rng.randf_range(20,54)*(1 if i%2 else -1),-2,rng.randf_range(-65,8))
        var h=rng.randf_range(3,14)
        item("pole","566477",p,Vector3(8,h,8))
        for j in 7:tree(p+Vector3(rng.randf_range(-2,2),h*.5,rng.randf_range(-2,2)),rng.randf_range(2,6))
    flush()
    var shape=SphereShape3D.new()
    shape.radius=.46
    solid(hero,shape,spawn)
    var ball=MeshInstance3D.new()
    ball.mesh=SphereMesh.new()
    ball.scale=Vector3.ONE*.92
    ball.mesh.material=mat("e64632")
    ball.mesh.material.roughness=.21
    hero.add_child(ball)
    var layer=CanvasLayer.new()
    add_child(layer)
    layer.add_child(hud)
    hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    hud.title=level.title
    hud.total=gems.size()
    hud.restart.connect(reset)
    hud.settings.connect(settings)
    settings()
    reset()
func _physics_process(dt):
    ticks+=1
    var dir=Input.get_vector("ui_left","ui_right","ui_up","ui_down")+hud.axis
    dir+=Vector2(int(Input.is_key_pressed(KEY_D))-int(Input.is_key_pressed(KEY_A)),int(Input.is_key_pressed(KEY_S))-int(Input.is_key_pressed(KEY_W)))
    dir=dir.limit_length()
    hero.velocity.x=dir.x*6.5
    hero.velocity.z=dir.y*6.5
    hero.velocity.y-=21*dt
    if hud.jump and hero.is_on_floor():hero.velocity.y=9
    hud.jump=false
    hero.move_and_slide()
    if hero.position.y< -2:reset()
    for g in gems:
        g.rotate_y(dt*.55)
        if g.visible and hero.position.distance_to(g.position)<1.15:
            g.visible=false
            hud.score+=1
    camera.position=camera.position.lerp(hero.position+Vector3(0,4,7),1-exp(-7*dt))
    camera.look_at(hero.position+Vector3(0,.24,-2.9))
    hud.queue_redraw()
    if probe and ticks==55:
        if not hero.is_on_floor():get_tree().quit(3)
        else:
            print("VEYRA PASS spawn floor, gems=",gems.size())
            get_tree().quit()
    if photo and ticks==60:
        RenderingServer.force_draw(true,.01667)
        RenderingServer.force_draw(true,.01667)
        var err=get_viewport().get_texture().get_image().save_png(OS.get_environment("VEYRA_PNG"))
        get_tree().quit(err)
