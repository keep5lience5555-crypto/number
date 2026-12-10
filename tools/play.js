window.__solve=function(){const g=[...document.querySelectorAll('#board .cell')].map(c=>c.classList.contains('given')?+c.textContent:0);
const ok=(i,v)=>{const r=i/9|0,c=i%9;for(let k=0;k<9;k++)if(g[r*9+k]===v||g[k*9+c]===v)return false;const br=r-r%3,bc=c-c%3;for(let y=0;y<3;y++)for(let x=0;x<3;x++)if(g[(br+y)*9+bc+x]===v)return false;return true};
const f=()=>{const i=g.indexOf(0);if(i<0)return true;for(let v=1;v<=9;v++)if(ok(i,v)){g[i]=v;if(f())return true;g[i]=0}return false};f();return g};
window.__play=async function(n,wrong){const s=window.__solve();const cells=[...document.querySelectorAll('#board .cell')];const pad=[...document.querySelectorAll('#pad button[data-v]')];let k=0;
const empt=cells.map((c,i)=>i).filter(i=>!cells[i].textContent).sort(()=>Math.random()-.5);
for(const i of empt){if(k>=n)break;cells[i].click();pad[(wrong?(s[i]%9):s[i]-1)].click();k++;await new Promise(r=>setTimeout(r,wrong?3300:150));}return k};
