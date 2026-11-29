// Phase 003C supplemental command acceptance cases; run against working copy.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {parseCommand,applyCommand} from '../commands.js';
const rows=[{zip:'03076',estimate:140000,available:true},{zip:'10001',estimate:100000,available:true},{zip:'90008',estimate:60000,available:true}];
const rejects=q=>{const c=parseCommand(q);assert.equal(c.type,'invalid',q);assert.match(c.label,/INVALID COMMAND/);assert.deepEqual(applyCommand(rows,c),[]);assert.ok(!c.copyAfter&&!c.exportAfter)};
test('C-01: bare top and punctuation-only top request rejected',()=>{for(const q of ['top','top?','TOP','show me top'])rejects(q)});
test('C-02: incomplete copy-top does not silently select highest',()=>{for(const q of ['copy top','copy the top','copy top?'])rejects(q)});
test('C-03: one or zero comparison ZIPs rejected',()=>{for(const q of ['compare','compare 03076','03076 vs','compare 0307 10001'])rejects(q)});
test('C-04: duplicate-only comparison rejected',()=>{for(const q of ['compare 03076 03076','03076 vs 03076'])rejects(q)});
test('C-05: placeholder comparison rejected',()=>rejects('compare 00000 03076'));
test('C-06: compare distinct ZIP strings with leading zeros',()=>{for(const q of ['compare 03076 10001','compare 03076 vs 10001','03076 versus 10001','03076 vs. 10001']){const c=parseCommand(q);assert.equal(c.type,'compare');assert.deepEqual(c.zips,['03076','10001']);assert.deepEqual(applyCommand(rows,c).map(x=>x.zip),['03076','10001'])}});
test('C-07: repeats alongside two distinct ZIPs collapse deterministically',()=>assert.deepEqual(parseCommand('compare 03076 10001 03076').zips,['03076','10001']));
test('C-08: valid top/copy/export commands preserve flags and counts',()=>{assert.equal(parseCommand('top 2').count,2);assert.equal(parseCommand('copy the top 2').copyAfter,true);assert.equal(parseCommand('export all').exportAfter,true);assert.equal(parseCommand('download all').exportAfter,true)});
test('C-09: blank and natural highest/lowest/rank-all instructions remain compatible',()=>{for(const [q,t] of [['','highest'],['what is the highest income?','highest'],['lowest','lowest'],['highest to lowest','all'],['richest to poorest','all']])assert.equal(parseCommand(q).type,t,q)});
