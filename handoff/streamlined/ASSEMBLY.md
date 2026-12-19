# Assembly guide: state on 18 Dec 2026

Branch `wave6/assembly-guide`, cut from `claude/streamlined-strength-pages-256158` at 60fb797 (46.4 kg design). The owner wants end-to-end
assembly instructions with pictures and a video, for customers.

**The robot cannot be put together as it is drawn.** `tools/assembly/explore.py` moves every part out of the built robot and measures
what it hits. Sliding in straight lines and two-part moves were tried, no turning.

| What | Where | Why it does not go in | Fix |
|---|---|---|---|
| 8 motors | hip roll, knee, shoulder roll, elbow | trapped between the mounting ring and the bearing strap, which are one piece | strap becomes its own part, screwed on after the motor |
| 8 forks | same joints | the bearing pin is solid with the strap, so the fork cannot pass it | loose pin, put in from outside through the bearing |
| 3 universal joints | both ankles, waist | the cross has solid pins in closed holes | cross with four separate pins |
| 1 motor | second waist lean motor | the first motor is in its way | open one side of the waist frame, or a screwed-on ring |
| 12 finger servos | both palms | the pockets are closed all round | palm in two halves, or a lid |
| battery, two boards | torso | the torso is closed; ledges block the bottom | a back panel (also needed to change the battery) |
| wrist roll and pitch servos, wrist bracket, head | | small overlaps of 40 to 340 mm3, probably shaft stubs and screws drawn solid | look at each |

These go in as drawn: hip pitch motors and rings, hip yaw motor and cup, ankle motors (before the cross), cranks, rods, shin plate, waist
yaw motor and cup, first waist motor, shoulder pitch motors and rings, shoulder yaw motor and cup, hand mounts, neck yaw servo, all bearings.

`tools/assembly/screws.py` writes all 580 screws the CAD has holes for (size, position, direction, what they join). Not in it: servo screws
(M2), rod ends, foot, electronics, covers.

Not designed at all yet, so no guide can show them: finger drive, cables and connectors, cover fixings, servo splines, belt tensioners.

Next: change the CAD for the table above, repeat clashes, sizing (the knee has no margin to spare) and the strength of the new straps and
pins, then make the guide: ordered steps, a picture each, one video, on the website's Build page. Pictures are computer drawings until a
robot is built; say so on the page.
