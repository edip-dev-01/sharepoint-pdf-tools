const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {runOperation, validate} = require('../lib/workflow');
const file = (id, name='sample.docx', kind='file') => ({id: String(id), name, kind});

test('multi-select validates each file and confirms eligible subset once', async () => {
  let calls=0; const simulated=[];
  const result = await runOperation('PDF', [file(1),file(2,'folder','folder'),file(3,'two.MSG'),file(4,'unsafe.exe')], async model => {
    calls++; assert.equal(model.files.length,2); assert.match(model.warning,/MOCK/); return true;
  }, {mode:'mock',async simulate(f){ simulated.push(f.id); }});
  assert.equal(calls,1); assert.deepEqual(simulated,['1','3']);
  assert.deepEqual(result.map(r=>r.status),['mock-only','blocked','mock-only','blocked']);
  assert.match(result[0].message,/No conversion/);
});
test('greyscale accepts only PDF case-insensitively', async () => {
  const result=await runOperation('GREYSCALE',[file(1,'a.PDF'),file(2)],async()=>true);
  assert.deepEqual(result.map(r=>r.status),['mock-only','blocked']);
});
test('cancel never invokes transport and retains blocked outcomes',async()=>{
  const result=await runOperation('PDF',[file(1),file(2,'a.pdf')],async()=>false,{mode:'mock',async simulate(){assert.fail('must not simulate');}});
  assert.deepEqual(result.map(r=>r.status),['cancelled','blocked']);
});
test('empty and entirely invalid selections never confirm',async()=>{
  const no=async()=>assert.fail('must not confirm');
  assert.deepEqual(await runOperation('PDF',[],no),[]);
  assert.equal((await runOperation('PDF',[file(1,'folder','folder')],no))[0].status,'blocked');
});
test('missing metadata and unknown item type fail closed',()=>{
  assert.ok(validate(file('', 'a.docx'),'PDF'));
  assert.ok(validate(file(1,''),'PDF'));
  assert.ok(validate(file(1,'a.docx','unknown'),'PDF'));
});
test('oversized batch blocks every row without confirmation',async()=>{
  const result=await runOperation('PDF',Array.from({length:101},(_,i)=>file(i+1)),async()=>assert.fail());
  assert.equal(result.length,101); assert.ok(result.every(r=>r.status==='blocked'));
});
test('transport error is isolated per file and sanitized',async()=>{
  const result=await runOperation('PDF',[file(1),file(2)],async()=>true,{mode:'mock',async simulate(f){if(f.id==='1')throw Error('sensitive details');}});
  assert.deepEqual(result.map(r=>r.status),['error','mock-only']);
  assert.doesNotMatch(JSON.stringify(result),/sensitive details/);
});
test('confirmation failure takes no action',async()=>{
  const result=await runOperation('PDF',[file(1)],async()=>{throw Error('secret');},{mode:'mock',async simulate(){assert.fail();}});
  assert.equal(result[0].status,'error'); assert.doesNotMatch(result[0].message,/secret/);
});
test('selection is snapshotted before async confirmation',async()=>{
  const source=file(1); const result=await runOperation('PDF',[source],async()=>{source.name='changed.exe';return true;});
  assert.equal(result[0].file.name,'sample.docx');
});
test('unknown commands and non-mock transports are rejected',async()=>{
  await assert.rejects(runOperation('OTHER',[file(1)],async()=>true),/Unknown command/);
  await assert.rejects(runOperation('PDF',[file(1)],async()=>true,{mode:'live'}),/Only mock/);
});
test('manifest and both-surface registration use same component and command IDs',()=>{
  const root=path.resolve(__dirname,'..');
  const manifest=JSON.parse(fs.readFileSync(path.join(root,'src/extensions/pdfTools/PdfToolsCommandSet.manifest.json'),'utf8'));
  const xml=fs.readFileSync(path.join(root,'sharepoint/assets/elements.xml'),'utf8');
  assert.deepEqual(Object.keys(manifest.items),['PDF','GREYSCALE']);
  assert.ok(xml.includes('ClientSideComponentId="'+manifest.id+'"'));
  assert.match(xml,/Location="ClientSideExtension.ListViewCommandSet"/);
  assert.match(xml,/RegistrationId="101"/);
});
