"""Compare the existing freeway forecast meter and free entry on matched driver draws.

Run from the project root: python3 tools/freeway_studies/rq2_paired_check.py --workers 6
Add --arrivals poisson for exponential-headway arrivals (written to rq2_paired_check_poisson/);
each seed then sets both the arrival stream and the driver draw, shared by both policies.
All scheduled arrivals occur before t=600 s. Both policies keep running with
zero new demand until the shared t=1,800 s endpoint. No controller is refitted.
"""
import argparse
from collections import deque
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean, median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from freeway.model import FreewaySimulation

SCENARIOS = {"default": "default.json", "two_lane": "two_lane.json", "heavy": "heavy_demand.json"}
SEEDS = tuple(range(11, 21))
CUTOFF = 600
FINAL = 1800
OUT = ROOT / "results/rq2_paired_check"
OUTPUTS = {"uniform": OUT, "poisson": ROOT / "results/rq2_paired_check_poisson"}


class CohortStudy(FreewaySimulation):
    """Reuse the normal dynamics and controller; retain cohort diagnostics only."""

    def __init__(self, config, mode):
        super().__init__(config, mode)
        self.traces = deque(maxlen=0)
        self.requests_by_time = []
        self.endpoints = {}
        self.ramp_vehicle_seconds = 0.0
        self.cleared_by = None

    def generate_arrivals(self, t):
        before = self.arrivals.copy()
        super().generate_arrivals(t)
        for origin, count in self.arrivals.items():
            added = count - before[origin]
            if added:
                self.requests_by_time.append((t, origin, added))

    def apply_updates(self, updates, t):
        # At this point a released vehicle has already entered the mainline;
        # the ramp queue includes physically admitted ramp cars and external requests.
        self.ramp_vehicle_seconds += len(self.queues["ramp"]) * self.dt
        super().apply_updates(updates, t)

    def snapshot(self, t):
        t = round(t)
        if t >= CUTOFF and self.cleared_by is None and self.exits == sum(self.arrivals.values()):
            self.cleared_by = t
        if t not in (CUTOFF, FINAL):
            return
        ramp_delay = self.ramp_vehicle_seconds - self.ramp.distance / self.ramp.speed
        total_delay = self.total_time - self.free_time - self.ramp.distance / self.ramp.speed
        self.endpoints[t] = {
            "exits": self.exits,
            "main_requested": self.arrivals["main"],
            "ramp_requested": self.arrivals["ramp"],
            "road_residual": len(self.vehicles),
            "main_boundary": self.main_waiting(),
            "ramp_residual": len(self.queues["ramp"]),
            "delay_veh_min": total_delay / 60,
            "ramp_delay_veh_min": ramp_delay / 60,
            "main_delay_veh_min": (total_delay - ramp_delay) / 60,
            "system_veh_s": self.total_time,
        }

    def result(self):
        short, final = self.endpoints[CUTOFF], self.endpoints[FINAL]
        for key in ("main_requested", "ramp_requested"):
            assert short[key] == final[key]
        assert self.requests_by_time[-1][0] < CUTOFF
        assert final["main_requested"] + final["ramp_requested"] == self.exits
        assert final["road_residual"] + final["main_boundary"] + final["ramp_residual"] == 0
        assert self.cleared_by is not None
        for row in (short, final):
            assert (row["exits"] + row["road_residual"] + row["main_boundary"] + row["ramp_residual"]
                    == row["main_requested"] + row["ramp_requested"])
        identity = json.dumps([self.requests_by_time, self.drivers], sort_keys=True)
        cohort = hashlib.sha256(identity.encode()).hexdigest()
        return self.endpoints, cohort, self.cleared_by


def run_pair(job):
    scenario, seed, arrivals = job
    config = json.loads((ROOT / "freeway/configs" / SCENARIOS[scenario]).read_text())
    assert config["duration_s"] == CUTOFF
    config["driver_distribution"]["seed"] = seed
    config["arrival_process"] = arrivals
    config["demand"].append({"start_s": CUTOFF, "main_vph": 0, "ramp_vph": 0})
    config["duration_s"] = FINAL
    baseline, cohort, clear_base = CohortStudy(config, "closure").run()
    forecast, other_cohort, clear_forecast = CohortStudy(config, "adaptive").run()
    assert cohort == other_cohort
    # Once all travelers have completed, the same cohort has covered the same
    # distances, so time in system and total delay have identical paired effects.
    v, u = forecast[FINAL], baseline[FINAL]
    assert abs((v["system_veh_s"] - u["system_veh_s"])/60
               - (v["delay_veh_min"] - u["delay_veh_min"])) < 1e-6
    rows = []
    for horizon in (CUTOFF, FINAL):
        u, v = baseline[horizon], forecast[horizon]
        rows.append({"scenario": scenario, "seed": seed, "arrival_process": arrivals, "horizon_s": horizon, "cohort_sha256": cohort,
                     "main_requests": u["main_requested"], "ramp_requests": u["ramp_requested"],
                     "unmetered_exits": u["exits"], "metered_exits": v["exits"],
                     "unmetered_delay": u["delay_veh_min"], "metered_delay": v["delay_veh_min"],
                     "meter_minus_free_delay": v["delay_veh_min"] - u["delay_veh_min"],
                     "meter_minus_free_main": v["main_delay_veh_min"] - u["main_delay_veh_min"],
                     "meter_minus_free_ramp": v["ramp_delay_veh_min"] - u["ramp_delay_veh_min"],
                     "unmetered_clear_by_s": clear_base, "metered_clear_by_s": clear_forecast})
    return rows


def write_csv(out, name, rows):
    with (out / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--arrivals", choices=tuple(OUTPUTS), default="uniform")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    out = OUTPUTS[args.arrivals]
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    jobs = [(scenario, seed, args.arrivals) for scenario in SCENARIOS for seed in SEEDS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for pair in pool.map(run_pair, jobs):
            rows.extend(pair)
            print(pair[-1]["scenario"], pair[-1]["seed"],
                  round(pair[-1]["meter_minus_free_delay"], 2), flush=True)
    write_csv(out, "pairs.csv", rows)
    report = []
    for scenario in SCENARIOS:
        for horizon in (CUTOFF, FINAL):
            group = [r for r in rows if r["scenario"] == scenario and r["horizon_s"] == horizon]
            effects = [r["meter_minus_free_delay"] for r in group]
            baseline = mean(r["unmetered_delay"] for r in group)
            report.append({"scenario": scenario, "arrival_process": args.arrivals, "horizon_s": horizon,
                           "seed_pairs": len(group), "pairs_saving_delay": sum(e < 0 for e in effects),
                           "mean_unmetered_delay": baseline,
                           "mean_metered_delay": mean(r["metered_delay"] for r in group),
                           "mean_difference": mean(effects), "median_difference": median(effects),
                           "min_difference": min(effects), "max_difference": max(effects),
                           "relative_difference_pct": 100 * mean(effects) / baseline,
                           "mean_main_difference": mean(r["meter_minus_free_main"] for r in group),
                           "mean_ramp_difference": mean(r["meter_minus_free_ramp"] for r in group),
                           "mean_unmetered_exits": mean(r["unmetered_exits"] for r in group),
                           "mean_metered_exits": mean(r["metered_exits"] for r in group)})
    write_csv(out, "summary.csv", report)


if __name__ == "__main__":
    main()
