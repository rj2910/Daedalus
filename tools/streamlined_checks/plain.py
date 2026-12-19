"""PLAIN=1: the robot without screw holes, for pieces whose holes the mesher cannot handle (tight screws fill them anyway)."""
import os
import streamlined as S
if os.environ.get("PLAIN"):
    S.streamlined_bolts.drill = S.streamlined_bolts.attach = lambda *a, **k: None
    S.streamlined_bolts.housing = lambda *a, **k: {}
