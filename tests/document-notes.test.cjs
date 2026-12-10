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

const {extractDocumentCollectionNotes}=require("../web/harness-controller.js");
test("Source collection cites each attached file and exact line without inferring cross-file answers",()=>{
  const documents = [
    {name:"Sprint notes.md",contents:"\nLaunch schedule: Friday.\nCost is reviewed separately."},
    {name:"Meeting notes.txt",contents:"Launch schedule: Monday.\nLaunch discussed."},
  ];
  assert.deepEqual(extractDocumentCollectionNotes({query:"What is the launch schedule?",documents}), {
    state:"completed",
    excerpts:[
      {name:"Sprint notes.md",source:1,line:2,quote:"Launch schedule: Friday.",clipped:false},
      {name:"Meeting notes.txt",source:2,line:1,quote:"Launch schedule: Monday.",clipped:false},
    ],
  });
  assert.deepEqual(extractDocumentCollectionNotes({query:"launch schedule cost",documents}),
    {state:"insufficient-evidence",excerpts:[]});
});

test("collections validate byte and file caps, and share bounded evidence fairly",()=>{
  const first={name:"Notes.md",contents:Array.from({length:12},(_,i)=>"Note "+(i+1)).join("\n")};
  const second={name:"Notes.md",contents:"Second note"};
  const result=extractDocumentCollectionNotes({query:"Make notes",documents:[first,second]});
  assert.equal(result.excerpts.length,6);
  assert.deepEqual(result.excerpts.slice(0,2).map(item=>[item.source,item.line]),[[1,1],[2,1]]);
  assert.equal(extractDocumentCollectionNotes({documents:Array(7).fill(first)}).state,"invalid-input");
  assert.equal(extractDocumentCollectionNotes({documents:[{name:"note.txt",contents:"λ".repeat(13000)}]}).state,"invalid-input");
  assert.equal(extractDocumentCollectionNotes({documents:Array(5).fill({name:"note.txt",contents:"x".repeat(24576)})}).state,"invalid-input");
  assert.equal(extractDocumentCollectionNotes({documents:[{name:"bad\nname",contents:"some text"}]}).state,"invalid-input");
});

test("PDF pages keep their original page and extracted line numbers in mixed collections", () => {
  const documents = [
    {name:"brief.pdf",pages:[{page:3,contents:"Heading.\nLaunch schedule: Friday."}]},
    {name:"notes.txt",contents:"Launch schedule: Monday."},
  ];
  const result = extractDocumentCollectionNotes({query:"launch schedule",documents});
  assert.deepEqual(result.excerpts.map(row => [row.name,row.page,row.line]), [
    ["brief.pdf",3,2], ["notes.txt",undefined,1],
  ]);
  assert.equal(extractDocumentCollectionNotes({documents:[{name:"bad.pdf",
    pages:[{page:2,contents:"first page"},{page:2,contents:"duplicate page id"}]}]}).state,"invalid-input");
});
