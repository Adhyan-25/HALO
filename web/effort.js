(() => {
  "use strict";
  const { models, rowsFor, snapshot, checkedOn, benchmarks } = window.HaloEffortData;
  const select = document.querySelector("#effort-model");
  const rows = document.querySelector("#effort-rows");
  const setText = (id, value) => { document.querySelector(id).textContent = value; };
  function sourceLink(label, href) {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
    return link;
  }
  function render() {
    const model = models.find(item => item.id === select.value);
    if (!model) return;
    setText("#effort-endpoint", model.endpoint);
    setText("#effort-note", model.note);
    setText("#effort-version", `Evidence snapshot ${snapshot} · checked ${checkedOn}`);
    const sources = document.querySelector("#effort-sources");
    sources.replaceChildren(sourceLink("Provider capability source", model.source));
    if (model.id === "gpt-5.4") sources.append(" · ", sourceLink("Published benchmark methodology", benchmarks));
    rows.replaceChildren(...rowsFor(model.id).map(row => {
      const tr = document.createElement("tr");
      const head = document.createElement("th");
      head.scope = "row";
      head.textContent = row.level;
      tr.append(head);
      for (const metric of ["support", "quality", "latency", "usage"]) {
        const cell = document.createElement("td");
        cell.textContent = row[metric];
        if (metric === "quality" && row.scope) {
          const note = document.createElement("small");
          note.textContent = row.scope;
          cell.append(note);
        }
        tr.append(cell);
      }
      return tr;
    }));
  }
  for (const model of models) {
    const option = document.createElement("option");
    option.value = model.id;
    option.textContent = model.label;
    select.append(option);
  }
  select.disabled = false;
  select.addEventListener("change", render);
  render();
})();
