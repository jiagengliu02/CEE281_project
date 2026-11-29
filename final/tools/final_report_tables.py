"""Regenerate the numerical results tables for the final LaTeX report."""
import argparse
import csv
from pathlib import Path
from statistics import mean, median


RESULTS = Path(__file__).resolve().parents[1] / "results"


def read_rows(relative_path):
    with (RESULTS / relative_path).open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def merge_table():
    positions = read_rows("lane_change_comparison/merge_positions.csv")
    flows = read_rows("lane_change_comparison/modes.csv")
    newell_events = read_rows("freeway_newell/closure/lane_changes.csv")
    newell_flows = read_rows("model_comparison/modes.csv")
    designs = [
        ("IDM", "LMRS, earlier anticipation", "lmrs"),
        ("IDM", "LMRS, shorter anticipation", "lmrs_late"),
        ("IDM", "MOBIL-style", "mobil"),
        ("Newell", "MOBIL-style", "newell"),
    ]
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrr@{}}",
             r"\toprule",
             r"Following rule & Lane-changing rule & Merge (m) & Flow (veh/h) \\",
             r"\midrule"]
    for follow, change, code in designs:
        if code == "newell":
            locations = [float(row["position_m"]) for row in newell_events
                         if row["reason"] == "closure_merge"]
            candidates = [row for row in newell_flows if row["model"] == code]
        else:
            locations = [float(row["position_m"]) for row in positions if row["lane_change"] == code]
            candidates = [row for row in flows if row["lane_change"] == code]
        row, = [r for r in candidates if r["mode"] == "closure" and r["scenario"] == "default"]
        flow = int(row["peak_discharge_900m_vph"])
        lines.append(f"{follow} & {change} & {median(locations):.0f} & {flow:,}" + r" \\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular*}", ""])


def pathway_table():
    data = [r for r in read_rows("intersection_study/summary.csv") if r["block"] == "stress"]
    metrics = [
        ("person_delay_s", 3600, 1), ("throughput_during_evaluation", 1, 0),
        ("maximum_boundary_queue", 1, 0), ("unfinished_vehicles", 1, 0),
        ("ped_wait_target_violations", 1, 1),
    ]
    cells = {}
    seeds = {r["seed"] for r in data}
    for case in ("balanced", "direction_shift", "heavy", "missing", "delayed"):
        for scheme in ("C", "S"):
            for policy in ("fixed", "responsive"):
                runs = [r for r in data if (r["case"], r["scheme"], r["policy"]) == (case, scheme, policy)]
                if len(runs) != 5 or {r["seed"] for r in runs} != seeds:
                    raise ValueError(f"Incomplete matched seeds for {case}, {scheme}, {policy}")
                cells[case, scheme, policy] = {
                    r["seed"]: tuple(float(r[field]) / scale for field, scale, _ in metrics)
                    for r in runs
                }
    # Missing and delayed inputs can share a printed row only if every matched
    # seed produced exactly the same results under both information defects.
    for scheme in ("C", "S"):
        for policy in ("fixed", "responsive"):
            if cells["missing", scheme, policy] != cells["delayed", scheme, policy]:
                raise ValueError("Missing-input and delayed-input outcomes differ. Print separate rows.")
    lines = [r"\setlength{\tabcolsep}{2pt}",
             r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrrrrr@{}}",
             r"\toprule",
             r"Test & Plan & \shortstack[r]{Delay\\(person-h)} & Exits & Peak & Residual & \shortstack[r]{Long\\waits} \\",
             r"\midrule"]
    cases = [("balanced", "Balanced"), ("direction_shift", "Shift"),
             ("missing", "Fault / lag"), ("heavy", "Heavy")]
    for case, label in cases:
        for scheme in ("C", "S"):
            pairs = []
            for i, (_, _, precision) in enumerate(metrics):
                values = [mean(row[i] for row in cells[case, scheme, policy].values())
                          for policy in ("fixed", "responsive")]
                pairs.append("/".join(f"{value:.{precision}f}" for value in values))
            lines.append(" & ".join([label if scheme == "C" else "", scheme, *pairs]) + r" \\")
        if case != "heavy":
            lines.append(r"\addlinespace[2pt]")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular*}", ""])


def sensitivity_table():
    data = [row for row in read_rows("intersection_study/paired_effects.csv")
            if (row["vehicle_multiplier"], row["pedestrian_vph"], row["right_share"],
                row["diagonal_share"], row["pattern"], row["contrast"])
            == ("1.0", "1200", "0.3", "0.35", "dispersed", "S-C fixed")]
    settings = [
        ("sensitivity", "base", "Reference settings"),
        ("sensitivity", "half_dt", "Integration step, 0.2 to 0.1~s"),
        ("sensitivity", "short_left_gap", "Opposing-traffic gap, 6 to 4~s"),
        ("sensitivity", "short_ped_gap", "Pedestrian gap, 1.5 to 0.75~s"),
        ("sensitivity", "slow_walk", "Walking speed 0.9--1.2~m/s and longer clearance"),
        ("cycle_sensitivity", "base", "Separately selected fixed plans"),
    ]
    lines = [r"\begin{tabularx}{\linewidth}{@{}Xrr@{}}", r"\toprule",
             r"Model or timing choice & Mean & Seed range \\", r"\midrule"]
    for block, case, label in settings:
        row, = [r for r in data if (r["block"], r["case"]) == (block, case)]
        effects = [float(row[f"seed_{seed}"]) for seed in (281, 391, 503, 617, 733)]
        lines.append(f"{label} & {mean(effects):.1f} & {min(effects):.1f} to {max(effects):.1f}" + r" \\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabularx}", ""])


def drain_table():
    data = read_rows("intersection_study/clearance_pairs.csv")
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}rrrrr@{}}", r"\toprule",
             r"Vehicles/h & Drain (min) & Residual C & Residual S & $\Delta_{S-C}$ (s/person) \\",
             r"\midrule"]
    for load in (1260, 1890):
        for duration in (600, 3600):
            group = [r for r in data if (int(r["vehicle_vph"]), int(r["drain_s"])) == (load, duration)]
            seeds = sorted(int(r["seed"]) for r in group)
            if seeds != [281, 391, 503, 617, 733]:
                raise ValueError(f"Incomplete matched clearance records for {load} veh/h, {duration} s")
            residual_c = mean(int(r["unfinished_C"]) for r in group)
            residual_s = mean(int(r["unfinished_S"]) for r in group)
            effect = mean(float(r["difference_s_person"]) for r in group)
            lines.append(f"{load:,} & {duration // 60} & {residual_c:.0f} & {residual_s:.0f} & {effect:.1f}" + r" \\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular*}", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RESULTS / "final_report_tables")
    output = parser.parse_args().output
    tables = {"merge_discharge.tex": merge_table(), "pathway_tests.tex": pathway_table(),
              "sensitivity.tex": sensitivity_table(), "drain.tex": drain_table()}
    output.mkdir(parents=True, exist_ok=True)
    for name, body in tables.items():
        (output / name).write_text(body, encoding="utf-8")
