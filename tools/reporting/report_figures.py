"""Two drawn figures of the final report: the project timeline and the overview of the two environments.

Run from the project root:
    python3 tools/reporting/report_figures.py

Writes results/figures/figA_timeline.png and figB_overview.png. Nothing is simulated;
the geometry is read from the two default configs.
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from plot_style import GRID, MUTED, TEXT, pyplot  # noqa: E402

FIGURES = ROOT / 'results' / 'figures'
BLUE, GREEN, ORANGE, RED, GREY = '#2a78d6', '#1baf7a', '#eb6834', '#c8372d', '#9a9893'

# (label, start, end, colour, planned)
PACKAGES = [
    ('Vehicle model (IDM) and freeway simulator', date(2026, 10, 12), date(2026, 10, 26), BLUE, False),
    ('Verification suite and detectors', date(2026, 10, 19), date(2026, 10, 28), BLUE, False),
    ('Observation, forecast, basic TMC loop', date(2026, 10, 26), date(2026, 11, 9), BLUE, False),
    ('Intersection prototype (pathway B)', date(2026, 11, 7), date(2026, 11, 16), GREEN, False),
    ('Second behaviour models: Newell, LMRS', date(2026, 11, 21), date(2026, 11, 22), BLUE, False),
    ('ALINEA, exhaustive service, spillback guard', date(2026, 11, 21), date(2026, 11, 22), GREEN, False),
    ('Off-ramp scenario and the five research questions', date(2026, 11, 22), date(2026, 11, 23), ORANGE, False),
    ('Video audit, component exchange, defence preparation', date(2026, 11, 23), date(2026, 12, 2), GREY, True),
]
MILESTONES = [
    (date(2026, 10, 14), 'Review 1\nproposal'),
    (date(2026, 10, 28), 'Review 2\nverified simulator'),
    (date(2026, 11, 9), 'Pathway B\nconfirmed'),
    (date(2026, 11, 16), 'Review 3\nloop + prototype'),
    (date(2026, 12, 2), 'Final\nreview'),
]


def draw_timeline(plt):
    import matplotlib.dates as mdates
    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    n = len(PACKAGES)
    for i, (label, start, end, colour, planned) in enumerate(PACKAGES):
        y = n - 1 - i
        ax.barh(y, (end - start).days + 0.9, left=mdates.date2num(start), height=0.56, color=colour,
                alpha=0.35 if planned else 0.9, hatch='///' if planned else None, edgecolor='white', lw=0.6)
        ax.text(mdates.date2num(start) - 0.6, y, label, ha='right', va='center', fontsize=8.5, color=TEXT,
                bbox={'fc': 'white', 'ec': 'none', 'pad': 1.5})
    for k, (day, label) in enumerate(MILESTONES):
        x = mdates.date2num(day)
        top = n - 0.25 + (0.95 if k == 2 else 0)
        ax.plot([x, x], [-0.6, top], color=MUTED, lw=0.8, ls='--', zorder=0)
        ax.plot([x], [top], marker='D', color=TEXT, ms=6, clip_on=False)
        ax.text(x, top + 0.3, label, ha='center', va='bottom', fontsize=8, color=TEXT)
    ax.set_ylim(-0.6, n + 2.2)
    ax.set_xlim(mdates.date2num(date(2026, 9, 2)), mdates.date2num(date(2026, 12, 6)))
    ax.set_yticks([])
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    ticks = [t for t in ax.get_xticks() if t >= mdates.date2num(date(2026, 10, 5))]
    ax.set_xticks(ticks)
    ax.spines['left'].set_visible(False)
    ax.grid(axis='y', visible=False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=BLUE, alpha=0.9), plt.Rectangle((0, 0), 1, 1, color=GREEN, alpha=0.9),
               plt.Rectangle((0, 0), 1, 1, color=ORANGE, alpha=0.9),
               plt.Rectangle((0, 0), 1, 1, facecolor=GREY, alpha=0.35, hatch='///', edgecolor='white')]
    ax.legend(handles, ['freeway', 'intersection', 'both', 'still to do (team)'], loc='lower left', ncol=4, fontsize=8,
              bbox_to_anchor=(0.0, -0.22))
    ax.set_title('Project timeline: work packages (bars, dates from the repository history) and course reviews (diamonds)',
                 loc='left', color=TEXT)
    fig.tight_layout()
    fig.savefig(FIGURES / 'figA_timeline.png')
    plt.close(fig)


def box(ax, x, y, w, h, title, lines, colour):
    from matplotlib.patches import FancyBboxPatch
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.01,rounding_size=0.02', fc='white', ec=colour, lw=1.4))
    ax.text(x + w / 2, y + h - 0.045, title, ha='center', va='top', fontsize=9, color=TEXT, weight='bold')
    ax.text(x + w / 2, y + h - 0.115, lines, ha='center', va='top', fontsize=7.6, color=MUTED, linespacing=1.35)


def draw_overview(plt):
    from matplotlib.patches import Polygon, Rectangle
    freeway = json.loads((ROOT / 'freeway/configs/default.json').read_text(encoding='utf-8'))
    fig = plt.figure(figsize=(11.5, 8.2))
    grid = fig.add_gridspec(2, 2, height_ratios=[1.05, 0.62], width_ratios=[1.45, 1], hspace=0.2, wspace=0.08)

    # (a) freeway
    ax = fig.add_subplot(grid[0, 0])
    length, lanes = freeway['road_length_m'], freeway['lanes']
    merge = freeway['merge_position_m']
    for lane in range(lanes + 1):
        ax.plot([0, length], [lane, lane], color=MUTED, lw=1.0 if lane in (0, lanes) else 0.6,
                ls='-' if lane in (0, lanes) else (0, (6, 6)))
    taper, start, end = freeway['taper_start_m'], freeway['closure_start_m'], freeway['closure_end_m']
    ax.add_patch(Polygon([(taper, lanes), (start, lanes - 1), (end, lanes - 1), (end, lanes), (taper, lanes)],
                         closed=True, fc=ORANGE, alpha=0.35, ec=ORANGE, hatch='///', lw=0.8))
    ax.text((start + end) / 2, lanes - 0.5, 'work zone\nleft lane closed', ha='center', va='center', fontsize=8, color=TEXT)
    ax.annotate('taper from 500 m;\nlane usable to 558 m', xy=(558, lanes - 0.4), xytext=(455, lanes + 0.75), fontsize=7.6,
                color=TEXT, ha='center', arrowprops={'arrowstyle': '-', 'color': MUTED, 'lw': 0.7})
    ax.plot([merge - 200, merge], [-1.25, 0], color=MUTED, lw=1.0)
    ax.plot([merge - 200 + 22, merge + 22], [-1.25, 0], color=MUTED, lw=1.0)
    ax.text(merge - 150, -1.42, '200 m on-ramp, metered', fontsize=8, color=TEXT, ha='center', va='top')
    ax.plot([merge - 28], [-0.32], marker='s', ms=7, color=RED)
    ax.text(merge + 6, -0.5, 'ramp meter', fontsize=7.6, color=RED, va='center')
    for x in freeway['detectors_m']:
        ax.plot([x, x], [0, lanes], color=BLUE, lw=1.6, alpha=0.85)
        above = x < merge
        ax.text(x, lanes + 0.12 if above else -0.14, f'loops\n{x} m', ha='center', va='bottom' if above else 'top',
                fontsize=7.4, color=BLUE)
    for x, label in ((0, 'entry\ncounter'), (length, 'exit\ncounter')):
        ax.plot([x, x], [0, lanes], color=GREEN, lw=2.2)
        ax.text(x, lanes + 0.12, label, ha='center', va='bottom', fontsize=7.4, color=GREEN)
    for lane in range(lanes):
        ax.annotate('', xy=(150, lane + 0.5), xytext=(60, lane + 0.5), arrowprops={'arrowstyle': '->', 'color': MUTED, 'lw': 0.9})
    ax.text(105, lanes - 0.5 + 0.28, 'left', fontsize=7, color=MUTED, ha='center')
    ax.set_xlim(-40, length + 40)
    ax.set_ylim(-2.1, lanes + 1.5)
    ax.set_yticks([])
    ax.set_xlabel('Position along the freeway (m)')
    ax.spines['left'].set_visible(False)
    ax.grid(False)
    ax.set_title('(a) Freeway: 1 km, three lanes, work zone and metered on-ramp (RQ1 to RQ3)', loc='left', color=TEXT)

    # (b) intersection
    ax = fig.add_subplot(grid[0, 1])
    half, reach = 10, 300
    road = '#efeeea'
    ax.add_patch(Rectangle((-reach - half, -half), 2 * (reach + half), 2 * half, fc=road, ec='none'))
    ax.add_patch(Rectangle((-half, -reach - half), 2 * half, 2 * (reach + half), fc=road, ec='none'))
    ax.add_patch(Rectangle((half, -half), reach, 2 * half, fc=ORANGE, alpha=0.3, ec='none'))
    ax.add_patch(Rectangle((-half, -half), 2 * half, 2 * half, fc='white', ec=MUTED, lw=0.8))
    marks = ((0, GREEN, 'stop line'), (100, BLUE, 'advance loop, 100 m'), (290, RED, 'entrance loop, 290 m'))
    for dist, colour, _ in marks:
        d = half + dist
        ax.plot([d, d], [-half, half], color=colour, lw=2.2)
        ax.plot([-d, -d], [-half, half], color=colour, lw=2.2)
        ax.plot([-half, half], [d, d], color=colour, lw=2.2)
        ax.plot([-half, half], [-d, -d], color=colour, lw=2.2)
    ax.annotate('', xy=(half + 40, 0), xytext=(half + 250, 0), arrowprops={'arrowstyle': '->', 'color': TEXT, 'lw': 1.1})
    ax.text(half + 150, 34, 'east approach = off-ramp\n300 m storage, about 41 vehicles', ha='center', va='bottom',
            fontsize=7.8, color=TEXT)
    ax.text(half + 150, -34, 'diversion surge\n300 to 900 or 1,100 veh/h', ha='center', va='top', fontsize=7.8, color=ORANGE)
    ax.text(0, reach + half + 14, 'north 500 veh/h', ha='center', va='bottom', fontsize=7.6, color=MUTED)
    ax.text(0, -reach - half - 14, 'south 500 veh/h', ha='center', va='top', fontsize=7.6, color=MUTED)
    ax.text(-half - 150, 34, 'west 200 veh/h', ha='center', va='bottom', fontsize=7.6, color=MUTED)
    for i, (_, colour, label) in enumerate(marks):
        ax.plot([-320, -292], [-205 - 38 * i] * 2, color=colour, lw=2.4)
        ax.text(-282, -205 - 38 * i, label, va='center', fontsize=7.6, color=TEXT)
    ax.set_xlim(-345, 345)
    ax.set_ylim(-345, 345)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_title('(b) Intersection and the off-ramp scenario (RQ4, RQ5)', loc='left', color=TEXT)

    # (c) shared loop
    ax = fig.add_subplot(grid[1, :])
    ax.axis('off')
    ax.set_xlim(-0.012, 1.012)
    ax.set_ylim(0, 1)
    steps = [('Observe', 'loop counts and speeds\nevery 30 s / 5 s\nobservations.csv', BLUE),
             ('Estimate', 'cumulative counts:\nentries minus exits\nestimates.csv', BLUE),
             ('Predict', '30 s arrivals: smoothing\nvs moving average\nforecasts.csv', BLUE),
             ('Decide', 'ramp meter or signal rule\nwith a logged reason\ncontrol_log.csv', GREEN),
             ('Act', 'bounds, minimum green,\nfallback to fixed plan\nphases.csv', GREEN),
             ('Evaluate', 'delay, queues, spillback\nagainst withheld truth\nmetrics.json', ORANGE)]
    width, gap, y, h = 0.13, 0.0376, 0.27, 0.5
    for i, (title, lines, colour) in enumerate(steps):
        x = 0.006 + i * (width + gap)
        box(ax, x, y, width, h, title, lines, colour)
        if i:
            ax.annotate('', xy=(x - 0.003, y + h / 2), xytext=(x - gap + 0.003, y + h / 2),
                        arrowprops={'arrowstyle': '->', 'color': MUTED, 'lw': 1.2})
    ax.text(0.006, 0.93, '(c) One loop and one set of file formats for both environments; simulator truth reaches only the last box',
            fontsize=9.5, color=TEXT, va='top')
    ax.text(0.5, 0.07, 'vehicle states (traces.csv) are written by the simulator and read only by the evaluation and the audits',
            fontsize=7.8, color=MUTED, ha='center')
    fig.savefig(FIGURES / 'figB_overview.png', bbox_inches='tight')
    plt.close(fig)


def main():
    plt = pyplot()
    if plt is None:
        return
    FIGURES.mkdir(parents=True, exist_ok=True)
    draw_timeline(plt)
    draw_overview(plt)
    print(f'Wrote {FIGURES}/figA_timeline.png and figB_overview.png')


if __name__ == '__main__':
    main()
