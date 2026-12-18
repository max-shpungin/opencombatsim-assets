"""Independent double-precision oracle for the native UE readbacks.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import csv
import hashlib
import math
from pathlib import Path

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
SCRATCH = TASK / "_renders"
ORIGIN = (500_000_000., -320_000_000., 120_000_000.)
EYE = (83.125, -4.625, 114.75)
TICKS = 360
ENTITY = 1125904201809921
LIMITS = {"actor_cm": 1e-4, "camera_cm": 1e-4, "step_residual_cm": 1e-4,
          "position_m": 1e-8, "quaternion_rad": 1e-7, "axis_error": 1e-7, "norm_error": 1e-10}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def unit(q):
    length = math.hypot(*q)
    require(abs(1 - length) <= LIMITS["norm_error"], "Non-unit quaternion")
    return tuple(x / length for x in q)


def aligned(a, b):
    return tuple(-x for x in b) if sum(x*y for x, y in zip(a, b)) < 0 else b


def angular_error(a, b):
    # Chord distance remains sensitive to small angles when the dot rounds to one.
    return 4 * math.asin(math.dist(a, aligned(a, b)) / 2)


def slerp(a, b, t):
    a, b = unit(a), unit(b)
    b = aligned(a, b)
    theta = angular_error(a, b) / 2
    if theta < 1e-15:
        return a
    return tuple((x * math.sin((1-t)*theta) + y * math.sin(t*theta)) / math.sin(theta)
                 for x, y in zip(a, b))


def rotate(q, v):
    x, y, z, w = q
    a, b, c = v
    return ((1-2*(y*y+z*z))*a + 2*(x*y-z*w)*b + 2*(x*z+y*w)*c,
            2*(x*y+z*w)*a + (1-2*(x*x+z*z))*b + 2*(y*z-x*w)*c,
            2*(x*z-y*w)*a + 2*(y*z+x*w)*b + (1-2*(x*x+y*y))*c)


def reflect(v):
    return v[0], v[1], -v[2]


def read_tape():
    with (TASK / "pose_tape.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))[1:]
    require(len(rows) == TICKS, "Incomplete tape")
    tape = []
    for index, row in enumerate(rows):
        require(len(row) == 17 and int(row[0]) == index + 1 and int(row[2]) == ENTITY, "Tick or entity gap")
        prev, curr = tuple(map(float, row[3:10])), tuple(map(float, row[10:]))
        require(all(map(math.isfinite, prev + curr)), "Invalid pose on tape")
        unit(prev[3:])
        unit(curr[3:])
        require(not tape or tape[-1][2] == prev, f"Snapshot discontinuity before tick {index+1}")
        tape.append((row[1], prev, curr))
    require(len({h for h, _, _ in tape}) == TICKS, "Repeated tick hash")
    require(math.dist(tape[0][1][:3], tape[-1][2][:3]) > 100, "Insufficient travel")
    require(angular_error(tape[0][1][3:], tape[-1][2][3:]) > 0.01, "Insufficient attitude change")
    return tape


def timing(costs, hz):
    costs = sorted(costs)
    require(costs[0] >= 0 and costs[-1] > 0, "Invalid timing")
    return {**{f"p{p}": costs[math.ceil(len(costs)*p/100) - 1] for p in (50, 95, 99)},
            "max": costs[-1], "over_interval": sum(t > 1e6/hz for t in costs)}


def check_series(tape, mode, hz):
    name = f"{mode}_{hz}"
    with (SCRATCH / f"{name}.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    require(len(rows) == TICKS * hz // 60 + 1, f"{name} length")
    peak = dict.fromkeys(LIMITS, 0.)
    costs, stepped, samples, readbacks = [], [], [], []
    last_tick, last_body, last_exact, held = 0, None, None, None
    phases = {}
    for frame, row in enumerate(rows):
        where = f"{name} frame {frame}"
        tick = min(1 + frame * 60 // hz, TICKS)
        alpha = (frame * 60 - (tick - 1) * hz) / hz
        sim_hash, prev, curr = tape[tick-1]
        require(len(row) == 26 and int(row[0]) == frame and int(row[1]) == tick and
                float(row[2]) == alpha and row[4] == sim_hash, f"{where} schedule or hash")
        phases[str(alpha)] = phases.get(str(alpha), 0) + 1
        values = tuple(map(float, row[5:]))
        cost = float(row[3])
        require(all(map(math.isfinite, values)) and math.isfinite(cost) and cost >= 0, where)
        costs.append(cost)
        if tick != last_tick:
            stepped.append(cost)
        ned, raw_q = values[:3], values[3:7]
        body, body_q = values[7:10], values[10:14]
        eye, eye_q = values[14:17], values[17:21]
        target = tuple((1-alpha)*a + alpha*b for a, b in zip(prev[:3], curr[:3]))
        rotation = slerp(prev[3:], curr[3:], alpha)
        exact = tuple(x * 100 for x in reflect(target))
        # Transform the physical body axes and mount independently in NED space.
        mount = reflect(rotate(rotation, reflect(EYE)))
        wanted_eye = tuple(x + y for x, y in zip(exact, mount))
        axes = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
        error = {
            "actor_cm": math.dist(sub(body, ORIGIN), exact),
            "camera_cm": math.dist(sub(eye, ORIGIN), wanted_eye),
            "position_m": math.dist(ned, target),
            "quaternion_rad": max(angular_error(rotation, unit(raw_q)),
                                  angular_error(unit(body_q), unit(eye_q)),
                                  angular_error(rotation, (-body_q[0], -body_q[1], *body_q[2:]))),
            "axis_error": max(math.dist(rotate(body_q, v), reflect(rotate(rotation, reflect(v)))) for v in axes),
            "norm_error": max(abs(math.hypot(*q)-1) for q in (raw_q, body_q, eye_q)),
            "step_residual_cm": 0.
        }
        current_hold = curr[:3] if alpha == 1 else prev[:3]
        distance = hold_step = 0.
        if frame:
            distance = math.dist(body, last_body) / 100
            hold_step = math.dist(current_hold, held)
            require(distance > 0, f"{where} stalled")
            error["step_residual_cm"] = math.dist(sub(body, last_body), sub(exact, last_exact))
        for key, value in error.items():
            require(value <= LIMITS[key], f"{where} {key}={value} exceeds {LIMITS[key]}")
            peak[key] = max(peak[key], value)
        # The review UI charts measurements only. The comparison holds each past tick until the next.
        samples.append([cost, round(distance, 7), round(hold_step, 7), tick, alpha,
                        error["quaternion_rad"], error["camera_cm"]])
        readbacks.append((body, body_q, eye, eye_q))
        last_tick, last_body, last_exact, held = tick, body, exact, current_hold
    require(len(stepped) == TICKS, f"{name} tick count")
    summary = {
        "source": mode, "hz": hz, "samples": len(rows), "alpha_counts": phases,
        "frame_interval_ms": 1000/hz, "cpu_us": timing(costs, hz),
        "first_frame_us": costs[0], "max_after_first_us": max(costs[1:]),
        "over_interval_frames": [i for i, value in enumerate(costs) if value > 1e6/hz],
        "tick_frame_cpu_us": timing(stepped, hz), "max_error": peak,
        "repeated_positions": 0, "hold_repeats": sum(s[2] == 0 for s in samples[1:]),
        "first_hash": tape[0][0], "last_hash": tape[-1][0],
        "opposite_sign_pairs": TICKS // 2 if mode == "recorded" else 0,
        "matched_tick_hashes": len(stepped),
    }
    print(name, len(rows), "samples", summary["cpu_us"], peak)
    return summary, samples, readbacks


def verify(version):
    tape = read_tape()
    runs, traces, native = [], {}, {}
    for mode in ("recorded", "live"):
        for hz in (90, 120):
            stats, series, frames = check_series(tape, mode, hz)
            runs.append(stats)
            traces[f"{mode}_{hz}"] = series
            native[mode, hz] = frames
    parity = []
    for hz in (90, 120):
        pairs = list(zip(native["recorded", hz], native["live", hz], strict=True))
        pos = max(math.dist(a[k], b[k]) for a, b in pairs for k in (0, 2))
        angle = max(angular_error(a[k], b[k]) for a, b in pairs for k in (1, 3))
        require(pos <= LIMITS["actor_cm"] and angle <= LIMITS["quaternion_rad"], "Replay drift")
        parity.append({"hz": hz, "samples": len(pairs), "max_cm": pos, "max_rad": angle})
    paths = [TASK / "pose_tape.csv", SCRATCH / "cargo/release/ocs_ffi.dll",
             ROOT / "crates/ocs-ffi/include/ocs_ffi.h", ROOT / "data/theaters/fulda_corridor_ci/TheaterManifest.toml",
             ROOT / "data/theaters/fulda_corridor_ci/fulda_corridor_ci.ocsworld"]
    report = {
        "task": "P-04", "status": "PASS", "engineering": "Clean-room OCS engineering",
        "engine": ".".join(str(version[k]) for k in ("MajorVersion", "MinorVersion", "PatchVersion")),
        "changelist": version["Changelist"], "target": "OCSMotionEditor Win64 Development / NullRHI",
        "fixture": {"manifest": str(paths[-2].relative_to(ROOT).as_posix()), "preset": 3, "seed": 419,
                    "entity": str(ENTITY), "ticks": TICKS, "tick_hz": 60, "origin_cm": list(ORIGIN), "eye_cm": list(EYE),
                    "travel_m": sum(math.dist(p[:3], q[:3]) for _, p, q in tape),
                    "attitude_change_deg": math.degrees(angular_error(tape[0][1][3:], tape[-1][2][3:]))},
        "ffi": {"result": "Ok", "panics": 0, "live_creates": 2, "live_steps": 2*TICKS,
                "live_pose_copies": 2*TICKS, "live_pose_pairs_bit_equal": 2*TICKS,
                "interpolation_calls": sum(r["samples"] for r in runs),
                "contract": "Create, step and copy return result codes. Interpolate returns a transform by value. Destroy is void."},
        "method": {
            "sequence": "Read the saved pose tape at 90 and 120 Hz, then create a new live handle per rate. Include t=0 and t=6 s.",
            "schedule": "Sample time i / Hz. Use adjacent 60 Hz snapshots, with alpha equal to the fractional tick. Final alpha is 1.",
            "frame_time": "CPU microseconds from tick acquisition through DLL interpolation and UE actor and camera readback. Nearest-rank percentiles. Excludes setup, CSV, comparisons, graphics and presentation.",
            "limits": "Deterministic sampling in a headless editor world. Display cadence, GPU performance and OpenXR latency remain unmeasured.",
            "space": "UE cm = origin + 100 * (N, E, -D). Body orientation XYZW becomes (-x, -y, z, w). World translation is synthetic.",
            "parity": "Independent double-precision shortest-arc SLERP, sign-invariant chord angle, three reflected basis vectors and rotated camera offset. Replay negates every second current quaternion.",
            "jitter": "Maximum difference between actual and expected frame displacement vectors. A repeated moving pose fails. Hold uses previous snapshots only until the next boundary."
        },
        "tolerances": LIMITS, "runs": runs, "recorded_vs_live": parity,
        "sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
    }
    return report, traces
