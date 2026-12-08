(function () {
  "use strict";
  const loader = document.querySelector("#halo-loading");
  if (!loader) return;
  const startedAt = performance.now();
  const minimumVisibleMs = 3000;
  let readyRequested = false;
  let finished = false;
  let revealTimer;
  let failsafeTimer;
  function finish() {
    if (finished) return;
    finished = true;
    window.clearTimeout(revealTimer);
    window.clearTimeout(failsafeTimer);
    loader.classList.add("is-ready");
  }
  function ready() {
    if (readyRequested || finished) return;
    readyRequested = true;
    const remaining = Math.max(0, minimumVisibleMs - (performance.now() - startedAt));
    revealTimer = window.setTimeout(finish, remaining);
  }
  if (document.querySelector("#task-form")) {
    if (window.haloReady) ready();
    else window.addEventListener("halo:ready", ready, { once: true });
  } else if (document.readyState === "complete") ready();
  else window.addEventListener("load", ready, { once: true });
  failsafeTimer = window.setTimeout(finish, 12000);
  for (const brand of document.querySelectorAll(".brand")) {
    brand.addEventListener("click", event => {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      window.location.reload();
    });
  }
})();
