"""Build a synchronized, offline replay from the two scored trajectories."""
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from intersection.study_model import StudySimulation

OUT = ROOT / 'results/intersection_study'


def main():
    payload = {}
    for scheme in ('C','S'):
        with gzip.open(OUT / f'runs/rq3_1.0_600_0.2_{scheme}_281.json.gz', 'rt') as f:
            archive = json.load(f)['run']
        result = StudySimulation(archive['config'], keep_frames=True).run()
        assert result['metrics'] == archive['metrics'], 'Replay and recorded measures disagree'
        payload[scheme] = [f for f in result['frames'] if 300 <= f['t'] <= 600]
    payload['network'] = result['network']
    template = (ROOT/'viewers/intersection/study_replay.html.in').read_text()
    (OUT/'comparison.html').write_text(template.replace('__PAYLOAD__',json.dumps(payload,separators=(',',':'))))


if __name__ == '__main__':
    main()
