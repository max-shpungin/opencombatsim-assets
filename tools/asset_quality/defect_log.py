# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Append and summarize evidence from aircraft reviews. Never issues acceptance."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

SCHEMA = json.loads(Path(__file__).with_name("defect.schema.json").read_text(encoding="utf-8"))
CLOSED = {"verified", "dismissed"}
# Retain exact family labels for recurrence. Use broad topics only to
# discover related cockpit and exterior tests across histories.
TOPICS = {
    "construction": {"construction", "attachment-fit", "reference-shape", "opening-depth"},
    "coverage": {"coverage", "evidence-coverage"},
    "texture": {"texture", "surface-continuity", "surface-shading", "marking-legibility", "repeated-wear"},
    "motion": {"motion", "lod-transition", "animation-clearance"},
}


def topic(family):
    label = family.lower().replace("_", "-")
    return next((k for k, v in TOPICS.items() if label in v), label)


def validate(row):
    if not isinstance(row, dict):
        raise ValueError("Expected a JSON object")
    fields = SCHEMA["properties"]
    missing = set(SCHEMA["required"]) - row.keys()
    extra = row.keys() - fields.keys()
    if missing or extra:
        raise ValueError(f"Missing {sorted(missing)}, unknown {sorted(extra)}")
    for name, v in row.items():
        spec = fields[name]
        if spec.get("type") == "array":
            if (not isinstance(v, list) or not v or
                    not all(isinstance(s, str) and s.strip() for s in v) or len(set(v)) != len(v)):
                raise ValueError(f"{name} requires unique non-empty evidence strings")
        elif (not isinstance(v, str) or not v.strip() or
              ("enum" in spec and v not in spec["enum"]) or
              ("const" in spec and v != spec["const"]) or
              ("pattern" in spec and not re.search(spec["pattern"], v))):
            raise ValueError(f"Invalid {name}")
    for name in ("task", "case_id", "family"):
        if row[name].strip() != row[name]:
            raise ValueError(f"Unexpected spaces in {name}")
    if row["state"] == "verified" and row["check_outcome"] != "passed":
        raise ValueError("Verification requires a passed retest")


def histories(events):
    groups = defaultdict(list)
    for row in events:
        validate(row)
        key = (row["task"], row["case_id"])
        case = groups[key]
        if row in case:
            raise ValueError(f"Duplicate event for {key}")
        if case:
            for field in ("family", "first_detector"):
                if row[field] != case[0][field]:
                    raise ValueError(f"{key} changed {field}")
            prior = case[-1]["state"]
            if prior in CLOSED and row["state"] != "reopened":
                raise ValueError(f"{key} is closed, use reopened for a regression")
            if prior not in CLOSED and row["state"] == "reopened":
                raise ValueError(f"{key} is already active")
        elif row["state"] == "reopened":
            raise ValueError(f"{key} has no earlier closure")
        case.append(row)
    return groups


def decode(line):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError(f"Repeated key {k}")
            result[k] = v
        return result
    return json.loads(line, object_pairs_hook=unique)


def read_log(path):
    result = []
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    if lines[-1] == "":
        lines.pop()
    for i, line in enumerate(lines, 1):
        try:
            row = decode(line)
            validate(row)
        except ValueError as err:
            raise ValueError(f"{path} line {i} {err}") from err
        result.append(row)
    if not result or len({r['task'] for r in result}) != 1:
        raise ValueError(f"{path} must contain events for exactly one task")
    histories(result)
    return result


def summarize(events):
    groups = histories(events)
    families = defaultdict(list)
    signals = []
    for (task, key), rows in groups.items():
        last = rows[-1]
        if last["state"] not in {"dismissed", "unverified"} and last["check_outcome"] != "false_positive":
            families[rows[0]["family"]].append((task, key))
        for event in rows:
            outcome = event["check_outcome"]
            if outcome in ("missed", "missing", "false_positive") or event["state"] == "reopened":
                signals.append({k: event[k] for k in (
                    "task", "case_id", "family", "build", "check", "check_outcome",
                    "escape_reason", "retest", "skill_version", "state")})
    repeats = {name: sorted(keys) for name, keys in families.items() if len(keys) > 1}
    topics = defaultdict(lambda: defaultdict(list))
    for name, cases in families.items():
        for task, key in cases:
            topics[topic(name)][task].append(key)
    latest = [rows[-1] for rows in groups.values()]
    return dict(events=len(events), cases=len(groups), states=dict(Counter(e["state"] for e in latest)),
                first_detectors=dict(Counter(e["first_detector"].lower().replace(" ", "-") for e in latest)),
                shared_topics={k: dict(v) for k, v in topics.items() if len(v) > 1},
                recurring_families=repeats, signals=signals,
                active=[dict(task=e["task"], case_id=e["case_id"], state=e["state"])
                        for e in latest if e["state"] not in CLOSED])


def brief(events):
    # Keep verified cases in the regression set. An old false alarm is a
    # negative control for the detector, never a prompt to change an asset.
    groups = histories(events)
    repeats = summarize(events)["recurring_families"]
    result = []
    for rows in groups.values():
        r = rows[-1]
        action = "retest"
        if r["check_outcome"] == "false_positive" or r["state"] == "dismissed":
            action = "check detector against control"
        elif r["state"] == "verified":
            action = "guard against regression"
        elif r["state"] == "unverified":
            action = "obtain evidence"
        recurring = (r["task"], r["case_id"]) in repeats.get(r["family"], ())
        result.append(dict(action=action, recurring=recurring, topic=topic(r["family"]),
                           original_finding=rows[0]["finding"], original_evidence=rows[0]["evidence"],
                           first_detector=r["first_detector"], escape_reason=rows[0]["escape_reason"],
                           **{k: r[k] for k in ("task", "case_id", "family", "area", "build",
                              "state", "check", "retest", "evidence", "skill_version")}))
    return sorted(result, key=lambda r: (r["state"] in CLOSED, not r["recurring"], r["family"], r["case_id"]))


def append(path, additions, history):
    # One supervisor writes each task. The exclusive sibling prevents two
    # concurrent writers from validating the same prior event as current.
    lock = path.with_name(path.name + ".lock")
    lock.open("xb").close()
    try:
        old = read_log(path) if path.exists() else []
        updated = old + additions
        if not additions or len({e["task"] for e in updated}) != 1:
            raise ValueError("Append requires one task")
        baseline = summarize(history + old)
        current = summarize(history + updated)
        new_signals = [s for s in current["signals"] if s not in baseline["signals"]]
        new_repeats = [k for k, v in current["recurring_families"].items()
                       if v != baseline["recurring_families"].get(k)]
        payload = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n"
                          for r in additions).encode("utf-8")
        if old and not path.read_bytes().endswith(b"\n"):
            payload = b"\n" + payload
        with path.open("ab") as out:
            out.write(payload)
        return dict(appended=len(additions), new_signals=new_signals,
                    new_repeats=new_repeats, states=current["states"])
    finally:
        lock.unlink()


def collect(paths):
    data = []
    seen = set()
    for path in paths:
        rows = read_log(path)
        task = rows[0]["task"]
        if task in seen:
            raise ValueError(f"Two log paths for {task}")
        seen.add(task)
        data.extend(rows)
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="cmd", required=True)
    for name in ("check", "maintenance", "brief"):
        sub = subs.add_parser(name)
        sub.add_argument("logs", type=Path, nargs="+")
    sub = subs.add_parser("append")
    sub.add_argument("log", type=Path)
    sub.add_argument("--event", required=True, help="UTF-8 object or array of events. Use - for stdin.")
    sub.add_argument("--history", type=Path, nargs="*", default=[])
    args = parser.parse_args(argv)
    try:
        if args.cmd == "append":
            raw = sys.stdin.buffer.read().decode("utf-8-sig") if args.event == "-" else Path(args.event).read_text(encoding="utf-8-sig")
            event = decode(raw)
            rows = event if isinstance(event, list) else [event]
            for row in rows:
                validate(row)
            other = collect(args.history)
            if not rows or rows[0]["task"] in {r["task"] for r in other}:
                raise ValueError("Provide at least one event and only other tasks in --history")
            result = append(args.log, rows, other)
        else:
            events = collect(args.logs)
            if args.cmd == "check":
                result = dict(valid=True, events=len(events), cases=len(histories(events)))
            elif args.cmd == "maintenance":
                result = summarize(events)
            else:
                result = brief(events)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
