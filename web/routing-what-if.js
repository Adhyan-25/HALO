/* Pure offline estimate. Never calls, configures, or ranks a real provider. */
(function (root) {
  "use strict";
  const bounds = { requests: 1000, local_misses_every: 1000, cloud_fail_every: 4000,
    cloud_quota: 4000, retries: 3 };

  function replay({ requests, local_misses_every, cloud_fail_every, cloud_quota, retries }, policy) {
    const report = { mode: "offline hypothetical", policy, requests, completed: 0,
      local_completed: 0, cloud_completed: 0, cloud_attempts: 0,
      retry_attempts: 0, failed: 0, stopped_by_quota: 0 };
    for (let index = 1; index <= requests; index++) {
      if (policy === "local-first" && (!local_misses_every || index % local_misses_every)) {
        report.local_completed++;
        continue;
      }
      for (let attempt = 0; attempt <= retries; attempt++) {
        if (report.cloud_attempts >= cloud_quota) {
          report.stopped_by_quota++;
          break;
        }
        report.cloud_attempts++;
        if (attempt) report.retry_attempts++;
        if (!cloud_fail_every || report.cloud_attempts % cloud_fail_every) {
          report.cloud_completed++;
          break;
        }
        if (attempt === retries) report.failed++;
      }
    }
    report.completed = report.local_completed + report.cloud_completed;
    return report;
  }

  function compare(input) {
    for (const [name, cap] of Object.entries(bounds)) {
      const value = input?.[name];
      if (!Number.isSafeInteger(value) || value < 0 || value > cap) {
        throw new RangeError("Invalid offline simulation parameter: " + name);
      }
    }
    return { "local-first": replay(input, "local-first"), "cloud-only": replay(input, "cloud-only") };
  }

  const api = Object.freeze({ compare });
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.HaloWhatIf = api;
})(globalThis);
