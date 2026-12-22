// A single qubit instance per process. Its only external input after
// initialization is a local random choice on a. b receives no wire samples.
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash, randomBytes } from 'node:crypto';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const [role,seedFile,out]=process.argv.slice(2);
assert.ok(['a','b'].includes(role) && out, 'clock.mjs a|b seed-file output-directory');
const seed=readFileSync(seedFile);
assert.equal(seed.length,32);
const bytes=8192;
const hash=x=>createHash('sha256').update(x).digest('hex');
const schedule=createHash('shake256',{outputLength:bytes})
  .update('zkqx/pair-clock/v1').update(seed).digest();
const module=new WebAssembly.Module(readFileSync(new URL('./vendor/qubit/qubit.wasm',import.meta.url)));
assert.equal(WebAssembly.Module.imports(module).length,0);
const q=new WebAssembly.Instance(module,{}).exports;
const radix=10n**15n;
assert.equal(q.q_init(radix,0n,0),0);
assert.equal(q.q_bytes(),4096);
const snap=()=>Buffer.from(new Uint8Array(q.memory.buffer,q.q_ptr(),q.q_bytes()));
const initial=snap();
const choose=role==='a'?randomBytes(bytes):null;
const trace=Buffer.alloc(bytes);
function bit(x,i){return (x[i>>3]>>(7-(i&7)))&1;}
function turn(){assert.equal(q.q_gate(2,radix-1n,radix-1n),0);}
function evolve(i,back){
  const flip=bit(schedule,i);
  // a fresh local choice offsets this tick by a half turn. apply only
  // the change of offset, so successive ticks retain the base clock.
  const edit=choose && (bit(choose,i)^(i?bit(choose,i-1):0));
  if(back && edit)turn();
  if(flip)turn();
  if(!back && edit)turn();
}
for(let i=0;i<8*bytes;i++){
  evolve(i,false);
  const even=q.q_even(0n,0n);
  assert.ok(even===0 || even===2);
  trace[i>>3]|=(1-even/2)<<(7-(i&7));
}
for(let i=8*bytes-1;i>=0;i--)evolve(i,true);
assert.deepEqual(snap(),initial);
const write=(name,x)=>writeFileSync(join(out,name),x,{mode:0o600,flag:'wx'});
const result={role,ticks:8*bytes,seed_commitment:hash(seed),trace_commitment:hash(trace),
  choice_commitment:choose?hash(choose):null,state_bytes:q.q_bytes(),imports:0,restored:true};
write(role+'.bin',trace);
if(choose)write('choice.bin',choose);
write(role+'.json',JSON.stringify(result)+'\n');
console.log(JSON.stringify(result));
