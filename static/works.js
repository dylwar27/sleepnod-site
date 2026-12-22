/* Works page: filter by medium, show twelve at a time, load more near the end of the list.
   Without this script the page shows every work and hides the filter buttons. */
(function () {
  var section = document.querySelector('[data-works]');
  if (!section) return;
  var rows = Array.prototype.slice.call(section.querySelectorAll('li[data-kind]'));
  var chipBox = section.querySelector('[data-chips]');
  var chips = Array.prototype.slice.call(chipBox.querySelectorAll('button[data-pick]'));
  var countLine = section.querySelector('[data-count-line]');
  var moreBox = section.querySelector('[data-more]');
  var moreButton = moreBox.querySelector('button');
  var endLine = section.querySelector('[data-end-line]');
  var step = parseInt(section.getAttribute('data-step'), 10) || 12;
  var countWords = section.getAttribute('data-count');
  var endWords = section.getAttribute('data-end');
  var kinds = chips.map(function (c) { return c.getAttribute('data-pick'); });
  var kind = 'all';
  var count = step;
  var watcher = null;

  function fill(words, shown, total) {
    return words.split('{shown}').join(shown).split('{total}').join(total);
  }

  function picked() {
    return rows.filter(function (r) { return kind === 'all' || r.getAttribute('data-kind') === kind; });
  }

  function draw() {
    var matching = picked();
    var shown = Math.min(count, matching.length);
    rows.forEach(function (r) { r.hidden = true; });
    matching.slice(0, shown).forEach(function (r) { r.hidden = false; });
    countLine.textContent = fill(countWords, shown, matching.length);
    endLine.textContent = fill(endWords, shown, matching.length);
    moreBox.hidden = shown >= matching.length;
    endLine.hidden = shown < matching.length;
    chips.forEach(function (c) {
      var on = c.getAttribute('data-pick') === kind;
      c.setAttribute('aria-pressed', on ? 'true' : 'false');
      c.classList.toggle('sn-chip-on', on);
    });
    if (watcher) { watcher.unobserve(moreBox); watcher.observe(moreBox); }
  }

  /* byHand: the button was pressed. Otherwise the page loaded more because the reader neared the end. */
  function more(byHand) {
    var hadFocus = document.activeElement === moreButton;
    var firstNew = picked()[count];
    count += step;
    draw();
    if (byHand === true && firstNew) {
      /* The new rows sit above the button, so put the keyboard on the first of them. */
      firstNew.setAttribute('tabindex', '-1');
      firstNew.focus();
    } else if (hadFocus && moreBox.hidden) {
      endLine.focus();
    }
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      kind = c.getAttribute('data-pick');
      count = step;
      draw();
      if (window.history && history.replaceState) {
        history.replaceState(null, '', kind === 'all' ? location.pathname : '?kind=' + kind);
      }
    });
  });
  moreButton.addEventListener('click', function () { more(true); });

  var asked = /[?&]kind=([a-z]+)/.exec(location.search);
  if (asked) {
    var want = asked[1].replace(/s$/, '');
    if (kinds.indexOf(want) !== -1) kind = want;
  }

  chipBox.hidden = false;
  if ('IntersectionObserver' in window) {
    watcher = new IntersectionObserver(function (entries) {
      if (entries.some(function (e) { return e.isIntersecting; })) more();
    }, { rootMargin: '200px' });
  }
  draw();
})();
