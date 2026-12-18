/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
(() => {
  const get = id => document.getElementById(id);
  const {report, pairs} = JSON.parse(get('results').textContent);
  const payload = JSON.parse(get('ocs-review-payload').textContent);
  pairs.groove = [payload.browser_shot, payload.ue5_shot];
  const a = report.assets;
  const sum = key => a.reduce((total, item) => total + item[key], 0);
  get('pass').textContent = '✓ ' + sum('native_field_count') + ' fields retained';
  get('engine').textContent = report.engine.split('-')[0] + ' · Interchange';
  const {web,ue} = report.visual.captures;
  const delta = sample => '+' + (sample.lower - sample.upper).toFixed(1);
  const notes = {
    groove: ['Below LG UP, the lower inner edge catches the light in both views. The groove reads as recessed.',
      'Luma difference   A  ' + delta(web) + '   /   B  ' + delta(ue)],
    gear: ['Both views show glossy lenses against matte paint. UE gives the lenses stronger highlights and the amber handle a more opaque finish.',
      '3 linear ORM maps'],
    hero: ['Compare the broad highlight on the pale grip with the dark, satin housing. The highlight is brighter in UE.',
      '3 normal maps · green flipped once']
  };
  function choose(attr, activate) {
    const buttons = document.querySelectorAll('[data-' + attr + ']');
    for (const button of buttons) button.onclick = () => {
      for (const b of buttons) b.setAttribute('aria-pressed', String(b === button));
      activate(button.dataset[attr]);
    };
  }
  choose('page', target => {
    for (const name of ['compare','audit','blockout']) get(name).hidden = name !== target;
    window.scrollTo(0,0);
    window.dispatchEvent(new Event('resize'));
  });
  function show(view) {
    const [left,right] = pairs[view];
    get('web').src = left;
    get('ue').src = right;
    get('finding').textContent = notes[view][0];
    get('measure').textContent = notes[view][1];
  }
  choose('view',show);
  show('groove');
  const slider = get('slider').querySelector('input');
  slider.oninput = () => get('pair').style.setProperty('--split',slider.value + '%');
  get('wipe').onclick = () => {
    const enabled = get('pair').classList.toggle('wiping');
    get('wipe').setAttribute('aria-pressed',String(enabled));
    get('slider').hidden = !enabled;
    get('wipe').textContent = enabled ? 'Side by side' : 'A/B wipe';
  };
  const row = (table, values) => {
    const r = table.insertRow();
    for (const v of values) r.insertCell().textContent = v;
  };
  for (const [index, asset] of a.entries()) {
    const name = index ? 'F-5E panel' : 'Two-seat blockout';
    row(get('counts'), [name, asset.mesh_reimports + ' / ' + asset.mesh_imports, asset.fields.ocs_control_id,
      asset.native_field_count, asset.material_slots, Object.keys(asset.display_bindings).length]);
    const section = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = name + ' · ' + asset.fields.ocs_control_id + ' controls';
    section.append(summary);
    const table = document.createElement('table');
    table.innerHTML = '<thead><tr><th>Mesh</th><th>ID</th><th>Kind</th><th>Seat</th><th>Axis</th><th>Range (°)</th><th>Detents</th></tr></thead>';
    const body = table.createTBody();
    for (const [mesh, node] of Object.entries(asset.nodes)) {
      const t = node.native_tags;
      if (t.ocs_control_id) row(body, [mesh,t.ocs_control_id,t.ocs_control_kind,t.ocs_seat_id,
        t.ocs_axis ?? '—',t.ocs_range_deg ?? '—',t.ocs_detents ?? '—']);
    }
    section.append(table);
    get('fields').append(section);
  }
  get('error').textContent = 'Maximum bounds error ' +
    Math.max(...a.map(item => item.max_bounds_error_uu)).toFixed(8) + ' UU across ' + sum('mesh_imports') + ' meshes.';
  get('provenance').textContent = 'UE ' + report.engine + '  ·  ' + a[0].translator +
    '  ·  Original assets by Max Shpungin, CC BY-NC 4.0';
})();
