/** JACKZIP Phase 002B — standalone, read-only regression harness.
 * Original baseline stays untouched. No network requests. No real personal data.
 * Run: node --test audit/defect-regression.mjs
 * Optional JACKZIP_BASELINE_DIR=/absolute/path/to/checkout
 * Expected on pinned baseline: 13 failing defect tests, 7 passing controls.
 * Proposed invalid-command contract: explicit invalid/error/unsupported state,
 * or a deliberate SyntaxError/RangeError, not silent fallback to highest.
 */
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const root=process.env.JACKZIP_BASELINE_DIR ? resolve(process.env.JACKZIP_BASELINE_DIR) : fileURLToPath(new URL('../baseline/',import.meta.url));
const load=f=>import(pathToFileURL(resolve(root,f)).href);
const {extractZipCandidates:z}=await load('parser.js');
const {parseCommand,applyCommand}=await load('commands.js');
const {makeTxt,makeCsv}=await load('export.js');
const ready=s=>z(s).ready.map(x=>x.zip);
const rows=[{zip:'03076',estimate:140000,available:true},{zip:'10001',estimate:100000,available:true},{zip:'90008',estimate:60000,available:true}];
const invalidCommand=c=>['invalid','error','unsupported'].includes(c?.type);
function commandOrExplicitRejection(s){try{return parseCommand(s)}catch(e){if(e instanceof SyntaxError||e instanceof RangeError)return {type:'invalid'};throw e}}

test('BRAIN-001: labeled invoice ZIP+4-shaped token is not lookup-ready',()=>assert.deepEqual(ready('Invoice 10001-1234'),[]));
test('BRAIN-002: short invoice cannot inflate occurrence count',()=>{const r=z('ZIP: 03076 NH | Invoice 3076');assert.deepEqual(r.ready.map(x=>[x.zip,x.occurrences]),[['03076',1]])});
test('BRAIN-003: currency is not a normalized ZIP',()=>assert.deepEqual(ready('MA ZIP $1500'),[]));
test('BRAIN-004: zero ZIP+4 base is invalid',()=>{const r=z('00000-1234');assert.deepEqual(r.ready,[]);assert.ok(r.invalid.some(x=>String(x.token).startsWith('00000')),'placeholder must be surfaced as invalid')});
test('BRAIN-005: comma-separated order and ZIP labels are isolated',()=>assert.deepEqual(ready('Order 10001, ZIP: 03076'),['03076']));
test('BRAIN-006: ordinary lowercase preposition is not state evidence',()=>{const r=z('I am in 10001');const row=r.ready.find(x=>x.zip==='10001');assert.ok(row,'legitimate ZIP signal must survive');assert.ok(!row.sourceStates.includes('IN'));assert.notEqual(row.contextStatus,'AGREES')});
test('BRAIN-007: unrelated preceding geographic rows cannot assign state to explicit ZIP',()=>{const r=z('NY 10001\nCA 90008\nZIP: 03076');assert.deepEqual(r.ready.map(x=>x.zip),['10001','90008','03076']);const row=r.ready.find(x=>x.zip==='03076');assert.deepEqual(row.sourceStates,[]);assert.notEqual(row.contextStatus,'AGREES')});
test('BRAIN-008: conflicting state evidence remains visible after aggregation',()=>{const row=z('NH 03076\nNY 03076').ready.find(x=>x.zip==='03076');assert.ok(row);assert.equal(row.occurrences,2);assert.deepEqual([...row.sourceStates].sort(),['NH','NY']);assert.equal(row.contextStatus,'CONFLICT')});
test('BRAIN-009: phone fragments excluded from review and ready queues',()=>{const r=z('ZIP: 03076 NH | Phone: 603-555-0123');assert.deepEqual(r.ready.map(x=>x.zip),['03076']);assert.ok(!r.review.some(x=>['603','555','0123'].includes(x.token))) });
test('CMD-001: descending ranking phrases return every ranked row',()=>{for(const s of ['highest to lowest','richest to poorest']){const c=parseCommand(s);assert.equal(c.type,'all',s);assert.deepEqual(applyCommand(rows,c).map(x=>x.zip),['03076','10001','90008'],s)}});
test('CMD-002: top zero is rejected or represented consistently',()=>{const c=commandOrExplicitRejection('top 0');if(invalidCommand(c))return;assert.equal(c.type,'top');assert.ok((c.count===0 && /\b0\b/.test(c.label) && applyCommand(rows,c).length===0)||(c.count===1 && /\b1\b/.test(c.label) && applyCommand(rows,c).length===1),JSON.stringify(c))});
test('CMD-003: malformed grouping does not silently become valid threshold',()=>assert.ok(invalidCommand(commandOrExplicitRejection('above 1,2,3')),'require explicit rejection/clarification'));
test('EXP-001: TXT and CSV support alternate occurrence count',()=>{const row={zip:'03076',occurrences:2};assert.match(makeTxt([row],{}),/\[2 occurrences\]/);assert.equal(makeCsv([row],{}).split('\r\n')[1].split(',')[5],'"2"')});

test('CONTROL-01: genuine ZIP+4 still retains base and suffix',()=>{const r=z('New York, NY 10001-1234');assert.deepEqual(r.ready.map(x=>x.zip),['10001']);assert.equal(r.occurrences[0].plus4,'1234')});
test('CONTROL-02: explicit short ZIP normalization with local state remains supported',()=>{const r=z('NH ZIP 3076');assert.deepEqual(r.ready.map(x=>x.zip),['03076']);assert.equal(r.ready[0].normalization.from,'3076')});
test('CONTROL-03: leading zeros and genuine duplicate lineage preserved',()=>{const r=z('03076\n03076\nZIP:03076');assert.equal(r.ready[0].zip,'03076');assert.equal(r.ready[0].occurrences,3);assert.equal(r.ready[0].occurrenceIds.length,3)});
test('CONTROL-04: explicit uppercase state abbreviation remains recognized',()=>{const row=z('IN 46201').ready[0];assert.equal(row.zip,'46201');assert.deepEqual(row.sourceStates,['IN'])});
test('CONTROL-05: ZIP column isolates ordinary order IDs',()=>assert.deepEqual(ready('city,state,zip,order\nPelham,NH,03076,12345'),['03076']));
test('CONTROL-06: legitimate lowest, top and grouped thresholds still work',()=>{assert.equal(parseCommand('lowest').type,'lowest');assert.equal(parseCommand('top 2').count,2);assert.equal(parseCommand('above 100,000').value,100000);assert.deepEqual(applyCommand(rows,parseCommand('rank all')).map(x=>x.zip),['03076','10001','90008'])});
test('CONTROL-07: canonical occurrenceCount and missing income survive exports',()=>{const row={zip:'03076',occurrenceCount:3,estimate:null,moe:null};assert.match(makeTxt([row],{}),/\[3 occurrences\]/);assert.match(makeTxt([row],{}),/Unavailable/);assert.equal(makeCsv([row],{}).split('\r\n')[1].split(',')[5],'"3"')});
