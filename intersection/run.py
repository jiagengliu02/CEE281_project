"""Build the single baseline simulation and offline geometry-review webpage."""
import base64
import json
from pathlib import Path
from .model import simulate

ROOT = Path(__file__).resolve().parent


def run_experiments(config, output, selected=None):
    if selected and selected != ['baseline']:
        raise ValueError('The geometry demonstration accepts only the baseline scenario.')
    output.mkdir(parents=True, exist_ok=True)
    payload = simulate(config)
    (output/'data.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')))
    (output/'network.json').write_text(json.dumps(payload['network'],ensure_ascii=False,indent=2))
    (output/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2))
    (output/'metrics.json').write_text(json.dumps(payload['metrics'],indent=2))
    write_viewer(payload, output)
    print('Baseline geometry:',len(payload['network']['lanes']),'incoming lanes,',
          len(payload['network']['routes']),'vehicle paths,',len(payload['network']['ped_paths']),'pedestrian directions')
    print('Demonstration audit:',json.dumps(payload['metrics']))
    return payload


def write_viewer(payload, output):
    """Rebuild the offline page from an existing payload without rerunning traffic."""
    config = payload['config']
    image = base64.b64encode((ROOT / config['reference']['image']).read_bytes()).decode()
    template = (ROOT.parent / 'viewers/intersection/viewer_template.html.in').read_text()
    template = template.replace('__SHARED_THEME__', (ROOT.parent / 'viewers/viewer_theme.css').read_text())
    template = template.replace('__VIEWER_SCRIPT__', (ROOT.parent / 'viewers/intersection/viewer.js').read_text())
    html = template.replace('__SITE_DATA__', json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))
    html = html.replace('__AERIAL_IMAGE__', 'data:image/jpeg;base64,' + image)
    (output / 'viewer.html').write_text(html, encoding='utf-8')
