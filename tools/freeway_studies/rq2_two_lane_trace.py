"""Audit the two-to-one peak and completed-trip delay on matched driver draws.

Run from the project root with python3 tools/freeway_studies/rq2_two_lane_trace.py --workers 4.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json

from rq2_paired_check import CohortStudy, CUTOFF, FINAL, ROOT, SCENARIOS, SEEDS


class TwoLanePeak(CohortStudy):
    def __init__(self, config, mode):
        super().__init__(config, mode)
        self.peak_start, self.peak_end = (d["start_s"] for d in config["demand"][1:3])
        self.peak_max_slow = 0

    def snapshot(self, t):
        super().snapshot(t)
        if self.peak_start <= t < self.peak_end:
            self.peak_max_slow = max(self.peak_max_slow, self.slow_vehicles())

    def result(self):
        endpoints, cohort, _ = super().result()
        crossings = sum(row["count"] for row in self.observations
                        if row["position_m"] == 900 and row["interval_start_s"] >= self.peak_start
                        and row["interval_end_s"] <= self.peak_end)
        releases = sum(row["executed_action"] == "release" for row in self.control_log
                       if self.peak_start <= row["apply_time_s"] < self.peak_end)
        return cohort, {
            "peak_detector_count": crossings,
            "peak_ramp_releases": releases,
            "peak_max_slow_1s": self.peak_max_slow,
            "exits_by_600s": endpoints[CUTOFF]["exits"],
            "completed_delay_veh_min": endpoints[FINAL]["delay_veh_min"],
            "completed_road_delay_veh_min": endpoints[FINAL]["main_delay_veh_min"],
            "completed_ramp_delay_veh_min": endpoints[FINAL]["ramp_delay_veh_min"],
        }


def run_pair(seed):
    config = json.loads((ROOT / "freeway" / "configs" / SCENARIOS["two_lane"]).read_text())
    config["driver_distribution"]["seed"] = seed
    assert config["duration_s"] == CUTOFF
    config["demand"].append({"start_s": CUTOFF, "main_vph": 0, "ramp_vph": 0})
    config["duration_s"] = FINAL
    original_cohort, free = TwoLanePeak(config, "closure").run()
    metered_cohort, meter = TwoLanePeak(config, "adaptive").run()
    assert original_cohort == metered_cohort
    return {"seed": seed, "cohort_sha256": original_cohort,
            **{f"free_{k}": v for k, v in free.items()}, **{f"meter_{k}": v for k, v in meter.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pairs = list(pool.map(run_pair, SEEDS))
    directory = ROOT / "results" / "rq2_two_lane_trace"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "peak.csv").open("w", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=pairs[0])
        out.writeheader()
        out.writerows(pairs)


if __name__ == "__main__":
    main()
