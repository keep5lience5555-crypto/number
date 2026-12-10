const fs = require('fs');
const h = fs.readFileSync(process.argv[2], 'utf8');
for (const id of ['mv3d-run', 'mv-chime']) {
  const a = h.indexOf('<script id="' + id + '">');
  const b = h.indexOf('</script>', a);
  new Function(h.slice(a + ('<script id="' + id + '">').length, b));
  console.log(id, 'ok');
}
const a = h.indexOf('<script id="mv3d-data" type="application/json">');
JSON.parse(h.slice(a + '<script id="mv3d-data" type="application/json">'.length, h.indexOf('</script>', a)));
console.log('size', (h.length / 1024 | 0) + 'KB');
