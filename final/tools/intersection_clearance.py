"""Follow up censored common-cycle runs with 60 minutes of clearance.

At the two a priori RQ3 traffic loads with 20% right turns and 600 ped/h,
extend both arms of each seed pair. This diagnostic is separate from the
frozen evaluation grid and uses its unchanged vehicle and pedestrian demand.
"""
import argparse
import json
from intersection_study import OUT, run_jobs, task, write_csv


def main(workers):
    protocol=json.loads((OUT/'protocol.json').read_text())
    jobs=[]
    for j in protocol['jobs']:
        r=j['labels']
        if (j['block']!='rq3' or r['vehicle_multiplier'] not in (1.,1.5) or
            r['right_share']!=.2 or r['pedestrian_vph']!=600):
            continue
        config={**protocol['base_config'],**j['config']}
        config['study']={**config['study'],'drain_s':3600}
        jobs.append(task('drain_'+j['name'],'clearance_followup',config,**r))
    rows=run_jobs(jobs,workers)
    write_csv(OUT/'clearance_followup.csv',rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=4)
    main(parser.parse_args().workers)
