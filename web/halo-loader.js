(function () {
  "use strict";
  const loader = document.querySelector("#halo-loading");
  if (!loader) return;
  function ready() { loader.classList.add("is-ready"); }
  if (document.querySelector("#task-form")) {
    if (window.haloReady) ready();
    else window.addEventListener("halo:ready", ready, { once: true });
  } else if (document.readyState === "complete") ready();
  else window.addEventListener("load", ready, { once: true });
  window.setTimeout(ready, 8000);
  for (const brand of document.querySelectorAll(".brand")) {
    brand.addEventListener("click", event => {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      window.location.reload();
    });
  }
})();
