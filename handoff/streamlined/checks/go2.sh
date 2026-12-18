S=@WORK@
cad run cad/templates/streamlined.py --spec | tail -2
uv run engine/sizing/size.py spec/drafts/humanoid_streamlined.robot.json --overrides engine/sizing/examples/humanoid_streamlined.overrides.json --pose-set engine/sizing/poses/humanoid_streamlined.realistic.json --max-poses ${MP:-100000} --out $S/siz >/dev/null; python3 $S/sum.py $S/siz/humanoid_streamlined.sizing.json; python3 $S/rep.py
