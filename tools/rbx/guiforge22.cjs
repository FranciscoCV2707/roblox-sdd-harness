'use strict';

// Local document engine. No network, filesystem paths, eval or editor dependencies.
// The host owns all files and applies only the validated scalar replacements.
const own = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);
const object = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const pointerKey = s => s.replace(/~/g, '~0').replace(/\//g, '~1');
const forbidden = /^(?:__proto__|constructor|prototype|code|script|scripts|source|luau|lua|actions?|events?|bindings?|url|uri|links?|assets?|images?|credentials?|auth|password|secrets?|tokens?|metadata|plugins?|html|css)$/i;
const color = /^#[0-9a-f]{6}(?:[0-9a-f]{2})?$/i;
const safeText = s => typeof s === 'string' && s.length <= 512 &&
    !/[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]|(?:https?|file|data|javascript|rbxassetid):/i.test(s);
const tag = s => s.replace(/[_-]/g, '').toLowerCase();

function requireValid(condition, message) {
    if (!condition) throw new Error(message);
}

function shape(value, allowed, required = []) {
    requireValid(object(value) && Object.keys(value).every(k => allowed.includes(k)) &&
        required.every(k => own(value, k)), 'Argumentos desconocidos o incompletos.');
}

function fieldType(key, value) {
    const k = tag(key);
    if (/^(?:text|label|title|subtitle|caption|placeholder|placeholdertext|buttontext|description|tooltiptext|displayname)$/.test(k)
            && safeText(value)) return 'text';
    if (/^(?:(?:background|text|border|stroke|fill|shadow|image|accent|placeholder|tint)?color3?|fill|stroke|background|hex)$/.test(k)
            && typeof value === 'string' && color.test(value)) return 'color';
    if (/^(visible|enabled|active|textscaled|textwrapped|clipsdescendants|richtext)$/.test(k)
            && typeof value === 'boolean') return 'boolean';
    if (typeof value !== 'number' || !Number.isFinite(value)) return null;
    if (/^(?:[a-z]*transparency|opacity|alpha|anchorscale)$/.test(k)) return 'ratio';
    if (/^(?:width|height|radius|cornerradius|padding|paddingtop|paddingright|paddingleft|paddingbottom|gap|fontsize|textsize|thickness|borderpixelsize)$/.test(k)) return 'size';
    if (/^(?:x|y|offsetx|offsety|xoffset|yoffset|scale|xscale|yscale|scalex|scaley|rotation)$/.test(k)) return 'number';
    return null;
}

function collect(doc) {
    requireValid(object(doc) && Object.keys(doc).length, 'Guarda un proyecto JSON desde GuiForge.');
    const fields = new Map();
    let count = 0;
    function visit(value, path, depth, blocked) {
        requireValid(++count <= 150000 && depth <= 64, 'Proyecto demasiado complejo.');
        if (value === null || typeof value !== 'object') return;
        for (const [key, item] of Object.entries(value)) {
            const pointer = path + '/' + pointerKey(key);
            const hidden = blocked || forbidden.test(key) || pointer.length > 512 ||
                /[\x00-\x1f\x7f]/.test(key);
            const kind = hidden ? null : fieldType(key, item);
            if (kind) {
                requireValid(typeof item !== 'number' || Math.abs(item) <= Number.MAX_SAFE_INTEGER,
                    'Propiedad numérica fuera del intervalo seguro.');
                fields.set(pointer, {path: pointer, kind, value: item});
            }
            visit(item, pointer, depth + 1, hidden);
        }
    }
    visit(doc, '', 0, false);
    requireValid(fields.size > 0, 'Sin campos compatibles. Comprueba el proyecto original.');
    return fields;
}

function page(rows, args) {
    shape(args, ['query', 'offset', 'limit']);
    const {query = '', offset = 0, limit = 24} = args;
    requireValid(typeof query === 'string' && query.length <= 100 &&
        Number.isInteger(offset) && offset >= 0 && offset <= 150000 &&
        Number.isInteger(limit) && limit >= 1 && limit <= 50, 'Revisa query, offset y limit.');
    const q = query.toLowerCase();
    const matches = rows.filter(row => !q || row.path.toLowerCase().includes(q) ||
        String(row.value).toLowerCase().includes(q));
    return {total: matches.length, rows: matches.slice(offset, offset + limit),
        nextOffset: offset + limit < matches.length ? offset + limit : null};
}

function validateValue(field, value) {
    const {kind} = field;
    if (kind === 'text') return safeText(value);
    if (kind === 'color') return typeof value === 'string' && color.test(value) &&
        value.length === field.value.length;
    if (kind === 'boolean') return typeof value === 'boolean';
    if (typeof value !== 'number' || !Number.isFinite(value)) return false;
    if (kind === 'ratio') return value >= 0 && value <= 1;
    if (kind === 'size') return value >= 0 && value <= 16384;
    return Math.abs(value) <= 32768;
}

function changes(fields, args, tokens) {
    shape(args, ['changes'], ['changes']);
    requireValid(Array.isArray(args.changes) && args.changes.length >= 1 &&
        args.changes.length <= 64, 'Usa entre 1 y 64 cambios.');
    const seen = new Set();
    return args.changes.map(edit => {
        shape(edit, ['path', 'expected', 'value', 'token'], ['path', 'expected']);
        const field = fields.get(edit.path);
        requireValid(field && !seen.has(edit.path), 'Ruta ausente, protegida o repetida.');
        seen.add(edit.path);
        requireValid(field.value === edit.expected, 'Valor anterior distinto. Repite la inspección.');
        requireValid(own(edit, 'value') !== own(edit, 'token'), 'Indica value o token.');
        let value = edit.value;
        if (own(edit, 'token')) {
            requireValid(typeof edit.token === 'string' && own(tokens, edit.token), 'Token UI desconocido.');
            value = tokens[edit.token];
        }
        requireValid(validateValue(field, value) && value !== field.value, 'Valor inválido o sin cambios.');
        return {path: field.path, before: field.value, after: value};
    });
}

function run({op, doc, args = {}, tokens = {}, reopened}) {
    const fields = collect(doc);
    switch (op) {
        case 'status':
            shape(args, []);
            return {editable: fields.size, tokens: Object.keys(tokens).length};
        case 'inspect': return page([...fields.values()], args);
        case 'tokens': return page(Object.entries(tokens).map(([path, value]) => ({path, value})), args);
        case 'preview':
        case 'apply': return {changes: changes(fields, args, tokens)};
        case 'verify': {
            shape(args, []);
            const saved = collect(reopened);
            const mismatch = [];
            for (const [path, field] of fields) {
                if (saved.get(path)?.value !== field.value) mismatch.push(path);
            }
            for (const path of saved.keys()) if (!fields.has(path)) mismatch.push(path);
            return {checked: fields.size, matches: !mismatch.length, differences: mismatch.length,
                firstPaths: mismatch.slice(0, 12)};
        }
        default: throw new Error('Operación no admitida.');
    }
}

module.exports = {run};
if (require.main === module) {
    const fs = require('node:fs');
    try {
        const result = run(JSON.parse(fs.readFileSync(0, 'utf8')));
        process.stdout.write(JSON.stringify({result}));
    } catch (error) {
        process.stdout.write(JSON.stringify({error: error.message}));
        process.exitCode = 1;
    }
}
