const v = (n) => `var(--${n})`;
export default { content: ["./index.html","./src/**/*.{ts,tsx}"], darkMode: ["class",'[data-theme="dark"]'],
theme:{extend:{fontFamily:{sans:['"Plus Jakarta Sans"',"system-ui","-apple-system",'"Segoe UI"',"sans-serif"],mono:["ui-monospace","Consolas","monospace"]},
colors:Object.fromEntries(["bg","surface","surface-2","border","text","text-muted","primary","primary-hover","primary-soft","on-primary","accent","accent-text","accent-soft","deep","navy","aqua","gold","success","warning","danger"].map(n=>[n,v(n)])),
borderRadius:{card:"14px",ctl:"10px"}}}};
