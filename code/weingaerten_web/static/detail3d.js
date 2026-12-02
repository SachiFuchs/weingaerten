// /haus3d: detail & photos side panel (tabs Details | Fotos, iframe, splitter drag, <|> collapse, hover tooltip links)
const Detail3d = (function () {
  const main = document.querySelector('main'), split = document.getElementById('split3d'), panel = document.getElementById('detail3d');
  const frame = document.getElementById('detailframe'), toggle = document.getElementById('detailtoggle');
  const photoDetail = document.getElementById('photodetail3d');
  const box = document.getElementById('details3d'), photoBox = document.getElementById('fotos3d');
  const tabBtns = document.querySelectorAll('#detailtabs3d .ptab');
  const detailPane = document.getElementById('detailpane3d'), photoPane = document.getElementById('photopane3d');

  // #tip comes after main in the page frame, so it is looked up on first use
  let tipEl = null;
  const T = () => { if (!tipEl) { tipEl = document.getElementById('tip'); tipEl.addEventListener('pointerleave', () => idle()); } return tipEl; };
  let frozen = false, timer = 0;
  let width = Math.round(main.clientWidth * 0.4), collapsed = false, tab = 'details';
  const clamp = w => Math.max(280, Math.min(w, main.clientWidth * 0.7));

  function syncTabs() {
    tabBtns.forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
    if (detailPane) detailPane.classList.toggle('on', tab === 'details');
    if (photoPane) photoPane.classList.toggle('on', tab === 'photos');
  }

  function apply() {
    const on = !!(box && box.checked) || !!(photoBox && photoBox.checked);
    split.style.display = on ? 'block' : 'none';
    panel.style.display = on ? 'flex' : 'none';
    panel.style.width = (collapsed ? 0 : clamp(width)) + 'px';
    syncTabs();
  }

  function setTab(nextTab) {
    tab = nextTab === 'photos' ? 'photos' : 'details';
    if (tab === 'photos' && photoBox) photoBox.checked = true;
    if (tab === 'details' && box) box.checked = true;
    collapsed = false;
    apply();
  }

  if (box) box.onchange = () => {
    if (box.checked) { tab = 'details'; collapsed = false; }
    else if (photoBox && photoBox.checked) tab = 'photos';
    apply();
  };
  if (photoBox) photoBox.onchange = () => {
    if (photoBox.checked) { tab = 'photos'; collapsed = false; }
    else if (box && box.checked) tab = 'details';
    apply();
  };
  tabBtns.forEach(b => {
    b.onclick = () => {
      tab = b.dataset.tab === 'photos' ? 'photos' : 'details';
      if (tab === 'photos' && photoBox) photoBox.checked = true;
      if (tab === 'details' && box) box.checked = true;
      collapsed = false;
      apply();
    };
  });

  toggle.onclick = e => { e.stopPropagation(); collapsed = !collapsed; apply(); };
  split.addEventListener('pointerdown', e => {
    if (e.target === toggle) return;
    split.setPointerCapture(e.pointerId);
    frame.style.pointerEvents = 'none';
    const move = ev => { collapsed = false; width = clamp(main.getBoundingClientRect().right - ev.clientX); apply(); };
    const up = () => { split.removeEventListener('pointermove', move); split.removeEventListener('pointerup', up); frame.style.pointerEvents = ''; };
    split.addEventListener('pointermove', move);
    split.addEventListener('pointerup', up);
  });

  function open(url) {
    if (photoDetail) photoDetail.style.display = 'none';
    frame.style.display = 'block';
    frame.removeAttribute('srcdoc');
    frame.src = url;
    tab = 'details';
    if (box) box.checked = true;
    collapsed = false;
    apply();
    idle();
  }

  function openPhoto(renderFn) {
    if (!photoDetail) return;
    frame.style.display = 'none';
    photoDetail.style.display = 'flex';
    if (typeof renderFn === 'function') renderFn(photoDetail);
    tab = 'details';
    if (box) box.checked = true;
    collapsed = false;
    apply();
    idle();
  }

  function unfreeze() { clearTimeout(timer); frozen = false; T().classList.remove('live'); }
  function idle() { unfreeze(); hideTip(); }

  function live(links) {
    unfreeze();
    const tip = T();
    if (links.length) {
      const d = document.createElement('div'); d.className = 'tiplinks';
      links.forEach(([label, url]) => {
        const a = document.createElement('a'); a.textContent = label; a.href = url;
        a.onclick = e => { e.preventDefault(); open(url); };
        d.appendChild(a);
      });
      tip.appendChild(d);
    }
    timer = setTimeout(() => { if (tip.style.display === 'block') { frozen = true; tip.classList.add('live'); } }, 300);
  }

  function held(e) {
    if (!frozen) return false;
    const r = T().getBoundingClientRect();
    const dx = Math.max(r.left - e.clientX, 0, e.clientX - r.right), dy = Math.max(r.top - e.clientY, 0, e.clientY - r.bottom);
    if (Math.hypot(dx, dy) <= 40) return true;
    unfreeze();
    return false;
  }

  const inTip = n => !!(n && T().contains(n));
  addEventListener('keydown', e => { if (e.key === 'Escape') idle(); });
  apply();
  return { open, openPhoto, setTab, live, held, idle, inTip };
})();
