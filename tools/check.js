const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.match(/<script type="module">([\s\S]*?)<\/script>/)[1];
try { new Function(script.replace(/^import.*$/gm, '')); console.log('Syntax OK'); } catch (e) { console.log('SYNTAX ERROR:', e.message); process.exit(1); }
// 擷取產生器部分單獨測試
const start = script.indexOf('function rng');
const end = script.indexOf('// ── 狀態');
const CLUES = { easy: 40, medium: 32, hard: 26 };
const gen = new Function('CLUES', script.slice(start, end) + '; return {makePuzzle,countSolutions};')(CLUES);
for (const d of ['easy','medium','hard']) {
  const t = Date.now();
  for (let s = 1; s <= 5; s++) {
    const {puz, sol} = gen.makePuzzle(s*7919, d);
    const clues = puz.filter(Boolean).length;
    const n = gen.countSolutions(puz.slice(), 3);
    const same = JSON.stringify(gen.makePuzzle(s*7919, d).puz) === JSON.stringify(puz);
    if (n !== 1 || !same) console.log('BAD', d, s, n, same);
    if (s===1) console.log(d, 'clues', clues);
  }
  console.log(d, 'ms/5 puzzles', Date.now()-t);
}
