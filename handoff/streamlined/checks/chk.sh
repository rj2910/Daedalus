a=(); for p in squat stride splay legs_in knee_up ankle_corners ankle_corners_b t_pose arms_raised carry elbows_full waist_turn home legs_wide knee_full lean_side waist_full lean_forward lean_back lean_corner lean_corner_b wrists wrists_b wrists_c; do a+=(--pose $p); done
out=$(cad run cad/templates/streamlined.py 2>&1); print -r -- "$out" | grep -E 'parts|rror|assert'
id=$(print -r -- "$out" | sed -n 's/^ *id: //p' | head -1)   # this checkout's document: the id depends on where the file is
cad model interference $id $a 2>&1 | cut -c1-330 | sed 's/daedalus_humanoid_streamlined.//g' | head -40
