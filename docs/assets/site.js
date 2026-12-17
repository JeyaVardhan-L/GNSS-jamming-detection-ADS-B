// Top bar gets its hairline once the page is scrolled.
(function () {
  var bar = document.querySelector('.topbar');
  if (!bar) return;
  var on = function () { bar.classList.toggle('scrolled', window.scrollY > 4); };
  window.addEventListener('scroll', on, { passive: true });
  on();
})();
