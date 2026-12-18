import json,sys
r=json.load(open(sys.argv[1]));print(r['mass']);print(r['summary']);print(r['warnings'][:8])
for j in r['joints']:
    if j['joint'].endswith('_right') or j['joint'].startswith(('finger','thumb')): continue
    R=j.get('realistic') or {}
    print('%-20s %-20s req %s  margin %s  %s  %s'%(j['joint'],j['actuator'],j['required_torque_nm'],j['margin'],j['status'],R.get('pose')))
print([(p['name'],p.get('reason')) for p in r['poses'] if not p.get('valid',True)][:20])
