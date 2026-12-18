import json
d=json.load(open('@WORK@/siz/humanoid_streamlined.sizing.json'))
print('invalid poses',[(p['name'],p.get('outside_limits'),p.get('cop_inside'),p.get('com_mm')) for p in d['poses'] if not p.get('valid',True)])
for j in d['joints']:
    if j['joint'] in('waist_a','waist_b'): print(j['joint'],j['required_torque_nm'],j['margin'],j['realistic'],j['note'][-120:])
    if 'wrist' in j['joint'] and 'left' in j['joint']: print(j['joint'],j['required_torque_nm'],'direct',j['margin'],'| with belt at 95%:',round((j['margin'] or 9)*.95*{'pitch':2.5,'yaw':2}.get(j['joint'].split('_')[1],1/.95),2),j['realistic'].get('pose'))
