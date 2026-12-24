// Agent Office / Sunroom. Local geometry, no assets or remote loaders.
import * as T from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'

export function createStudio(canvas, onSelect) {
  const renderer = new T.WebGLRenderer({ canvas, antialias:true, alpha:false })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.7))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFSoftShadowMap
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(24,1,.1,100)
  scene.background = new T.Color(0xf1eee5)
  const controls = new OrbitControls(camera,canvas)
  controls.enablePan=false
  controls.enableDamping=true
  controls.dampingFactor=.105
  controls.minDistance=11.2
  controls.maxDistance=39
  controls.minAzimuthAngle=-.53
  controls.maxAzimuthAngle=1.36
  controls.minPolarAngle=.4
  controls.maxPolarAngle=1.17
  const pi=Math.PI, V=T.Vector3
  const cream=0xfff5df, brass=0xd99c46, oak=0xd39b68, ink=0x23383f, dark=0x434653
  const colors=[0x15887a,0x4d71bc,0xe57a45,0x9864ae]
  const materials=new Map(), shapes=new Map(), textures=[]
  const sphere=new T.SphereGeometry(1,16,12)
  const brick=new T.BoxGeometry(), plane=new T.PlaneGeometry()
  function group(parent,x=0,y=0,z=0) {
    const g=new T.Group()
    parent.add(g)
    g.position.set(x,y,z)
    return g
  }
  function paint(c) {
    if (c.isMaterial) return c
    if (!materials.has(c)) materials.set(c,new T.MeshStandardMaterial({color:c,roughness:.78}))
    return materials.get(c)
  }
  function mesh(g,geometry,c,x,y,z) {
    const m=new T.Mesh(geometry,paint(c))
    m.position.set(x,y,z)
    m.castShadow=m.receiveShadow=true
    g.add(m)
    return m
  }
  function box(g,c,w,h,d,x,y,z,r=0) {
    if (!r) {
      const m=mesh(g,brick,c,x,y,z)
      m.scale.set(w,h,d)
      return m
    }
    const key=[w,h,d,r].join()
    if (!shapes.has(key)) shapes.set(key,new RoundedBoxGeometry(w,h,d,1,r))
    return mesh(g,shapes.get(key),c,x,y,z)
  }
  function ball(g,c,w,h,d,x,y,z) {
    const m=mesh(g,sphere,c,x,y,z)
    m.scale.set(w,h,d)
    return m
  }
  function tube(g,c,r,h,x,y,z,b=r) {
    const key=[r,h,b].join()
    if (!shapes.has(key)) shapes.set(key,new T.CylinderGeometry(r,b,h,24))
    return mesh(g,shapes.get(key),c,x,y,z)
  }
  function texture(w,h,draw) {
    const el=document.createElement('canvas')
    el.width=w; el.height=h
    draw(el.getContext('2d'),w,h)
    const tex=new T.CanvasTexture(el)
    tex.colorSpace=T.SRGBColorSpace
    textures.push(tex)
    return tex
  }
  const shadowMap=texture(64,64,c=>{
    const grad=c.createRadialGradient(32,32,0,32,32,32)
    grad.addColorStop(0,'#41261099')
    grad.addColorStop(1,'#41261000')
    c.fillStyle=grad; c.fillRect(0,0,64,64)
  })
  const soft=new T.MeshBasicMaterial({map:shadowMap,transparent:true,depthWrite:false,opacity:.62})
  function shadow(g,x,y,z,w,d) {
    const s=mesh(g,plane,soft,x,y,z)
    s.scale.set(w,d,1); s.rotation.x=-pi/2
    s.castShadow=s.receiveShadow=false
  }
  scene.add(new T.HemisphereLight(0xfff9eb,0xf8d7c7,1.63))
  const sun=new T.DirectionalLight(0xffecd2,2.1)
  sun.position.set(-5,11,6)
  sun.castShadow=true
  Object.assign(sun.shadow.camera,{left:-11,right:11,bottom:-11,top:11,near:.5,far:35})
  sun.shadow.mapSize.set(1536,1536)
  sun.shadow.bias=-.0002
  sun.shadow.normalBias=.017
  scene.add(sun)
  const rim=new T.DirectionalLight(0xe0f3ff,1.22)
  rim.position.set(5,6,-8)
  scene.add(rim)
  const room=group(scene)
  const wood=[0xe2b988,0xe8bf91,0xe7be95,0xe1b283,0xe9c39a]
  const books=[0xbb5943,cream,0x597784,0x478377,brass,0xf2cfa2]
  function plant(g,x,y,z,size,pot=cream) {
    const p=group(g,x,y,z)
    p.scale.setScalar(size)
    shadow(p,0,.006,0,1,1)
    tube(p,pot,.32,.48,0,.24,0,.25)
    tube(p,pot,.345,.09,0,.46,0)
    tube(p,0x745943,.29,.025,0,.51,0)
    for(let i=0;i<10;i++){
      const leaf=group(p,0,.46,0)
      leaf.rotation.y=i*2.4
      const b=ball(leaf,[0x286857,0x529463,0x689d57,0x337660][i%4],.135,.34+i*.018,.066,0,.65-.037*i,.055*i)
      b.rotation.x=.11*i
    }
    return p
  }
  function library(g,x,y,z,n) {
    for(let i=0;i<n;i++) {
      const h=.32+((i*5)%7)*.045
      box(g,books[i%6],.108,h,.265,x+i*.118,y+h/2,z)
      box(g,cream,.084,.019,.01,x+i*.118,y+.09,z+.134)
    }
  }
  // The entire model sits on a bevelled maple base.
  shadow(room,.35,-.66,.48,22,17)
  box(room,0xb17d57,14.3,.52,10.65,0,-.345,0,.16)
  box(room,0xebc29a,14.36,.14,10.69,0,-.154,0,.06)
  for(let j=0;j<22;j++){
    const split=2.7*(j%4)-4.2
    for(const [a,b] of [[-7.1,split],[split,7.1]]){
      box(room,wood[(j+(a< -6?2:0))%5],b-a-.012,.12,.466,(a+b)/2,-.061,j*.475-4.987)
    }
  }
  // Tall factory windows with layered skyline silhouettes.
  box(room,0xf5e6cc,14.3,4.15,.24,0,2.04,-5.18,.055)
  box(room,0xd5ded2,.26,4.15,10.57,-7.04,2.04,0,.055)
  box(room,oak,14.4,.12,.31,0,4.12,-5.18,.045)
  box(room,oak,.33,.12,10.66,-7.04,4.12,0,.04)
  box(room,cream,14,.22,.12,0,.11,-5)
  box(room,cream,.12,.22,10.45,-6.86,.11,0)
  const glass=texture(512,256,(c,w,h)=>{
    const sky=c.createLinearGradient(0,0,0,h)
    sky.addColorStop(0,'#94c4da');sky.addColorStop(1,'#fcf2d7')
    c.fillStyle=sky;c.fillRect(0,0,w,h)
    c.fillStyle='#fff4d1';c.beginPath();c.arc(116,82,43,0,pi*2);c.fill()
    for(let k=0;k<3;k++){
      c.fillStyle=['#a0c2cb','#81a5aa','#608d8a'][k]
      for(let i=0;i<16;i++) c.fillRect(i*36,h-62-46*Math.cos(i*1.5+k)+k*20,37,150)
    }
  })
  function windowFrame(x,z,w,angle=0) {
    const g=group(room,x,2.36,z)
    g.rotation.y=angle
    const pane=mesh(g,plane,new T.MeshBasicMaterial({map:glass}),0,0,0)
    pane.scale.set(w,2.62,1)
    for(let i=-2;i<=2;i++)box(g,ink,.065,2.73,.12,i*w/4,0,.052)
    for(const y of [-1.32,.44,1.32])box(g,ink,w+.08,.07,.12,0,y,.052)
    box(g,oak,w+.38,.12,.45,0,-1.4,.14,.035)
  }
  windowFrame(-3.44,-5.034,5.46)
  windowFrame(-6.88,1.91,5,pi/2)
  // Storage, a small reading nook and an original Bauhaus print.
  box(room,0x356462,4.5,.78,.69,-3.5,.41,-4.49,.065)
  box(room,oak,4.62,.12,.78,-3.5,.84,-4.49,.04)
  for(const x of [-5.15,-4.05,-2.95,-1.85]){
    box(room,0x447674,1.06,.65,.05,x,.42,-4.12,.025)
    ball(room,brass,.07,.045,.052,x,.55,-4.08)
  }
  plant(room,-5.22,.9,-4.48,.76,0xcd6942)
  library(room,-4.35,.9,-4.38,8)
  plant(room,-1.8,.9,-4.52,.45)
  const art=texture(300,380,(c,w,h)=>{
    c.fillStyle='#fff3db';c.fillRect(0,0,w,h)
    for(const [x,y,r,col] of [[150,129,96,'#e56942'],[130,176,73,'#eab442']]){
      c.fillStyle=col;c.beginPath();c.arc(x,y,r,0,pi*2);c.fill()
    }
    c.fillStyle='#285855';c.fillRect(35,185,230,110)
    c.fillStyle='#fbebbe';c.font='bold 21px sans-serif';c.fillText('S U N R O O M',70,258)
    c.fillStyle='#183c42';c.fillRect(35,323,230,4)
  })
  box(room,oak,2.14,2.69,.12,1.1,2.43,-4.99,.04)
  mesh(room,plane,new T.MeshBasicMaterial({map:art}),1.1,2.43,-4.92).scale.set(1.96,2.5,1)
  for(let j=0;j<3;j++){
    const y=1.05+j*.88
    box(room,oak,3.3,.1,.54,4.65,y,-4.77,.035)
    library(room,3.28+j*.46,y+.05,-4.68,j===2?8:6)
    plant(room,j===2?3.35:5.75,y+.05,-4.75,.51,j===1?brass:cream)
  }
  plant(room,6.28,0,-4,1.47,0xc96845)
  plant(room,-6.1,0,4.22,1.25)
  plant(room,-6.1,0,-4.05,1.56,0xe8a748)
  box(room,0x2c665f,.5,1.2,2.96,-6.48,.67,-1.87,.2)
  for(let i=0;i<2;i++){
    box(room,0x41887c,1.14,.47,1.48,-6.01,.36,-2.63+i*1.51,.16)
    box(room,i?brass:cream,.29,.69,.77,-6.08,.89,-2.75+i*1.68,.12).rotation.z=.28
  }
  for(const z of [-3.5,-.26]) box(room,0x356c68,1.45,.83,.33,-6.15,.51,z,.135)
  // Wall clock
  tube(room,ink,.57,.1,-6.8,2.74,-2.23).rotation.z=pi/2
  tube(room,cream,.51,.1,-6.735,2.74,-2.23).rotation.z=pi/2
  box(room,ink,.04,.39,.045,-6.655,2.93,-2.23)
  box(room,ink,.04,.045,.32,-6.655,2.74,-2.08)

  const stations=[], targets=[], mail=[]
  const symbols={}
  for(const [type,text] of Object.entries({idle:'Z z',failed:'!',review:'?',approved:'✓',queued:'···'})){
    symbols[type]=texture(160,100,c=>{
      c.font='bold 74px system-ui,sans-serif'
      c.lineWidth=8;c.textAlign='center';c.lineJoin='round'
      c.strokeStyle='white';c.strokeText(text,80,78)
      c.fillStyle=type==='failed'?'#af4028':'#203b44'
      c.fillText(text,80,78)
    })
  }
  const wordColors={busy:'#0b725a',failed:'#b3422e',review:'#845721',queued:'#325e9b',done:'#27635d',approved:'#306d38'}
  const names=['CEO','Analyst','Designer','Reviewer']
  const skin=[0xf0b88e,0xb97751,0xffce9e,0xbf8059]
  function station(i,x,z,yaw) {
    const base=group(scene,x,0,z)
    const g=group(base)
    g.rotation.y=yaw
    const color=colors[i]
    const mat=tube(g,[0x91c3aa,0x8fb9cd,0xe6a27a,0xc29ec4][i],2.05,.036,0,.028,0)
    mat.scale.x=1.14
    shadow(g,0,.05,0,4.5,3.4)
    const halo=mesh(g,new T.TorusGeometry(2,.048,8,64),new T.MeshBasicMaterial({color:0xfff1a2}),0,.058,0)
    halo.rotation.x=pi/2;halo.scale.x=1.14
    // Writing table and task lamp.
    for(const a of [-1,1]){
      box(g,ink,.11,1.07,.96,a*1.39,.58,.64,.035)
      box(g,0x936240,.14,.12,1.1,a*1.39,.13,.65,.03)
    }
    box(g,0xb07b4a,3.53,.15,1.39,0,1.13,.67,.065)
    box(g,i%2?0xf7daab:0xffe3b4,3.57,.12,1.43,0,1.23,.67,.045)
    box(g,0x56716b,1.62,.03,.91,0,1.31,.54,.014)
    box(g,cream,.95,.065,.34,0,1.36,.32,.03)
    for(let k=0;k<3;k++)box(g,0x81948b,.8,.013,.032,0,1.4,.23+k*.085)
    const screen=group(g,.11,1.76,1.00)
    screen.rotation.x=.1
    box(screen,ink,1.55,.95,.115,0,0,0,.065)
    box(screen,0x415050,.095,.54,.1,0,-.29,.11)
    box(screen,ink,.63,.057,.34,0,-.45,.085,.022)
    const glow=new T.MeshBasicMaterial({color:0x5c6c72})
    ball(screen,glow,.068,.068,.03,0,.065,.077)
    const bars=[]
    for(let j=0;j<4;j++) bars.push(box(screen,glow,.78-j*.084,.062,.018,0,.24-.144*j,-.063))
    tube(g,ink,.24,.066,1.34,1.32,1)
    tube(g,brass,.036,.9,1.34,1.77,1)
    tube(g,color,.12,.33,1.34,2.18,1,.315)
    tube(g,new T.MeshBasicMaterial({color:0xffe6ab}),.29,.025,1.34,2.015,1)
    plant(g,-1.32,1.29,.93,.45,i===2?ink:cream)
    for(let j=0;j<3;j++)box(g,books[(j+i)%6],.43,.057,.5,-1.13,1.33+.06*j,.32,.015).rotation.y=.14*j
    tube(g,cream,.125,.27,1.07,1.43,.31)
    tube(g,0x6b452c,.094,.013,1.07,1.566,.31)
    // Pivoted worker, seated in a high back task chair.
    shadow(g,-1.31,1.296,.92,.55,.47)
    shadow(g,1.34,1.296,1,.75,.75)
    shadow(g,0,.057,-.72,2.18,1.76)
    shadow(g,0,.056,.71,4.2,1.8)
    const seat=group(g,0,0,-.72)
    tube(seat,ink,.36,.12,0,.14,0)
    tube(seat,dark,.115,.65,0,.46,0)
    box(seat,dark,1.13,.24,1.03,0,.78,0,.11)
    box(seat,ink,1.16,1.25,.25,0,1.32,-.46,.12)
    const torso=group(seat,0,.87,.05)
    ball(torso,color,.51,.58,.41,0,.45,0)
    const arms=[],eyes=[]
    for(const side of [-1,1]){
      ball(seat,dark,.185,.17,.36,side*.23,.91,.31)
      tube(seat,dark,.146,.56,side*.23,.62,.58)
      ball(seat,cream,.187,.131,.266,side*.235,.319,.67)
      const arm=group(torso,side*.414,.69,0)
      arms.push(arm)
      ball(arm,color,.158,.19,.334,0,-.123,.228).rotation.x=.59
      ball(arm,color,.147,.141,.31,-side*.07,-.236,.554).rotation.y=-side*.19
      ball(arm,skin[i],.157,.124,.196,-side*.12,-.212,.809)
    }
    const head=group(torso,0,1,0)
    const hair=[0x3c2d29,0x231e27,0xad4b27,0x302333][i]
    ball(head,skin[i],.604,.597,.565,0,.36,0)
    ball(head,hair,.632,.613,.573,0,.47,-.144)
    for(const side of [-1,1]){
      ball(head,skin[i],.136,.15,.112,side*.569,.31,.04)
      const eye=ball(head,0x192128,.056,.091,.044,side*.219,.352,.527)
      eyes.push(eye)
      ball(head,0xf68a69,.088,.048,.031,side*.335,.217,.445)
      ball(head,hair,.137,.034,.046,side*.221,.499,.494)
      if (i===1||i===3){
        mesh(head,new T.TorusGeometry(.186,.023,8,24),ink,side*.226,.344,.576)
        box(head,ink,.22,.034,.35,side*.481,.36,.417).rotation.y=-side*.36
      }
      if(i===2)ball(head,color,.146,.236,.254,side*.655,.367,.036)
    }
    if(i===1||i===3)box(head,ink,.12,.035,.04,0,.368,.576)
    ball(head,skin[i],.084,.072,.07,0,.252,.552)
    mesh(head,new T.TorusGeometry(.093,.016,6,18,2.35),hair,0,.177,.528).rotation.z=3.535
    if(i===0||i===2) {
      ball(head,hair,.51,.218,.325,-.123,.782,.306).rotation.z=.275
      ball(head,hair,.245,.25,.291,.365,.71,.29)
      if(i===0)ball(head,hair,.367,.345,.36,0,1.093,-.252)
      else mesh(head,new T.TorusGeometry(.684,.055,8,32,pi),ink,0,.36,.06)
    }
    if(i===1){
      for(let n=0;n<10;n++) ball(head,hair,.236,.21,.221,.447*Math.sin(n*.628),.804+.06*Math.cos(n*3),.344*Math.cos(n*.628))
    }
    if(i===3){
      ball(head,0xf2ab3b,.66,.396,.65,0,.773,-.063)
      tube(head,0xe38e2c,.675,.158,0,.707,-.055)
      ball(head,cream,.124,.124,.124,0,1.181,-.057)
    }
    // The reviewer lifts a checklist during inspection.
    const clipboard=group(arms[1],-.02,-.052,.76)
    box(clipboard,brass,.458,.6,.048,0,.21,0,.02)
    box(clipboard,cream,.412,.53,.024,0,.21,.03)
    for(let n=0;n<4;n++)box(clipboard,ink,.27,.029,.018,0,.36-.1*n,.05)
    clipboard.rotation.x=.41;clipboard.visible=false
    const badge=new T.Sprite(new T.SpriteMaterial({transparent:true,depthTest:false,depthWrite:false}))
    badge.renderOrder=20
    base.add(badge)
    const symbol=new T.Sprite(new T.SpriteMaterial({map:symbols.idle,transparent:true,depthWrite:false}))
    seat.add(symbol)
    symbol.scale.set(.77,.48,1)
    base.traverse(m=>{
      if(m.isMesh||m.isSprite){
        m.userData.index=i
        targets.push(m)
      }
    })
    stations.push({base,torso,head,eyes,arms,symbol,badge,halo,clipboard,glow,bars,index:i,
      state:'idle',taskId:null,awake:0,since:0})
  }
  station(0,-3,-2.15,1.22)
  station(1,3,-2.15,-.52)
  station(2,-3,2.33,1.26)
  station(3,3,2.33,-.58)

  // Repaint one texture per seat so changing room names cannot grow a GPU cache.
  function label(s) {
    const map=s.badge.material.map||texture(400,112,()=>{})
    const c=map.image.getContext('2d')
    c.clearRect(0,0,400,112)
    c.fillStyle=wordColors[s.state]||'#25383e'
    c.beginPath();c.roundRect(2,2,396,108,50);c.fill()
    c.fillStyle=s.state==='failed'?'#ffbf82':s.state==='busy'?'#aff39d':'#faf5de'
    c.beginPath();c.arc(47,56,13,0,2*Math.PI);c.fill()
    c.fillStyle='#ffffff';c.textAlign='center';c.textBaseline='middle'
    c.font='bold 53px system-ui,sans-serif'
    c.fillText(s.name||names[s.index],222,54,302)
    map.needsUpdate=true
    s.badge.material.map=map
    s.badge.material.needsUpdate=true
  }
  stations.forEach(label)
  function deliver(from,to) {
    const card=group(scene)
    box(card,cream,.55,.39,.044,0,0,0,.022)
    box(card,colors[to],.38,.047,.054,0,.059,0)
    box(card,colors[to],.22,.036,.054,-.08,-.046,0)
    mail.push({card,from:stations[from].base.position,to:stations[to].base.position,time:performance.now()})
  }
  let initialized=false, shownRoom=0
  function update(desks,selected) {
    const room=desks[0]?.roomId||0
    if(room!==shownRoom){
      shownRoom=room
      initialized=false
      for(const m of mail)m.card.removeFromParent()
      mail.length=0
    }
    stations.forEach((s,i)=>{
      const d=desks[i]
      if (!d)return
      s.halo.visible=selected===i
      const name=d.role||names[i]
      if (s.state===d.state && s.taskId===d.taskId && s.name===name) return
      s.name=name
      const next=d.state
      if(initialized && next==='busy' && s.state!=='busy' && d.taskId!=null){
        if(i===1||i===2) {
          if(desks[0]?.taskId===d.taskId && desks[0].state==='done')deliver(0,i)
        }
        if(i===3) for(const j of [1,2]){
          if(desks[j]?.taskId===d.taskId && desks[j].state==='done')deliver(j,3)
        }
      }
      s.since=performance.now()
      s.state=next;s.taskId=d.taskId
      label(s)
      s.glow.color.set(({busy:0x5affb7,failed:0xff4a31,review:0xffb638,queued:0x72aaff,approved:0xb2ed85})[next]||0x657572)
    })
    initialized=!!desks.length
  }
  // Batch fixed scenery by geometry and material to avoid individual draw calls.
  room.updateMatrixWorld()
  const batches=new Map()
  room.traverse(m=>{
    if(!m.isMesh || m.material.transparent)return
    const key=m.geometry.uuid+m.material.uuid
    if(!batches.has(key))batches.set(key,[])
    batches.get(key).push(m)
  })
  for(const objects of batches.values()){
    if(objects.length<2)continue
    const m=objects[0]
    const inst=new T.InstancedMesh(m.geometry,m.material,objects.length)
    objects.forEach((obj,i)=>{inst.setMatrixAt(i,obj.matrixWorld);obj.removeFromParent()})
    inst.castShadow=inst.receiveShadow=true
    room.add(inst)
  }
  batches.clear()

  let width=0,height=0
  function resize(){
    width=canvas.clientWidth; height=canvas.clientHeight
    if(!width || !height)return
    const aspect=width/height
    // At home the room occupies a 19.4 by 13.05 envelope on the focal plane.
    const span=Math.max(13.05,19.4/aspect)
    camera.aspect=aspect
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(span/(2*homeDistance)))
    camera.updateProjectionMatrix()
    renderer.setSize(width,height,false)
  }
  const homeDistance=32
  const home=new V(-.5,.61,.32)
  const homeOrbit=new T.Spherical().setFromVector3(new V(9.7,15.92,24.31).setLength(homeDistance))
  const pathPoint=new T.Spherical()
  let flight=null
  function interrupt(){ flight=null;canvas.dataset.camera='ready' }
  controls.addEventListener('start',interrupt)
  function glide(target,orbit){
    // Clear any inertial delta without moving the start of the next camera path.
    const position=camera.position.clone()
    controls.enableDamping=false
    controls.update()
    controls.enableDamping=true
    camera.position.copy(position)
    canvas.dataset.camera='moving'
    flight={
      time:performance.now(), from:controls.target.clone(), to:target,
      a:new T.Spherical().setFromVector3(position.sub(controls.target)), b:orbit
    }
  }
  function focus(index){
    if(!stations[index])return
    const target=stations[index].base.position.clone()
    target.y=1.64
    // Keep both the keyboard and the near cheek visible in the close-up.
    glide(target,new T.Spherical(15.7,1.105,index%2?.15:.57))
  }
  function reset(){ glide(home,homeOrbit) }
  function moveCamera(now){
    if(flight){
      const {time,from,to,a,b}=flight
      const t=T.MathUtils.clamp((now-time)/900,0,1)
      const u=t*t*t*(t*(t*6-15)+10)
      const lerp=T.MathUtils.lerp
      // Pull back gently when switching desks so the room stays legible in transit.
      const lift=1.45*Math.sin(pi*u)*Math.min(1,from.distanceTo(to)/4)
      pathPoint.set(lerp(a.radius,b.radius,u)+lift,lerp(a.phi,b.phi,u),lerp(a.theta,b.theta,u))
      controls.target.lerpVectors(from,to,u)
      camera.position.setFromSpherical(pathPoint).add(controls.target)
      if(t===1)interrupt()
    }
    controls.update()
    camera.updateMatrixWorld()
  }
  controls.target.copy(home)
  camera.position.setFromSpherical(homeOrbit).add(home)
  resize()
  moveCamera(0)
  canvas.dataset.camera='ready'
  const observer=new ResizeObserver(resize)
  observer.observe(canvas)
  const pointer=new T.Vector2(),caster=new T.Raycaster()
  let start=null
  function pick(e) {
    const r=canvas.getBoundingClientRect()
    pointer.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1)
    caster.setFromCamera(pointer,camera)
    const hits=caster.intersectObjects(targets,false)
    const target=hits.find(h=>h.object.isSprite && h.object.visible)||hits.find(h=>h.object.visible && h.object.parent.visible)
    return target?.object.userData.index
  }
  function press(e){ start=e.isPrimary?[e.clientX,e.clientY]:null }
  function release(e){
    if(!start || !e.isPrimary || Math.hypot(e.clientX-start[0],e.clientY-start[1])>5)return
    start=null
    const index=pick(e)
    if(index!=null)onSelect(index)
  }
  function move(e){
    if(e.pointerType==='mouse')canvas.style.cursor=e.buttons?'grabbing':pick(e)!=null?'pointer':'grab'
  }
  canvas.addEventListener('pointerdown',press)
  canvas.addEventListener('pointerup',release)
  canvas.addEventListener('pointermove',move)
  const sin=Math.sin
  let frame,last=performance.now()
  const offset=new V(), projected=new V()
  function draw(now) {
    frame=requestAnimationFrame(draw)
    if(!width || !height || document.hidden)return
    const dt=Math.min(.4,(now-last)/1000)
    last=now
    moveCamera(now)
    const pixelFactor=2*Math.tan(T.MathUtils.degToRad(camera.fov*.5))/height
    offset.setFromMatrixColumn(camera.matrix,0)
    for(const s of stations) {
      const t=now/1000+s.index*1.81
      const age=(now-s.since)*.001
      const typing=s.state==='busy', waiting=s.state==='review', upset=s.state==='failed'
      const wake=typing||waiting||upset||s.state==='queued'||(s.state==='approved'&&age<2)
      s.awake+=(Number(wake)-s.awake)*(1-Math.exp(-dt*(wake?6:2.35)))
      const awake=s.awake,rest=1-awake
      const inspect=s.index===3&&(typing||waiting)
      const breathe=sin(t*1.95)
      // Lift the shoulders on wake, then let the forearms alternate at the keys.
      const rise=wake ? Math.max(0,1-age*1.65):0
      s.torso.position.y=.87+.022*breathe+.063*sin(pi*rise)
      s.torso.rotation.y=rest*.115*sin(t*.69)+(typing ? .065*sin(t*3.37):0)
      s.torso.rotation.x=.145*rest+.015*awake+(typing ? .036*sin(t*6.65):0)
      s.head.rotation.x=-.245*sin(pi*rise)+.225*rest+awake*(-.063+.081*sin(t*2.11))+(inspect ? .13*sin(t*4.6):0)
      s.head.rotation.z=.19*rest+.047*breathe+(upset ? .16:0)
      s.head.rotation.y=awake*(upset ? .33*sin(t*7):.22*sin(t*2.24))+.055*rest*sin(t)+(s.index%2 ? .19:-.19)
      for(const eye of s.eyes)eye.scale.y=.012+.08*awake*(Math.sin(t*1.67)>.995 ? .13:1)
      for(let j=0;j<2;j++){
        const arm=s.arms[j]
        arm.rotation.x=.26*rest+(typing ? .03+.149*sin(t*14.3+j*pi):0)
        arm.rotation.z=(j?1:-1)*.085
        arm.rotation.y=typing ? .082*sin(t*7.41+j*pi):0
        if(j && inspect)arm.rotation.x=-.31-.048*sin(t*4.6)
        if(j && s.state==='approved' && age<1.5)arm.rotation.x=-.92*sin(age*pi/1.5)
      }
      s.clipboard.visible=inspect
      for(let j=0;j<4;j++)s.bars[j].scale.x=typing ? .44+.28*sin(t*4+j):.34
      const side=s.index%2?1:-1
      const bubble=symbols[s.state]||(!wake?symbols.idle:null)
      s.symbol.visible=!!bubble
      if (bubble) {
        s.symbol.material.map=bubble
        s.symbol.position.set(.12*sin(t*2),3.33+.105*sin(t*2.89),0)
      }
      s.badge.position.copy(offset).multiplyScalar(side*(width<580 ? 2.71:2.09))
      s.badge.position.y=1.82
      projected.copy(s.base.position).add(s.badge.position).applyMatrix4(camera.matrixWorldInverse)
      const pixels=Math.max(54,Math.min(98,width*.106))
      const w=pixelFactor*-projected.z*pixels
      s.badge.scale.set(w,w*.28,1)
      projected.applyMatrix4(camera.projectionMatrix)
      s.badge.visible=Math.abs(projected.x)<1-pixels/width && Math.abs(projected.y)<1-pixels*.28/height
    }
    for(let i=mail.length-1;i>=0;i--){
      const m=mail[i],u=Math.max(0,(now-m.time)/1100)
      if(u>=1) {
        m.card.removeFromParent()
        mail.splice(i,1)
      }else{
        const ease=u*u*(3-2*u)
        m.card.position.lerpVectors(m.from,m.to,ease)
        m.card.position.y=2.15+1.58*sin(pi*u)
        m.card.quaternion.copy(camera.quaternion)
        m.card.rotateZ(.46*sin(u*pi*2))
        m.card.scale.setScalar(1.55*sin(pi*u)**.52)
      }
    }
    renderer.render(scene,camera)
  }
  draw(last)
  function dispose(){
    cancelAnimationFrame(frame)
    observer.disconnect()
    controls.removeEventListener('start',interrupt)
    controls.dispose()
    canvas.removeEventListener('pointerdown',press)
    canvas.removeEventListener('pointerup',release)
    canvas.removeEventListener('pointermove',move)
    canvas.style.cursor=''
    const assets=new Set([...textures,...materials.values(),...shapes.values()])
    scene.traverse(m=>{
      if(m.isInstancedMesh)m.dispose()
      if(m.geometry)assets.add(m.geometry)
      if(m.material)assets.add(m.material)
    })
    for(const a of assets)a.dispose()
    sun.shadow.dispose()
    renderer.dispose()
  }
  return { update, focus, reset, dispose }
}
