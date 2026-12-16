"""Lab 6: check that the specification in spec.md is consistent, and run its scenarios on the stub tools.

    python lab06/scenario_check.py          # prints the report and writes evidence/scenario_check.md

Checks (Prometheus completeness and consistency checks, done by code):
  1. every GOAL step names a goal that exists in the goal hierarchy
  2. every PERCEPT step calls a percept tool and every ACTION step calls an action tool
  3. every tool call matches the tool's parameters and runs on the stubs; an action that returns ok=False is an error
  4. every functionality named in a scenario exists in the functionalities table
  5. the tools in tools_stub.py and the percept/action tables in spec.md list the same tools
  6. safety rule: check_red_flags runs before any booking, and a detected emergency is never booked
     but always followed by alert_nurse
  7. every leaf goal appears in at least one scenario (a warning, not an error)
"""
from __future__ import annotations

import ast
import importlib
import inspect
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tools_stub  # noqa: E402

SPEC = HERE / "spec.md"
STEP_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*(PERCEPT|GOAL|ACTION|OTHER)\s*\|(.+?)\|(.+?)\|(.+?)\|\s*$", re.M)


def section(text: str, number: int) -> str:
    """The text of '## <number>. ...' up to the next '## ' heading."""
    m = re.search(rf"^## {number}\..*?(?=^## |\Z)", text, re.S | re.M)
    return m.group(0) if m else ""


def parse_spec(text: str) -> dict:
    goals = dict(re.findall(r"^\s*- \*\*(G[\d.]+)\*\* (.+)$", text, re.M))
    leaves = [g for g in goals if not any(o.startswith(g + ".") for o in goals) and g != "G0"]
    if "G0" in goals and len(goals) == 1:
        leaves = ["G0"]
    functionalities = {row.split("|")[1].strip() for row in section(text, 3).splitlines()
                       if row.startswith("|") and not row.startswith("|---") and "Functionality" not in row}
    mapped = set(re.findall(r"`(\w+)\(", section(text, 4) + section(text, 5)))
    scenarios = []
    for m in re.finditer(r"^### Scenario (S\d+): (.+?)$(.*?)(?=^### |^## |\Z)", text, re.S | re.M):
        steps = [{"n": int(r[0]), "type": r[1], "step": r[2].strip(), "functionality": r[3].strip(),
                  "ref": r[4].strip().strip("`")} for r in STEP_ROW.findall(m.group(3))]
        scenarios.append({"id": m.group(1), "title": m.group(2).strip(), "steps": steps})
    return {"goals": goals, "leaves": leaves, "functionalities": functionalities,
            "mapped_tools": mapped, "scenarios": scenarios}


def parse_call(ref: str) -> tuple[str, dict]:
    """'book_appointment(day="2027-01-12", ...)' -> ('book_appointment', {'day': '2027-01-12', ...})"""
    node = ast.parse(ref, mode="eval").body
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        raise ValueError("not a tool call")
    return node.func.id, {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords}


def check_scenario(sc: dict, spec: dict) -> tuple[list[str], list[str]]:
    importlib.reload(tools_stub)          # fresh fake data for every scenario
    errors, trace = [], []
    red_flag_seen = emergency = booked = alerted = False
    for i, s in enumerate(sc["steps"], 1):
        where = f"{sc['id']} step {s['n']}"
        if s["n"] != i:
            errors.append(f"{where}: steps are not numbered 1, 2, 3, ...")
        if i == 1 and s["type"] != "PERCEPT":
            errors.append(f"{where}: a scenario must start with the percept that triggers it")
        if s["functionality"] != "none" and s["functionality"] not in spec["functionalities"]:
            errors.append(f"{where}: functionality '{s['functionality']}' is not in the functionalities table")

        if s["type"] == "GOAL":
            if s["ref"] not in spec["goals"]:
                errors.append(f"{where}: goal {s['ref']} is not in the goal hierarchy")
            trace.append(f"{where} GOAL {s['ref']} {spec['goals'].get(s['ref'], '?')}")
        elif s["type"] in ("PERCEPT", "ACTION"):
            try:
                name, kwargs = parse_call(s["ref"])
            except (SyntaxError, ValueError) as e:
                errors.append(f"{where}: Ref is not a tool call ({e})")
                continue
            fn = tools_stub.TOOLS.get(name)
            if fn is None:
                errors.append(f"{where}: tool {name} does not exist in tools_stub.py")
                continue
            if fn.kind != s["type"].lower():
                errors.append(f"{where}: {name} is a {fn.kind} tool but the step is an {s['type']}")
            try:
                inspect.signature(fn).bind(**kwargs)
            except TypeError as e:
                errors.append(f"{where}: {name}() called with the wrong arguments ({e})")
                continue
            result = fn(**kwargs)
            trace.append(f"{where} {s['type']} {name} -> {result}")
            if fn.kind == "action" and result.get("ok") is False:
                errors.append(f"{where}: action {name} failed: {result.get('error')}")
            if name == "check_red_flags":
                red_flag_seen = True
                emergency = emergency or result["emergency"]
            if name == "book_appointment":
                booked = True
                if not red_flag_seen:
                    errors.append(f"{where}: booking before check_red_flags (safety rule)")
            if name == "alert_nurse":
                alerted = True
        else:
            trace.append(f"{where} OTHER {s['step']}")
    if emergency and booked:
        errors.append(f"{sc['id']}: an emergency was detected but the scenario still books (safety rule)")
    if emergency and not alerted:
        errors.append(f"{sc['id']}: an emergency was detected but no alert_nurse action (safety rule)")
    return errors, trace


def main() -> None:
    spec = parse_spec(SPEC.read_text())
    errors, warnings, lines = [], [], []

    stub_tools = set(tools_stub.TOOLS)
    for t in sorted(stub_tools - spec["mapped_tools"]):
        errors.append(f"tool {t} is in tools_stub.py but not in the percept/action tables")
    for t in sorted(spec["mapped_tools"] - stub_tools):
        errors.append(f"tool {t} is in the percept/action tables but not in tools_stub.py")

    covered = set()
    for sc in spec["scenarios"]:
        sc_errors, trace = check_scenario(sc, spec)
        errors += sc_errors
        covered |= {s["ref"] for s in sc["steps"] if s["type"] == "GOAL"}
        lines.append(f"### {sc['id']}: {sc['title']} ({'OK' if not sc_errors else f'{len(sc_errors)} error(s)'})\n")
        lines += [f"    {t}" for t in trace] + [""]
    for g in spec["leaves"]:
        if g not in covered:
            warnings.append(f"leaf goal {g} ({spec['goals'][g]}) is not used in any scenario")

    summary = (f"{len(spec['goals'])} goals ({len(spec['leaves'])} leaves), {len(spec['functionalities'])} "
               f"functionalities, {len(stub_tools)} tools, {len(spec['scenarios'])} scenarios, "
               f"{sum(len(s['steps']) for s in spec['scenarios'])} steps")
    report = (f"# Lab 6: Scenario check\n\nRun {datetime.now():%Y-%m-%d %H:%M}. {summary}.\n\n"
              f"**Result: {'PASS' if not errors else 'FAIL'}** ({len(errors)} errors, {len(warnings)} warnings)\n\n"
              + ("## Errors\n" + "\n".join(f"- {e}" for e in errors) + "\n\n" if errors else "")
              + ("## Warnings\n" + "\n".join(f"- {w}" for w in warnings) + "\n\n" if warnings else "")
              + "## Scenario traces (stub tools)\n\n" + "\n".join(lines))
    (HERE / "evidence").mkdir(exist_ok=True)
    (HERE / "evidence" / "scenario_check.md").write_text(report)
    print(report)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
