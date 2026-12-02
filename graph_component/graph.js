const svg = document.getElementById('graph');
const view = document.getElementById('viewport');
const status = document.getElementById('status');
const {fitCamera, wrapLabel, edgeGeometry, placeLabel, wrapMeasured} = GraphGeometry;
let data = null, positions = [], camera = {x:0,y:0,k:1}, drag = null, sequence = 0;
const textMeasure = document.createElement('canvas').getContext('2d');
const fontFamily = getComputedStyle(document.body).fontFamily;
function textWidth(text, font) { textMeasure.font = `${font} ${fontFamily}`; return textMeasure.measureText(text).width; }
let routeSignature='';
const routeCache=new Map();
const instance = String(Date.now()) + '-' + Math.random();
const send = (type, extra={}) => window.parent.postMessage({isStreamlitMessage:true,type,...extra}, '*');

function element(tag, attrs={}, text) {
  const item = document.createElementNS('http://www.w3.org/2000/svg',tag);
  for (const [key,value] of Object.entries(attrs)) item.setAttribute(key,String(value));
  if (text !== undefined) item.textContent = text;
  return item;
}

function transform() {
  view.setAttribute('transform',`translate(${camera.x} ${camera.y}) scale(${camera.k})`);
  document.getElementById('scale').textContent = `${Math.round(camera.k*100)}%`;
}

function fit() {
  if (!positions.length) return;
  camera = fitCamera(view.getBBox(), svg.clientWidth, svg.clientHeight);
  transform();
}

function readableView() {
  const box=view.getBBox();
  camera={k:.85,x:24-box.x*.85,y:24-box.y*.85};
  transform();
}

function screenHeight() {
  // Высота окна браузера: компонент открыт во фрейме того же сервера, поэтому берём окно страницы.
  try { return window.parent.innerHeight || window.innerHeight; } catch { return window.screen.availHeight || 800; }
}
function sizeCanvas() {
  // Поле графа вместе с панелью кнопок и легендой не выше экрана.
  const fitScreen = Math.max(320, screenHeight() - 150);
  if(data.grouped){svg.style.height=`${Math.min(window.innerWidth<600?520:760, fitScreen)}px`;return;}
  const ys = data.positions.map(position=>position.y);
  const height = Math.max(...ys)-Math.min(...ys)+200;
  svg.style.height = `${Math.min(window.innerWidth<600?440:540,fitScreen,Math.max(260,height))}px`;
}

function layout() {
  sizeCanvas();
  positions = data.positions.map(p=>({...p}));
  draw();
  if(data.grouped)readableView();
  else fit();
}

function hasSelection() {
  return (data?.selected ?? null) !== null || (data?.inspected_node ?? null) !== null;
}
function clearSelection() {
  if (!data || !hasSelection()) return;
  data.selected = null;
  data.inspected_node = null;
  // Иначе карточка или стрелка с фокусом снова подсветит свои связи.
  if (view.contains(document.activeElement)) document.activeElement.blur();
  draw();
  status.textContent = 'Выберите вершину или стрелку для проверки основания.';
  send('streamlit:setComponentValue',{value:{clear:true,nonce:instance+'-'+(++sequence)},dataType:'json'});
}

function choose(edge) {
  data.selected = edge.id;
  draw();
  status.textContent = `${edge.label}. Основание — под графом.`;
  send('streamlit:setComponentValue',{value:{edge:edge.id,nonce:instance+'-'+(++sequence)},dataType:'json'});
}

function drawEdge(edge, bundle, labelBoxes, routeUsage) {
  const lines = wrapLabel(edge.label,24,3);
  const width = Math.max(...lines.map(line=>textWidth(line,'12px')))+20;
  const height = lines.length*16+12;
  const routeKey=JSON.stringify([edge.id,edge.source,edge.target,bundle.indexOf(edge),bundle.length]);
  if(!routeCache.has(routeKey)) {
    if(data.grouped) routeCache.set(routeKey,GraphGeometry.groupedRoute(edge,data.nodes,positions,width,height,labelBoxes,routeUsage));
    else routeCache.set(routeKey,edgeGeometry(positions[edge.source],positions[edge.target],bundle.indexOf(edge),bundle.length,edge.source===edge.target,false));
  }
  const geometry=routeCache.get(routeKey);
  const displayedPath=geometry.points?.length>1?GraphGeometry.arrowPath(geometry.points):geometry.path;
  const active = edge.id === data.selected;
  const group = element('g',{class:`edge basis-${edge.basis}${active?' selected':''}${data.grouped?' detail':''}${edge.relation==='before'?' sequence':''}`,tabindex:0,role:'button','aria-label':`${edge.reference}: ${data.nodes[edge.source].label} → ${data.nodes[edge.target].label}: ${edge.label}`,'data-edge':edge.id,'data-reference':edge.reference});
  group.append(element('path',{d:displayedPath,fill:'none',stroke:'transparent','stroke-width':20}));
  group.append(element('path',{d:displayedPath,class:'edge-path','stroke-dasharray':edge.hypothesis?'7 5':'none','marker-end':active?'url(#active)':edge.basis==='analysis'?'url(#explanation)':'url(#arrow)'}));
  const caption = placeLabel(geometry.label,width,height,positions,labelBoxes);
  labelBoxes.push({...caption,width,height});
  if(data.grouped)routeUsage.push({...geometry,width,height});
  const label = element('g',{class:'edge-label',transform:`translate(${caption.x} ${caption.y})`});
  if (Math.hypot(caption.x-geometry.label.x,caption.y-geometry.label.y)>16) {
    label.append(element('line',{x1:geometry.label.x-caption.x,y1:geometry.label.y-caption.y,x2:0,y2:0,stroke:active?'#2457D6':'#A5B0C1','stroke-width':1}));
  }
  label.append(element('rect',{x:-width/2,y:-height/2,width,height,rx:5}));
  lines.forEach((line,i)=>label.append(element('text',{x:0,y:(i-(lines.length-1)/2)*16+4,'text-anchor':'middle'},line)));
  group.append(label,element('title',{},edge.label));
  group.addEventListener('pointerenter',()=>highlightConnections(null,edge.id));
  group.addEventListener('pointerleave',restoreConnections);
  group.addEventListener('focus',()=>highlightConnections(null,edge.id));
  group.addEventListener('blur',restoreConnections);
  group.addEventListener('click',()=>choose(edge));
  group.addEventListener('keydown',event=>{
    if (event.key==='Enter'||event.key===' ') {
      event.preventDefault();
      choose(edge);
      view.querySelector(`[data-edge="${edge.id}"]`).focus();
    }
  });
  return group;
}

const icons = {
  step:'M2 2h17v19H2z M6 7h9 M6 11h9 M6 15h5',
  file:'M3 1h9l5 5v16H3z M12 1v6h5 M6 12h8 M6 16h8',
  report:'M2 2h16v20H2z M6 6h8 M6 10h8 M6 14h8 M6 18h5',
  host:'M1 2h19v14H1z M7 21h7 M10 16v5',
  user:'M14 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M2 22v-3a8 8 0 0 1 16 0v3',
  ip:'M10 1v20 M1 11h18 M10 1a10 10 0 1 1 0 20 10 10 0 0 1 0-20 M10 1c-6 5-6 15 0 20 M10 1c6 5 6 15 0 20',
  hash:'M7 2l-3 20 M16 2l-3 20 M1 8h19 M0 16h19',
  artifact:'M10 1l10 10-10 10L0 11z M10 7v8 M6 11h8'
};

function chooseNode(node) {
  if (!node.inspectable) return;
  send('streamlit:setComponentValue',{value:{reference:node.reference,nonce:instance+'-'+(++sequence)},dataType:'json'});
}

function drawNode(node, related) {
  const p = positions[node.id];
  const group = element('g',{class:`node node-${node.type}${related?' related':''}${node.inspectable?' inspectable':''}`,transform:`translate(${p.x} ${p.y})`,'data-node':node.id,'data-reference':node.reference,tabindex:0,role:node.inspectable?'button':'img','aria-label':node.kind+': '+node.label+(node.inspectable?' — подробнее':'')});
  group.append(element('rect',{x:-98,y:-53,width:196,height:106,rx:10,class:'surface'}));
  if(node.type!=='event'){
    const icon = element('g',{class:'icon',transform:'translate(-82 -45) scale(.65)',stroke:node.color});
    icon.append(element('path',{d:icons[({actor:'user',software:'file',device:'host',record:'report',method:'artifact'})[node.type] || node.type] || icons.artifact}));
    group.append(icon,element('text',{x:-62,y:-33,class:'kind',fill:node.color},node.kind));
  } else group.append(element('text',{x:-82,y:-34,class:'time-note'},node.kind));
  const title = GraphGeometry.fitTitle(node.display_label,164,text=>textWidth(text,'600 16px'),text=>textWidth(text,'600 14px'));
  const noteLines = title.lines.length>2?1:2;
  const lineHeight = title.size===16?19:17;
  const top = node.description?(title.lines.length===1?-3:title.lines.length===2?-12:-18):(15-(title.lines.length-1)*lineHeight/2);
  title.lines.forEach((line,i)=>group.append(element('text',{x:-82,y:top+i*lineHeight,class:'name','font-size':title.size},line)));
  if (node.description) {
    const notes=wrapMeasured(node.description,164,noteLines,text=>textWidth(text,'12px'));
    notes.forEach((line,i)=>group.append(element('text',{x:-82,y:(noteLines===1?36:28)+i*13,class:'description'},line)));
  }
  group.addEventListener('pointerenter',()=>highlightConnections(node.id));
  group.addEventListener('pointerleave',restoreConnections);
  group.addEventListener('focus',()=>highlightConnections(node.id));
  group.addEventListener('blur',restoreConnections);
  group.append(element('title',{},node.kind+': '+node.label+(node.description?' — '+node.description:'')+(node.time?' · '+node.time:'')));
  if (node.inspectable) {
    group.append(element('circle',{cx:76,cy:-35,r:11,fill:'#E9EFFC'}),element('text',{x:76,y:-30,'text-anchor':'middle',fill:'#2457D6','font-size':17},'?'));
    group.addEventListener('click',event=>{if(event.detail===0)chooseNode(node);});
    group.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();chooseNode(node);}});
  }
  return group;
}

function highlightConnections(nodeId=null, edgeId=null) {
  if(!data?.grouped)return;
  const focusedEdges=new Set(data.edges.filter(e=>nodeId!==null?(e.source===nodeId||e.target===nodeId):e.id===edgeId).map(e=>e.id));
  const focusedNodes=new Set(nodeId===null?[]:[nodeId]);
  for(const e of data.edges)if(focusedEdges.has(e.id)){focusedNodes.add(e.source);focusedNodes.add(e.target);}
  const hasFocus=nodeId!==null||edgeId!==null;
  for(const el of view.querySelectorAll('[data-edge]')){
    const related=focusedEdges.has(Number(el.dataset.edge));
    el.classList.toggle('connected',related);
    el.classList.toggle('muted',hasFocus&&!related);
  }
  for(const el of view.querySelectorAll('[data-node]')){
    el.classList.toggle('muted',hasFocus&&!focusedNodes.has(Number(el.dataset.node)));
  }
}
function restoreConnections(){
  highlightConnections(data.inspected_node??null,data.selected??null);
}

function draw() {
  const focused = view.contains(document.activeElement) ? document.activeElement : null;
  const focusReference = focused?.dataset.reference;
  const focusKind = focused?.dataset.edge !== undefined ? 'edge' : 'node';
  const signature=JSON.stringify(positions);
  if(signature!==routeSignature){routeSignature=signature;routeCache.clear();}
  view.replaceChildren();
  const labelBoxes=[];
  for (const group of data.groups || []) {
    const bounds=GraphGeometry.groupBounds(group.node_ids,positions);
    if(!bounds)continue;
    const lines=wrapMeasured(group.title,bounds.width-32,group.title.length,text=>textWidth(text,'500 14px'));
    const headerHeight=36+(lines.length-1)*18;
    const box=GraphGeometry.groupBounds(group.node_ids,positions,headerHeight);
    const region=element('g',{class:'group-region','data-group':group.id});
    region.append(element('rect',{x:box.x,y:box.y,width:box.width,height:box.height,rx:18,class:'group-surface'}));
    lines.forEach((line,i)=>region.append(element('text',{x:box.x+16,y:box.y+24+i*18,class:'group-title'},line)));
    region.append(element('title',{},group.title));
    view.append(region);
    labelBoxes.push({x:box.x+box.width/2,y:box.y+24+(lines.length-1)*9,width:box.width-24,height:28+(lines.length-1)*18});
  }
  const bundles = new Map();
  const keyFor = edge=>[edge.source,edge.target].sort((a,b)=>a-b).join(':');
  for (const edge of data.edges) {
    const key = keyFor(edge);
    if (!bundles.has(key)) bundles.set(key,[]);
    bundles.get(key).push(edge);
  }
  const routeUsage=[];
  for (const edge of data.edges) view.append(drawEdge(edge,bundles.get(keyFor(edge)),labelBoxes,routeUsage));
  const selected = data.edges.find(edge=>edge.id===data.selected);
  for (const node of data.nodes) view.append(drawNode(node,node.id===data.inspected_node || selected&&(selected.source===node.id||selected.target===node.id)));
  if (data.inspected_node !== null && data.inspected_node !== undefined) status.textContent = 'Пояснение — под графом. Esc или щелчок по пустому месту снимает выделение.';
  else if (selected) status.textContent = `${selected.label}. Основание — под графом. Esc снимает выделение.`;
  document.getElementById('clear').hidden = !hasSelection();
  restoreConnections();
  transform();
  if (focusReference !== undefined) {
    const target = [...view.querySelectorAll(`[data-${focusKind}]`)].find(item=>item.dataset.reference===focusReference);
    target?.focus({preventScroll:true});
  }
}

function exportSvgText() {
  const box=view.getBBox(), pad=32;
  const copy=svg.cloneNode(true);
  copy.classList.add('show-labels');
  copy.removeAttribute('style');
  copy.setAttribute('xmlns','http://www.w3.org/2000/svg');
  copy.setAttribute('width',Math.ceil(box.width+pad*2));
  copy.setAttribute('height',Math.ceil(box.height+pad*2));
  copy.setAttribute('viewBox',`0 0 ${Math.ceil(box.width+pad*2)} ${Math.ceil(box.height+pad*2)}`);
  copy.querySelector('#viewport').setAttribute('transform',`translate(${pad-box.x} ${pad-box.y})`);
  for(const el of copy.querySelectorAll('.muted'))el.classList.remove('muted');
  const css=[...document.styleSheets].flatMap(sheet=>{try{return [...sheet.cssRules].map(rule=>rule.cssText);}catch{return [];}}).join('\n');
  const style=document.createElementNS('http://www.w3.org/2000/svg','style');
  style.textContent=css+`\nsvg{font-family:${fontFamily};}`;
  copy.insertBefore(style,copy.firstChild);
  return {text:new XMLSerializer().serializeToString(copy),width:box.width+pad*2,height:box.height+pad*2};
}
function download(url,name){
  const link=document.createElement('a');
  link.href=url;link.download=name;document.body.append(link);link.click();link.remove();
}
function exportImage(format) {
  if(!data||!positions.length)return;
  const image=exportSvgText();
  const svgUrl=URL.createObjectURL(new Blob([image.text],{type:'image/svg+xml;charset=utf-8'}));
  if(format==='svg'){download(svgUrl,'graph.svg');setTimeout(()=>URL.revokeObjectURL(svgUrl),1000);return;}
  const picture=new Image();
  picture.onload=()=>{
    const scale=2, canvas=document.createElement('canvas');
    canvas.width=Math.ceil(image.width*scale);canvas.height=Math.ceil(image.height*scale);
    const context=canvas.getContext('2d');
    context.fillStyle='#FFFFFF';context.fillRect(0,0,canvas.width,canvas.height);
    context.scale(scale,scale);context.drawImage(picture,0,0);
    URL.revokeObjectURL(svgUrl);
    canvas.toBlob(blob=>{const url=URL.createObjectURL(blob);download(url,'graph.png');setTimeout(()=>URL.revokeObjectURL(url),1000);},'image/png');
  };
  picture.src=svgUrl;
}

function point(event) {
  const box = svg.getBoundingClientRect();
  return {x:event.clientX-box.left,y:event.clientY-box.top};
}
svg.addEventListener('pointerdown',event=>{
  if (event.button!==0) return;
  const node = event.target.closest('.node');
  if (!node&&event.target.closest('.edge')) return;
  drag = {...point(event),distance:0,id:node?Number(node.dataset.node):null};
  svg.setPointerCapture(event.pointerId);
  svg.classList.add('dragging');
});
svg.addEventListener('pointermove',event=>{
  if (!drag) return;
  const p = point(event), dx = p.x-drag.x, dy = p.y-drag.y;
  if (drag.id===null) {
    camera.x+=dx;
    camera.y+=dy;
    transform();
  } else {
    positions[drag.id].x+=dx/camera.k;
    positions[drag.id].y+=dy/camera.k;
    draw();
  }
  drag.distance+=Math.hypot(dx,dy);
  drag.x=p.x;
  drag.y=p.y;
});
function endDrag(event) {
  const finished=drag;
  drag=null;
  svg.classList.remove('dragging');
  if(event.type==='pointerup'&&finished&&finished.id!==null&&GraphGeometry.isClick(data.nodes[finished.id].inspectable,finished.distance))chooseNode(data.nodes[finished.id]);
  // Щелчок по пустому месту поля (без перетаскивания) снимает выделение.
  if(event.type==='pointerup'&&finished&&finished.id===null&&finished.distance<=4)clearSelection();
}
for (const event of ['pointerup','pointercancel','lostpointercapture']) svg.addEventListener(event,endDrag);

function zoom(factor,p={x:svg.clientWidth/2,y:svg.clientHeight/2}) {
  const next = Math.max(.001,Math.min(4,camera.k*factor));
  const ratio = next/camera.k;
  camera.x=p.x-(p.x-camera.x)*ratio;
  camera.y=p.y-(p.y-camera.y)*ratio;
  camera.k=next;
  transform();
}
svg.addEventListener('wheel',event=>{event.preventDefault();zoom(Math.exp(-event.deltaY*.0015),point(event));},{passive:false});
document.getElementById('plus').onclick=()=>zoom(1.25);
document.getElementById('minus').onclick=()=>zoom(.8);
document.getElementById('fit').onclick=fit;
document.getElementById('reset').onclick=layout;
document.getElementById('export-svg').onclick=()=>exportImage('svg');
document.getElementById('clear').onclick=clearSelection;
window.addEventListener('keydown',event=>{if(event.key==='Escape')clearSelection();});
// Esc срабатывает и когда фокус на самой странице, а не внутри поля графа.
try { window.parent.document.addEventListener('keydown',event=>{if(event.key==='Escape')clearSelection();}); } catch {}
document.getElementById('export-png').onclick=()=>exportImage('png');
document.getElementById('labels').onclick=event=>{
  const enabled = event.currentTarget.getAttribute('aria-pressed')!=='true';
  event.currentTarget.setAttribute('aria-pressed',String(enabled));
  svg.classList.toggle('show-labels',enabled);
};
window.addEventListener('message',event=>{
  if (event.source!==window.parent||event.data.type!=='streamlit:render') return;
  const next=event.data.args.data;
  const topology = value => JSON.stringify([value.nodes.map(node=>node.reference),value.edges.map(edge=>[edge.reference,edge.source,edge.target]),value.positions]);
  const changed = data===null || topology(data)!==topology(next);
  data=next;
  svg.classList.toggle('reading-mode',Boolean(data.grouped));
  const bases=new Set(data.edges.map(edge=>edge.basis));
  document.getElementById('causal-legend').hidden=!bases.has('reported');
  document.getElementById('analysis-legend').hidden=!bases.has('analysis');
  document.getElementById('unspecified-legend').hidden=!bases.has('unspecified');
  document.getElementById('hypothesis-legend').hidden=!bases.has('hypothesis');
  if (changed) layout();
  else draw();
  send('streamlit:setFrameHeight',{height:document.body.scrollHeight});
});
try { window.parent.addEventListener('resize',()=>{ if(data){ sizeCanvas(); send('streamlit:setFrameHeight',{height:document.body.scrollHeight}); } }); } catch {}
let lastWidth=0;
new ResizeObserver(()=>{
  if (svg.clientWidth!==lastWidth) {
    lastWidth=svg.clientWidth;
    if (data) { sizeCanvas(); if(data.grouped)transform();else fit(); }
  }
  send('streamlit:setFrameHeight',{height:document.body.scrollHeight});
}).observe(document.body);
send('streamlit:componentReady',{apiVersion:1});
send('streamlit:setFrameHeight',{height:820});
