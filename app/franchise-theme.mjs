export const TEAM_THEMES = {
    CSK: {
      primary: "#f5b000",
      secondary: "#004ba0",
      accent: "#fff3b0",
      glow: "rgba(245, 176, 0, 0.4)",
      onPrimary: "#070b1f",
      gradient: "linear-gradient(135deg, rgba(245, 176, 0, 0.28) 0%, rgba(0, 75, 160, 0.35) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    SRH: {
      primary: "#ff6a00",
      secondary: "#1e1e1e",
      accent: "#ffe2c1",
      glow: "rgba(255, 106, 0, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(255, 106, 0, 0.28) 0%, rgba(30, 30, 30, 0.5) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    MI: {
      primary: "#0066cc",
      secondary: "#cca038",
      accent: "#b3deff",
      glow: "rgba(0, 102, 204, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(0, 102, 204, 0.28) 0%, rgba(0, 43, 91, 0.6) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    RCB: {
      primary: "#d61a2c",
      secondary: "#1a1a1a",
      accent: "#ffa3b0",
      glow: "rgba(214, 26, 44, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(214, 26, 44, 0.28) 0%, rgba(20, 20, 20, 0.6) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    KKR: {
      primary: "#6b21a8",
      secondary: "#cca038",
      accent: "#e8d8ff",
      glow: "rgba(107, 33, 168, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(107, 33, 168, 0.28) 0%, rgba(35, 15, 60, 0.6) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    RR: {
      primary: "#ea1a85",
      secondary: "#004ba0",
      accent: "#ffc0e0",
      glow: "rgba(234, 26, 133, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(234, 26, 133, 0.28) 0%, rgba(0, 75, 160, 0.35) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    DC: {
      primary: "#2563eb",
      secondary: "#d61a2c",
      accent: "#bfbfff",
      glow: "rgba(37, 99, 235, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(37, 99, 235, 0.28) 0%, rgba(180, 20, 30, 0.3) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    PBKS: {
      primary: "#dc2626",
      secondary: "#94a3b8",
      accent: "#ffb0b0",
      glow: "rgba(220, 38, 38, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(220, 38, 38, 0.28) 0%, rgba(40, 10, 15, 0.6) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    GT: {
      primary: "#1e3a8a",
      secondary: "#cca038",
      accent: "#c4d4ff",
      glow: "rgba(30, 58, 138, 0.45)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(30, 58, 138, 0.32) 0%, rgba(15, 23, 42, 0.8) 60%, rgba(7, 11, 31, 0.98) 100%)"
    },
    LSG: {
      primary: "#0284c7",
      secondary: "#ea580c",
      accent: "#cbe7ff",
      glow: "rgba(2, 132, 199, 0.4)",
      onPrimary: "#ffffff",
      gradient: "linear-gradient(135deg, rgba(2, 132, 199, 0.28) 0%, rgba(15, 30, 55, 0.7) 60%, rgba(7, 11, 31, 0.98) 100%)"
    }
  };
const NAMES = { CSK:"Chennai Super Kings", MI:"Mumbai Indians", RCB:"Royal Challengers Bengaluru", KKR:"Kolkata Knight Riders", SRH:"Sunrisers Hyderabad", RR:"Rajasthan Royals", DC:"Delhi Capitals", PBKS:"Punjab Kings", GT:"Gujarat Titans", LSG:"Lucknow Super Giants" };
const KEY = "powerplay-franchise-theme";
export const franchiseCode = name => Object.hasOwn(TEAM_THEMES,name) ? name : Object.keys(NAMES).find(code => NAMES[code] === name);
export function rememberedFranchise() { try { return franchiseCode(localStorage.getItem(KEY)); } catch { return undefined; } }
export function primaryTextColor(hex) {
  const rgb = hex.slice(1).match(/../g).map(n => parseInt(n,16)/255).map(n => n <= .04045 ? n/12.92 : ((n+.055)/1.055)**2.4);
  const luminance = rgb[0]*.2126 + rgb[1]*.7152 + rgb[2]*.0722;
  return luminance > .179 ? "#080b10" : "#ffffff";
}
export function readableAccent(hex) {
  const rgb=hex.slice(1).match(/../g).map(n=>parseInt(n,16));
  // Lift franchise colours toward white for readable text on dark surfaces.
  return "#"+rgb.map(n=>Math.round(n+(255-n)*.42).toString(16).padStart(2,"0")).join("");
}
export function applyFranchiseTheme(value, remember = true) {
  const code = franchiseCode(value), root = globalThis.document?.documentElement;
  if (!root) return;
  const theme = TEAM_THEMES[code];
  if (!theme) {
    root.removeAttribute?.("data-franchise");
    for (const key of ["primary","secondary","accent","glow","on-primary","gradient","logo","readable"]) root.style.removeProperty(`--team-${key}`);
  } else {
    root.setAttribute?.("data-franchise",code);
    const tokens = { readable:readableAccent(theme.primary), primary:theme.primary, secondary:theme.secondary, accent:theme.accent, glow:theme.glow, "on-primary":primaryTextColor(theme.primary), gradient:theme.gradient, logo:`url("/app/icons/teams/${code}.svg")` };
    for (const [name,value] of Object.entries(tokens)) root.style.setProperty(`--team-${name}`,value);
    if (remember) try { localStorage.setItem(KEY,code); } catch {}
  }
  const identity = document.getElementById("franchise-identity");
  if (identity) {
    identity.hidden = !theme;
    if (theme) identity.innerHTML = `<img src="/app/icons/teams/${code}.svg" alt="" width="32" height="32"><span><small>YOUR FRANCHISE</small><b>${NAMES[code]}</b></span>`;
  }
  const meta = document.querySelector('meta[name="theme-color"]');
  meta?.setAttribute?.("content",theme?.secondary || "#10131d");
  return code;
}
