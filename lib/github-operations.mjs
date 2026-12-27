const mutation = "mutation Publish($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}";
const branch = name => typeof name==="string" && /^[a-zA-Z0-9_][\w./-]{0,199}$/.test(name) &&
  !name.includes("..") && !name.includes("//") && !name.endsWith("/");

// Only construct known GitHub operations. Never forward caller-supplied queries or URLs.
export function operation({repo,path,body,page}) {
  if (Number.isInteger(page) && page>0 && page<=1000)
    return ["/user/repos?sort=updated&per_page=100&page="+page];
  if (typeof repo!=="string" || !/^[\w-]+\/[\w.-]+$/.test(repo) || /^\.+$/.test(repo.split("/")[1])) return;
  const root = "/repos/"+repo;
  if (!body && typeof path==="string" && (path==="" || path==="/branches?per_page=100" ||
      /^\/compare\/[a-f0-9]{40}\.\.\.[a-f0-9]{40}$/.test(path) ||
      /^\/git\/(trees\/[a-f0-9]{40}\?recursive=1|blobs\/[a-f0-9]{40})$/.test(path) ||
      (path.startsWith("/commits/") && branch(decodeURIComponent(path.slice(9))) &&
      encodeURIComponent(decodeURIComponent(path.slice(9)))===path.slice(9)))) return [root+path];
  if (path==="/git/refs" && body?.ref?.startsWith("refs/heads/") && branch(body.ref.slice(11)) && /^[a-f0-9]{40}$/.test(body.sha))
    return [root+path,{ref:body.ref,sha:body.sha}];
  if (path==="/pulls" && branch(body?.head) && branch(body.base) && body.head!==body.base && typeof body.title==="string")
    return [root+path,{head:body.head,base:body.base,title:body.title,body:String(body.body||""),draft:true}];
  const input=body?.variables?.input;
  if (path==="" && branch(input?.branch?.branchName) && /^[a-f0-9]{40}$/.test(input.expectedHeadOid) &&
      Array.isArray(input.fileChanges?.additions) && input.fileChanges.additions.every(({path,contents})=>
        typeof path==="string" && path.split("/").every(p=>p && !p.startsWith(".")) && typeof contents==="string" && contents.length<=174764))
    return ["/graphql",{query:mutation,variables:{input:{
      branch:{repositoryNameWithOwner:repo,branchName:input.branch.branchName},expectedHeadOid:input.expectedHeadOid,
      message:{headline:String(input.message.headline)},fileChanges:{additions:input.fileChanges.additions.map(({path,contents})=>({path,contents}))}
    }}}];
}
