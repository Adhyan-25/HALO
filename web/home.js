"use strict";

const routingDemo = document.querySelector("#routing-demo");
function openLinkedRoutingDemo() {
  if (location.hash !== "#routing-demo") return;
  routingDemo.open = true;
  routingDemo.scrollIntoView();
}
openLinkedRoutingDemo();
window.addEventListener("hashchange", openLinkedRoutingDemo);

const policy = document.querySelector("#sample-policy");
const steps = document.querySelector(".screen-log");
const output = document.querySelector(".screen-output");
document.querySelector(".demo-controls").hidden = false;
policy.addEventListener("change", () => {
  steps.hidden = true;
  output.textContent = "";
});
document.querySelector("#dispatch").addEventListener("click", () => {
  const localOnly = policy.value === "local";
  document.querySelector("#retry-result").textContent = localOnly
    ? "The local-only policy stops here."
    : "A connected cloud model fills in the missing steps.";
  output.textContent = localOnly
    ? "Local check failed. Cloud retry skipped."
    : "Task completed. Model assessment passed.";
  steps.hidden = false;
});

// Measure the sticky header for section links without moving the hero artwork.
const homeHeader = document.querySelector(".home-page > .halo-header");
if (homeHeader) {
  const measureHeader = () => document.documentElement.style.setProperty(
    "--home-header-height", homeHeader.getBoundingClientRect().height + "px"
  );
  measureHeader();
  if (typeof ResizeObserver === "function") new ResizeObserver(measureHeader).observe(homeHeader);
  else window.addEventListener("resize", measureHeader);
}
