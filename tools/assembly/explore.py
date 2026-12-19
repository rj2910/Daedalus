"""Which way can each part leave the robot? Run from the repo root:
    uv run --no-project --with manifold3d --with numpy python tools/assembly/explore.py
Prints, for six straight directions, FREE or the overlap (mm3) and the distance (mm) where it is worst. Straight and two-part moves only, no turning."""
import sys, math, itertools; sys.path.insert(0,'tools/assembly')
import numpy as np, fit, time
t=time.time(); R=fit.Robot(); print('loaded',len(R.body),'bad',R.bad,round(time.time()-t,1))
D={'+x':(1,0,0),'-x':(-1,0,0),'+y':(0,1,0),'-y':(0,-1,0),'+z':(0,0,1),'-z':(0,0,-1)}
l=lambda *a:[x+'_left' for x in a]
def t_(name,move,there,dist=220,dirs=D):
    a,b=R.join(move),R.join(there); out=[]
    for k,d in dirs.items():
        w,at=R.overlap(a,b,[np.array(d)*dist]); out.append(f'{k}:{w:.0f}@{at:.0f}' if w>20 else f'{k}:FREE')
    print(f'{name:34}',' '.join(out),flush=True)
leg_sh=l('link_shank')
t_('ankle_cross<-foot',l('ankle_cross'),l('foot'))
t_('ankle motor a <- shank',l('actuator_ankle_a'),leg_sh); t_('ankle motor b <- shank',l('actuator_ankle_b'),leg_sh)
t_('shank plate <- shank',l('shank_plate'),leg_sh)
t_('motor a <- shank+plate',l('actuator_ankle_a'),l('link_shank','shank_plate')); t_('motor b <- shank+plate',l('actuator_ankle_b'),l('link_shank','shank_plate'))
t_('crank a',l('ankle_crank_a'),l('link_shank','shank_plate','actuator_ankle_a','actuator_ankle_b')); t_('crank b',l('ankle_crank_b'),l('link_shank','shank_plate','actuator_ankle_a','actuator_ankle_b'))
t_('foot+cross <- shank',l('foot','ankle_cross'),l('link_shank','shank_plate','actuator_ankle_a','actuator_ankle_b')); t_('foot <- shank+cross',l('foot'),l('link_shank','ankle_cross')); t_('cross <- shank',l('ankle_cross'),l('link_shank','shank_plate'))
t_('rod a',l('ankle_rod_a'),l('link_shank','shank_plate','actuator_ankle_a','actuator_ankle_b','ankle_crank_a','ankle_crank_b','foot','ankle_cross')); t_('rod b',l('ankle_rod_b'),l('link_shank','shank_plate','actuator_ankle_a','actuator_ankle_b','ankle_crank_a','ankle_crank_b','foot','ankle_cross'))
t_('knee motor <- thigh',l('actuator_knee'),l('link_thigh','thigh_tube')); t_('knee bearing <- shank',l('bearing_knee'),leg_sh)
t_('shank <- thigh+motor',leg_sh,l('link_thigh','thigh_tube','actuator_knee')); t_('shank <- thigh',leg_sh,l('link_thigh','thigh_tube')); t_('knee motor <- thigh+shank',l('actuator_knee'),l('link_thigh','thigh_tube','link_shank'))
t_('hip yaw motor <- cup',l('actuator_hip_yaw'),l('hip_yaw_cup')); t_('yaw motor <- thigh',l('actuator_hip_yaw'),l('link_thigh')); t_('yaw cup <- roll bracket',l('hip_yaw_cup'),l('hip_roll_bracket')); t_('cup+motor<-roll bracket',l('hip_yaw_cup','actuator_hip_yaw'),l('hip_roll_bracket'))
t_('hip roll motor <- pitch bracket',l('actuator_hip_roll'),l('hip_pitch_bracket')); t_('roll brk <- pitch brk+motor',l('hip_roll_bracket'),l('hip_pitch_bracket','actuator_hip_roll')); t_('roll brk <- pitch brk',l('hip_roll_bracket'),l('hip_pitch_bracket')); t_('roll motor <- both brk',l('actuator_hip_roll'),l('hip_pitch_bracket','hip_roll_bracket')); t_('roll bearing <- roll brk',l('bearing_hip_roll'),l('hip_roll_bracket'))
t_('hip pitch motor <- ring',l('actuator_hip_pitch'),l('hip_pitch_ring')); t_('ring+motor <- pelvis',l('hip_pitch_ring','actuator_hip_pitch'),['pelvis']); t_('pitch brk <- pelvis+motor',l('hip_pitch_bracket'),['pelvis']+l('hip_pitch_ring','actuator_hip_pitch'))
t_('waist yaw motor <- cup',['actuator_waist_yaw'],['waist_yaw_cup']); t_('cup+motor <- pelvis',['waist_yaw_cup','actuator_waist_yaw'],['pelvis']); t_('waist bracket',['waist_bracket'],['pelvis','waist_yaw_cup','actuator_waist_yaw'])
t_('cross <- waist bracket',['waist_cross'],['waist_bracket']); t_('frame <- bracket+cross',['waist_frame'],['waist_bracket','waist_cross']); t_('waist motor a <- frame',['actuator_waist_a'],['waist_frame']); t_('waist motor b <- frame',['actuator_waist_b'],['waist_frame'])
F=['waist_frame','actuator_waist_a','actuator_waist_b']; t_('crank a <- frame',['waist_crank_a'],F); t_('crank b <- frame',['waist_crank_b'],F); G=F+['waist_crank_a','waist_crank_b','waist_bracket','waist_cross']; t_('rod a',['waist_rod_a'],G); t_('rod b',['waist_rod_b'],G); t_('torso <- waist',['torso'],G+['waist_rod_a','waist_rod_b'],400)
import json
for q in json.load(open('tools/assembly/screws.json')):
    if q['under']=='elbow_bracket_left' and q['where']=='motor body': a=q['dir']
ax=np.array(a); up=np.cross([1,0,0],ax); A={'+x':(1,0,0),'-x':(-1,0,0),'+a':ax,'-a':-ax,'+u':up,'-u':-up}
print('arm axes',ax.round(3),up.round(3))
T=lambda n,m,t,d=200: t_(n,m,t,d,A)
t_('sh pitch motor<-ring',l('actuator_shoulder_pitch'),l('shoulder_ring')); t_('ring+motor<-torso',l('shoulder_ring','actuator_shoulder_pitch'),['torso']); t_('motor<-torso+ring',l('actuator_shoulder_pitch'),['torso']+l('shoulder_ring'))
t_('sh roll motor<-bracket',l('actuator_shoulder_roll'),l('shoulder_bracket')); t_('bracket<-torso',l('shoulder_bracket'),['torso']+l('shoulder_ring','actuator_shoulder_pitch'))
T('upper<-bracket',l('link_upper'),l('shoulder_bracket')); T('upper<-bracket+motor',l('link_upper'),l('shoulder_bracket','actuator_shoulder_roll')); T('bearing sr<-upper',l('bearing_shoulder_roll'),l('link_upper'))
T('yaw motor<-cup',l('actuator_shoulder_yaw'),l('shoulder_yaw_cup')); T('cup+motor<-upper',l('shoulder_yaw_cup','actuator_shoulder_yaw'),l('link_upper')); T('elbow brk<-yaw motor',l('elbow_bracket'),l('actuator_shoulder_yaw','shoulder_yaw_cup'))
T('elbow motor<-brk',l('actuator_elbow'),l('elbow_bracket')); T('forearm<-brk',l('link_forearm','forearm_tube'),l('elbow_bracket')); T('forearm<-brk+motor',l('link_forearm','forearm_tube'),l('elbow_bracket','actuator_elbow')); T('bearing el<-forearm',l('bearing_elbow'),l('link_forearm'))
W=l('link_forearm','forearm_tube'); T('wrist roll servo<-forearm',l('actuator_wrist_roll'),W); T('wrist brk<-forearm',l('wrist_bracket'),W+l('actuator_wrist_roll')); T('pitch servo<-brk',l('actuator_wrist_pitch'),l('wrist_bracket')); T('wrist link<-brk',l('wrist_link'),l('wrist_bracket')); T('pitch pin',l('wrist_pitch_pin'),l('wrist_bracket','wrist_link')); T('pitch pulley',l('wrist_pitch_pulley'),l('wrist_bracket','wrist_link')); T('yaw servo<-link',l('actuator_wrist_yaw'),l('wrist_link'))
P=l('palm','hand_mount','hand_mount_front'); T('palm<-mounts',l('palm'),l('hand_mount','hand_mount_front')); T('rear mount<-link',l('hand_mount'),l('wrist_link')); T('front mount<-link',l('hand_mount_front'),l('wrist_link')); T('yaw pin',l('wrist_yaw_pin'),P+l('wrist_link'))
for f in ('finger_index_mcp','finger_middle_mcp','finger_ring_mcp','finger_little_mcp','thumb_rotation','thumb_mcp'): T(f+' servo<-palm',l('actuator_'+f),l('palm'))
t_('neck yaw<-torso',['actuator_neck_yaw'],['torso']); t_('neck brk<-yaw',['neck_bracket'],['torso','actuator_neck_yaw']); t_('neck pitch<-brk',['actuator_neck_pitch'],['neck_bracket']); t_('head<-neck',['head'],['neck_bracket','actuator_neck_pitch','torso'])
for e in ('battery','driver_board','compute','imu'): t_(e+'<-torso',[e],['torso'],400)
# two-move paths for the motors that looked trapped: along the axis first, then sideways
def two(name,move,there,axis,far=200):
    a,b=R.join(move),R.join(there); best=[]
    for s in (1,-1):
        for g in (10,20,30,40,50,60,70,80,100):
            for k,d in D.items():
                d=np.array(d); u=np.array(axis)*s
                if abs(d@u)>.9: continue
                w,at=R.overlap(a,b,[u*g,d*far]); best.append((w,s*g,k))
    best.sort(); print('two moves',name,best[:3],flush=True)
two('knee motor<-thigh',l('actuator_knee'),l('link_thigh','thigh_tube'),(0,1,0)); two('hip roll motor<-pitch brk',l('actuator_hip_roll'),l('hip_pitch_bracket'),(1,0,0)); two('waist a<-frame',['actuator_waist_a'],['waist_frame'],(0,1,0)); two('waist b<-frame(+a)',['actuator_waist_b'],['waist_frame','actuator_waist_a'],(0,1,0))
two('shoulder roll motor',l('actuator_shoulder_roll'),l('shoulder_bracket'),(1,0,0)); two('elbow motor',l('actuator_elbow'),l('elbow_bracket'),tuple(ax))
print('time',round(time.time()-t,1))
