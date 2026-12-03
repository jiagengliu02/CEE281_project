/* Offline smoke test of the actual embedded script, with a strict canvas adapter.
   Browser screenshots remain the visual check; this catches data/control errors. */
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'..'),html=fs.readFileSync(path.join(root,'intersection.html'),'utf8');
const json=html.match(/<script id="site-data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const script=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
if(/__VIEWER_SCRIPT__|__AERIAL_IMAGE__|__SITE_DATA__/.test(html))throw Error('Unresolved build placeholder');
const data=JSON.parse(json),elements=new Map();let width=1100,height=650,drawCalls=0;
const numeric=new Set(['moveTo','lineTo','arc','fillRect','strokeRect','clearRect','translate','rotate','setTransform','quadraticCurveTo','roundRect']);
const ctx=new Proxy({}, {get(o,k){if(k in o)return o[k];if(k==='measureText')return s=>({width:s.length*5});return (...a)=>{if(numeric.has(k)&&a.some(v=>typeof v==='number'&&!Number.isFinite(v)))throw Error('Non-finite canvas '+k);drawCalls++}},set(o,k,v){o[k]=v;return true}});
function element(id){if(!elements.has(id))elements.set(id,{id,checked:['show-agents','show-labels'].includes(id),value:id==='speed'?'1':'0',style:{},dataset:{},classList:{toggle(){}},children:[],append(x){this.children.push(x)},addEventListener(){},getBoundingClientRect(){return{width,height,left:0,top:0}},getContext(){return ctx},setPointerCapture(){},parentElement:{}});return elements.get(id)}
element('site-data').textContent=json;
// The smoke test covers the baseline replay only; the RQ3 and RQ4 tabs are left out.
element('rq3-data').textContent='null';element('rq4-data').textContent='null';
const views=['model','geometry','aerial'].map(v=>Object.assign(element('view-'+v),{dataset:{view:v}}));
const lanes=data.network.lanes.map(l=>Object.assign(element('lane-'+l.id),{dataset:{lane:l.id}}));
const doc={getElementById:element,createElement:()=>({style:{},children:[],append(x){this.children.push(x)}}),querySelectorAll:s=>s==='[data-view]'?views:s==='[data-lane]'?lanes:[]};
let callback;const win={devicePixelRatio:2,addEventListener(){}};
const sandbox={document:doc,window:win,Image:class{constructor(){this.complete=true;this.naturalWidth=1400}},ResizeObserver:class{observe(){}},requestAnimationFrame:cb=>{callback=cb},console};
vm.createContext(sandbox);vm.runInContext(script,sandbox,{timeout:10000});
let snapshots=0;
for(const size of [[1100,650],[760,620],[390,560]]){[width,height]=size;vm.runInContext('resize()',sandbox);for(const view of views){view.onclick();for(const t of [0,5,25,30,35.5,65,67,67.2,72,84,112,151.5,183,191.7,240]){win.__review.setTime(t);snapshots++}}}
views[1].onclick();for(const l of lanes){l.onclick();if(win.__review.getState().selected!==l.dataset.lane)throw Error('Lane selection failed')}
element('clear-selection').onclick();if(win.__review.getState().selected!==null)throw Error('Clear selection failed');
for(const id of ['show-paths','show-agents','show-labels','show-detectors']){element(id).checked=!element(id).checked;element(id).onchange()}
element('reset').onclick();element('play').onclick();callback(1000);callback(2000);if(win.__review.getState().time<=0)throw Error('Play did not advance');element('play').onclick();
element('scrub').value='84';element('scrub').oninput();if(win.__review.getState().time!==84||win.__review.getState().playing)throw Error('Scrubbing failed');
for(const id of ['zoom-in','zoom-out','fit'])element(id).onclick();
const result={passed:true,snapshots,viewports:3,views:3,laneSelections:lanes.length,canvasCalls:drawCalls};
fs.writeFileSync(path.join(root,'results/westwood_leconte/viewer_verification.json'),JSON.stringify(result,null,2)+'\n');console.log(result);
