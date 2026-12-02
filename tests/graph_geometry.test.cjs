const {test} = require('node:test');
const assert = require('node:assert/strict');
const {fitCamera, wrapLabel, edgeGeometry, placeLabel, wrapMeasured} = require('../graph_component/geometry.js');

test('fit includes a long allowed chain without a 5 percent floor', () => {
  const box = {x:-100,y:-50,width:24000,height:100};
  const camera = fitCamera(box,700,620);
  assert(camera.k < .05);
  assert(box.x*camera.k+camera.x >= 20);
  assert((box.x+box.width)*camera.k+camera.x <= 680);
  assert(Number.isFinite(fitCamera({x:0,y:0,width:0,height:0},300,440).k));
});
test('labels wrap long words, preserve short names, and indicate truncation', () => {
  assert.deepEqual(wrapLabel('worker.conf',22,2),['worker.conf']);
  const lines=wrapLabel('a'.repeat(100),22,2);
  assert.equal(lines.length,2);
  assert(lines.every(line=>line.length<=22));
  assert(lines[1].endsWith('…'));
  assert.deepEqual(wrapLabel('Один два три',8,2),['Один два','три']);
});
test('parallel and reverse edges have distinct routes with finite geometry', () => {
  const a={x:0,y:0},b={x:300,y:0};
  const first=edgeGeometry(a,b,0,2,false);
  const second=edgeGeometry(a,b,1,2,false);
  assert.notEqual(first.path,second.path);
  assert.notEqual(first.label.y,second.label.y);
  assert(!edgeGeometry(b,a,1,2,false).path.includes('NaN'));
  assert(!edgeGeometry(a,a,0,1,true).path.includes('NaN'));
});

test('edge caption avoids node rectangles', () => {
  const nodes=[{x:0,y:0},{x:300,y:0}];
  const label=placeLabel({x:85,y:0},140,44,nodes);
  for (const node of nodes) {
    assert(Math.abs(label.x-node.x)>=140/2+108 || Math.abs(label.y-node.y)>=44/2+51);
  }
});

test('wide glyphs cannot overflow a node caption', () => {
  const measure=text=>Array.from(text).reduce((sum,c)=>sum+(c==='W'?16:8),0);
  const lines=wrapMeasured('W'.repeat(40),164,2,measure);
  assert.equal(lines.length,2);
  assert(lines.every(line=>measure(line)<=164));
  assert(lines[1].endsWith('…'));
  assert.deepEqual(wrapMeasured('worker.conf',164,2,measure),['worker.conf']);
});
test('simultaneous captions do not overlap each other', () => {
  const existing={x:0,y:0,width:140,height:44};
  const label=placeLabel({x:0,y:0},140,44,[],[existing]);
  assert(Math.abs(label.x)>=148 || Math.abs(label.y)>=52);
});
test('dragging a card is not interpreted as a click', () => {
  const {isClick}=require('../graph_component/geometry.js');
  assert.equal(isClick(true,0),true);
  assert.equal(isClick(true,8),false);
  assert.equal(isClick(false,0),false);
});
test('long vertical detail edges bypass intermediate cards', () => {
  const route=edgeGeometry({x:400,y:70},{x:400,y:460},0,1,false);
  assert(route.label.x < 400-108);
});
test('explanation links run through the gap between the two rows', () => {
  const route=edgeGeometry({x:930,y:470},{x:530,y:130},0,1,false,true);
  assert(route.path.includes(' C '));
  assert(route.label.y>185 && route.label.y<415);
  assert(route.label.x>530 && route.label.x<930);
});
test('generic relations route around unrelated objects', () => {
  const {orthogonalRoute}=require('../graph_component/geometry.js');
  const nodes=[{x:0,y:0},{x:300,y:0},{x:600,y:0}];
  const route=orthogonalRoute(nodes[0],nodes[2],nodes);
  for(let i=1;i<route.points.length;i++){
    const a=route.points[i-1],b=route.points[i];
    for(let t=0;t<=100;t++){
      const x=a.x+(b.x-a.x)*t/100,y=a.y+(b.y-a.y)*t/100;
      assert(!(Math.abs(x-300)<98&&Math.abs(y)<53));
    }
  }
});
test('grouped event-object edges stay below the event-order spine', () => {
  const {groupedRoute}=require('../graph_component/geometry.js');
  const nodes=[{type:'event'},{type:'file'},{type:'event'}];
  const positions=[{x:150,y:207},{x:150,y:367},{x:450,y:207}];
  const route=groupedRoute({source:1,target:0,relation:'evidence'},nodes,positions,130,28,[],[]);
  assert(route.points.length>=2);
  assert(route.points.every(point=>point.y>=260));
  assert(route.label.y>=260);
});
test('grouped event chronology stays on the top band', () => {
  const {groupedRoute}=require('../graph_component/geometry.js');
  const nodes=[{type:'event'},{type:'event'},{type:'file'}];
  const positions=[{x:150,y:207},{x:450,y:207},{x:150,y:367}];
  const route=groupedRoute({source:0,target:1,relation:'before'},nodes,positions,80,28,[],[]);
  assert(route.points.every(point=>point.y===207));
  assert.equal(route.label.y,207);
});
test('group edge labels move off every node and reserved title box', () => {
  const {placeLabel}=require('../graph_component/geometry.js');
  const nodes=[{x:150,y:367},{x:450,y:367},{x:150,y:207}];
  const titles=[{x:300,y:115,width:600,height:36}];
  const label=placeLabel({x:150,y:367},150,28,nodes,titles);
  for(const node of nodes){
    assert(Math.abs(label.x-node.x)>=150/2+108 || Math.abs(label.y-node.y)>=28/2+63);
  }
  const title=titles[0];
  assert(Math.abs(label.x-title.x)>=(150+title.width)/2+8 || Math.abs(label.y-title.y)>=(28+title.height)/2+8);
});

test('grouped fallback never crosses an unrelated card', () => {
  const nodes=[{type:'host'},{type:'record'},{type:'software'}];
  const positions=[{x:100,y:100},{x:400,y:100},{x:700,y:100}];
  const edge={source:0,target:2,relation:'related'};
  const route=require('../graph_component/geometry.js').groupedRoute(edge,nodes,positions,800,500,[],[]);
  for(let i=1;i<route.points.length;i++){
    const a=route.points[i-1],b=route.points[i];
    const intersects=a.x===b.x
      ? a.x>302&&a.x<498&&Math.max(a.y,b.y)>47&&Math.min(a.y,b.y)<153
      : a.y>47&&a.y<153&&Math.max(a.x,b.x)>302&&Math.min(a.x,b.x)<498;
    assert.equal(intersects,false);
  }
});

test('group enclosure follows only its members and shrinks when they return', () => {
  const {groupBounds}=require('../graph_component/geometry.js');
  const positions=[{x:150,y:225},{x:450,y:225},{x:-500,y:-500}];
  const initial=groupBounds([0,1],positions);
  assert.equal(initial.x,28);
  assert.equal(initial.width,544);
  positions[1]={x:700,y:400};
  const expanded=groupBounds([0,1],positions);
  assert.equal(expanded.width,initial.width+250);
  assert.equal(expanded.height,initial.height+175);
  positions[1]={x:450,y:225};
  assert.deepEqual(groupBounds([0,1],positions),initial);
  positions[0]={x:50,y:100};
  const shifted=groupBounds([0,1],positions);
  assert.equal(shifted.x,initial.x-100);
  assert.equal(shifted.y,initial.y-125);
});

test('group enclosure includes header space and handles empty membership', () => {
  const {groupBounds}=require('../graph_component/geometry.js');
  assert.equal(groupBounds([],[]),null);
  const short=groupBounds([0],[{x:0,y:0}],36);
  const wrapped=groupBounds([0],[{x:0,y:0}],76);
  assert.equal(wrapped.y,short.y-40);
  assert.equal(wrapped.height,short.height+40);
  assert.equal(wrapped.y+wrapped.height,short.y+short.height);
});

test('arrow path rounds elbows and leaves a gap before the target card', () => {
  const {arrowPath}=require('../graph_component/geometry.js');
  const result=arrowPath([{x:0,y:0},{x:100,y:0},{x:100,y:100},{x:200,y:100}]);
  assert.match(result,/Q/);
  assert(result.startsWith('M 0 0'));
  assert(result.endsWith('L 193 100'));
  assert(!/NaN|Infinity/.test(result));
  const short=arrowPath([{x:0,y:0},{x:2,y:0},{x:2,y:2}]);
  assert(!/NaN|Infinity/.test(short));
});

test('dragging a target preserves outward and inward ports in every quadrant', () => {
  const {groupedRoute,arrowPath}=require('../graph_component/geometry.js');
  const nodes=[{type:'event'},{type:'event'}];
  function normal(point,center){
    if(Math.abs(Math.abs(point.x-center.x)-98)<1e-6)return {x:Math.sign(point.x-center.x),y:0};
    assert(Math.abs(Math.abs(point.y-center.y)-53)<1e-6,'endpoint must touch a card port');
    return {x:0,y:Math.sign(point.y-center.y)};
  }
  for(const relation of ['causal','before'])for(let x=-400;x<=400;x+=40)for(let y=-240;y<=240;y+=40){
    if(Math.abs(x)<196&&Math.abs(y)<106)continue;
    const centers=[{x:0,y:0},{x,y}];
    const route=groupedRoute({source:0,target:1,relation},nodes,centers,160,44,[],[]);
    const points=route.points;
    assert(points.length>=2,`missing path for ${x},${y}`);
    const first=points[0],next=points[1],last=points.at(-1),previous=points.at(-2);
    const outgoing=normal(first,centers[0]),incoming=normal(last,centers[1]);
    assert((next.x-first.x)*outgoing.x+(next.y-first.y)*outgoing.y>0,`wrong exit at ${x},${y}`);
    assert((previous.x-last.x)*incoming.x+(previous.y-last.y)*incoming.y>0,`wrong entry at ${x},${y}`);
    for(let i=1;i<points.length;i++)for(const center of centers){
      const a=points[i-1],b=points[i];
      assert(a.x===b.x||a.y===b.y,'route must remain orthogonal');
      const hit=a.x===b.x
        ? a.x>center.x-98&&a.x<center.x+98&&Math.max(a.y,b.y)>center.y-53&&Math.min(a.y,b.y)<center.y+53
        : a.y>center.y-53&&a.y<center.y+53&&Math.max(a.x,b.x)>center.x-98&&Math.min(a.x,b.x)<center.x+98;
      assert(!hit,`card crossing at ${x},${y}`);
    }
    assert(!/NaN|Infinity/.test(arrowPath(points)));
  }
});

test('long card titles shrink before they are truncated', () => {
  const {fitTitle}=require('../graph_component/geometry.js');
  const large=text=>text.length*10, small=text=>text.length*8.5;
  const short=fitTitle('Короткое имя',164,large,small);
  assert.equal(short.size,16);
  const medium=fitTitle('Сведения отправлены серверу управления',164,large,small);
  assert.ok(medium.lines.every(line=>!line.endsWith('…')));
  assert.ok(medium.lines.length<=3);
});
