/* ==========================================================================
   MacrolibArchive: minimal ZIP and TAR(.GZ) reader/writer for data backlogs.
   No external libraries: uses the browser's CompressionStream /
   DecompressionStream ("deflate-raw", "gzip") when available.
   ========================================================================== */
(function () {
    'use strict';

    const enc = new TextEncoder();
    const dec = new TextDecoder('utf-8');
    const toBytes = (d) => (typeof d === 'string' ? enc.encode(d) : d);

    const CRC_TABLE = (() => {
        const t = new Uint32Array(256);
        for (let n = 0; n < 256; n++) {
            let c = n;
            for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
            t[n] = c >>> 0;
        }
        return t;
    })();

    function crc32(bytes) {
        let c = 0xffffffff;
        for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
        return (c ^ 0xffffffff) >>> 0;
    }

    async function transform(bytes, stream) {
        const out = new Blob([bytes]).stream().pipeThrough(stream);
        return new Uint8Array(await new Response(out).arrayBuffer());
    }
    const canCompress = (fmt) => { try { new CompressionStream(fmt); return true; } catch (e) { return false; } };
    const canDecompress = (fmt) => { try { new DecompressionStream(fmt); return true; } catch (e) { return false; } };

    function concat(parts) {
        const total = parts.reduce((s, p) => s + p.length, 0);
        const out = new Uint8Array(total);
        let off = 0;
        parts.forEach(p => { out.set(p, off); off += p.length; });
        return out;
    }

    /* ----------------------------- ZIP ------------------------------ */
    function dosDateTime(d) {
        const time = (d.getHours() << 11) | (d.getMinutes() << 5) | Math.floor(d.getSeconds() / 2);
        const date = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
        return { time, date };
    }

    /** files: [{name, data: string|Uint8Array}] (names ending in "/" are folders). */
    async function buildZip(files, when = new Date()) {
        const { time, date } = dosDateTime(when);
        const deflate = canCompress('deflate-raw');
        const locals = [], centrals = [];
        let offset = 0;

        for (const f of files) {
            const name = enc.encode(f.name);
            const isDir = f.name.endsWith('/');
            const raw = isDir ? new Uint8Array(0) : toBytes(f.data);
            let method = 0, body = raw;
            if (!isDir && deflate && raw.length > 64) {
                const packed = await transform(raw, new CompressionStream('deflate-raw'));
                if (packed.length < raw.length) { method = 8; body = packed; }
            }
            const crc = isDir ? 0 : crc32(raw);

            const lh = new DataView(new ArrayBuffer(30));
            lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true);
            lh.setUint16(8, method, true); lh.setUint16(10, time, true); lh.setUint16(12, date, true);
            lh.setUint32(14, crc, true); lh.setUint32(18, body.length, true); lh.setUint32(22, raw.length, true);
            lh.setUint16(26, name.length, true); lh.setUint16(28, 0, true);
            locals.push(new Uint8Array(lh.buffer), name, body);

            const ch = new DataView(new ArrayBuffer(46));
            ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true);
            ch.setUint16(8, 0x0800, true); ch.setUint16(10, method, true); ch.setUint16(12, time, true);
            ch.setUint16(14, date, true); ch.setUint32(16, crc, true); ch.setUint32(20, body.length, true);
            ch.setUint32(24, raw.length, true); ch.setUint16(28, name.length, true);
            ch.setUint32(38, isDir ? 0x10 : 0, true); ch.setUint32(42, offset, true);
            centrals.push(new Uint8Array(ch.buffer), name);

            offset += 30 + name.length + body.length;
        }
        const cd = concat(centrals);
        const end = new DataView(new ArrayBuffer(22));
        end.setUint32(0, 0x06054b50, true);
        end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
        end.setUint32(12, cd.length, true); end.setUint32(16, offset, true);
        return concat([...locals, cd, new Uint8Array(end.buffer)]);
    }

    async function readZip(bytes) {
        const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        let eocd = -1;
        for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65557); i--) {
            if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
        }
        if (eocd < 0) throw new Error('Invalid ZIP (central directory not found).');
        const count = dv.getUint16(eocd + 10, true);
        let p = dv.getUint32(eocd + 16, true);
        const out = new Map();
        for (let k = 0; k < count; k++) {
            if (dv.getUint32(p, true) !== 0x02014b50) throw new Error('Corrupted ZIP.');
            const method = dv.getUint16(p + 10, true);
            const csize = dv.getUint32(p + 20, true);
            const nlen = dv.getUint16(p + 28, true), elen = dv.getUint16(p + 30, true), clen = dv.getUint16(p + 32, true);
            const local = dv.getUint32(p + 42, true);
            const name = dec.decode(bytes.subarray(p + 46, p + 46 + nlen));
            p += 46 + nlen + elen + clen;
            if (name.endsWith('/')) continue;
            const start = local + 30 + dv.getUint16(local + 26, true) + dv.getUint16(local + 28, true);
            const body = bytes.subarray(start, start + csize);
            if (method === 0) out.set(name, body.slice());
            else if (method === 8) {
                if (!canDecompress('deflate-raw')) throw new Error('This browser cannot decompress ZIP; use the .tar.gz format.');
                out.set(name, await transform(body, new DecompressionStream('deflate-raw')));
            } else throw new Error(`Unsupported ZIP compression method (${method}) in ${name}.`);
        }
        return out;
    }

    /* ----------------------------- TAR ------------------------------ */
    function tarHeader(name, size, type, mtime) {
        const h = new Uint8Array(512);
        const put = (str, off, len) => h.set(enc.encode(str).subarray(0, len), off);
        const oct = (num, len) => num.toString(8).padStart(len - 1, '0') + '\0';
        put(name, 0, 100);   // longer names are carried by a preceding PAX header
        put(oct(type === '5' ? 0o755 : 0o644, 8), 100, 8);
        put(oct(0, 8), 108, 8); put(oct(0, 8), 116, 8);
        put(oct(size, 12), 124, 12);
        put(oct(mtime, 12), 136, 12);
        put('        ', 148, 8);
        put(type, 156, 1);
        put('ustar\0', 257, 6); put('00', 263, 2);
        const sum = h.reduce((s, b) => s + b, 0);
        put(sum.toString(8).padStart(6, '0') + '\0 ', 148, 8);
        return h;
    }

    function paxRecord(key, value) {
        // "<len> key=value\n", where <len> counts the whole record including itself
        const body = enc.encode(` ${key}=${value}\n`).length;
        let len = body + String(body).length;
        if (String(len).length !== String(body).length) len = body + String(len).length;
        return `${len} ${key}=${value}\n`;
    }

    function pushPadded(parts, data) {
        parts.push(data);
        const pad = (512 - (data.length % 512)) % 512;
        if (pad) parts.push(new Uint8Array(pad));
    }

    function buildTar(files, when = new Date()) {
        const mtime = Math.floor(when.getTime() / 1000);
        const parts = [];
        files.forEach(f => {
            const isDir = f.name.endsWith('/');
            const name = isDir ? f.name.slice(0, -1) : f.name;
            const data = isDir ? new Uint8Array(0) : toBytes(f.data);
            if (enc.encode(name).length > 100) {
                const pax = enc.encode(paxRecord('path', name));
                parts.push(tarHeader('PaxHeader/' + name.slice(-80), pax.length, 'x', mtime));
                pushPadded(parts, pax);
            }
            parts.push(tarHeader(name, data.length, isDir ? '5' : '0', mtime));
            if (data.length) pushPadded(parts, data);
        });
        parts.push(new Uint8Array(1024));
        return concat(parts);
    }

    async function buildTarGz(files, when) {
        if (!canCompress('gzip')) throw new Error('This browser cannot create .tar.gz; use the .zip format.');
        return transform(buildTar(files, when), new CompressionStream('gzip'));
    }

    function readTar(bytes) {
        const out = new Map();
        const str = (off, len) => {
            const s = bytes.subarray(off, off + len);
            const z = s.indexOf(0);
            return dec.decode(z >= 0 ? s.subarray(0, z) : s);
        };
        let p = 0, longName = null, paxPath = null;
        while (p + 512 <= bytes.length) {
            if (bytes.subarray(p, p + 512).every(b => b === 0)) break;
            let name = str(p, 100);
            const prefix = str(p + 257, 6).startsWith('ustar') ? str(p + 345, 155) : '';
            if (prefix) name = `${prefix}/${name}`;
            const size = parseInt(str(p + 124, 12).trim() || '0', 8) || 0;
            const type = String.fromCharCode(bytes[p + 156] || 48);
            const data = bytes.subarray(p + 512, p + 512 + size);
            p += 512 + Math.ceil(size / 512) * 512;

            if (type === 'L') { longName = dec.decode(data).replace(/\0+$/, ''); continue; }
            if (type === 'x') {
                const m = dec.decode(data).match(/\d+ path=([^\n]*)\n/);
                paxPath = m ? m[1] : null;
                continue;
            }
            if (type === 'g') continue;
            const finalName = paxPath || longName || name;
            paxPath = longName = null;
            if (type === '0' || type === '\0' || type === '7') out.set(finalName, data.slice());
        }
        return out;
    }

    /** Read a .zip, .tar.gz/.tgz or .tar archive. Returns Map(path -> Uint8Array). */
    async function readArchive(input) {
        const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
        if (bytes[0] === 0x50 && bytes[1] === 0x4b) return readZip(bytes);
        if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
            if (!canDecompress('gzip')) throw new Error('This browser cannot decompress .tar.gz; use the .zip format.');
            return readTar(await transform(bytes, new DecompressionStream('gzip')));
        }
        if (dec.decode(bytes.subarray(257, 262)) === 'ustar') return readTar(bytes);
        throw new Error('Unrecognised format: use a .zip or .tar.gz created by the backlog.');
    }

    window.MacrolibArchive = { crc32, buildZip, buildTar, buildTarGz, readZip, readTar, readArchive, decode: (b) => dec.decode(b) };
})();
