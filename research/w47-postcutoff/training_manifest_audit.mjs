// Training-only manifest comparator, not a parser or authorization gate.
// This module has no file or network access. Caller must authenticate source and manifests.
// Never publish detailed manifests, IDs or token fingerprints. Run synthetic tests only with node --input-type=module -e "import {selftest} from './training_manifest_audit.mjs'; console.log(selftest())".
function auditManifest(m) {
  function need(ok,reason){if(!ok)throw new Error(reason)}
  const isInt=x=>Number.isSafeInteger(x)&&x>=0;
  const isId=x=>typeof x==="string"&&x.length>0&&x.length<=128;
  const hex=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x);
  const fields=(o,k)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join(",")===k.slice().sort().join(",");
  need(fields(m,["schema","scope","transcription","rows","blocks","pairs"]),"manifest schema");
  need(m.schema===1&&m.scope==="AUTHORIZED_TRAINING_ONLY"&&["ZL3b","IT2a"].includes(m.transcription),"manifest scope");
  need([m.rows,m.blocks,m.pairs].every(Array.isArray),"manifest arrays");
  const rows=new Map(), blocks=new Map(), byPage=new Map();
  let prev=-1, prevPage=null;const closedPages=new Set();
  for(const r of m.rows){
    need(fields(r,["id","page","physical_line","locus_index","kind","currier","starts","ends","token_count","token_digest","first_digest","block_id"]),"row schema");
    need(isId(r.id)&&isId(r.page)&&isInt(r.physical_line)&&r.physical_line>prev&&isInt(r.locus_index),"row identity/order");
    need(["P","L","C","R","OTHER"].includes(r.kind)&&["A","B","UNKNOWN","OTHER"].includes(r.currier),"row category");
    need(typeof r.starts==="boolean"&&typeof r.ends==="boolean"&&isInt(r.token_count),"row attributes");
    need(r.kind==="P"||r.token_count===0,"non-P token count");
    need(r.token_count>0?hex(r.token_digest)&&hex(r.first_digest):r.token_digest===null&&r.first_digest===null,"token fingerprints");
    need(r.block_id===null||isId(r.block_id),"block reference");
    need(!rows.has(r.id),"duplicate row");
    if(prevPage!==r.page){if(prevPage!==null)closedPages.add(prevPage);need(!closedPages.has(r.page),"reopened page");}
    if(!byPage.has(r.page))byPage.set(r.page,[]);byPage.get(r.page).push(r);
    rows.set(r.id,r);prev=r.physical_line;prevPage=r.page;
  }
  const assigned=new Set(), blockCurrier=new Map();let lastEnd=-1;
  for(const b of m.blocks){
    need(fields(b,["id","page","status","start","end","close_reason","row_ids"]),"block schema");
    need(isId(b.id)&&isId(b.page)&&!blocks.has(b.id)&&["complete","incomplete","divergent"].includes(b.status),"block identity/status");
    need(isId(b.start)&&isId(b.end)&&isId(b.close_reason)&&Array.isArray(b.row_ids)&&b.row_ids.length>0,"block bounds");
    const a=rows.get(b.start),z=rows.get(b.end);
    need(a&&z&&a.page===b.page&&z.page===b.page&&a.physical_line<=z.physical_line&&a.physical_line>lastEnd,"block overlap/order");
    need(b.row_ids[0]===b.start&&b.row_ids.at(-1)===b.end,"block boundary mismatch");
    const expected=byPage.get(b.page).filter(r=>r.physical_line>=a.physical_line&&r.physical_line<=z.physical_line);
    need(expected.length===b.row_ids.length&&expected.every((r,i)=>r.id===b.row_ids[i]),"missing/interposed block row");
    for(const id of b.row_ids){need(!assigned.has(id)&&rows.get(id).block_id===b.id,"block membership");assigned.add(id)}
    if(b.status==="complete"){
      need(a.starts&&z.ends&&b.close_reason==="END_MARKER","complete block markers");
      need(expected.every((r,i)=>r.starts===(i===0)&&r.ends===(i===expected.length-1)),"nested or premature marker");
    }
    const languages=new Set(expected.filter(r=>r.kind==='P'&&r.token_count>0).map(r=>r.currier));
    blockCurrier.set(b.id,languages.size===1&&['A','B'].includes([...languages][0]));
    blocks.set(b.id,b);lastEnd=z.physical_line;
  }
  for(const r of rows.values())need(r.block_id===null?!assigned.has(r.id):assigned.has(r.id)&&blocks.has(r.block_id),"dangling membership");
  const expectedPairs=new Set(), exclusions={page_boundary:0,block_boundary:0,physical_gap:0,index_gap:0,non_P:0,empty_P:0,unresolved_block:0,currier:0};
  const all=[...rows.values()];
  for(let i=1;i<all.length;i++){
    const a=all[i-1],b=all[i];let reason=null;
    if(a.page!==b.page)reason="page_boundary";
    else if(a.block_id===null||a.block_id!==b.block_id)reason="block_boundary";
    else if(b.physical_line!==a.physical_line+1)reason="physical_gap";
    else if(a.kind!=="P"||b.kind!=="P")reason="non_P";
    else if(b.locus_index!==a.locus_index+1)reason="index_gap";
    else if(!a.token_count||!b.token_count)reason="empty_P";
    else if(blocks.get(a.block_id).status!=="complete")reason="unresolved_block";
    else if(!blockCurrier.get(a.block_id)||!["A","B"].includes(a.currier)||a.currier!==b.currier)reason="currier";
    if(reason)exclusions[reason]++;
    else expectedPairs.add(JSON.stringify([a.id,b.id]));
  }
  const actualPairs=new Set();
  for(const p of m.pairs){
    need(Array.isArray(p)&&p.length===2&&p.every(isId),"pair schema");
    const key=JSON.stringify(p);need(!actualPairs.has(key)&&expectedPairs.has(key),"duplicate/ineligible pair");actualPairs.add(key);
  }
  need(actualPairs.size===expectedPairs.size,"missing eligible pair");
  const unresolved=[...blocks.values()].filter(b=>b.status!=="complete").length+
    all.filter(r=>r.block_id===null&&(r.starts||r.ends)).length;
  return {rows,blocks,pairs:actualPairs,summary:{rows:rows.size,canonical_P:all.filter(r=>r.kind==="P"&&r.token_count>0).length,
    tokens:all.reduce((s,r)=>s+r.token_count,0),blocks:blocks.size,pairs:actualPairs.size,
    outside_block_P:all.filter(r=>r.kind==="P"&&r.block_id===null).length,unresolved,exclusions}};
}
function compareManifests(a,b){
  const A=auditManifest(a),B=auditManifest(b);
  if(a.transcription!==b.transcription)throw new Error("comparison requires same transcription");
  const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
  const diff=(x,y)=>{let left=0,right=0,changed=0;for(const [k,v] of x){if(!y.has(k))left++;else if(JSON.stringify(canon(v))!==JSON.stringify(canon(y.get(k))))changed++;}for(const k of y.keys())if(!x.has(k))right++;return {left_only:left,right_only:right,changed};};
  const rows=diff(A.rows,B.rows),blocks=diff(A.blocks,B.blocks),pairs=diff(new Map([...A.pairs].map(k=>[k,true])),new Map([...B.pairs].map(k=>[k,true])));
  const mismatches=[rows,blocks,pairs].reduce((s,d)=>s+d.left_only+d.right_only+d.changed,0);
  return {scope:"TRAINING_GEOMETRY_AUDIT_ONLY",status:mismatches?"DIFFERENCES":A.summary.unresolved||B.summary.unresolved?"UNRESOLVED_STRUCTURE":!A.summary.pairs||!B.summary.pairs?"NO_COMPARABLE_PAIRS":"MATCH_UNATTESTED",left:A.summary,right:B.summary,differences:{rows,blocks,pairs},mismatches,gate_ready:false};
}
function selftest(){
  const row=(id,i,starts,ends)=>({id,page:"synthetic-page",physical_line:i,locus_index:i,kind:"P",currier:"A",starts,ends,token_count:1,token_digest:"a".repeat(64),first_digest:"b".repeat(64),block_id:"b"});
  const fixture=()=>({schema:1,scope:"AUTHORIZED_TRAINING_ONLY",transcription:"ZL3b",rows:[row("x",1,true,false),row("y",2,false,false),row("z",3,false,true)],blocks:[{id:"b",page:"synthetic-page",status:"complete",start:"x",end:"z",close_reason:"END_MARKER",row_ids:["x","y","z"]}],pairs:[["x","y"],["y","z"]]});
  let n=0;
  const check=(ok)=>{if(!ok)throw new Error("synthetic expectation failed");n++};
  const reject=f=>{let failed=false;try{f()}catch{failed=true}check(failed)};
  check(compareManifests(fixture(),fixture()).status==="MATCH_UNATTESTED");
  let a=fixture();a.rows[1].token_digest="c".repeat(64);check(compareManifests(fixture(),a).differences.rows.changed===1);
  a=fixture();a.pairs.pop();reject(()=>compareManifests(a,a));
  a=fixture();a.pairs.push(["x","z"]);reject(()=>compareManifests(a,a));
  a=fixture();a.rows[1].physical_line=3;reject(()=>compareManifests(a,a));
  a=fixture();a.rows[1].kind="L";a.rows[1].token_count=0;a.rows[1].token_digest=null;a.rows[1].first_digest=null;reject(()=>compareManifests(a,a));a.pairs=[];check(auditManifest(a).summary.exclusions.non_P===2);
  a=fixture();a.rows[1].token_count=0;a.rows[1].token_digest=null;a.rows[1].first_digest=null;a.pairs=[];check(auditManifest(a).summary.exclusions.empty_P===2);
  a=fixture();a.blocks[0].row_ids=["x","z"];reject(()=>compareManifests(a,a));
  a=fixture();a.rows[1].starts=true;reject(()=>compareManifests(a,a));
  a=fixture();a.blocks[0].status="incomplete";a.blocks[0].close_reason="EOF";a.pairs=[];check(compareManifests(a,a).status==="UNRESOLVED_STRUCTURE");
  a=fixture();a.rows[1].id="x";reject(()=>compareManifests(a,a));
  a=fixture();a.rows[1].block_id=null;reject(()=>compareManifests(a,a));
  a=fixture();a.scope="FULL_CORPUS";reject(()=>compareManifests(a,a));
  a=fixture();a.transcription="IT2a";reject(()=>compareManifests(fixture(),a));
  a=fixture();a.rows[1].currier="UNKNOWN";a.pairs=[];check(auditManifest(a).summary.exclusions.currier===2);
  a=fixture();a.rows[1].physical_line=3;a.rows[2].physical_line=4;a.pairs=[["y","z"]];check(auditManifest(a).summary.exclusions.physical_gap===1);
  a=fixture();a.rows[2].currier="B";reject(()=>auditManifest(a));a.pairs=[];check(auditManifest(a).summary.exclusions.currier===2);
  check(compareManifests(a,a).status==="NO_COMPARABLE_PAIRS");
  return n;
}
export {auditManifest,compareManifests,selftest};
