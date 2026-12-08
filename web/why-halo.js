(() => {
  "use strict";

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
    if (hardware !== "none" && workload === "light") local += .1;
    if (hardware !== "none" && workload === "deep") local -= .09;
    let free = preference === "free" ? .49 : preference === "balanced" ? .34 : .16;
    let premium = workload === "deep" ? .17 : .08;
    if (preference === "paid") premium += .12;
    if (preference === "free") premium *= .5;
    local = Math.min(Math.max(local, 0), .7);
    free = Math.min(free, Math.max(0, 1 - local - premium));
    const paid = Math.max(0, 1 - local - free - premium);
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
    out("sim-tradeoff").textContent = projectedSpend > budget
      ? `${money.format(projectedSpend - budget)} over budget.`
      : "Within budget.";
    out("sim-budget").setAttribute("aria-describedby", "sim-tradeoff");
  }

  Object.values(fields).forEach(field => field?.addEventListener("input", updateScenario));
  Object.values(fields).forEach(field => field?.addEventListener("change", updateScenario));
  updateScenario();

})();
