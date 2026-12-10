/* Cockpit bridge reads aggregate-only snapshot; no separate HTTP service. */
"use strict";
const $ = id => document.getElementById(id);
let snapshot = null;
const format = bytes => {let n=Number(bytes)||0;const units=["B","KiB","MiB","GiB","TiB"];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++}return `${n.toFixed(i?2:0)} ${units[i]}`};
const el = (tag, className, value) => {const node=document.createElement(tag); if(className)node.className=className; if(value!==undefined)node.textContent=value;return node};
function renderChart(data) {
  const graph=$('graph');graph.replaceChildren();
  const points=Array.isArray(data.buckets)?data.buckets:[];
  $('chart-caption').textContent = data.bucket_unit === 'hour' ? 'Hourly · UTC' : data.bucket_unit === 'day' ? 'Daily · UTC' : 'Monthly · UTC';
  if (!points.length) {graph.appendChild(el('p','empty-chart','No traffic recorded yet.'));return;}
  const max=Math.max(1,...points.flatMap(p=>[Number(p.saved_bytes)||0,Number(p.origin_bytes)||0]));
  const roundMax = max === 1 ? 1 : Math.ceil(max / (10**Math.floor(Math.log10(max)))) * (10**Math.floor(Math.log10(max)));
  const yaxis=el('div','chart-y-axis');
  for(let i=4;i>=0;i--) yaxis.appendChild(el('span','',format(roundMax*i/4)));
  graph.appendChild(yaxis);
  const viewport=el('div','chart-viewport');
  const plot=el('div','chart-plot');
  plot.style.setProperty('--columns',String(points.length));
  for(const point of points){
    const group=el('div','chart-group');
    const barPair=el('div','chart-pair');
    const title=`${point.label} UTC\nCache HIT: ${format(point.saved_bytes)}\nOrigin: ${format(point.origin_bytes)}`;
    for(const [kind,key] of [['saved','saved_bytes'],['origin','origin_bytes']]){
      const bar=el('div',`chart-bar ${kind}`);
      const amount=Math.max(0,Number(point[key])||0);
      bar.style.height=`${Math.min(100,100*amount/roundMax)}%`;
      bar.title=title;
      bar.setAttribute('aria-label',`${point.label} UTC ${kind === 'saved'?'cache HIT':'origin'} ${format(amount)}`);
      barPair.appendChild(bar);
    }
    group.appendChild(barPair);
    group.appendChild(el('span','chart-x-label',point.label));
    plot.appendChild(group);
  }
  viewport.appendChild(plot);graph.appendChild(viewport);
}
function render(){if(!snapshot)return;const period=$('period').value;const s=snapshot.periods?.[period];if(!s)return;
 $('saved').textContent=format(s.saved_bytes);$('origin').textContent=format(s.origin_bytes);
 $('requests').textContent=Number(s.requests).toLocaleString();$('hit-rate').textContent=s.requests?`${(100*s.hits/s.requests).toFixed(1)}%`:'—';
 renderChart(s);
 const tbody=$('domains');tbody.replaceChildren();for(const d of s.domains){const tr=el('tr');for(const v of [d.host,format(d.saved_bytes),Number(d.hits).toLocaleString()]){const td=el('td','',v);tr.appendChild(td)}tbody.appendChild(tr)}
 if(!s.domains.length){const tr=el('tr');const td=el('td','','No cache hits during this period');td.colSpan=3;tr.appendChild(td);tbody.appendChild(tr)}
 $('updated').textContent=`Last snapshot: ${snapshot.generated_at}`;}
function refresh(){cockpit.file('/var/lib/lancache-cockpit/summary.json').read().then(content=>{if(!content){$('status').textContent='Waiting for metrics';return}snapshot=JSON.parse(content);$('status').textContent='Collector active';render()},err=>{$('status').textContent='Metrics unavailable: '+(err.message||String(err))})}
$('period').addEventListener('change',render);refresh();setInterval(refresh,15000);
