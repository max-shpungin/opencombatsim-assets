"""Independent checks for the editor observations and original render files.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import hashlib
import math
import re

from PIL import Image

GEAR, LEVER, THUMB, BRAKE = "gear_handle", "flap_lever", "flap_thumb_switch", "speed_brake_switch"
STOPS = {GEAR: 2, LEVER: 3, THUMB: 3, BRAKE: 3}


def check(ok, description):
    if not ok:
        raise ValueError(description)


def verify_state(state, scene):
    values = state["switches"]
    check(state["gear_down"] == values[GEAR], "Handle and shared gear gauge disagree")
    rgb = [.012, .72, .13] if state["gear_down"] else [0, 0, 0]
    check(state["emissive_rgb"] == [rgb]*3, "Lens material readback disagrees with gauge")
    for key, count in STOPS.items():
        check(values[key] in range(count), f"Bad detent {key}")
        actual = state["poses"][key]
        base = scene["parts"][scene["bindings"][key]["node"]]
        x, y, z = base["local_cm"]
        shift = values[key]-1 if key == THUMB else 0
        location = [x, y-.42*shift, z-.122*shift]
        check(math.dist(location, actual["local_cm"]) < .00001, f"{key} local pivot drift")
        turn = {GEAR: [-42, 0], LEVER: [40, 0, -40], THUMB: [0]*3, BRAKE: [6, 0, -6]}[key][values[key]]
        angles = [0, 0, turn] if key == BRAKE else [turn, 0, 0]
        check(math.dist(angles, actual["rpy_deg"]) < .0001, f"{key} incorrect articulation")
    pivot = state["poses"][GEAR]["world_cm"]
    hub = state["hub_cm"]
    offset = scene["parts"]["gear_warning_lamp"]["local_cm"]
    check(abs(math.dist(pivot, hub)-math.dist([0, 0, 0], offset)) < .0001, "Child radius changed")


def verify(data, folder):
    scene = data["scene"]
    parts, controls = scene["parts"], scene["bindings"]
    check(len(parts) == 22 and len(controls) == 12, "Incomplete P-02 import")
    check(len(scene["textures"]) == 7 and len(scene["material_maps"]) == 3, "PBR map count")
    check(data["entity"].isdecimal() and int(data["entity"]) > 0 and data["seat"] == 0, "Missing pilot")
    check(re.fullmatch("[0-9a-f]{16}", data["setup_hash"]), "Setup step failed")
    check(len(data["events"]) == 12 and data["events"][0]["control"] is None, "Missing miss or click")
    seen = Counter()
    last = None
    for tick, row in enumerate(data["events"], 2):
        key, ray = row["control"], row["ray"]
        before, after = row["before"], row["applied"]
        check(ray["tick_before"] == tick and re.fullmatch("[0-9a-f]{16}", row["step_hash"]), "Step gap")
        check(last is None or last == before, "State discontinuity")
        check(before == row["queued"], "Command affected visuals before Rust step")
        verify_state(before, scene)
        verify_state(after, scene)
        last = after
        if not key:
            check("hit" not in ray and not ray["callbacks"] and ray["requested"] == -1 and
                  not ray["sent"] and before == after, "Miss had an effect")
            continue
        mesh = parts[controls[key]["node"]]
        check(ray["hit"] == mesh["component"] and ray["face"] >= 0, "Wrong triangle target")
        check(ray["callbacks"] == 1 and ray["sent"] == key, "Delegate did not submit exactly once")
        request = (before["switches"][key]+1) % STOPS[key]
        check(ray["requested"] == request and after["switches"] == {**before["switches"], key: request},
              f"{key}: requested detent did not arrive in one step")
        check(before["poses"][key] != after["poses"][key], f"{key}: no movement")
        check((math.dist(before["hub_cm"], after["hub_cm"]) > 3) == (key == GEAR), "Gear child motion")
        seen[key] += 1
    check(seen == STOPS and last == data["events"][0]["before"], "Incomplete cycle")
    frames = data["frames"]
    check(len(frames) == sum(STOPS.values())+len(STOPS), "Missing renders")
    for event in data["events"][1:]:
        key = event["control"]
        hashes = set()
        for offset, phase in enumerate(("before", "applied")):
            tick = event["ray"]["tick_before"] + offset
            name = f"{key}_{tick}"
            frame = frames[name]
            check(frame["tick"] == tick and event[phase]["switches"][key] == frame["value"], "Wrong frame tick")
            check(frame["eye_cm"] == event["start_cm"], "Pick and camera origins differ")
            path = folder / frame["file"]
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            check(frame["sha256"] == digest, f"{path.name}: changed capture")
            hashes.add(digest)
            with Image.open(path) as image:
                check(image.size == (960, 800) and image.format == "JPEG", "Invalid capture")
                check(max(b-a for a, b in image.getextrema()[:3]) > 50, "Blank capture")
        check(len(hashes) == 2, f"{key}: duplicate captures")
    data["summary"] = dict(clicks=seen.total(), misses=1, premature_changes=0, latency_steps=1,
                           meshes=len(parts), slots=sum(len(p["slots"]) for p in parts.values()),
                           controls=len(controls), fields=sum(len(c["user_data"]) for c in controls.values()),
                           sound_profiles=sum("ocs_sound_profile" in c["user_data"] for c in controls.values()),
                           max_pivot_error_cm=max(p["pivot_error_cm"] for p in parts.values()))
    print("PASS", data["summary"])
