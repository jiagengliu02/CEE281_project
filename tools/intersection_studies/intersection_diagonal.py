"""Exploratory diagonal demand sweep near the lower-traffic grid boundary."""
import argparse
import json
from intersection_study import OUT, config, run_jobs, task, write_csv


def main(workers):
    plans=json.loads((OUT/'fixed_plans.json').read_text())['plans']
    jobs=[]
    for share in [.20,.35,.50,.65]:
        for scheme in 'CS':
            plan=plans[scheme]['common_cycle']
            for seed in [1103,1217,1301,1423,1553]:
                c=config(scheme,'fixed',seed,.5,1200,.2,share,cycle_s=plan['cycle_s'],ns_split=plan['ns_split'])
                jobs.append(task(f'diagonal_{share}_{scheme}_{seed}','diagonal_followup',c,diagonal_share=share))
    write_csv(OUT/'diagonal_followup.csv',run_jobs(jobs,workers))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=4)
    main(parser.parse_args().workers)
