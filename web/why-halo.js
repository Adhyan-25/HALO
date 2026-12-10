(() => {
  "use strict";

  function planMonthly(form) {
    const numeric = (name, label, high, options = {}) => {
      const raw = form[name];
      if (raw == null || (typeof raw === "string" && raw.trim() === "")) {
        if (options.optional) return null;
        throw new Error(label + " is required.");
      }
      const n = Number(raw);
      const low = options.low ?? 0;
      if (!Number.isFinite(n) || n < low || n > high || (options.whole && !Number.isInteger(n))) {
        throw new Error(label + " must be " + (options.whole ? "a whole number " : "") + "between " + low + " and " + high + ".");
      }
      return n;
    };
    const currency = form.currency;
    if (!["USD", "INR"].includes(currency)) throw new Error("Choose USD or INR.");
    const fx = currency === "USD" ? 1 : numeric("fx", "Exchange rate", 1000, { low: .01 });
    const budget = numeric("budget", "Budget", 1000000);
    const workload = numeric("days", "Days", 31, { low: 1, whole: true })
      * numeric("requests", "Requests per day", 100000, { whole: true });
    const input = numeric("inputTokens", "Input tokens", 10000000, { whole: true });
    const output = numeric("outputTokens", "Output tokens", 10000000, { whole: true });
    const inputRate = numeric("inputRate", "Input rate", 10000);
    const outputRate = numeric("outputRate", "Output rate", 10000);
    const cachedShare = numeric("cachedPercent", "Cached input share", 100) / 100;
    const cacheRate = cachedShare ? numeric("cacheRate", "Cached input rate", 10000) : 0;
    const expectedRetries = numeric("retryPercent", "Billed retries per 100 paid requests", 300) / 100;
    const paidUnit = (input * ((1 - cachedShare) * inputRate + cachedShare * cacheRate) + output * outputRate)
      * (1 + expectedRetries) * fx / 1000000;
    const localLimit = numeric("localLimit", "Monthly local capacity", 3100000, { optional: true, whole: true });
    const freeLimit = numeric("freeLimit", "Monthly free cloud quota", 3100000, { optional: true, whole: true });
    function scenario(local, free) {
      const paid = workload - local - free;
      const capacity = paidUnit === 0 ? paid : Math.min(paid, budget / paidUnit);
      const nearest = Math.round(capacity);
      // Correct binary rounding at an integer boundary without giving a fixed budget allowance.
      const atInteger = Math.abs(nearest - capacity) <= 4 * Number.EPSILON * capacity;
      const affordable = atInteger ? nearest : Math.floor(capacity);
      return { local, free, paid, affordable, scheduled: local + free + affordable,
        cost: paid * paidUnit, withinBudget: affordable === paid };
    }
    const local = Math.min(workload, localLimit ?? 0);
    return {
      currency, budget, workload, paidUnit, cloud: scenario(0, 0),
      hybrid: localLimit == null || freeLimit == null ? null : scenario(local, Math.min(workload - local, freeLimit)),
    };
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { planMonthly };
  if (typeof document === "undefined") return;
  const form = document.querySelector("#budget-simulator");
  if (!form) return;
  const results = document.querySelector("#sim-results");
  const error = document.querySelector("#sim-error");
  const fxGroup = document.querySelector("#sim-fx-row");
  const cacheGroup = document.querySelector("#sim-cache-row");
  const number = new Intl.NumberFormat();
  function render() {
    const values = Object.fromEntries(new FormData(form));
    fxGroup.hidden = values.currency !== "INR";
    cacheGroup.hidden = !(Number(values.cachedPercent) > 0);
    try {
      const plan = planMonthly(values);
      const currency = new Intl.NumberFormat(undefined, { style: "currency", currency: plan.currency, maximumFractionDigits: 2 });
      const money = value => value > 0 && value < .01 ? "< " + currency.format(.01) : currency.format(value);
      const summary = scenario => money(scenario.cost) + " for full workload · " + number.format(scenario.scheduled)
        + " of " + number.format(plan.workload) + " requests fit"
        + (scenario.withinBudget ? " · Within budget" : " · Over budget");
      document.querySelector("#sim-cloud").textContent = summary(plan.cloud);
      document.querySelector("#sim-hybrid").textContent = plan.hybrid
        ? summary(plan.hybrid) + " · " + number.format(plan.hybrid.local) + " local / "
          + number.format(plan.hybrid.free) + " free / " + number.format(plan.hybrid.affordable) + " paid within budget"
        : "Enter both capacity figures to compare. Use 0 if you know a route is unavailable.";
      error.textContent = "";
      results.hidden = false;
    } catch (failure) {
      error.textContent = failure.message;
      results.hidden = true;
    }
  }
  form.addEventListener("input", render);
  form.addEventListener("change", render);
  form.addEventListener("submit", event => { event.preventDefault(); render(); });
  render();
})();
