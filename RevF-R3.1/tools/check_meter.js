// Run the offline calculator with synthetic serial lines. No board required.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, '..', 'meter.html'), 'utf8');
const scripts = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length,2);
const controls = {};
const document = {
  getElementById(id) {
    return controls[id] ??= {value:'', click(){ this.onclick(); }, insertAdjacentHTML(){}};
  },
  addEventListener(name, fn) {this[name] = fn;}
};
const ctx = vm.createContext({document});
for(const s of scripts) vm.runInContext(s[1],ctx);
const run = s => vm.runInContext(s,ctx);
controls.demo.click();
assert.equal(run('report.source'),'SYNTHETIC');
const result = run('report.channels');
assert.ok(result.every(c=>c.bound<100 && Math.abs(c.error)<5));
assert.ok(result[0].gain>1 && result[1].gain<1);
console.log('PASS synthetic calibration', result.map(x=>x.bound.toFixed(2)));
document.input();
assert.equal(controls.save.disabled,true);
assert.equal(run('report'),null);
const data = run('({...sample})');
const analyze = changes=>ctx.analyze({...data,...changes});
assert.ok(analyze({lsb:'10',pct:'1'}).channels.every(c=>c.verdict==='证据不足'));
assert.ok(analyze({v2:'4380'}).channels.every(c=>c.verdict==='复测偏差过大'));
for (const changes of [{pct:''},{lsb:'0'},{digits:'1.5'},{v2:'NaN'},{v2:'3300'},
                       {d0:'DCWAIT,5'},{d2:'DC,100,4100,81,4100,3'},{v1:'6020'}]) {
  assert.throws(()=>analyze(changes));
}
const converted=analyze({extra:'DC,100,4200,6,5100,4'}).channels;
assert.ok(Math.abs(converted[0].converted - (4200*converted[0].gain + converted[0].offset)) < 1e-8);
assert.equal(converted[1].converted,null);
assert.equal(analyze({extra:data.d2,lsb:'10',pct:'1'}).channels[0].converted,null);
controls.reset.click();
assert.equal(controls.d0.value,'');
console.log('PASS uncertainty, high residual, invalid inputs and clearing stale results');
