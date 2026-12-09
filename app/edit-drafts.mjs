const KEY='powerplay-edits-v1';
export function readEdits(key) {
  try {const rows=JSON.parse(localStorage.getItem(KEY));const value=Array.isArray(rows)?rows.find(row=>row?.key===key)?.value:null;return value && typeof value==='object' && !Array.isArray(value)?value:null;} catch {return null;}
}
export function writeEdits(key,value) {
  try {
    const rows=JSON.parse(localStorage.getItem(KEY));
    const kept=Array.isArray(rows)?rows.filter(row=>row && typeof row.key==='string' && row.key!==key):[];
    localStorage.setItem(KEY,JSON.stringify([...kept,{key,value}].slice(-16)));
  } catch {}
}
