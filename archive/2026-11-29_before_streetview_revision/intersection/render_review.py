"""Render a static aerial/model geometry audit using the same exported road graph."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from PIL import Image
from .geometry import sample
from .verify import rectangle

ROOT=Path(__file__).resolve().parent

def render():
    folder=ROOT.parent/'results/westwood_leconte'
    run=json.loads((folder/'data.json').read_text());n=run['network']
    frame=min(run['frames'],key=lambda f:abs(f['t']-84))
    fig,axes=plt.subplots(1,2,figsize=(16,8),facecolor='#f5f7f8')
    image=Image.open(ROOT/'reference/aerial.jpg');b=n['aerial_bounds']
    colors={'T':'#4596d6','L':'#b286d3','R':'#43a58f'}
    for k,ax in enumerate(axes):
        if k==0:
            ax.imshow(image,extent=[b[0],b[2],b[1],b[3]])
        else:
            ax.set_facecolor('#e7ede6')
            ax.add_patch(Polygon(n['road_outline'],fc='#556169',ec='#ccd1c7',lw=15,zorder=1))
            ax.add_patch(Polygon(n['road_outline'],fc='#556169',ec='none',zorder=2))
            for p in n['medians']:ax.add_patch(Polygon(p,fc='#d6ceb1',zorder=3))
            for p in n['bike_strips']:ax.add_patch(Polygon(p,fc='#668e79',alpha=.5,zorder=3))
        if k==0:
            ax.add_patch(Polygon(n['road_outline'],fill=False,ec='#65d5d5',lw=1.5,zorder=4))
        for marking in n['lane_markings']:
            points=marking['points']
            color='#f5d77e' if marking['color']=='yellow' else '#f2f1e7'
            line,=ax.plot([p[0] for p in points],[p[1] for p in points],
                         color=color,lw=.9,zorder=4,solid_capstyle='butt')
            if marking['dash_m']:
                line.set_dashes([5,5])
        for lane in n['lanes']:
            p=sample(lane,lane['length']);ux,uy=-__import__('math').sin(p[2]),__import__('math').cos(p[2])
            ax.plot([p[0]-ux*1.5,p[0]+ux*1.5],[p[1]-uy*1.5,p[1]+uy*1.5],color='#fff8dc',lw=3,zorder=5)
        for w in n['crosswalks']:
            a,bb=w['stripe_points']
            ax.plot([a[0],bb[0]],[a[1],bb[1]],color='#f5efc9',lw=8 if not w['id'].startswith('diagonal') else 4,alpha=.8,zorder=4)
        if k==0:
            for r in n['routes']:
                ps=[p for p,s in zip(r['points'],r['s']) if r['stop_s']<=s<=r['connector_end_s']]
                ax.plot([p[0] for p in ps],[p[1] for p in ps],color=colors[r['turn']],lw=1.3,alpha=.9,zorder=6)
        else:
            for car in frame['cars']:
                r=n['routes'][car[1]]
                ax.add_patch(Polygon(rectangle(r,car[2]),fc=colors[r['turn']],ec='#234154',lw=.6,zorder=7))
            waiting={}
            for ped in frame['peds']:
                path=n['ped_paths'][ped[1]]
                if ped[4]:p=sample(path,ped[2])
                else:
                    i=waiting.get(path['origin'],0);waiting[path['origin']]=i+1
                    corner=n['corners'][path['origin']];p=[corner[0]+(-1 if corner[0]<0 else 1)*(2+i%4*.8),corner[1]+(2 if corner[1]>0 else -2)]
                ax.add_patch(Circle(p[:2],.4,fc='#edb050',ec='#fff5da',lw=.5,zorder=8))
        ax.set_xlim(-65,65);ax.set_ylim(-65,65);ax.set_aspect('equal');ax.set_xticks([]);ax.set_yticks([])
        for spine in ax.spines.values():spine.set_visible(False)
        ax.text(.97,.95,'N\n↑',transform=ax.transAxes,ha='center',va='top',color='#17384d',fontsize=13,
                bbox=dict(fc='white',ec='none',alpha=.9,pad=5))
        ax.plot([-58,-48],[-58,-58],color='white' if k==0 else '#264257',lw=2,zorder=10)
        ax.text(-53,-56,'10 m',ha='center',fontsize=9,color='white' if k==0 else '#264257',zorder=10)
        ax.set_title('Aerial + shared vehicle paths' if k==0 else 'Simulation frame · pedestrian clearance · 84 s',loc='left',pad=15,color='#243e51',fontsize=13)
    fig.suptitle('Westwood / Le Conte     |     Stage 01 geometry review',x=.055,ha='left',fontsize=20,color='#203b51')
    fig.text(.055,.035,'11 inbound lanes  ·  14 vehicle paths  ·  6 pedestrian connections\nEsri / Vantor aerial (2026-01-09); OSM topology. Relative reconstruction, not a survey. Synthetic demonstration timing.',fontsize=10,color='#60747f',linespacing=1.7)
    fig.subplots_adjust(left=.035,right=.98,top=.87,bottom=.14,wspace=.045)
    fig.savefig(folder/'geometry_review.png',dpi=150,facecolor=fig.get_facecolor())
    print(folder/'geometry_review.png')

if __name__=='__main__':render()
