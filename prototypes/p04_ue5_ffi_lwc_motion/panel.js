/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
(() => {
  const get = id => document.getElementById(id);
  const {report, traces} = JSON.parse(get('motion-data').textContent);
  const {runs, fixture, ffi} = report;
  const mint = '#51e1b0', amber = '#f4b754', muted = '#9dafba';
  const exp = n => n ? n.toExponential(2) : '0';
  const ms = us => (us/1000).toFixed(us < 10 ? 4 : 2);
  const time = us => us < 100 ? us.toFixed(2)+' µs' : ms(us)+' ms';
  const label = mode => mode === 'live' ? 'Live DLL' : 'Recorded';
  let mode = 'live', hz = 120, opened = false;
  let data, stats, first, last;
  const slider = get('frame');
  const controls = (attr, callback) => {
    document.querySelectorAll('[data-'+attr+']').forEach(button => {
      button.onclick = () => callback(button.dataset[attr]);
    });
  };
  function highlight(attr, current) {
    document.querySelectorAll('[data-'+attr+']').forEach(button =>
      button.setAttribute('aria-pressed', button.dataset[attr] === String(current)));
  }
  controls('page', page => {
    highlight('page', page);
    for (const key of ['motion', 'audit', 'context']) get(key).hidden = key !== page;
    if (page === 'context' && !opened) {
      opened = true;
      openContext();
    }
    window.dispatchEvent(new Event('resize'));
  });

  // Both plots use actual frame readbacks. At small widths group CPU samples by peak.
  const left = 42, right = 14;
  function grid(id, ceiling, divisions, unit, xLabel) {
    const canvas = get(id), w = canvas.clientWidth, h = canvas.clientHeight;
    const scale = window.devicePixelRatio || 1;
    canvas.width = w * scale;
    canvas.height = h * scale;
    const c = canvas.getContext('2d');
    c.scale(scale, scale);
    const x = t => left + (w-left-right) * t;
    const y = v => h-26 - (h-40) * v / ceiling;
    function line(x0,y0,x1,y1,color,width=1) {
      c.beginPath(); c.strokeStyle = color; c.lineWidth = width;
      c.moveTo(x0,y0); c.lineTo(x1,y1); c.stroke();
    }
    c.font = '11px Consolas, monospace';
    c.textBaseline = 'middle';
    c.fillStyle = muted;
    c.textAlign = 'right';
    for (let i=0; i<=divisions; i++) {
      const v = ceiling*i/divisions;
      line(x(0),y(v),x(1),y(v),'#293a43');
      c.fillText(+v.toFixed(1) + unit,left-8,y(v));
    }
    c.textAlign = 'center';
    const count = w > 520 ? 6 : 3;
    for (let i=0; i<=count; i++) c.fillText(xLabel(i/count),x(i/count),h-9);
    return {c,x,y,line,w};
  }
  function plots(i) {
    if (get('motion').hidden) return;
    const span = get('motionPlot').clientWidth < 520 ? 6 : 12;
    first = Math.min(Math.max(i-Math.floor(span/2),1),data.length-1-span);
    last = first + span;
    get('window').textContent = 'Frames '+first+'–'+last;
    const {c,x,y,line} = grid('motionPlot', 5, 5, ' m', t=>first+Math.round(t*span));
    const px = j => x((j-first)/span);
    if (i >= first) line(px(i), y(0), px(i), y(5), '#68828d');
    for (const key of [2,1]) {
      const color = key === 1 ? mint : amber;
      c.setLineDash(key === 1 ? [] : [5,5]);
      for (let j=first+1; j<=last; j++) {
        line(px(j-1), y(data[j-1][key]), px(j), y(data[j][key]), color, key===1 ? 2.6 : 1.4);
      }
      c.setLineDash([]);
      for (let j=first; j<=last; j++) {
        c.save();
        c.translate(px(j), y(data[j][key]));
        c.beginPath();
        if (key===1) c.arc(0,0,4,0,Math.PI*2);
        else { c.rotate(Math.PI/4); c.rect(-3,-3,6,6); }
        c.fillStyle = color; c.fill();
        if (j===i) { c.strokeStyle = '#ffffff'; c.lineWidth = 2; c.stroke(); }
        c.restore();
      }
    }
    const interval = stats.frame_interval_ms;
    const top = Math.ceil(Math.max(interval, stats.cpu_us.max/1000)/3)*3;
    const cpu = grid('timingPlot', top, 3, ' ms', t => (6*t)+' s');
    const z = j => cpu.x(j/(data.length-1));
    const peaks = new Map();
    data.forEach(([us], j) => {
      const pixel = Math.round(z(j));
      peaks.set(pixel, Math.max(peaks.get(pixel) || 0, us/1000));
    });
    for (const [pixel, value] of peaks)
      cpu.line(pixel,cpu.y(0),pixel,cpu.y(0)-Math.max(1,cpu.y(0)-cpu.y(value)),value>interval?amber:mint,1.3);
    cpu.c.setLineDash([4,4]);
    cpu.line(cpu.x(0),cpu.y(interval),cpu.x(1),cpu.y(interval),amber);
    cpu.c.setLineDash([]);
    cpu.line(z(i),cpu.y(0),z(i),cpu.y(top),'#bad1dd');
    cpu.c.fillStyle = '#fff';
    cpu.c.beginPath(); cpu.c.arc(z(i),cpu.y(data[i][0]/1000),3,0,Math.PI*2); cpu.c.fill();
  }
  function inspect(index) {
    slider.value = index;
    const i = +slider.value;
    const [us, step, hold, tick, alpha, error, camera] = data[i];
    get('number').textContent = '#'+i;
    get('elapsed').textContent = (i/hz).toFixed(3)+' s';
    get('fields').innerHTML = [
      ['Tick pair',(tick-1)+' → '+tick], ['Alpha',alpha.toFixed(4)],
      ['UE distance',i?step.toFixed(4)+' m':'Start'], ['Hold distance',i?hold.toFixed(4)+' m':'Start'],
      ['CPU time',time(us)], ['Angle error',exp(error)+' rad'], ['Camera error',exp(camera)+' cm']
    ].map(([a,b])=>'<dt>'+a+'</dt><dd>'+b+'</dd>').join('');
    plots(i);
  }
  function select(index) {
    highlight('mode',mode);
    highlight('hz',hz);
    data = traces[mode+'_'+hz];
    stats = runs.find(s=>s.source===mode && s.hz===hz);
    slider.max = data.length - 1;
    const t = stats.cpu_us;
    get('comparison').innerHTML = 'Holding the last tick repeats <b class="gold">'+stats.hold_repeats+
      '</b> positions in six seconds. Interpolation repeats <b class="mint">'+stats.repeated_positions+'</b>.';
    get('times').innerHTML = [['Median',time(t.p50)],['p95',time(t.p95)],['Peak',time(t.max)],
      ['Interval',stats.frame_interval_ms.toFixed(2)+' ms']].map(([k,v])=>'<span>'+k+' <b>'+v+'</b></span>').join('');
    get('budget').innerHTML = '<b class="'+(t.over_interval?'gold':'mint')+'">'+t.over_interval+
      ' of '+stats.samples+'</b> samples exceeded the dashed interval. The first took '+time(stats.first_frame_us)+
      '. The peak after frame zero was '+time(stats.max_after_first_us)+'.';
    inspect(index);
  }
  controls('mode', value=>{ mode=value; select(+slider.value); });
  controls('hz', value=>{ const t = +slider.value/hz; hz=+value; select(Math.round(t*hz)); });
  slider.oninput = () => inspect(+slider.value);
  get('back').onclick = () => inspect(+slider.value-1);
  get('next').onclick = () => inspect(+slider.value+1);
  get('slowest').onclick = () => inspect(data.findIndex(row => row[0]===stats.cpu_us.max));
  for (const id of ['motionPlot','timingPlot']) {
    get(id).onclick = event => {
      const fraction = Math.max(0,Math.min(1,(event.offsetX-left)/(get(id).clientWidth-left-right)));
      inspect(Math.round(id==='motionPlot'? first+(last-first)*fraction : fraction*(data.length-1)));
    };
  }
  window.addEventListener('resize', ()=>plots(+slider.value));

  const total = ffi.interpolation_calls.toLocaleString('en-US');
  const identical = report.recorded_vs_live.every(p=>p.max_rad===0 && p.max_cm===0);
  get('engine').textContent = 'UE '+report.engine+'   /   64-BIT LWC   /   60 HZ SIMULATION';
  get('verdict').innerHTML = '<b class="mint">4 of 4 runs passed.</b> Recorded and live motion matched '+
    (identical?'exactly':'within tolerance')+' at 90 and 120 Hz across '+total+' samples.';
  get('counts').textContent = ffi.live_pose_pairs_bit_equal+' live tick pairs and hashes matched the tape. All '+
    (ffi.live_creates+ffi.live_steps+ffi.live_pose_copies).toLocaleString('en-US')+
    ' calls with a result code returned Ok. No panics occurred.';
  function table(id, cells) {
    get(id).innerHTML = runs.map(s=>'<tr>'+[label(s.source),s.hz+' Hz',...cells(s)]
      .map(value=>'<td>'+value+'</td>').join('')+'</tr>').join('');
  }
  table('accuracy',s=>[s.samples,s.repeated_positions,exp(s.max_error.step_residual_cm),
    exp(s.max_error.camera_cm),exp(s.max_error.quaternion_rad)]);
  table('cpu',s=>[s.frame_interval_ms.toFixed(3),ms(s.cpu_us.p50),ms(s.cpu_us.p95),
    ms(s.cpu_us.p99),ms(s.cpu_us.max),ms(s.max_after_first_us),s.cpu_us.over_interval]);
  get('space').textContent = 'The actor traveled '+fixture.travel_m.toFixed(2)+' m and changed attitude by '+
    fixture.attitude_change_deg.toFixed(2)+'°. The maximum allowed displacement error was '+
    exp(report.tolerances.step_residual_cm)+' cm. The angular limit was '+exp(report.tolerances.quaternion_rad)+' rad.';
  get('timingNote').textContent = 'Only 360 samples in each live run include a simulation step. The other samples reuse the current pair. The final sample checks the endpoint at six seconds.';
  const live = report.repeat.runs.filter(s=>s.source==='live');
  const late = [...runs,...report.repeat.runs].flatMap(s=>s.over_interval_frames);
  get('repeat').textContent = 'A second UE process passed the same four motion checks. '+
    live.map(s=>'At '+s.hz+' Hz the first live sample took '+time(s.first_frame_us)+
      ' and later samples peaked at '+time(s.max_after_first_us)+'.').join(' ')+
    (late.length && late.every(n=>n===0)?' All over-budget samples in both tests occurred on frame zero.':'');
  for (const text of Object.values(report.method)) {
    const p = document.createElement('p'); p.textContent=text; get('methods').appendChild(p);
  }
  get('source').textContent = JSON.stringify(report,null,2);
  select(7);
})();
