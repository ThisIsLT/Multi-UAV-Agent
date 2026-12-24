(() => {
  'use strict';
  const { cities, unit, viewport } = window.FLEET_CITIES;
  const get = id => document.getElementById(id);
  const cityButtons = [...document.querySelectorAll('[data-city]')];
  const degrees = value => value.toFixed(1) + '°';
  const source = view => '../assets/cities/' + view.file;
  const time = value => {
    if (typeof value === 'string') return value === 'golden' ? 'Golden hour' : 'Midday';
    const minutes = Math.round(value * 60);
    return [Math.floor(minutes / 60), minutes % 60].map(i => String(i).padStart(2,'0')).join(':') + ' JST';
  };
  let city, current;
  function update(address = true) {
    const view = city.views[current];
    if (address) {
      const url = new URL(location.href);
      url.searchParams.set('city', city.id);
      url.searchParams.set('view', view.id);
      url.hash = '';
      try { history.replaceState({}, '', url); } catch { /* File previews can restrict history. */ }
    }
    document.title = city.title + ' · Scene gallery · Multi-UAV-Agent';
    for (const button of cityButtons) button.setAttribute('aria-pressed', String(button.dataset.city === city.id));
    [...get('strip').children].forEach((button, i) => button.setAttribute('aria-pressed', String(current === i)));
    const tokyo = city.id === 'tokyo';
    get('scene').src = source(view);
    get('scene').alt = view.alt;
    get('large').href = source(view);
    get('place').textContent = city.district + '  /  ' + (current + 1) + ' of ' + city.views.length;
    get('shot').textContent = view.title;
    get('note').textContent = view.alt;
    const { actual, angles, sha256, display } = window.FLEET_CAPTURES[view.file];
    const rows = [
      ['Position (m)', view.from.join(', ')],
      ['Look point (m)', view.at.join(', ')],
      ['True bearing', angles.bearingDeg === null ? 'Vertical view' : degrees(angles.bearingDeg)],
      ['Elevation', degrees(angles.elevationDeg)],
      ['Vertical FOV', view.fov + '°'],
      ['Lighting', time(view.time)]
    ];
    get('metrics').replaceChildren(...rows.map(([key,value]) => {
      const div = document.createElement('div');
      const term = document.createElement('dt'), detail = document.createElement('dd');
      term.textContent = key;
      detail.textContent = value;
      div.append(term,detail);
      return div;
    }));
    const pose = {
      city:city.id, unit, gridNorthDeg:city.gridNorthDeg, frame:city.frame,
      origin:city.origin, vertical:city.vertical, ...(tokyo ? {lon:city.lon, lat:city.lat} : {}),
      view, actual, angles, viewport, sha256, display, renderer:city.renderer, upstream:city.upstream,
      revision:city.revision, revisionScope:city.revisionScope, author:city.author
    };
    get('pose').href = 'data:application/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(pose,null,2) + '\n');
    get('pose').download = city.id + '-' + view.id + '.json';
    get('record').href = 'records/' + view.file + '.json';
    get('live').href = city.demo;
    get('frame').textContent = tokyo
      ? 'Tokyo uses east, up and south axes around Tokyo Station. Height follows the Tokyo Peil datum. The local renderer streams 256 m tiles from a compiled city model.'
      : 'New York uses grid east, up and grid south at Fifth Avenue and 42nd Street. Grid north is 29.02° clockwise from true north. These previews use a lightweight WebGL 2 renderer with the original geographic layers.';
    get('topCredit').textContent = tokyo
      ? 'Procedural Tokyo · Yong Su · Project PLATEAU (MLIT Japan) · GSI ·'
      : 'Slop New York · Mr.doob · NYC Open Data · Multi-UAV-Agent rendering ·';
  }
  function selectCity(next, viewId, address = true) {
    city = cities.find(c => c.id === next) || cities[0];
    current = Math.max(0, city.views.findIndex(v => v.id === viewId));
    get('strip').replaceChildren(...city.views.map((v,i) => {
      const button = document.createElement('button'), img = document.createElement('img');
      button.type = 'button';
      img.src = source(v);
      img.alt = '';
      button.append(img, document.createTextNode(v.title));
      button.addEventListener('click', () => { current = i; update(); });
      return button;
    }));
    update(address);
  }
  get('strip').addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const n = city.views.length;
    const i = [...get('strip').children].indexOf(event.target);
    const next = { ArrowLeft:(i+n-1)%n, ArrowRight:(i+1)%n, Home:0, End:n-1 }[event.key];
    if (i < 0 || !Number.isInteger(next)) return;
    event.preventDefault();
    current = next;
    update();
    get('strip').children[current].focus();
  });
  get('scene').addEventListener('error', () => {
    get('loadError').hidden = false;
    get('large').hidden = true;
  });
  get('scene').addEventListener('load', () => {
    get('loadError').hidden = true;
    get('large').hidden = false;
  });
  cityButtons.forEach(button => button.addEventListener('click', () => {
    if (button.dataset.city !== city.id) selectCity(button.dataset.city);
  }));
  const params = new URLSearchParams(location.search);
  selectCity(params.get('city'),params.get('view'),false);
})();
