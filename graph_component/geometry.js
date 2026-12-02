(function (root) {
  function fitCamera(box, width, height) {
    const k = Math.min(1.15, Math.max(.1, width - 56) / Math.max(.1, box.width), Math.max(.1, height - 56) / Math.max(.1, box.height));
    return {k, x: width / 2 - (box.x + box.width / 2) * k, y: height / 2 - (box.y + box.height / 2) * k};
  }

  function wrapLabel(value, limit = 24, maxLines = 2) {
    const words = value.trim().split(/\s+/).flatMap(word => word.match(new RegExp(`.{1,${limit}}`, 'gu')) || []);
    const lines = [];
    for (const word of words) {
      const last = lines.length - 1;
      if (last >= 0 && lines[last].length + word.length + 1 <= limit) lines[last] += ' ' + word;
      else lines.push(word);
    }
    if (lines.length > maxLines) {
      lines.length = maxLines;
      lines[maxLines - 1] = lines[maxLines - 1].slice(0, limit - 1) + '…';
    }
    return lines;
  }

  function wrapMeasured(value, width, maxLines, measure) {
    let remaining = Array.from(value.trim());
    const lines = [];
    while (remaining.length && lines.length < maxLines) {
      const rest = remaining.join('');
      if (measure(rest) <= width) { lines.push(rest); break; }
      const lastLine = lines.length === maxLines-1;
      let count = 1;
      while (count < remaining.length && measure(remaining.slice(0,count+1).join('')+(lastLine?'…':'')) <= width) count++;
      if (lastLine) { lines.push(remaining.slice(0,count).join('')+'…'); break; }
      const space = remaining.slice(0,count).lastIndexOf(' ');
      if (space > 0) count = space;
      lines.push(remaining.slice(0,count).join(''));
      remaining = Array.from(remaining.slice(count).join('').trimStart());
    }
    return lines;
  }

  function endpoint(p, toward) {
    const dx = toward.x - p.x, dy = toward.y - p.y;
    const factor = 1 / Math.max(Math.abs(dx) / 100, Math.abs(dy) / 55, 1e-6);
    return {x: p.x + dx * factor, y: p.y + dy * factor};
  }

  function edgeGeometry(a, b, slot, count, self, explanation=false) {
    if (explanation) {
      const direction=a.y>b.y?-1:1;
      const start={x:a.x,y:a.y+direction*55},end={x:b.x,y:b.y-direction*55};
      const middle=(start.y+end.y)/2;
      return {path:`M ${start.x} ${start.y} C ${start.x} ${middle},${end.x} ${middle},${end.x} ${end.y}`,label:{x:(a.x+b.x)/2,y:middle}};
    }
    if (self) {
      const lift = 110 + slot * 50;
      return {path: `M ${a.x-40} ${a.y-43} C ${a.x-150} ${a.y-lift-65},${a.x+150} ${a.y-lift-65},${a.x+40} ${a.y-43}`, label: {x:a.x, y:a.y-lift-25}};
    }
    const dx = b.x-a.x, dy = b.y-a.y, length = Math.hypot(dx,dy) || 1;
    const direction = (a.x < b.x || (a.x === b.x && a.y < b.y)) ? 1 : -1;
    const offset = (slot-(count-1)/2)*110;
    const control = {x:(a.x+b.x)/2-dy/length*offset*direction, y:(a.y+b.y)/2+dx/length*offset*direction};
    if (Math.abs(dx)>400) control.y = Math.min(a.y,b.y)-180-slot*70;
    else if (Math.abs(dy)>260) control.x = Math.min(a.x,b.x)-260-slot*70;
    const start = endpoint(a,control), end = endpoint(b,control);
    return {path:`M ${start.x} ${start.y} Q ${control.x} ${control.y} ${end.x} ${end.y}`, label:{x:(start.x+2*control.x+end.x)/4,y:(start.y+2*control.y+end.y)/4}};
  }

  function placeLabel(anchor, width, height, nodes, labels=[]) {
    const available = point => nodes.every(node => Math.abs(point.x-node.x) >= width/2+108 || Math.abs(point.y-node.y) >= height/2+63) && labels.every(label => Math.abs(point.x-label.x) >= (width+label.width)/2+8 || Math.abs(point.y-label.y) >= (height+label.height)/2+8);
    if (available(anchor)) return anchor;
    for (let step=1; step<=60; step++) {
      const distance=step*16;
      for (const [dx,dy] of [[0,-distance],[0,distance],[-distance,0],[distance,0]]) {
        const point={x:anchor.x+dx,y:anchor.y+dy};
        if (available(point)) return point;
      }
    }
    return anchor;
  }

  function isClick(clickable, distance) { return Boolean(clickable) && distance <= 4; }

  // Название карточки: сначала 2 строки крупным шрифтом, затем 2 или 3 строки
  // шрифтом поменьше. Многоточие остаётся только для очень длинных названий.
  function fitTitle(value, width, measureLarge, measureSmall) {
    const truncated = lines => lines.length && lines[lines.length-1].endsWith('…');
    let lines = wrapMeasured(value, width, 2, measureLarge);
    if (!truncated(lines)) return {lines, size:16};
    lines = wrapMeasured(value, width, 2, measureSmall);
    if (!truncated(lines)) return {lines, size:14};
    return {lines: wrapMeasured(value, width, 3, measureSmall), size:14};
  }

  function orthogonalRoute(a,b,nodes,offset=0) {
    if(a.x===b.x&&a.y===b.y)return {...edgeGeometry(a,b,0,1,true),points:[]};
    const horizontal=Math.abs(b.x-a.x)>=Math.abs(b.y-a.y);
    const sign=horizontal?Math.sign(b.x-a.x):Math.sign(b.y-a.y);
    const first=horizontal?{x:a.x+sign*98,y:a.y+offset}:{x:a.x+offset,y:a.y+sign*53};
    const last=horizontal?{x:b.x-sign*98,y:b.y+offset}:{x:b.x+offset,y:b.y-sign*53};
    const start=horizontal?{x:a.x+sign*125,y:first.y}:{x:first.x,y:a.y+sign*85};
    const end=horizontal?{x:b.x-sign*125,y:last.y}:{x:last.x,y:b.y-sign*85};
    const xs=[...new Set([start.x,end.x,...nodes.flatMap(p=>[p.x-125,p.x+125])])].sort((a,b)=>a-b);
    const ys=[...new Set([start.y,end.y,...nodes.flatMap(p=>[p.y-85,p.y+85])])].sort((a,b)=>a-b);
    const clear=(p,q)=>nodes.every(n=>{
      if(p.x===q.x)return !(p.x>n.x-110&&p.x<n.x+110&&Math.max(p.y,q.y)>n.y-65&&Math.min(p.y,q.y)<n.y+65);
      return !(p.y>n.y-65&&p.y<n.y+65&&Math.max(p.x,q.x)>n.x-110&&Math.min(p.x,q.x)<n.x+110);
    });
    const key=(x,y)=>y*xs.length+x;
    const startKey=key(xs.indexOf(start.x),ys.indexOf(start.y));
    const endKey=key(xs.indexOf(end.x),ys.indexOf(end.y));
    const queue=[startKey], previous=new Map([[startKey,null]]);
    for(let cursor=0;cursor<queue.length&&!previous.has(endKey);cursor++) {
      const current=queue[cursor],x=current%xs.length,y=Math.floor(current/xs.length);
      const choices=[[x+1,y],[x-1,y],[x,y+1],[x,y-1]].filter(([i,j])=>i>=0&&j>=0&&i<xs.length&&j<ys.length);
      choices.sort((p,q)=>(Math.abs(xs[p[0]]-end.x)+Math.abs(ys[p[1]]-end.y))-(Math.abs(xs[q[0]]-end.x)+Math.abs(ys[q[1]]-end.y)));
      for(const [i,j] of choices) {
        const next=key(i,j);
        if(!previous.has(next)&&clear({x:xs[x],y:ys[y]},{x:xs[i],y:ys[j]})){previous.set(next,current);queue.push(next);}
      }
    }
    if(!previous.has(endKey))return {...edgeGeometry(a,b,0,1,false),points:[]};
    const points=[last];
    for(let key=endKey;key!==null;key=previous.get(key))points.push({x:xs[key%xs.length],y:ys[Math.floor(key/xs.length)]});
    points.push(first);points.reverse();
    const compact=[];
    for(const p of points){
      while(compact.length>1){const q=compact[compact.length-1],r=compact[compact.length-2];if((r.x===q.x&&q.x===p.x)||(r.y===q.y&&q.y===p.y))compact.pop();else break;}
      compact.push(p);
    }
    let label={x:(a.x+b.x)/2,y:(a.y+b.y)/2},longest=-1;
    for(let i=1;i<compact.length;i++){
      const p=compact[i-1],q=compact[i],length=Math.abs(p.x-q.x)+Math.abs(p.y-q.y);
      if(length>longest){longest=length;label={x:(p.x+q.x)/2,y:(p.y+q.y)/2};}
    }
    return {path:compact.map((p,i)=>`${i?'L':'M'} ${p.x} ${p.y}`).join(' '),label,points:compact};
  }


  function groupedRoute(edge, nodes, positions, labelWidth, labelHeight, reserved, occupied) {
    const a=positions[edge.source], b=positions[edge.target];
    const candidates=[];
    const add=points=>{
      const compact=[];
      for(const p of points){
        if(!compact.length||p.x!==compact[compact.length-1].x||p.y!==compact[compact.length-1].y)compact.push(p);
      }
      if(compact.length<2)return;
      // Remove collinear points.
      for(let i=compact.length-2;i>0;i--){
        const p=compact[i-1],q=compact[i],r=compact[i+1];
        if((p.x===q.x&&q.x===r.x)||(p.y===q.y&&q.y===r.y))compact.splice(i,1);
      }
      candidates.push(compact);
    };
    const rectClear=(p,q)=>nodes.every((node,i)=>{
      const n=positions[i];
      const endpoint=i===edge.source||i===edge.target;
      const halfWidth=endpoint?98:108,halfHeight=endpoint?53:63;
      if(p.x===q.x)return !(p.x>n.x-halfWidth&&p.x<n.x+halfWidth&&Math.max(p.y,q.y)>n.y-halfHeight&&Math.min(p.y,q.y)<n.y+halfHeight);
      if(p.y===q.y)return !(p.y>n.y-halfHeight&&p.y<n.y+halfHeight&&Math.max(p.x,q.x)>n.x-halfWidth&&Math.min(p.x,q.x)<n.x+halfWidth);
      return false;
    });
    const outward=(port,center)=>Math.abs(Math.abs(port.x-center.x)-98)<1e-6
      ? {x:Math.sign(port.x-center.x),y:0}
      : {x:0,y:Math.sign(port.y-center.y)};
    const pathClear=path=>{
      if(path.length<2)return false;
      const first=path[0],next=path[1],last=path[path.length-1],previous=path[path.length-2];
      const startNormal=outward(first,a),endNormal=outward(last,b);
      return (next.x-first.x)*startNormal.x+(next.y-first.y)*startNormal.y>0
        && (previous.x-last.x)*endNormal.x+(previous.y-last.y)*endNormal.y>0
        && path.slice(1).every((p,i)=>rectClear(path[i],p));
    };
    const dx=b.x-a.x,dy=b.y-a.y;
    const horizontalDirection=Math.sign(dx)||1,verticalDirection=Math.sign(dy)||1;
    const sourceSide={x:a.x+horizontalDirection*98,y:a.y};
    const targetSide={x:b.x-horizontalDirection*98,y:b.y};
    for(const x of [(sourceSide.x+targetSide.x)/2,sourceSide.x+horizontalDirection*28,targetSide.x-horizontalDirection*28])
      add([sourceSide,{x,y:a.y},{x,y:b.y},targetSide]);
    const sourceVertical={x:a.x,y:a.y+verticalDirection*53};
    const targetVertical={x:b.x,y:b.y-verticalDirection*53};
    for(const y of [(sourceVertical.y+targetVertical.y)/2,sourceVertical.y+verticalDirection*28,targetVertical.y-verticalDirection*28])
      add([sourceVertical,{x:a.x,y},{x:b.x,y},targetVertical]);
    // Exterior lanes are available when facing ports are blocked by another card.
    for(const direction of [-1,1]){
      const x=(direction<0?Math.min(...positions.map(p=>p.x)):Math.max(...positions.map(p=>p.x)))+direction*140;
      add([{x:a.x+direction*98,y:a.y},{x,y:a.y},{x,y:b.y},{x:b.x+direction*98,y:b.y}]);
      const y=(direction<0?Math.min(...positions.map(p=>p.y)):Math.max(...positions.map(p=>p.y)))+direction*100;
      add([{x:a.x,y:a.y+direction*53},{x:a.x,y},{x:b.x,y},{x:b.x,y:b.y+direction*53}]);
    }
    // Обход сбоку: выйти вниз или вверх, пройти между строками и войти в карточку
    // сбоку, не пересекая заголовок группы над целевой карточкой.
    if(Math.abs(b.y-a.y)>106){
      const ym=(a.y+verticalDirection*53+b.y-verticalDirection*53)/2;
      const minX=Math.min(...positions.map(p=>p.x)),maxX=Math.max(...positions.map(p=>p.x));
      for(const lane of [b.x-98-80,b.x+98+80,minX-200,maxX+200]){
        const side=Math.sign(lane-b.x)||-1;
        add([{x:a.x,y:a.y+verticalDirection*53},{x:a.x,y:ym},{x:lane,y:ym},{x:lane,y:b.y},{x:b.x+side*98,y:b.y}]);
      }
    }
    if(!candidates.length){
      const g=edgeGeometry(a,b,0,1,false);
      return {...g,points:[]};
    }
    const intersects=(box,p)=>Math.abs(box.x-p.x)<(box.width+labelWidth)/2+3&&Math.abs(box.y-p.y)<(box.height+labelHeight)/2+3;
    const score=path=>{
      if(!pathClear(path))return Infinity;
      const segments=path.slice(1).map((p,i)=>[path[i],p]);
      const anchors=[];
      for(const [p,q] of segments){
        const length=Math.abs(q.x-p.x)+Math.abs(q.y-p.y);
        if(p.y===q.y&&length>=labelWidth+12)anchors.push({x:(p.x+q.x)/2,y:p.y});
        else if(p.x===q.x&&length>=labelHeight+12)anchors.push({x:p.x,y:(p.y+q.y)/2});
      }
      if(!anchors.length){
        const longest=segments.reduce((best,s)=>Math.abs(s[1].x-s[0].x)+Math.abs(s[1].y-s[0].y)>best.length?{s,length:Math.abs(s[1].x-s[0].x)+Math.abs(s[1].y-s[0].y)}:best,{s:segments[0],length:0});
        const [p,q]=longest.s;anchors.push({x:(p.x+q.x)/2,y:(p.y+q.y)/2});
      }
      let best=null,bestLabel=Infinity;
      for(const point of anchors){
        const headerCollision=reserved.some(box=>intersects(box,point));
        const nodeCollision=nodes.some((node,i)=>intersects({x:positions[i].x,y:positions[i].y,width:196,height:106},point));
        const collision=(headerCollision||nodeCollision)?100000:0;
        const occupiedLabel=occupied.some(route=>route.label&&Math.abs(route.label.x-point.x)<(labelWidth+route.width)/2+8&&Math.abs(route.label.y-point.y)<(labelHeight+route.height)/2+8)?12000:0;
        const cost=collision+occupiedLabel;
        if(cost<bestLabel){best=point;bestLabel=cost;}
      }
      if(bestLabel>=100000)return Infinity;
      const length=segments.reduce((sum,[p,q])=>sum+Math.abs(q.x-p.x)+Math.abs(q.y-p.y),0);
      // Линия не должна проходить по заголовку группы или по чужой подписи.
      const crossesBox=(p,q,box)=>Math.min(p.x,q.x)<box.x+box.width/2&&Math.max(p.x,q.x)>box.x-box.width/2
        &&Math.min(p.y,q.y)<box.y+box.height/2&&Math.max(p.y,q.y)>box.y-box.height/2;
      const crossings=segments.reduce((sum,[p,q])=>sum+reserved.filter(box=>crossesBox(p,q,box)).length,0);
      let overlap=crossings*20000;
      for(const [p,q] of segments)for(const used of occupied){
        const points=used.points||[];
        for(let i=1;i<points.length;i++){
          const r=points[i-1],s=points[i];
          if(p.x===q.x&&r.x===s.x&&p.x===r.x)overlap+=Math.max(0,Math.min(Math.max(p.y,q.y),Math.max(r.y,s.y))-Math.max(Math.min(p.y,q.y),Math.min(r.y,s.y)));
          if(p.y===q.y&&r.y===s.y&&p.y===r.y)overlap+=Math.max(0,Math.min(Math.max(p.x,q.x),Math.max(r.x,s.x))-Math.max(Math.min(p.x,q.x),Math.min(r.x,s.x)));
        }
      }
      return {cost:length+overlap*5,label:best,points:path};
    };
    let winner=null;
    for(const path of candidates){
      const result=score(path);
      if(result===Infinity)continue;
      if(!winner||result.cost<winner.cost)winner=result;
    }
    if(!winner){
      const path=candidates.find(pathClear);
      if(!path)return {...orthogonalRoute(a,b,positions),width:labelWidth,height:labelHeight};
      const segments=path.slice(1).map((p,i)=>[path[i],p]);
      const [p,q]=segments.reduce((best,s)=>Math.abs(s[1].x-s[0].x)+Math.abs(s[1].y-s[0].y)>Math.abs(best[1].x-best[0].x)+Math.abs(best[1].y-best[0].y)?s:best);
      winner={points:path,label:{x:(p.x+q.x)/2,y:(p.y+q.y)/2}};
    }
    return {path:winner.points.map((p,i)=>`${i?'L':'M'} ${p.x} ${p.y}`).join(' '),label:winner.label,points:winner.points,width:labelWidth,height:labelHeight};
  }
  function arrowPath(points, radius=12, targetGap=7) {
    const route=points.filter((p,i)=>i===0||p.x!==points[i-1].x||p.y!==points[i-1].y).map(p=>({...p}));
    if(route.length<2)return '';
    const last=route[route.length-1], previous=route[route.length-2];
    const endLength=Math.hypot(last.x-previous.x,last.y-previous.y);
    const gap=Math.min(targetGap,endLength/3);
    last.x-=(last.x-previous.x)/endLength*gap;
    last.y-=(last.y-previous.y)/endLength*gap;
    let path=`M ${route[0].x} ${route[0].y}`;
    for(let i=1;i<route.length-1;i++){
      const a=route[i-1],b=route[i],c=route[i+1];
      const incoming=Math.hypot(b.x-a.x,b.y-a.y),outgoing=Math.hypot(c.x-b.x,c.y-b.y);
      const r=Math.min(radius,incoming/2,outgoing/2);
      const enter={x:b.x-(b.x-a.x)/incoming*r,y:b.y-(b.y-a.y)/incoming*r};
      const leave={x:b.x+(c.x-b.x)/outgoing*r,y:b.y+(c.y-b.y)/outgoing*r};
      path+=` L ${enter.x} ${enter.y} Q ${b.x} ${b.y} ${leave.x} ${leave.y}`;
    }
    return path+` L ${last.x} ${last.y}`;
  }

  function groupBounds(memberIds, positions, headerHeight=36, padding=24) {
    const members=memberIds.map(id=>positions[id]).filter(Boolean);
    if(!members.length)return null;
    const left=Math.min(...members.map(p=>p.x))-98-padding;
    const right=Math.max(...members.map(p=>p.x))+98+padding;
    const top=Math.min(...members.map(p=>p.y))-53-padding-headerHeight;
    const bottom=Math.max(...members.map(p=>p.y))+53+padding;
    return {x:left,y:top,width:right-left,height:bottom-top};
  }

  const api = {fitCamera, wrapLabel, edgeGeometry, placeLabel, wrapMeasured, isClick, fitTitle, orthogonalRoute, groupedRoute, groupBounds, arrowPath};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.GraphGeometry = api;
})(typeof window !== 'undefined' ? window : globalThis);
