/* Filter the static parts index. No requests, storage, or serial-number lookup. */
(function () {
  'use strict';
  const get = id => document.getElementById(id);
  const root = get('parts-index');
  if (!root) return;
  const controls = get('parts-controls');
  const search = get('parts-search');
  const model = get('parts-model');
  const category = get('parts-category');
  const count = get('parts-count');
  const empty = get('parts-empty');
  const reset = get('parts-reset');
  const more = get('parts-more');
  const pageSize = 24;
  let limit = pageSize;
  const format = new Intl.NumberFormat(document.documentElement?.lang || 'en');
  const keys = ['q', 'model', 'category'];
  const rows = Array.from(root.querySelectorAll('[data-part-code]'), el => ({
    el, code: el.dataset.partCode,
    related: el.dataset.partPairs.split(' ').map(item => item.split(':'))
  }));
  const options = select => new Map(Array.from(select.options, option => [option.value, option.textContent]));
  const models = options(model);
  const categories = options(category);
  const normalize = value => value.toUpperCase().replace(/[\s-]/g, '');

  function show(el, visible) {
    if (el.hidden === visible) el.hidden = !visible;
  }

  function render(anchor = '', focusAt = 0) {
    const query = normalize(search.value);
    const m = model.value;
    const c = category.value;
    const matches = [];
    for (const row of rows) {
      if ((!query || row.code.includes(query)) && (!m && !c || row.related.some(accepts))) matches.push(row);
      else show(row.el, false);
    }
    function accepts([modelId, categoryId]) {
      return (!m || modelId === m) && (!c || categoryId === c);
    }
    function summarize(pairs, field, labels) {
      return Array.from(new Set(pairs.map(pair => labels.get(pair[field])))).join(', ');
    }
    if (anchor) {
      const position = matches.findIndex(row => row.code === anchor);
      limit = Math.max(limit, Math.ceil((position + 1) / pageSize) * pageSize);
    }
    matches.forEach((row, i) => {
      show(row.el, i < limit);
      if (i >= limit) return;
      const available = m || c ? row.related.filter(accepts) : row.related;
      for (const [selector, value] of [
        ['.part-summary', summarize(available, 1, categories)],
        ['.part-summary-models', summarize(available, 0, models)]
      ]) {
        const node = row.el.querySelector(selector);
        if (node.textContent !== value) node.textContent = value;
      }
    });
    root.classList.toggle('parts-single', matches.length === 1);
    const shown = Math.min(matches.length, limit);
    const partial = shown < matches.length;
    const status = (partial ? count.dataset.partial : count.dataset.format)
      .replace('{shown}', format.format(shown)).replace('{count}', format.format(matches.length));
    if (count.textContent !== status) count.textContent = status;
    show(empty, !matches.length);
    show(reset, Boolean(search.value || m || c));
    if (focusAt && matches[focusAt]) matches[focusAt].el.querySelector('.part-code').focus();
    show(more, partial);
  }

  const anchorCode = () => /^#fru-([A-Z0-9]+)$/.exec(window.location.hash)?.[1];

  function restore() {
    if (typeof URLSearchParams === 'function') {
      const params = new URLSearchParams(window.location.search);
      search.value = (params.get('q') || '').slice(0, 32);
      const m = params.get('model');
      const c = params.get('category');
      model.value = models.has(m) ? m : '';
      category.value = categories.has(c) ? c : '';
    }
    limit = pageSize;
    render(anchorCode());
  }

  function write(method) {
    if (!window.history || typeof window.history[method] !== 'function') return;
    const loc = window.location;
    const unrelated = loc.search.slice(1).split('&').filter(pair => {
      if (!pair) return false;
      try { return !keys.includes(decodeURIComponent(pair.split('=', 1)[0].replace(/\+/g, ' '))); }
      catch (_) { return true; }
    });
    const values = [search.value.slice(0, 32), model.value, category.value];
    try {
      for (let i = 0; i < keys.length; i += 1) {
        if (values[i]) unrelated.push(keys[i] + '=' + encodeURIComponent(values[i]));
      }
      const query = unrelated.length ? '?' + unrelated.join('&') : '';
      const hash = /^#fru-[A-Z0-9]+$/.test(loc.hash) ? '' : loc.hash;
      if (query !== loc.search || hash !== loc.hash) window.history[method](null, '', loc.pathname + query + hash);
    } catch (_) { /* Filtering still works where History writes are restricted. */ }
  }

  function update(method) {
    limit = pageSize;
    render();
    write(method);
  }
  restore();
  controls.hidden = false;
  search.addEventListener('input', () => update('replaceState'));
  function select() { update('pushState'); }
  model.addEventListener('change', select);
  category.addEventListener('change', select);
  reset.addEventListener('click', () => {
    search.value = model.value = category.value = '';
    if (typeof search.focus === 'function') search.focus();
    select();
  });
  more.addEventListener('click', () => {
    const firstNew = limit;
    limit += pageSize;
    render('', firstNew);
  });
  window.addEventListener('popstate', restore);
}());
