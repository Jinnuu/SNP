import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const source=readFileSync(new URL('../../static/ui/boot.js',import.meta.url),'utf8');
function boot(saved,frameMode=null,blocked=false){
 const root={dataset:{}};const state={'snp.ui.mode.v1':saved,'snp.guide.nutritionist.v1.7':'preserve-reading'};
 vm.runInNewContext(source,{window:{frameElement:frameMode===null?null:{getAttribute:()=>frameMode}},document:{documentElement:root},localStorage:{getItem:k=>state[k],setItem:(k,v)=>{if(blocked)throw Error('storage blocked');state[k]=v;}}});return {root:root.dataset,state};
}
test('fresh browser renders Civic',()=>assert.equal(boot(null).root.snpMode,'civic'));
test('stored Green selection is migrated to Civic',()=>{const r=boot('green');assert.equal(r.root.snpMode,'civic');assert.equal(r.state['snp.ui.mode.v1'],'civic');});
test('stored Reference selection is migrated to Civic',()=>assert.equal(boot('reference').root.snpMode,'civic'));
test('invalid stored selection cannot change Civic',()=>assert.equal(boot('prototype').root.snpMode,'civic'));
test('blocked storage still renders Civic',()=>assert.equal(boot('green',null,true).root.snpMode,'civic'));
test('legacy comparison frames cannot select another design or preview mode',()=>{const r=boot('green','reference');assert.equal(r.root.snpMode,'civic');assert.equal(r.root.snpPreview,undefined);});
test('normalization never changes tutorial reading progress',()=>assert.equal(boot('green').state['snp.guide.nutritionist.v1.7'],'preserve-reading'));
