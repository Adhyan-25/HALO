(() => {
  const root = document.documentElement;
  const progress = document.querySelector(".scroll-progress");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const revealItems = [...document.querySelectorAll(".reveal")];

  if ("IntersectionObserver" in window && !reducedMotion.matches) {
    const observer = new IntersectionObserver(entries => {
      for (const { target, isIntersecting } of entries) target.classList.toggle("visible", isIntersecting);
    }, { threshold: 0.06, rootMargin: "0px 0px -6% 0px" });
    revealItems.forEach((item, index) => {
      item.classList.add("reveal-ready");
      const siblings = [...item.parentElement.children].filter(child => child.classList.contains("reveal"));
      item.style.setProperty("--reveal-delay", `${Math.min(Math.max(siblings.indexOf(item), 0), 4) * 55}ms`);
      observer.observe(item);
    });
  }

  const particlesHost = document.createElement("div");
  particlesHost.className = "why-particles";
  particlesHost.setAttribute("aria-hidden", "true");
  for (let index = 0; index < 18; index += 1) {
    const particle = document.createElement("i");
    particle.style.setProperty("--px", `${(index * 47 + 9) % 100}%`);
    particle.style.setProperty("--ps", `${index % 4 === 0 ? 3 : 2}px`);
    particle.style.setProperty("--pd", `${7 + (index % 6) * 1.7}s`);
    particle.style.setProperty("--pdelay", `${-((index * 1.73) % 13)}s`);
    particle.style.setProperty("--drift", `${((index * 19) % 36) - 18}px`);
    particlesHost.append(particle);
  }
  document.querySelector(".why-hero")?.append(particlesHost);

  let scrollFrame = 0;
  function updateProgress() {
    scrollFrame = 0;
    if (!progress) return;
    const max = document.documentElement.scrollHeight - window.innerHeight;
    progress.style.transform = `scaleX(${max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0})`;
  }
  window.addEventListener("scroll", () => {
    if (!scrollFrame) scrollFrame = requestAnimationFrame(updateProgress);
  }, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();

  const fields = Object.fromEntries([
    "budget", "requests", "input-tokens", "output-tokens", "workload", "hardware", "preference", "in-rate", "out-rate"
  ].map(name => [name, document.querySelector(`#sim-${name}`)]));
  const out = id => document.querySelector(`#${id}`);
  const money = new Intl.NumberFormat(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 2 });
  const number = new Intl.NumberFormat();
  const bars = ["local", "free", "paid", "premium"].map(name => out(`sim-${name}-bar`));
  const shares = ["local", "free", "paid", "premium"].map(name => out(`sim-${name}-share`));

  function updateScenario() {
    if (!fields.budget) return;
    const value = key => Math.max(0, Number(fields[key].value) || 0);
    const workload = fields.workload.value;
    const preference = fields.preference.value;
    const hardware = fields.hardware.value;
    let local = hardware === "none" ? 0 : hardware === "modest" ? .17 : .34;
    if (workload === "light") local += .1;
    if (workload === "deep") local -= .09;
    let free = preference === "free" ? .49 : preference === "balanced" ? .34 : .16;
    let premium = workload === "deep" ? .17 : .08;
    if (preference === "paid") premium += .12;
    if (preference === "free") premium *= .5;
    local = Math.min(Math.max(local, 0), .7);
    let paid = Math.max(0, 1 - local - free - premium);
    if (paid < 0) {
      free = Math.max(0, free + paid);
      paid = 0;
    }
    const proportions = [local, free, paid, premium];
    const sum = proportions.reduce((total, share) => total + share, 0) || 1;
    const normalized = proportions.map(share => share / sum);
    const monthlyRequests = value("requests") * 30;
    const inputTokens = value("input-tokens");
    const outputTokens = value("output-tokens");
    const paidCostPerRequest = (normalized[2] * (inputTokens * value("in-rate") + outputTokens * value("out-rate"))
      + normalized[3] * 2 * (inputTokens * value("in-rate") + outputTokens * value("out-rate"))) / 1e6;
    const projectedSpend = monthlyRequests * paidCostPerRequest;
    const budget = value("budget");
    const affordableRequests = paidCostPerRequest > 0 ? Math.floor(budget / paidCostPerRequest) : monthlyRequests;
    const capacity = Math.min(monthlyRequests, affordableRequests);
    const neededTokens = monthlyRequests * (inputTokens + outputTokens);
    out("sim-spend").textContent = money.format(projectedSpend);
    bars.forEach((bar, index) => {
      bar.className = `sim-${["local", "free", "paid", "premium"][index]}`;
      bar.style.width = `${normalized[index] * 100}%`;
    });
    shares.forEach((share, index) => { share.textContent = `${Math.round(normalized[index] * 100)}%`; });
    out("sim-capacity").textContent = `${number.format(capacity)} of ${number.format(monthlyRequests)} requests fit the scenario budget · ${number.format(neededTokens)} estimated task tokens / month`;
    const rateNote = `Using your example rates (${money.format(value("in-rate"))} input / ${money.format(value("out-rate"))} output per million tokens), the scenario projects ${money.format(projectedSpend)} in paid inference.`;
    const budgetNote = projectedSpend > budget ? ` That is ${money.format(projectedSpend - budget)} above the entered monthly budget; the capacity estimate shows how many could fit.` : ` The projected paid share is within the entered monthly budget.`;
    const tradeoff = hardware === "none" ? "No local model is included. A local option may lower API use, but needs compatible hardware and can be slower." : workload === "deep" ? "Long reasoning may use more compute and output tokens; a modest local model may not match a stronger cloud model's quality." : "Local and free routes can reduce estimated paid volume, but availability, capability, speed and quality are not guaranteed.";
    out("sim-tradeoff").textContent = `${rateNote}${budgetNote} ${tradeoff}`;
    out("sim-budget").setAttribute("aria-describedby", "sim-tradeoff");
  }

  Object.values(fields).forEach(field => field?.addEventListener("input", updateScenario));
  Object.values(fields).forEach(field => field?.addEventListener("change", updateScenario));
  updateScenario();

  document.querySelectorAll('a[href^="#"]').forEach(link => {
    link.addEventListener("click", event => {
      const target = document.querySelector(link.getAttribute("href"));
      if (!target) return;
      event.preventDefault();
      target.scrollIntoView({ behavior: reducedMotion.matches ? "instant" : "smooth", block: "start" });
      history.replaceState(null, "", link.getAttribute("href"));
    });
  });
})();
