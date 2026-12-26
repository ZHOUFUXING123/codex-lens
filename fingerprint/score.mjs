// Fixed-version Dubias / lmfpd. Load just the local statistical detector.
import {readFileSync} from 'node:fs';
import {decodeDetector} from './vendor/fpd-v7qh6e8w.js';
import {analyzeSharedOutputs} from './vendor/fpd-r7exp63t.js';
const files = name=>readFileSync(new URL(name,import.meta.url));
const bank=JSON.parse(files('./vendor/models.json'));
const artifact=decodeDetector(files('./vendor/shared_detector.bin'));
const outputs=JSON.parse(readFileSync(0,'utf8'));
const result=analyzeSharedOutputs(outputs,bank,artifact);
console.log(JSON.stringify({status:result.decision,valid:result.used_outputs,
  top:result.results.slice(0,3).map(m=>({name:m.model,score:m.probability}))}));
