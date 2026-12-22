// offline analysis only. read sealed outputs after both runs have ended.
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [a,b]=process.argv.slice(2);
const load=(dir,name)=>readFileSync(join(dir,name));
const hash=x=>createHash('sha256').update(x).digest('hex');
const x=JSON.parse(load(a,'a.json')),y=JSON.parse(load(b,'b.json'));
assert.equal(x.seed_commitment,y.seed_commitment);
assert.equal(x.ticks,y.ticks);
assert.ok(x.restored && y.restored);
const A=load(a,'a.bin'),B=load(b,'b.bin'),C=load(a,'choice.bin');
for(const [data,digest] of [[A,x.trace_commitment],[B,y.trace_commitment],[C,x.choice_commitment]]){
  assert.equal(data.length*8,x.ticks);
  assert.equal(hash(data),digest);
}
let hits=0;
for(let j=0;j<A.length;j++){
  assert.equal(A[j]^B[j],C[j]);
  for(let k=0;k<8;k++)hits+=1-(((C[j]^B[j])>>k)&1);
}
console.log(JSON.stringify({ticks:x.ticks,receiver_parity_as_guess:hits,
  agreed_clock_after_removing_local_shift:x.ticks,
  recovered_after_comparing_traces:x.ticks,post_run_trace_bytes_each:A.length}));
