(() => {
  'use strict';
  const { cities } = window.FLEET_CITIES;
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
    get('place').textContent = city.district + '  /  0' + (current + 1);
    get('shot').textContent = view.title;
    get('note').textContent = view.alt;
    const [x,y,z] = view.at.map((v,i) => v - view.from[i]);
    const bearing = (360 + city.gridNorthDeg + Math.atan2(x,-z) * 180 / Math.PI) % 360;
    const rows = [
      ['Position (m)', view.from.join(', ')],
      ['Look point (m)', view.at.join(', ')],
      ['True bearing', degrees(bearing)],
      ['Elevation', degrees(Math.atan2(y,Math.hypot(x,z)) * 180 / Math.PI)],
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
    get('pose').href = 'data:application/json;charset=utf-8,' + encodeURIComponent(
      JSON.stringify({city:city.id,gridNorthDeg:city.gridNorthDeg,view},null,2) + '\n');
    get('pose').download = city.id + '-' + view.id + '.json';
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
    const change = { ArrowLeft:-1, ArrowRight:1 }[event.key];
    if (!change) return;
    event.preventDefault();
    current = (current + change + city.views.length) % city.views.length;
    update();
    get('strip').children[current].focus();
  });
  cityButtons.forEach(button => button.addEventListener('click', () => {
    if (button.dataset.city !== city.id) selectCity(button.dataset.city);
  }));
  const params = new URLSearchParams(location.search);
  selectCity(params.get('city'),params.get('view'),false);
})();

