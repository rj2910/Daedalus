import sys,json,random
sys.path.insert(0,"@REPO@/cad/templates")
import build123d as bd
from cad import model
import streamlined as S
@model
def exp():
    rig=S.build()
    for p in rig.parts: bd.export_stl(p,f"@WORK@/stl/{p.label}.stl",tolerance=.15,angular_tolerance=.2)
    L=json.load(open("@REPO@/spec/drafts/humanoid_streamlined.robot.json"))["joints"]
    js=[(j["name"],*j["limits_deg"]) for j in L if j["type"]=="revolute" and not j["name"].startswith(("finger","thumb","ankle_a","ankle_b","ankle_rod","waist_a","waist_b","waist_rod"))]
    R=random.Random(1); sets={"single":[],"random":[],"moderate":[]}
    for n,a,b in js:
        for i in range(25): sets["single"].append({n:a+(b-a)*i/24})
    for i in range(12000): sets["random"].append({n:R.uniform(a,b) for n,a,b in js})
    for i in range(12000): sets["moderate"].append({n:R.uniform(a,b)*.5 for n,a,b in js})
    out={}; bad=0
    for k,v in sets.items():
        out[k]=[]
        for q in v:
            try: out[k].append((q,S.with_linkage(q)))
            except Exception as e: bad+=1
    json.dump({"js":js,"bad":bad,"sets":out},open("@WORK@/poses.json","w"))
    return bd.Box(1,1,1)
if __name__=="__main__": exp()
