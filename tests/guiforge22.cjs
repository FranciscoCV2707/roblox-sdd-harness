'use strict';
// Synthetic data only. This is not a claim about the editor's serialization.
const {run} = require('../tools/rbx/guiforge22.cjs');
const doc = {
    'ui/~a': [{Text: 'Play', TextSize: 18, BackgroundColor3: '#789abc', Visible: true,
        opacity: 0.8, Position: {x: -12}, id: 'internal', script: {text: 'ignore'}}],
    title: 'Mi juego', metadata: {title: 'oculto'}, token: 'ignore', unknown: 12
};
const original = JSON.stringify(doc);
const tokens = {'menu.go': '¡Jugar!', 'theme.accent': '#FFB200'};
const base = '/ui~1~0a/0/';
const call = (op, args, extra) => run({doc, op, args, tokens, ...extra});
let passed = 0;
function check(ok, label) {
    if (!ok) throw new Error(label);
    ++passed;
}
function rejects(fn, label) {
    let rejected = false;
    try { fn(); } catch { rejected = true; }
    check(rejected, label);
}
const edit = {path: base + 'Text', expected: 'Play', token: 'menu.go'};
const change = (...changes) => call('apply', {changes});
check(call('status').editable === 7, 'editable fields');
check(call('inspect', {query: 'PLAY'}).rows[0].path === edit.path, 'pointer escapes');
check(call('inspect', {query: 'ignore'}).total === 0, 'private keys');
check(call('inspect', {limit: 3}).nextOffset === 3, 'paging');
check(call('inspect', {offset: 6}).rows.length === 1, 'last page');
check(call('tokens', {query: 'theme'}).rows[0].value === '#FFB200', 'palette');
check(call('preview', {changes: [edit]}).changes[0].after === '¡Jugar!', 'token edit');
check(change(edit, {path: base + 'Visible', expected: true, value: false},
    {path: base + 'BackgroundColor3', expected: '#789abc', token: 'theme.accent'},
    {path: base + 'Position/x', expected: -12, value: 0}).changes.length === 4, 'batch');
check(change({path: '/title', expected: 'Mi juego', value: 'México 🚀'}).changes[0].after === 'México 🚀', 'unicode');
check(call('verify', {}, {reopened: {...doc, unknown: 55}}).matches, 'ignore other fields');
check(!call('verify', {}, {reopened: {...doc, title: 'Otra'}}).matches, 'detect changes');
check(!call('verify', {}, {reopened: {...doc, label: 'extra'}}).matches, 'extra fields');
for (const path of ['/metadata/title', '/token', '/__proto__/text', base + 'id', base + 'script/text',
    base + 'text', '/ui/~a/0/Text', '/constructor', '/ui~1~0a/00/Text']) {
    rejects(() => change({...edit, path}), path);
}
for (const value of [0, null, {}, [], true, 'Play', 'a'.repeat(513), 'file:///tmp', 'a\u0000b']) {
    rejects(() => change({path: edit.path, expected: 'Play', value}), 'unsafe literal');
}
for (const invalid of [{...edit, token: 'constructor'}, {...edit, value: 'x'}, {...edit, expected: 'Old'},
    {...edit, execute: true}, {path: base + 'opacity', expected: 0.8, value: 2},
    {path: base + 'TextSize', expected: 18, value: -1},
    {path: base + 'BackgroundColor3', expected: '#789abc', value: '#ffffff00'},
    {path: base + 'BackgroundColor3', expected: '#789abc', value: 'red'}]) {
    rejects(() => change(invalid), 'reject invalid edits');
}
rejects(() => change(), 'empty');
rejects(() => change(edit, edit), 'duplicate');
rejects(() => change(...Array(65).fill(edit)), 'too many');
rejects(() => call('inspect', {limit: 51}), 'limit');
rejects(() => call('inspect', {offset: -1}), 'offset');
rejects(() => call('status', {file: 'evil'}), 'arbitrary file');
rejects(() => call('shell'), 'unknown method');
rejects(() => call('inspect', {}, {doc: {secret: {title: 'hidden'}}}), 'no fields');
rejects(() => call('inspect', {}, {doc: Array.from({length: 80}).reduce(x => ({x}), {text:'x'})}), 'too deep');
rejects(() => call('status', {}, {doc: {x: 2 ** 53}}), 'lossy coordinate');
check(call('status', {}, {doc: {Text: 'X', id: 2 ** 53}}).editable === 1, 'opaque identifier');
check(JSON.stringify(doc) === original, 'immutable input');
console.log('GuiForge document checks: ' + passed);
