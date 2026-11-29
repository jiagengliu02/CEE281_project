"""Plot completed-trip effects from python3 tools/freeway_studies/rq2_paired_check.py."""
import csv
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plot_style import pyplot


DATA = Path(__file__).resolve().parents[2] / "results" / "rq2_paired_check"
MAIN = "#376b80"
TOTAL = "#202d37"
RAMP = "#a96539"


def main():
    plt = pyplot()
    if plt is None:
        return
    plt.rcParams["pdf.fonttype"] = 42
    with (DATA / "pairs.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if int(r["horizon_s"]) == 1800]
    fig, (primary, reference) = plt.subplots(
        1, 2, figsize=(6.5, 2.38), sharey=True, gridspec_kw={"width_ratios": [2.7, 1.15]})
    fig.subplots_adjust(left=0.105, right=0.985, top=0.84, bottom=0.32, wspace=0.13)
    for ax in (primary, reference):
        ax.grid(False)
        ax.grid(axis="y", linewidth=0.4)
        ax.axhline(0, color="#5c6165", linewidth=0.95)
        ax.set_ylim(-190, 190)
        ax.set_yticks([-150, -75, 0, 75, 150])
        ax.tick_params(axis="both", length=2, labelsize=8, pad=2)

    # In each paired draw the ramp change is the distance between these marks.
    draws = sorted((r for r in rows if r["scenario"] == "two_lane"), key=lambda r: int(r["seed"]))
    seeds = [int(r["seed"]) for r in draws]
    main_changes = [float(r["meter_minus_free_main"]) for r in draws]
    total_changes = [float(r["meter_minus_free_delay"]) for r in draws]
    segment = primary.vlines(seeds, main_changes, total_changes, color=RAMP, lw=1.8,
                             label="Added ramp delay", zorder=2)
    main_point = primary.scatter(seeds, main_changes, s=20, facecolor="white",
                                 edgecolor=MAIN, linewidth=1.1, label="Mainline change", zorder=3)
    total_point = primary.scatter(seeds, total_changes, s=20, marker="D", color=TOTAL,
                                  linewidth=0, label="Total change", zorder=4)
    primary.set_title("(a) Two lanes to one", loc="left", fontsize=9.5, weight="bold", pad=5)
    primary.set_xticks(seeds)
    primary.set_xlim(seeds[0] - 0.6, seeds[-1] + 0.6)
    primary.set_xlabel("Driver seed", fontsize=8.5, labelpad=2)
    primary.set_ylabel("Change in delay (veh-min)", fontsize=8.5, labelpad=2)

    for center, scenario in enumerate(("default", "heavy")):
        effects = sorted(float(r["meter_minus_free_delay"]) for r in rows if r["scenario"] == scenario)
        # Separate nearby marks horizontally while preserving each exact effect.
        positions = list(range(len(effects)))
        positions = positions[::2] + positions[1::2]
        x = [center + 0.70 * ((i + 0.5) / len(effects) - 0.5) for i in positions]
        reference.scatter(x, effects, s=20, marker="D", c=TOTAL, edgecolors="white",
                          linewidths=0.4, zorder=3)
    reference.set_title("(b) Three lanes to two", loc="left", fontsize=9.5, weight="bold", pad=5)
    reference.set_xticks([0, 1], labels=["Default", "Heavy"])
    reference.set_xlim(-0.55, 1.55)
    reference.set_xlabel("Demand", fontsize=8.5, labelpad=2)
    reference.tick_params(axis="y", left=False)
    reference.spines["left"].set_visible(False)

    fig.legend(handles=[main_point, segment, total_point], loc="lower center", bbox_to_anchor=(0.53, 0),
               ncol=3, fontsize=8, handlelength=1.0, handletextpad=0.45, columnspacing=1.6)
    for extension in ("png", "pdf"):
        fig.savefig(DATA / f"completed_trip_effects.{extension}", dpi=240, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
