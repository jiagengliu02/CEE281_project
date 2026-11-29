"""Export the current scene and trajectory audit from the shared metric network."""
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from .geometry import sample
from .verify import rectangle

ROOT=Path(__file__).resolve().parent

def draw_road(ax, n):
    """Draw the road, crosswalks and stop lines from the simulation network."""
    ax.set_facecolor('#e3eadc')
    ax.add_patch(Polygon(n['road_outline'],fc='#596164',ec='#ddd4c3',lw=12,zorder=1))
    ax.add_patch(Polygon(n['road_outline'],fc='#596164',ec='none',zorder=2))
    for p in n['scene']['parking']:
        ax.add_patch(Polygon(p['polygon'],fc='#788183',zorder=3))
    for p in n['bike_strips']+n['scene']['shared_cycle_blocks']:
        ax.add_patch(Polygon(p,fc='#79a46d',zorder=3))
    for marking in n['lane_markings']:
        points=marking['points'];color='#edc66e' if marking['color']=='yellow' else '#f2f1e7'
        line,=ax.plot(*zip(*points),color=color,lw=.7,zorder=4,solid_capstyle='butt')
        if marking['dash_m']:line.set_dashes([4,4])
    for w in n['crosswalks']:
        if w['id'].startswith('diagonal'):continue
        a,b=w['stripe_points'];L=math.dist(a,b);u=[(b[j]-a[j])/L for j in (0,1)];v=[-u[1],u[0]]
        t=.35
        while t<L-.25:
            p=[a[j]+u[j]*t for j in (0,1)];h=w['width_m']/2
            ring=[[p[j]+x*u[j]+y*v[j] for j in (0,1)] for x,y in [(-.32,-h),(.32,-h),(.32,h),(-.32,h)]]
            ax.add_patch(Polygon(ring,fc='#f6f3e7',ec='none',zorder=4));t+=1.25
    for edge in n['scramble_outline']:ax.plot(*zip(*edge),color='#f6f3e7',lw=1,zorder=4)
    for p in n['medians']:ax.add_patch(Polygon(p,fc='#d2c6ac',ec='#edc66e',lw=.6,zorder=5))
    ax.add_patch(Polygon(n['scene']['refuge'],fc='#ded4c2',zorder=6))
    for p in n['scene']['median_plants']:ax.add_patch(Circle(p,.65,fc='#81966c',zorder=6))
    for lane in n['lanes']:
        p=sample(lane,lane['length']);v=(-math.sin(p[2]),math.cos(p[2]))
        ax.plot([p[0]-v[0]*1.6,p[0]+v[0]*1.6],[p[1]-v[1]*1.6,p[1]+v[1]*1.6],color='#fff8dc',lw=2,zorder=5)

def render():
    folder=ROOT.parent/'results/westwood_leconte'
    run=json.loads((folder/'data.json').read_text());n=run['network']
    frame=min(run['frames'],key=lambda f:abs(f['t']-84))
    fig,axes=plt.subplots(1,2,figsize=(15,8),facecolor='#f5f7f8')
    colors={'T':'#52a9e4','L':'#b49add','R':'#48b6a0'}
    for k,ax in enumerate(axes):
        draw_road(ax, n)
        if k==0:
            for car in frame['cars']:
                r=n['routes'][car[1]];ax.add_patch(Polygon(rectangle(r,car[2]),fc=colors[r['turn']],ec='#234154',lw=.5,zorder=7))
            for ped in frame['peds']:
                p=sample(n['ped_paths'][ped[1]],ped[2]);ax.add_patch(Circle(p[:2],.32,fc='#efb35e',ec='white',lw=.4,zorder=8))
        else:
            for r in n['routes']:ax.plot(*zip(*r['points']),color=colors[r['turn']],lw=1,alpha=.8,zorder=7)
            for l in n['lanes']:
                p=sample(l,l['length']-17);ax.text(*p[:2],l['id'],color='white',fontsize=6,ha='center',rotation=90 if l['approach'] in ('N','S') else 0,zorder=8)
        ax.set(xlim=(-65,65),ylim=(-65,65),aspect='equal');ax.set_xticks([]);ax.set_yticks([])
        for spine in ax.spines.values():spine.set_visible(False)
        ax.set_title(['Street-view reconstruction | pedestrian clearance','Shared geometry | all 14 vehicle paths'][k],loc='left',fontsize=12,pad=12,color='#294350')
    fig.suptitle('Westwood × Le Conte',x=.055,ha='left',fontsize=20,color='#223c4a')
    fig.text(.055,.035,'Street View: May 2024 / Oct 2025 · approximate dimensions; no pixel-registered aerial overlay · parked traffic excluded from simulation',fontsize=9,color='#607275')
    fig.subplots_adjust(left=.04,right=.98,top=.9,bottom=.09,wspace=.06)
    out=folder/'geometry_review.png';fig.savefig(out,dpi=160,facecolor=fig.get_facecolor());plt.close(fig);print(out)

if __name__=='__main__':render()
