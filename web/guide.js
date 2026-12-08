"use strict";

function openGuideTopic() {
  const id = window.location.hash.slice(1);
  if (!id) return;
  const target = document.getElementById(id);
  const topic = target?.closest(".minimal-disclosure");
  if (!topic) return;
  topic.open = true;
  topic.scrollIntoView();
}

window.addEventListener("hashchange", openGuideTopic);
openGuideTopic();
