// Minimal zero-dependency QR Code (ISO/IEC 18004) SVG generator for 3DS FBI installs.
// Byte mode, Error Correction Level L, Versions 1..10 (up to 271 UTF-8 bytes).

const EXP = new Uint8Array(512);
const LOG = new Uint8Array(256);
{
  let v = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = v;
    LOG[v] = i;
    v <<= 1;
    if (v & 0x100) v ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
}

// Version 1..10 ECC-L parameters: [totalDataCodewords, eccPerBlock, numBlocksGroup1, dataPerBlockG1, numBlocksG2, dataPerBlockG2]
const VER_L = [
  null,
  [19, 7, 1, 19, 0, 0],
  [34, 10, 1, 34, 0, 0],
  [55, 15, 1, 55, 0, 0],
  [80, 20, 1, 80, 0, 0],
  [108, 26, 1, 108, 0, 0],
  [136, 18, 2, 68, 0, 0],
  [156, 20, 2, 78, 0, 0],
  [194, 24, 2, 97, 0, 0],
  [232, 30, 2, 116, 0, 0],
  [274, 18, 2, 68, 2, 69],
];

const ALIGN = [
  null,
  [],
  [6, 18],
  [6, 22],
  [6, 26],
  [6, 30],
  [6, 34],
  [6, 22, 38],
  [6, 24, 42],
  [6, 26, 46],
  [6, 28, 50],
];

function rsGenPoly(deg) {
  let poly = [1];
  for (let i = 0; i < deg; i++) {
    const next = new Array(poly.length + 1).fill(0);
    const root = EXP[i];
    for (let j = 0; j < poly.length; j++) {
      next[j] ^= poly[j];
      if (poly[j]) next[j + 1] ^= EXP[LOG[poly[j]] + LOG[root]];
    }
    poly = next;
  }
  return poly;
}

function rsRemainder(data, deg) {
  const gen = rsGenPoly(deg);
  const rem = new Uint8Array(deg);
  for (const b of data) {
    const factor = b ^ rem[0];
    rem.copyWithin(0, 1);
    rem[deg - 1] = 0;
    if (factor) {
      for (let i = 0; i < deg; i++) {
        if (gen[i + 1]) rem[i] ^= EXP[LOG[gen[i + 1]] + LOG[factor]];
      }
    }
  }
  return rem;
}

function encodeBits(bytes, ver) {
  const cap = VER_L[ver][0];
  const bits = [];
  const push = (val, len) => {
    for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
  };
  push(0b0100, 4); // Byte mode
  push(bytes.length, ver >= 10 ? 16 : 8);
  for (const b of bytes) push(b, 8);
  const maxBits = cap * 8;
  for (let i = 0; i < 4 && bits.length < maxBits; i++) bits.push(0);
  while (bits.length % 8 !== 0) bits.push(0);
  const cw = [];
  for (let i = 0; i < bits.length; i += 8) {
    let b = 0;
    for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
    cw.push(b);
  }
  let pad = 0xec;
  while (cw.length < cap) {
    cw.push(pad);
    pad = pad === 0xec ? 0x11 : 0xec;
  }
  return cw;
}

function makeCodewords(bytes, ver) {
  const [, eccLen, g1n, g1d, g2n, g2d] = VER_L[ver];
  const raw = encodeBits(bytes, ver);
  const dataBlocks = [];
  const eccBlocks = [];
  let off = 0;
  for (let i = 0; i < g1n; i++) {
    const blk = raw.slice(off, off + g1d);
    off += g1d;
    dataBlocks.push(blk);
    eccBlocks.push(rsRemainder(blk, eccLen));
  }
  for (let i = 0; i < g2n; i++) {
    const blk = raw.slice(off, off + g2d);
    off += g2d;
    dataBlocks.push(blk);
    eccBlocks.push(rsRemainder(blk, eccLen));
  }
  const out = [];
  const maxD = Math.max(g1d, g2d);
  for (let i = 0; i < maxD; i++) {
    for (const b of dataBlocks) if (i < b.length) out.push(b[i]);
  }
  for (let i = 0; i < eccLen; i++) {
    for (const b of eccBlocks) out.push(b[i]);
  }
  return out;
}

function bch15_5(data5) {
  let d = data5 << 10;
  for (let i = 14; i >= 10; i--) {
    if ((d >> i) & 1) d ^= 0x537 << (i - 10);
  }
  return ((data5 << 10) | d) ^ 0x5412;
}

function bch18_6(ver) {
  let d = ver << 12;
  for (let i = 17; i >= 12; i--) {
    if ((d >> i) & 1) d ^= 0x1f25 << (i - 12);
  }
  return (ver << 12) | d;
}

function buildMatrix(text) {
  const bytes = new TextEncoder().encode(text);
  let ver = 1;
  while (ver <= 10) {
    const overhead = ver >= 10 ? 3 : 2;
    if (bytes.length + overhead <= VER_L[ver][0]) break;
    ver++;
  }
  if (ver > 10) return null;

  const size = ver * 4 + 17;
  const mod = Array.from({ length: size }, () => new Uint8Array(size));
  const func = Array.from({ length: size }, () => new Uint8Array(size));

  const setFunc = (r, c, v) => {
    if (r >= 0 && r < size && c >= 0 && c < size) {
      mod[r][c] = v ? 1 : 0;
      func[r][c] = 1;
    }
  };

  // Finder patterns + separators
  const finder = (r0, c0) => {
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const inside = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
        const dark = inside && (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
        setFunc(r0 + dr, c0 + dc, dark);
      }
    }
  };
  finder(0, 0);
  finder(0, size - 7);
  finder(size - 7, 0);

  // Timing patterns
  for (let i = 8; i < size - 8; i++) {
    setFunc(6, i, i % 2 === 0);
    setFunc(i, 6, i % 2 === 0);
  }

  // Alignment patterns
  const pos = ALIGN[ver];
  for (const r of pos) {
    for (const c of pos) {
      if (func[r][c]) continue;
      for (let dr = -2; dr <= 2; dr++) {
        for (let dc = -2; dc <= 2; dc++) {
          const d = Math.max(Math.abs(dr), Math.abs(dc));
          setFunc(r + dr, c + dc, d !== 1);
        }
      }
    }
  }

  // Reserve format info + dark module
  for (let i = 0; i < 9; i++) {
    if (!func[8][i]) setFunc(8, i, 0);
    if (!func[i][8]) setFunc(i, 8, 0);
  }
  for (let i = 0; i < 8; i++) {
    setFunc(8, size - 1 - i, 0);
    setFunc(size - 1 - i, 8, 0);
  }
  setFunc(size - 8, 8, 1);

  // Version info (ver >= 7)
  if (ver >= 7) {
    const vbits = bch18_6(ver);
    for (let i = 0; i < 18; i++) {
      const bit = (vbits >> i) & 1;
      const a = Math.floor(i / 3);
      const b = size - 11 + (i % 3);
      setFunc(a, b, bit);
      setFunc(b, a, bit);
    }
  }

  // Place data bits in zigzag order
  const cw = makeCodewords(bytes, ver);
  let bitIdx = 0;
  const totalBits = cw.length * 8;
  let upward = true;
  for (let right = size - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < size; step++) {
      const r = upward ? size - 1 - step : step;
      for (let k = 0; k < 2; k++) {
        const c = right - k;
        if (func[r][c]) continue;
        let bit = 0;
        if (bitIdx < totalBits) {
          bit = (cw[bitIdx >> 3] >> (7 - (bitIdx & 7))) & 1;
          bitIdx++;
        }
        mod[r][c] = bit;
      }
    }
    upward = !upward;
  }

  // Apply mask 0 ((r + c) % 2 === 0) — simple, balanced, fast
  const maskId = 0;
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (!func[r][c] && (r + c) % 2 === 0) mod[r][c] ^= 1;
    }
  }

  // Write format info (ECC L = 01, mask = 000 -> 0b01000 = 8)
  const fbits = bch15_5((0b01 << 3) | maskId);
  const fCoords1 = [
    [8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8],
    [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8],
  ];
  const fCoords2 = [
    [size - 1, 8], [size - 2, 8], [size - 3, 8], [size - 4, 8], [size - 5, 8], [size - 6, 8], [size - 7, 8],
    [8, size - 8], [8, size - 7], [8, size - 6], [8, size - 5], [8, size - 4], [8, size - 3], [8, size - 2], [8, size - 1],
  ];
  for (let i = 0; i < 15; i++) {
    const bit = (fbits >> (14 - i)) & 1;
    mod[fCoords1[i][0]][fCoords1[i][1]] = bit;
    mod[fCoords2[i][0]][fCoords2[i][1]] = bit;
  }

  return mod;
}

export function qrSvg(text, { size = 180, fg = '#111217', bg = '#ffffff', quiet = 3 } = {}) {
  const m = buildMatrix(text);
  if (!m) return '';
  const n = m.length;
  const full = n + quiet * 2;
  let d = '';
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (m[r][c]) d += `M${c + quiet},${r + quiet}h1v1h-1z`;
    }
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${full} ${full}" width="${size}" height="${size}" shape-rendering="crispEdges" role="img" aria-label="QR Code"><rect width="${full}" height="${full}" fill="${bg}" rx="1.5"/><path d="${d}" fill="${fg}"/></svg>`;
}
