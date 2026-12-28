// Run after npm ci: node e_frontend/tests/offline-voice-capability.mjs
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('../', import.meta.url));
const entries = new Map();
Object.defineProperty(globalThis, 'localStorage', {value: {
  getItem: k => entries.get(k) ?? null, setItem: (k, v) => entries.set(k, String(v))
}});
const server = await createServer({root, configFile: false, logLevel: 'error', appType:'custom', optimizeDeps:{noDiscovery:true,include:[]},
  server:{middlewareMode: true, hmr:false, watch:null}});
try {
  const {createLocalService} = await server.ssrLoadModule('/02_网页源码/03_服务适配/local-practice-service.js');
  const service = createLocalService(undefined, {delay:0});
  assert.equal(service.asrAvailable(), false);
  // Nonempty, valid WAV encoding one second of silence, not an empty-blob shortcut.
  const sampleRate = 8000, pcm = Buffer.alloc(44 + sampleRate * 2);
  pcm.write('RIFF'); pcm.writeUInt32LE(pcm.length-8, 4); pcm.write('WAVEfmt ',8);
  pcm.writeUInt32LE(16,16); pcm.writeUInt16LE(1,20); pcm.writeUInt16LE(1,22);
  pcm.writeUInt32LE(sampleRate,24); pcm.writeUInt32LE(sampleRate*2,28);
  pcm.writeUInt16LE(2,32); pcm.writeUInt16LE(16,34); pcm.write('data',36);
  pcm.writeUInt32LE(pcm.length-44,40);
  await assert.rejects(service.transcribe({blob:new Blob([pcm],{type:'audio/wav'}),language:'zh'}), /没有语音识别服务/);
  assert.throws(() => service.create({mode:'mock',questionId:'Q001'}), /没有语音识别服务/);
  assert.deepEqual(service.list(), []);
  const practice = service.create({mode:'random',questionId:'Q001'});
  await assert.rejects(service.submit(practice.id, 'initial', {text:'示例', input:'voice', demo:true}), /没有语音识别服务/);
  assert.deepEqual(service.get(practice.id).answers, {});
  assert.equal(service.get(practice.id).stage, 'awaiting_initial');
  console.log('PASS: nonempty silent WAV rejected, mock creation and simulated voice submission prevented.');
} finally {
  await server.close();
}
