// Private stdin/stdout adapter. Do not pass keys or document content as arguments.
import {runPiPreview} from "./preview.mjs";
import {createOllamaPiTransport} from "./ollama.mjs";
import {createGeminiPiTransport} from "./gemini.mjs";

let input="";
try {
  for await (const chunk of process.stdin) {
    input+=chunk;
    if (Buffer.byteLength(input,"utf8")>24000) throw new Error("Input limit.");
  }
  const body=JSON.parse(input);
  let transport;
  if (body.provider==="ollama") {
    transport=await createOllamaPiTransport({modelId:body.model});
  } else if (body.provider==="gemini" && body.strict_zero_cost!==true && body.local_only!==true) {
    transport=createGeminiPiTransport({modelId:body.model,apiKey:body.api_key,cloudConsent:body.consent});
  } else throw new Error("Unavailable provider.");
  const result=body.provider==="ollama" && body.model==="qwen3:4b"
    ? await transport.guidedEdit({name:body.name,before:body.text,request:body.request})
    : await runPiPreview({...transport,task:body.request,documentName:body.name,
        sources:[{id:"attachment",text:body.text}],maxModelCalls:3});
  process.stdout.write(JSON.stringify({status:result.status,documentEdit:result.documentEdit,method:result.method}));
} catch {
  process.stdout.write(JSON.stringify({status:"unavailable"}));
}
