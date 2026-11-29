"""Compare longer clearance and independent-seed diagonal demand experiments."""
import gzip
import json
from collections import defaultdict
from statistics import mean

from intersection_results import BLUE, GOLD, OUT, TEAL, chart_save, dump_csv, plt


def scored(name):
    with gzip.open(OUT/'runs'/(name+'.json.gz'),'rt') as f:
        return json.load(f)['run']


def compare(left,right):
    assert (left['arrivals'],left['ped_arrivals']) == (right['arrivals'],right['ped_arrivals'])
    s,c=left['metrics'],right['metrics']
    n=s['evaluation_vehicles']+s['evaluation_pedestrians']
    return {'difference_s_person':(s['person_time_s']-c['person_time_s'])/n,
            'vehicle_part_s_person':(s['vehicle_travel_s']-c['vehicle_travel_s'])/n,
            'pedestrian_part_s_person':(s['pedestrian_travel_s']-c['pedestrian_travel_s'])/n,
            'unfinished_S':s['unfinished_vehicles']+s['unfinished_pedestrians'],
            'unfinished_C':c['unfinished_vehicles']+c['unfinished_pedestrians']}


def trip_effects(scramble, concurrent):
    """Compare completed trips for the same individual and corner pair."""
    effects = defaultdict(list)
    assert scramble['metrics']['all_completed'] and concurrent['metrics']['all_completed']
    for mode in ('vehicle', 'pedestrian'):
        field = mode + '_trips'
        travelers = [{t['id']: t for t in run[field] if t['evaluation']}
                     for run in (scramble, concurrent)]
        s_trips, c_trips = travelers
        assert s_trips.keys() == c_trips.keys()
        for person_id, s_trip in s_trips.items():
            c_trip = c_trips[person_id]
            group = 'driver'
            if mode == 'pedestrian':
                origin, destination = s_trip['origin'], s_trip['destination']
                assert (origin, destination) == (c_trip['origin'], c_trip['destination'])
                opposite = origin[0] != destination[0] and origin[1] != destination[1]
                group = 'opposite_corner_pedestrian' if opposite else 'adjacent_corner_pedestrian'
            effects[group].append(s_trip['travel_s'] - c_trip['travel_s'])
    return {f's_minus_c_s_per_{group}_trip': mean(times) for group, times in effects.items()}


def plot_diagonal_balance(rows):
    by_share = defaultdict(list)
    for row in rows:
        by_share[row['diagonal_share']].append(row)
    shares = sorted(by_share)
    positions = list(range(len(shares)))
    fig, (net, parts) = plt.subplots(1, 2, figsize=(7.05, 2.85), sharey=True,
                                     layout='constrained')
    for x, share in enumerate(shares):
        pairs = sorted(by_share[share], key=lambda row: row['seed'])
        changes = [row['difference_s_person'] for row in pairs]
        offsets = [(i - (len(pairs) - 1) / 2) * 0.075 for i in range(len(pairs))]
        net.scatter([x + d for d in offsets], changes, s=20, facecolor='white',
                    edgecolor=BLUE, zorder=3, label='Seed pair' if x == 0 else None)
        net.plot(x, mean(changes), marker='_', ms=17, mew=2.1, color='#162e3a',
                 zorder=4, label='Mean' if x == 0 else None)

    for field, offset, color, label in [('vehicle_part_s_person', -.15, GOLD, 'Drivers'),
                                         ('pedestrian_part_s_person', .15, TEAL, 'Pedestrians')]:
        heights = [mean(row[field] for row in by_share[share]) for share in shares]
        parts.bar([x + offset for x in positions], heights, width=.27, color=color, label=label)

    for ax, title in [(net, 'Paired travel time difference'), (parts, 'Mean contribution by mode')]:
        ax.set_title(title, loc='left', fontsize=10.5, weight='bold')
        ax.axhline(0, color='#526373', lw=1)
        ax.set(xticks=positions, xticklabels=[f'{s:.0%}' for s in shares],
               xlim=(-.45, len(shares)-.55), ylim=(-14, 17.5), yticks=[-12, -6, 0, 6, 12])
        ax.spines[['top', 'right', 'left']].set_visible(False)
        ax.grid(axis='y', color='#dadfe2', lw=.5)
        ax.set_axisbelow(True)
        ax.tick_params(axis='y', length=0)
        ax.tick_params(labelsize=9)
        ax.legend(loc='upper left', frameon=False, ncol=2, fontsize=8.6,
                  handlelength=1.5, handletextpad=.4, columnspacing=1, borderaxespad=0)
    net.set_ylabel('Scramble minus concurrent\n(seconds per traveler)', fontsize=9)
    fig.supxlabel('Share of pedestrians traveling to the opposite corner', fontsize=9.5)
    chart_save(fig, 'rq3_diagonal_balance')


def main():
    rows=[]
    for v in (1.,1.5):
        for seed in [281,391,503,617,733]:
            prefix=f'rq3_{v}_600_0.2_'
            ext=[scored('drain_'+prefix+k+'_'+str(seed)) for k in 'SC']
            base=[scored(prefix+k+'_'+str(seed)) for k in 'SC']
            for a,b in zip(base,ext):
                assert (a['arrivals'],a['ped_arrivals']) == (b['arrivals'],b['ped_arrivals'])
            for duration,(left,right) in [(600,base),(3600,ext)]:
                rows.append(dict(vehicle_vph=int(v*1260),seed=seed,drain_s=duration,**compare(left,right)))
    dump_csv('clearance_pairs.csv',rows)
    rows=[]
    for ratio in [.20,.35,.50,.65]:
        for seed in [1103,1217,1301,1423,1553]:
            s,c=[scored(f'diagonal_{ratio}_{k}_{seed}') for k in 'SC']
            rows.append(dict(diagonal_share=ratio,seed=seed,**compare(s,c),**trip_effects(s,c)))
    dump_csv('diagonal_pairs.csv',rows)
    plot_diagonal_balance(rows)


if __name__=='__main__':
    main()
