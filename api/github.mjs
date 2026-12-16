import {createHmac,createCipheriv,createDecipheriv,randomBytes} from "node:crypto";
import {operation} from "../lib/github-operations.mjs";

const cookie = "__Host-halo-github";
function session(req,res) {
  const master = JSON.parse(process.env.HALO_VAULT_KEYS)[process.env.HALO_VAULT_ACTIVE_VERSION];
  const secret = Buffer.from(master,"base64");
  if (secret.length !== 32) throw Error();
  const key = createHmac("sha256",secret).update("HALO GitHub session v1").digest();
  function save(data,seconds) {
    const iv = randomBytes(12);
    const cipher = createCipheriv("aes-256-gcm",key,iv);
    const encrypted = cipher.update(JSON.stringify({...data,until:Date.now()+seconds*1000}));
    const value = Buffer.concat([iv,encrypted,cipher.final(),cipher.getAuthTag()]).toString("base64url");
    res.setHeader("Set-Cookie",cookie+"="+value+"; Path=/; Max-Age="+seconds+"; HttpOnly; Secure; SameSite=Strict");
  }
  try {
    const entry = req.headers.cookie?.split(/;\s*/).find(s=>s.startsWith(cookie+"="));
    if (entry) {
      const bytes = Buffer.from(entry.slice(cookie.length+1),"base64url");
      const decoder = createDecipheriv("aes-256-gcm",key,bytes.subarray(0,12));
      decoder.setAuthTag(bytes.subarray(-16));
      const data = JSON.parse(Buffer.concat([decoder.update(bytes.subarray(12,-16)),decoder.final()]));
      if (data.until > Date.now()) return {...data,save};
    }
  } catch { /* Invalid or rotated cookies start signed out. */ }
  return {save};
}

export default async function handler(req,res) {
  res.setHeader("Cache-Control","private, no-store");
  const fail = (status,error)=>res.status(status).json({error});
  const origin=req.headers.origin;
  if (req.method!=="POST" || req.headers["x-halo-github"]!=="1" || origin!=="https://"+req.headers.host ||
      !(process.env.HALO_AUTH_ORIGINS||"").split(",").some(s=>s.trim().replace(/\/$/,"")===origin))
    return fail(403,"Open GitHub sync on the HALO production site.");
  try {
    const {action,privateRepos,page}=req.body;
    const {save,device,token}=session(req,res);
    if (action==="disconnect") { save({},0); return res.json({signedIn:false}); }
    if (action==="session") return res.json({signedIn:Boolean(token)});
    const headers={Accept:"application/json","Content-Type":"application/json","User-Agent":"HALO-Workbench"};
    const options={headers,redirect:"error",signal:AbortSignal.timeout(20000)};
    if (action==="start" || action==="poll") {
      const client_id=process.env.HALO_GITHUB_CLIENT_ID;
      if (!client_id) return fail(503,"GitHub sign-in is not configured.");
      const start=action==="start";
      if (!start && !device) return fail(401,"Restart GitHub sign-in.");
      const body=start ? {client_id,scope:privateRepos===true?"repo":"public_repo"} :
        {client_id,device_code:device,grant_type:"urn:ietf:params:oauth:grant-type:device_code"};
      const result=await fetch("https://github.com/login/"+(start?"device/code":"oauth/access_token"),
        {...options,method:"POST",body:JSON.stringify(body)});
      const data=await result.json();
      if (start && data.device_code) {
        save({device:data.device_code},Math.min(data.expires_in||900,900));
        return res.json({code:data.user_code,interval:data.interval});
      }
      if (!start && data.access_token) {
        save({token:data.access_token},Math.min(data.expires_in||3600,3600));
        return res.json({signedIn:true});
      }
      if (["authorization_pending","slow_down"].includes(data.error)) return res.json({slow:data.error==="slow_down"});
      return fail(400,"GitHub sign-in declined or expired. Start again.");
    }
    if (!token) return fail(401,"Sign in with GitHub first.");
    const op=operation(req.body);
    if (!op) return fail(400,"Unsupported GitHub request.");
    const [path,payload]=op;
    headers.Authorization="Bearer "+token;
    const response=await fetch("https://api.github.com"+path,{...options,method:payload?"POST":"GET",body:JSON.stringify(payload)});
    if (!response.ok) return fail(response.status,"GitHub returned "+response.status+". Check access and branch rules.");
    const data=await response.json();
    if (page) return res.json({repos:data.map(r=>({name:r.full_name,private:r.private}))});
    return res.json(data);
  } catch { return fail(502,"Could not complete the GitHub request. Check the branch before retrying."); }
}
