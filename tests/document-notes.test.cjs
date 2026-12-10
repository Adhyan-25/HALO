const {test}=require("node:test");
const assert=require("node:assert/strict");
const {extractDocumentNotes}=require("../web/harness-controller.js");
test("Source mode quotes actual lines and rejects irrelevant partial matches",()=>{
  const document="\n  Launch schedule: Friday.\nUnrelated reference to launch.\nBudget is reviewed separately.";
  const notes=extractDocumentNotes({document,query:"What is the launch schedule?"});
  assert.deepEqual(notes,{state:"completed",excerpts:[{line:2,quote:"  Launch schedule: Friday.",clipped:false}]});
  assert.equal(extractDocumentNotes({document,query:"Launch schedule cost"}).state,"insufficient-evidence");
  assert.equal(extractDocumentNotes({document,query:"How is it?"}).state,"insufficient-evidence");
  assert.equal(extractDocumentNotes({document,query:"Make notes"}).excerpts.length,3);
  assert.equal(extractDocumentNotes({document:"x".repeat(24577)}).state,"invalid-input");
});
