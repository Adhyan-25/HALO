// Compare saved outputs only. Never start or change a model request from review.
window.HaloReview = (() => {
  const delivered = run => run?.mode === "live" && run.workflow === "general" &&
    run.status === "completed" && typeof run.result === "string" && run.result.trim().length > 0;

  function route(run) {
    if (run.steps?.some(step => step.stage === "reply")) return "Direct";
    const names = {adaptive:"Smart",local:"Primary only",strong:"Fallback only"};
    return Object.hasOwn(names,run.policy) ? names[run.policy] : "Other";
  }
  function samePrompt(run, history) {
    if (!delivered(run) || !run.goal) return [];
    const matches = history.filter(item => delivered(item) && item.id !== run.id && item.goal === run.goal);
    // Prefer the latest different routing policy over another repetition of the same route.
    const other = matches.find(item => route(item) !== route(run)) || matches[0];
    return other ? [run,other] : [];
  }
  const number = value => Number.isFinite(value) && value >= 0 ? value : null;
  function observations(run) {
    const calls = (run.steps || []).filter(step => step.status !== "skipped");
    const metrics = run.metrics || {};
    return {
      route:route(run),
      outcome:run.stopped ? "stopped" : ["completed","failed","partial"].includes(run.status) ? run.status : "unknown",
      first_text_ms:number(metrics.first_text_ms),
      cloud_calls:number(metrics.cloud_calls),
      elapsed_ms:number(metrics.latency_ms),
      cloud_tokens:number(metrics.cloud_tokens),
      estimated_usd:number(metrics.cloud_cost_usd),
      retries:calls.filter(step => step.route?.transition === "retry").length,
      model_switches:calls.filter(step => step.route?.transition === "switch").length,
    };
  }

  function control(label,action) {
    const button = element("button","chip-button",label);
    button.type = "button";
    button.onclick = action;
    return button;
  }

  function feedback(group, choice = null) {
    const panel = element("details","review-feedback");
    const fields = element("div","review-fields");
    const preview = element("pre","");
    const decision = element("select","");
    decision.setAttribute("aria-label","Did the routing details change your choice?");
    for (const option of ["Skip this question","Yes","No","Unsure"]) decision.add(new Option(option));
    const setup = element("details","setup-review");
    setup.append(element("summary","","First chat feedback (optional)"));
    const setupFields = {};
    for (const [key,label,choices] of [
      ["first_reply","Did you get a useful first reply?",["Without help","With help","No"]],
      ["destination","Where did you think it ran?",["On my computer","Online","Both","Unsure"]],
      ["blocker","What was hardest?",["Nothing","Choosing a model","API key","Download","Sending","Finding a reply","Other"]],
    ]) {
      const field = element("label","",label);
      const select = element("select","");
      select.add(new Option("Skip this question",""));
      for (const answer of choices) select.add(new Option(answer));
      field.append(select);
      setup.append(field);
      setupFields[key] = select;
    }
    const rows = group.map(observations);
    const download = control("Download JSON", () => {
      if (!privateChat && !download.disabled) downloadTasks(JSON.parse(preview.textContent),"halo-route-review.json");
    });
    function refresh() {
      const keys = Array.from(fields.querySelectorAll("input:checked"), input => input.value);
      const report = {};
      if (keys.length) report.runs = rows.map(row => Object.fromEntries(keys.map(key => [key,row[key]])));
      if (decision.selectedIndex) report.changed_decision = ["","yes","no","unsure"][decision.selectedIndex];
      for (const [key,select] of Object.entries(setupFields)) {
        if (select.value) report[key] = select.value;
      }
      preview.textContent = JSON.stringify(report,null,2);
      download.disabled = !Object.keys(report).length;
    }
    const labels = {route:"Route",outcome:"Outcome",elapsed_ms:"Elapsed time",first_text_ms:"Time to first text",cloud_calls:"Cloud calls",cloud_tokens:"Cloud tokens",
      estimated_usd:"Estimated cost",retries:"Retries",model_switches:"Model switches"};
    if (choice !== null) {
      labels.preferred = "My choice";
      rows.forEach((row,index) => {row.preferred = index === choice;});
    }
    for (const [key,label] of Object.entries(labels)) {
      const input = element("input","");
      input.type = "checkbox";
      input.value = key;
      const wrapper = element("label","");
      wrapper.append(input,label);
      fields.append(wrapper);
    }
    setup.onchange = fields.onchange = decision.onchange = refresh;
    panel.append(element("summary","","Export run feedback"),
      element("p","","Select fields to preview a local file. Nothing is uploaded. Cost is an estimate. Unknown values appear as null."),
      fields,element("p","","Did the routing details change which route you would use?"),decision,setup,preview,download);
    refresh();
    return panel;
  }

  // Harness²-inspired anonymized selection. Keep the order fixed when revealing route details.
  function button(group) {
    const order = [...group];
    for (let i = order.length-1; i > 0; i--) {
      const j = Math.floor(Math.random()*(i+1));
      [order[i],order[j]] = [order[j],order[i]];
    }
    return control("Compare answers blind", () => {
      if (privateChat || document.querySelector(".route-review")) return;
      const dialog = element("dialog","route-review");
      dialog.setAttribute("aria-label","Compare answers");
      const header = element("header","");
      const close = control("Close", () => dialog.close());
      header.append(element("h2","","Compare answers"),close);
      const cards = element("div","review-answers");
      const footer = element("footer","");
      const note = element("p","field-note","Same prompt. Context and settings may differ. Choose a reply before revealing routes, or skip the choice.");
      const pickers = [], sources = [];
      let chosen = null;
      const reveal = control("Reveal routes", () => {
        pickers.forEach(picker => {picker.disabled = true;});
        sources.forEach((source,index) => {
          const run = order[index], data = observations(run);
          const model = answerModel(run) || run.primary_label;
          source.textContent = [data.route,model,time(data.elapsed_ms),
            data.first_text_ms === null ? "" : time(data.first_text_ms)+" to first text",
            data.cloud_calls === null ? "" : count(data.cloud_calls)+(data.cloud_calls === 1 ? " cloud call" : " cloud calls"),
            count(data.cloud_tokens)+" cloud tokens",
            data.estimated_usd === null ? "Cost unknown" : cost(data.estimated_usd)+" est.",
            data.retries+(data.retries === 1 ? " retry" : " retries"),
            data.model_switches+(data.model_switches === 1 ? " switch" : " switches")].filter(Boolean).join(" · ");
          source.hidden = false;
        });
        note.textContent = "Estimated spend covers the whole run. This review does not change routing.";
        if (chosen !== null && order.length === 2) {
          const pick = observations(order[chosen]), other = observations(order[1-chosen]);
          const delta = [];
          if (pick.elapsed_ms !== null && other.elapsed_ms !== null && pick.elapsed_ms !== other.elapsed_ms) {
            delta.push(time(Math.abs(pick.elapsed_ms-other.elapsed_ms))+(pick.elapsed_ms < other.elapsed_ms ? " faster" : " slower"));
          }
          if (pick.cloud_tokens !== null && other.cloud_tokens !== null && pick.cloud_tokens !== other.cloud_tokens) {
            delta.push(count(Math.abs(pick.cloud_tokens-other.cloud_tokens))+
              (pick.cloud_tokens < other.cloud_tokens ? " fewer cloud tokens" : " more cloud tokens"));
          }
          if (delta.length) note.prepend("Your choice ("+pick.route+") · "+delta.join(" · ")+". ");
        }
        footer.replaceChildren(feedback(order,chosen));
      });
      order.forEach((run,index) => {
        const card = element("article","");
        const source = element("small","");
        source.hidden = true;
        const answer = element("div","assistant-content");
        answer.tabIndex = 0;
        renderAssistantMarkdown(answer,run.result);
        const pick = control("Prefer this answer", () => {
          chosen = chosen === index ? null : index;
          pickers.forEach((item,i) => {
            item.setAttribute("aria-pressed",String(chosen === i));
            item.textContent = chosen === i ? "Preferred" : "Prefer this answer";
          });
        });
        pick.setAttribute("aria-pressed","false");
        pickers.push(pick);
        sources.push(source);
        card.append(element("strong","","Answer "+String.fromCharCode(65+index)),source,answer,pick);
        cards.append(card);
      });
      footer.append(reveal);
      dialog.append(header,element("p","review-question",order[0].goal),note,cards,footer);
      document.body.append(dialog);
      dialog.onclose = () => dialog.remove();
      dialog.showModal();
    });
  }
  return {samePrompt,button,feedback,delivered};
})();
