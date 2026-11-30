import assert from 'node:assert/strict';
import {TEAM_THEMES,applyFranchiseTheme,rememberedFranchise,primaryTextColor,readableAccent,franchiseCode} from '../app/franchise-theme.mjs';
const properties=new Map(),attributes=new Map(),storage=new Map();
const identity={hidden:true,innerHTML:''};const meta={setAttribute:(k,v)=>attributes.set('meta:'+k,v)};
globalThis.document={documentElement:{style:{setProperty:(k,v)=>properties.set(k,v),removeProperty:k=>properties.delete(k)},setAttribute:(k,v)=>attributes.set(k,v),removeAttribute:k=>attributes.delete(k)},getElementById:()=>identity,querySelector:()=>meta};
globalThis.localStorage={getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)};
const luminance=hex=>hex.slice(1).match(/../g).map(n=>parseInt(n,16)/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0);
for(const [code,theme] of Object.entries(TEAM_THEMES)){
 applyFranchiseTheme(code);
 assert.equal(attributes.get('data-franchise'),code);
 assert.equal(properties.get('--team-primary'),theme.primary);
 assert(properties.get('--team-logo').includes(`${code}.svg`));assert(identity.innerHTML.includes(`${code}.svg`));
 assert.equal(rememberedFranchise(),code);
 const selected=luminance(readableAccent(theme.primary)),ink=luminance('#080b10');assert((Math.max(selected,ink)+.05)/(Math.min(selected,ink)+.05)>=4.5,`${code}: selected toggle contrast`);
 const a=luminance(theme.primary),b=luminance(primaryTextColor(theme.primary));assert((Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5,`${code}: button contrast`);
}
assert.equal(franchiseCode('Sunrisers Hyderabad'),'SRH');assert.equal(franchiseCode('constructor'),undefined);
applyFranchiseTheme('SRH');assert.equal(properties.get('--team-primary'),'#ff6a00');
applyFranchiseTheme('MI');assert.equal(properties.get('--team-primary'),'#0066cc');assert(!identity.innerHTML.includes('SRH.svg'));
applyFranchiseTheme(undefined,false);assert(!attributes.has('data-franchise'));assert.equal(properties.size,0);assert(identity.hidden);
console.log('PASS: all ten palettes, selected-team persistence, official identity, stale theme cleanup, and WCAG AA button contrast');
