"""Write reproducible English appendix tables from the paired result files."""
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import mean

OUT=Path(__file__).resolve().parents[2]/'results/intersection_study'


def read(name):
    with (OUT/name).open() as f:
        return list(csv.DictReader(f))


def select(rows,**keys):
    return [r for r in rows if all(str(r[k])==str(value) for k,value in keys.items())]


def table(headers, rows):
    lines=['| '+' | '.join(headers)+' |','|'+'|'.join('---' for _ in headers)+'|']
    lines+=['| '+' | '.join(map(str,row))+' |' for row in rows]
    return '\n'.join(lines)+'\n'


def fmt(row,key):
    return f'{float(row[key]):.1f}'


def pulse_scramble_table():
    """Count realized WALK starts and vehicle green over each scored arrival window."""
    protocol = json.loads((OUT / 'protocol.json').read_text())
    start = protocol['warmup_s']
    end = start + protocol['evaluation_s']
    expected = {(seed, offset) for seed in protocol['evaluation_seeds'] for offset in (0, 40, 80)}
    cases = select(read('summary.csv'), block='rq4', scheme='S', pattern='pulse',
                   vehicle_multiplier=1.0, pedestrian_vph=600, right_share=0.2, diagonal_share=0.35)
    rows = []
    for policy in ('fixed', 'responsive'):
        runs = select(cases, policy=policy)
        observed = {(int(row['seed']), float(row['signal_offset_s'])) for row in runs}
        if observed != expected or len(runs) != len(expected):
            raise ValueError(f'Incomplete or duplicated pulse scramble cases for {policy}')
        walk_counts = []
        green_shares = []
        for row in runs:
            with gzip.open(OUT / 'runs' / f"{row['name']}.json.gz", 'rt') as file:
                phases = json.load(file)['run']['phases']
            covered_until = start
            walk_starts = 0
            green_seconds = 0.0
            for phase in phases:
                left = max(start, phase['start_s'])
                right = min(end, phase['end_s'])
                if right <= left:
                    continue
                if not math.isclose(left, covered_until, rel_tol=0, abs_tol=1e-7):
                    raise ValueError(f"Gap or overlap in phase record for {row['name']}")
                covered_until = right
                if phase['stage'] == 'PED_WALK' and phase['start_s'] >= start:
                    walk_starts += 1
                if phase['stage'] in ('NS_GREEN', 'EW_GREEN'):
                    green_seconds += right - left
            if not math.isclose(covered_until, end, rel_tol=0, abs_tol=1e-7):
                raise ValueError(f"Phase record ends early for {row['name']}")
            walk_counts.append(walk_starts)
            green_shares.append(green_seconds / (end - start))
        rows.append([policy.capitalize(), f'{mean(walk_counts):.1f}', f'{mean(green_shares):.1%}'])
    return table(['Scramble timing', 'WALK starts per 30 min', 'Vehicle green share'], rows)


def build():
    groups=read('group_metrics.csv');pairs=read('paired_effects.csv')
    sections=[]
    coverage=select(groups,block='rq3',right_share=0.2,diagonal_share=0.35)
    rows=[]
    for r in coverage:
        rows.append([int(float(r['vehicle_multiplier'])*1260),r['pedestrian_vph'],r['scheme'],fmt(r,'mean_vehicle_delay_s'),fmt(r,'mean_pedestrian_delay_s'),fmt(r,'p95_pedestrian_wait_s'),fmt(r,'unfinished_vehicles')])
    sections.append('## Vehicle and pedestrian service by demand\n\nThe common-cycle fixed plans use 20% right turns and 35% diagonal demand. Rows report means across five seeds. Vehicle and pedestrian delay are accrued seconds per evaluation traveler of that mode. P95 is the mean of five within-run pedestrian waiting percentiles. Residual is the number of evaluation vehicles still present after the 600 s drain.\n\n'+table(['Vehicles/h','Peds/h','Plan','Vehicle delay (s)','Ped. delay (s)','Ped. P95 (s)','Residual (veh)'],rows))

    rows=[]
    for v in [.5,1.,1.5]:
        for ratio in [0.,.35,.6]:
            g=select(pairs,block='mechanism',vehicle_multiplier=v,diagonal_share=ratio)
            row=[int(1260*v),g[0]['pedestrian_vph'],f'{ratio:.0%}']
            for k in ['E-C','S-E','S-C fixed']:
                q=select(g,contrast=k)[0]
                row.append(fmt(q,'mean_s_person'))
            rows.append(row)
    sections.append('## What changes when diagonal crossings open\n\nAll entries are paired differences in accrued seconds per person. Each row averages five seeds. The 630 veh/h cases use 20% right turns, while the other two cases use 30%. The intermediate plan E uses the scramble timing with perimeter crossings. Both components depend on this choice of intermediate plan.\n\n'+table(['Vehicles/h','Peds/h','Diagonal share','E minus C','S minus E','S minus C'],rows)+'\n![Changes in accrued time for the same five seed pairs. Error bars span the smallest to largest seed difference.](../results/intersection_study/rq3_mechanism.png)\n')

    rows=[]
    for case in ['balanced','direction_shift','heavy','missing','delayed']:
        for r in select(groups,block='stress',case=case):
            rows.append([case.replace('_',' '),r['scheme']+' '+r['policy'],fmt(r,'excess'),fmt(r,'throughput_during_evaluation'),fmt(r,'maximum_boundary_queue'),fmt(r,'unfinished_vehicles'),fmt(r,'ped_wait_target_violations')])
    sections.append('## Signal service under changes in demand and observation\n\nEach row averages five seeds. Outflow is the number of vehicle exits in 30 minutes. Boundary is the maximum total external vehicle queue. Residual counts evaluation vehicles after the drain. Long waits count pedestrians whose longest single wait exceeded 120 s. Nominal demand has an unequal split by axis. The balanced case requests 315 veh/h on each arm. The shift transfers half the north and south demand to the side streets at 900 s.\n\n'+table(['Case','Plan','Excess (s/person)','Outflow (veh)','Boundary (veh)','Residual (veh)','Long waits'],rows))
    sections[-1] += ('\nAt 1,260 vehicles/h and 600 pedestrians/h arriving in waves, each row below '
                     'averages five seeds and three signal offsets per seed. WALK starts count exclusive '
                     'pedestrian phases that began during the 30-minute arrival window. Vehicle green '
                     'share is the fraction of that window spent on either vehicle green.\n\n'
                     + pulse_scramble_table())
    rows=[]
    for case in ['balanced','direction_shift','heavy']:
        for r in select(groups,block='stress',case=case):
            rows.append([case.replace('_',' '),r['scheme']+' '+r['policy']]+[fmt(r,a+'_delay_s') for a in 'NSEW'])
    sections.append('## Which approaches absorb delay\n\nAccrued seconds of delay per requested vehicle, by entrance direction, averaged across five paired runs. The east and west approaches each have a shared through and right-turn lane. Additional queue maxima, pedestrian waiting, service counts and unmet demand appear in group_metrics.csv.\n\n'+table(['Case','Plan','North','South','East','West'],rows))
    rows=[]
    labels = {'base': 'Base timing', 'half_dt': 'Half time step',
              'short_left_gap': 'Left-turn gap', 'short_ped_gap': 'Pedestrian gap',
              'slow_walk': 'Slow walkers', 'cycle_sensitivity': 'Selected cycle',
              'arrival_load': 'Load', 'pulse_width': '60 s wave'}
    for k in ['cycle_sensitivity','sensitivity','arrival_load','pulse_width']:
        for r in select(pairs,block=k):
            if not r['contrast'].startswith('S-C'):continue
            label = labels[r['case'] if k == 'sensitivity' else k]
            rows.append([label,int(float(r['vehicle_multiplier'])*1260),r['pedestrian_vph'],r['pattern'],r['contrast'][4:],fmt(r,'mean_s_person'),f"{fmt(r,'seed_min')} to {fmt(r,'seed_max')}"])
    sections.append('## Sensitivity to model and arrival assumptions\n\nThe outcome is S minus C in accrued seconds per person. The range covers five independent paired seeds. The time-step comparison uses 0.10 s against 0.20 s. Short pedestrian and left-turn gaps change 1.5 to 0.75 s and 6 to 4 s respectively. Slow walkers travel at 0.9–1.2 m/s, with longer signal clearance. The selected-cycle row uses the independently selected fixed plans.\n\n'+table(['Change','Veh/h','Peds/h','Arrivals','Timing','Mean','Seed range'],rows))
    text='\n\n'.join(sections)+'\n';(OUT/'appendix_tables.md').write_text(text)
    return text


if __name__=='__main__':
    build()
