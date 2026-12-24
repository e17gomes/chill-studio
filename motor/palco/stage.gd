extends Node3D
var data
var cam = Camera3D.new()
var cast = []
var tick = 0
var mats = {}
func group(parent,x,y,z):
    var n = Node3D.new()
    parent.add_child(n)
    n.position = Vector3(x,y,z)
    return n

func shape(parent,x,y,z,w,h,d,c,box=false):
    var n = MeshInstance3D.new()
    parent.add_child(n)
    if box:
        n.mesh = BoxMesh.new()
    else:
        var sphere = SphereMesh.new()
        sphere.radial_segments = 24
        sphere.rings = 12
        n.mesh = sphere
    n.scale = Vector3(w,h,d)
    n.position = Vector3(x,y,z)
    if not mats.has(c):
        var m = StandardMaterial3D.new()
        m.albedo_color = Color(c)
        m.roughness = .47
        mats[c] = m
    n.material_override = mats[c]
    return n

func actor(i):
    var side = 1-i*2
    var root = group(self,-side*1.08,0,0)
    var body = group(root,0,1.55,0)
    var art = data.get("art","robots" if data.kids else "fruit")
    var robot = art=="robots"
    var block = art=="voxel"
    var suit = ["ba1858","17466e"][i] if not data.kids else ["f37225","228ba1"][i]
    var hair = ["16633f","507523"][i] if not data.kids else ["562338","382949"][i]
    var color = (["ffaf18","1dd5d9"] if robot else ["ee2142","95cf19"])[i]
    var ink = "281935"
    if data.kids and not robot:
        color = ["ffbd84","bb714e"][i]
    shape(body,0,0,0,1.65,1.85,1.49,color,robot or block)
    if not robot:
        body.scale = Vector3.ONE*(.79 if art!="avatar" else .7)
        shape(root,0,1.63,0,.45,.6,.43,color,block)
        shape(root,0,1.16,0,1.02,1.07,.66,suit,data.kids)
        shape(root,0,1.48,.04,1.12,.19,.7,"ffd059",data.kids)
        if not data.kids and i==0:
            shape(root,0,.78,0,1.33,.74,.91,suit)
        for k in range(3):
            shape(root,0,1.27-k*.16,.346,.075,.075,.055,"ffda78",block)
        for s in [-1,1]:
            shape(body,s*.73,.18,-.16,.46,1.69 if i==0 else .96,1.08,hair,block)
            shape(body,s*.79,-.22,.21,.14,.24,.16,"ffcf29",block)
        shape(body,0,.85,-.05,1.83,.47,1.61,hair,block)
        for k in range(5):
            shape(body,(k-2)*.335,.83+.09*sin(k*1.2),.62,.47,.34,.44,hair,block).rotation.z = .28 if not block else 0
        if art=="avatar":
            shape(body,0,1.08,0,1.54,.58,1.47,suit)
            shape(body,0,.95,.65,1.98,.12,1.04,suit)
    if robot:
        shape(body,0,.1,.75,1.52,1.14,.12,ink,true)
        shape(body,0,1,0,.08,.48,.08,ink,true)
        shape(body,0,1.31,0,.3,.3,.3,color,true)
    elif not data.kids:
        shape(body,0,1.14,0,.14,.5,.14,"65372c").rotation.z = -.24
        for j in [-1,1]:
            shape(body,.3*j,1.23,.04,.8,.23,.42,"148551").rotation.z = .4*j
        if i==0:
            for j in range(-3,4):
                shape(body,j*.14,.64-abs(j)*.03,.53-j*j*.009,.055,.11,.07,"ffcb76")
    var eyes = []
    var arms = []
    for s in [-1,1]:
        shape(root,s*.29,.51,0,.17 if robot else .37,.78,.4,ink,data.kids)
        shape(root,s*.35,.2,.09,.55,.34,.7,"fff5cf",robot)
        shape(root,s*.35,.11,.09,.56,.17,.72,ink,robot)
        var arm = group(body,s*.73,-.1,0) if robot else group(root,s*.54,1.44,0)
        arms.append(arm)
        shape(arm,0,-.29,0,.16 if robot else .34,.78,.36,ink if robot else suit,data.kids)
        shape(arm,0,-.64,0,.32,.34,.34,"fff5df" if robot else color,block)
        var eye = group(body,s*.3,.16,.83 if robot else (.76 if block else .71))
        shape(eye,0,0,0,.49,.61,.27,"fffaf0")
        shape(eye,.045*side,-.01,.113,.297,.415,.14,ink)
        shape(eye,.045*side-.05,.088,.186,.092,.096,.03,"ffffff")
        var brow = shape(body,s*.32,.54,eye.position.z,.39,.088,.1,"422339" if not robot else "ffffff")
        eyes.append([eye,brow,s])
        shape(body,.49*s,-.165,.83 if robot else (.76 if block else .6),.245,.117,.07,"ff8983")
    var mouth = group(body,0,-.263,.84 if robot else (.77 if block else .718))
    shape(mouth,0,0,0,.42,.36,.095,"43152c")
    shape(mouth,0,-.094,.038,.255,.113,.04,"ff7187")
    shape(mouth,0,.104,.04,.292,.083,.043,"ffffff")
    var bill = group(arms[1-i],0,-.64,.18)
    bill.rotation.z = -side*1.91
    shape(bill,0,0,0,.46,.76,.04,"fff3cd",true)
    for j in range(5):
        shape(bill,0,j*.106-.21,.026,.32 if j!=3 else .19,.035,.01,"845444",true)
    cast.append([body,eyes,arms,mouth,bill])

func _ready():
    data = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
    var env = WorldEnvironment.new()
    add_child(env)
    env.environment = Environment.new()
    env.environment.background_mode = Environment.BG_COLOR
    env.environment.background_color = Color("84dfff")
    env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.environment.ambient_light_color = Color("ffece8")
    env.environment.ambient_light_energy = .69
    var sun = DirectionalLight3D.new()
    add_child(sun)
    sun.rotation_degrees = Vector3(-44,-32,0)
    sun.light_energy = .84
    sun.shadow_enabled = true
    var rim = DirectionalLight3D.new()
    add_child(rim)
    rim.rotation_degrees = Vector3(-25,150,0)
    rim.light_color = Color("ffdb8c")
    rim.light_energy = .56
    shape(self,0,-.16,0,30,.3,30,"77b7ae" if data.kids else "c6835d",true)
    if data.get("art","")=="voxel":
        for j in [-1,1]:
            shape(self,j*2.4,1.8,-3.6,.64,4,.64,"874d32",true)
            for k in range(3):
                shape(self,j*2.4,3.4+k*.74,-3.6,3.7-k,.93,2.8-k*.63,"459559",true)
    for j in range(-8,9):
        var x = j*.69
        if data.get("art","")!="voxel":
            shape(self,x,2,-4,.7,6+sin(j*3),1,["167576","224768","196372"][j%3],true)
        if data.kids:
            for k in range(3+j%3):
                shape(self,x,.36+k*.72,-2,.66,.68,.71,["68c293","46a4cc","ebb85e"][(j+k)%3],true)
        else:
            var col = "c6334a" if j%2 else "fff1b5"
            shape(self,x,3.96,-2.6,.69,.15,2.5,col,true).rotation.x = .34
            shape(self,x,3.49,-1.42,.695,.58,.19,col)
            shape(self,x,.57,-2.5,.68,1.14,1.6,"9b5136",true)
            for k in range(3):
                shape(self,x+.23*(k-1),1.24,-2.05,.33,.32,.35,["ffab17","adce39","f76138"][j%3])
        shape(self,x,2.77+x*x*.09,-2.9,.13,.16,.13,"fffca5")
    actor(0)
    actor(1)
    add_child(cam)
    cam.fov = 38
    pose(0.0)

func _process(_delta):
    pose(tick/24.0)
    tick+=1

func pose(t):
    var n = 0
    for j in range(data.lines.size()):
        if data.lines[j].start <= t+.11:
            n = j
    var l = data.lines[n]
    var elapsed = t-l.start
    var key = "X"
    for cue in l.cues:
        if elapsed>=cue.start and elapsed<cue.end:
            key = cue.value
            break
    for i in range(2):
        var a = cast[i]
        var side = 1-i*2
        var active = i==l.who
        var emph = l.mood=="excited"
        var beat = max(0,sin(clamp(elapsed*6,0,PI))) if active else 0.0
        a[0].position.y = (1.55 if data.get("art","")=="robots" else 2.31)+.028*sin(t*4+i)+beat*.105
        a[0].rotation = Vector3(.044*sin(t*8) if active else -.04,side*(.2 if active else .49),side*(.12 if active and l.mood=="question" else .03*sin(t*4)))
        for pair in a[1]:
            pair[0].scale.y = .08 if fmod(t+i*.83,2.6)<.13 and t>.2 else 1
            pair[1].position.y = .54+beat*.1+(.08 if active and l.mood=="question" and pair[2]==1 else 0)
            pair[1].rotation.z = pair[2]*(.33 if active and emph else -.12)
        a[4].visible = active and l.prop
        for j in range(2):
            var lift = .29+.09*sin(t*4+j)
            if active and j==(1-i if l.prop else i):
                lift = 1.91 if l.prop else .66+beat+.3*sin(t*6)
            elif active and emph:
                lift += .73+beat
            a[2][j].rotation.z = (2*j-1)*lift
            a[2][j].rotation.x = -.59 if active else -.12
        var size = {"B":[1,.32],"C":[1,.69],"D":[1.05,1.16],"E":[.68,.8],"F":[.41,.56],"G":[.87,.36],"H":[.94,.52]}.get(key if active else "X",[.78,.09])
        a[3].scale = Vector3(size[0],size[1],1)
    var close = l.who!=2 and n>0 and n%3!=0 and not l.prop
    var x = (l.who*2-1)*(.86 if close else 0.0)
    cam.position = Vector3(x,2.34,(6.5 if close else 11.8)-.17*max(0,elapsed))
    cam.position.z = max(cam.position.z,5.8 if close else 11.3)
    cam.look_at(Vector3(x,1.46 if data.get("art","")=="robots" else (2.02 if close else 1.68),0))


