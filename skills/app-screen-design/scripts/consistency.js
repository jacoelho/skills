// Consistency audit for SKILL.md step 8: the colours, typefaces, decoration and words a rendered
// page uses, checked against a style's tokens and references/tells.md. Inject into the page, then
// call window.__consistency({ tokens, fonts, fallbacks, root, exclude }). It reads only the rendered DOM.
(() => {
  // CIE76 distances. A colour within ON_TOKEN of a token is that token. Two text or border colours
  // within DRIFT of each other read as one decision made twice; tiers such as muted and faint, or
  // border and rule, sit further apart. Fills are left out: a surface one tone step from the
  // ground is about ΔE 2 by design.
  const ON_TOKEN = 2;
  const DRIFT = 3;
  const TEMPLATE_NEAR = 5;
  const CHROMATIC = 10;
  const SAMPLES = 5;
  const ICON = 32;
  const GENERIC = new Set(["serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif", "ui-sans-serif",
    "ui-monospace", "ui-rounded", "math", "emoji", "fangsong", "-apple-system", "blinkmacsystemfont"]);
  const HEADING = 'h1, h2, h3, h4, h5, h6, [role="heading"]';
  const MARKS = "path, rect, circle, ellipse, line, polyline, polygon";
  // Template defaults (Tailwind indigo, violet and purple 400-700) that no brand chose; a token
  // with the same value is the brand's and is not reported.
  const TEMPLATE_VIOLETS = ["#818cf8", "#6366f1", "#4f46e5", "#4338ca", "#a78bfa", "#8b5cf6", "#7c3aed", "#6d28d9", "#a855f7", "#9333ea"];
  // references/tells.md, Common cuts, owns these words. "Unlock" counts only before your, the or new:
  // "Unlock account" is a control.
  const COPY = [
    { check: "copy-hype", re: /\b(elevate|elevates|elevating|supercharg\w*|unleash\w*|empower\w*|streamlin\w*|seamless\w*|cutting-edge|next-gen\w*|game-chang\w*|revolution(?:ary|i[sz]\w*)|effortless\w*|intuitive\w*|unlock (your|the|new)|not just an? \w+)\b/i, what: "marketing words" },
    { check: "copy-build", re: /\b(powered by|built with|webassembly|in your browser|processed locally|no mocks|demo mode|sample data|mock data)\b/i, what: "the build or the brief" },
    { check: "copy-placeholder", re: /\b(lorem ipsum|acme|john doe|jane doe|user \d+)\b/i, what: "placeholder data" },
  ];
  // Emoji presentation only: text-style symbols such as ✔ ▶ ⚠ are glyph icons, not emoji.
  const EMOJI = /\p{Emoji_Presentation}|\p{Extended_Pictographic}\u{FE0F}/u;

  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const rgbaCache = new Map();
  // Computed colours can stay in the authored space (oklch, color()); the canvas resolves any of them to sRGB.
  function rgba(css) {
    let v = rgbaCache.get(css);
    if (v) return v;
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = "#000";
    ctx.fillStyle = css;
    ctx.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
    v = { r, g, b, a: a / 255 };
    rgbaCache.set(css, v);
    return v;
  }
  const over = (top, bottom) => ({
    r: top.r * top.a + bottom.r * (1 - top.a),
    g: top.g * top.a + bottom.g * (1 - top.a),
    b: top.b * top.a + bottom.b * (1 - top.a),
    a: 1,
  });
  const hex = ({ r, g, b }) => "#" + [r, g, b].map((c) => Math.round(c).toString(16).padStart(2, "0")).join("");
  const fromHex = (h) => {
    const s = h.length === 4 ? h.replace(/[0-9a-f]/gi, "$&$&").slice(1) : h.slice(1, 7);
    return { r: parseInt(s.slice(0, 2), 16), g: parseInt(s.slice(2, 4), 16), b: parseInt(s.slice(4, 6), 16), a: 1 };
  };
  function lab({ r, g, b }) {
    const lin = (c) => ((c /= 255) <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    const [R, G, B] = [lin(r), lin(g), lin(b)];
    const f = (t) => (t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116);
    const x = f((0.4124 * R + 0.3576 * G + 0.1805 * B) / 0.95047);
    const y = f(0.2126 * R + 0.7152 * G + 0.0722 * B);
    const z = f((0.0193 * R + 0.1192 * G + 0.9505 * B) / 1.08883);
    return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
  }
  const count = (n, noun) => n + " " + noun + (n === 1 ? "" : "s");
  const deltaE = (a, b) => Math.hypot(...lab(a).map((v, i) => v - lab(b)[i]));
  const chroma = (c) => Math.hypot(lab(c)[1], lab(c)[2]);
  const luminance = ({ r, g, b }) => {
    const lin = (c) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  };
  const contrast = (a, b) => {
    const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
  };

  // Accepts "name: colour" text, an object, or a list of either, later entries winning. Length
  // tokens are the geometry audit's and are left out here.
  const COLOUR = String.raw`#[0-9a-f]{3,8}\b|(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^)]*\)`;
  // A value that is no CSS colour, or a translucent one, whose colour depends on what lies beneath, is
  // left out and listed in meta.unusedTokens.
  function colourTokens(input, unused) {
    if (!input) return {};
    if (Array.isArray(input)) return Object.assign({}, ...input.map((i) => colourTokens(i, unused)));
    const whole = new RegExp("^(?:" + COLOUR + ")$", "i");
    const entries = typeof input === "object"
      ? Object.entries(input).map(([k, v]) => [k, String(v).trim()]).filter(([, v]) => whole.test(v))
      : [...String(input).matchAll(new RegExp("([a-z][a-z0-9-]*):\\s*(" + COLOUR + ")", "gi"))].map((m) => [m[1], m[2]]);
    return Object.fromEntries(entries.flatMap(([k, v]) => {
      const c = CSS.supports("color", v) && rgba(v);
      if (!c || c.a < 1) {
        unused.push({ name: k, value: v, reason: c ? "translucent" : "no CSS colour" });
        return [];
      }
      return [[k, hex(c)]];
    }));
  }

  window.__consistency = function (opts = {}) {
    const unusedTokens = [];
    const tokens = colourTokens(opts.tokens, unusedTokens);
    // references/foundation.md: accent-soft, unset, is accent at 12% over surface.
    if (!tokens["accent-soft"] && tokens.accent && tokens.surface) {
      tokens["accent-soft"] = hex(over({ ...fromHex(tokens.accent), a: 0.12 }, fromHex(tokens.surface)));
    }
    const tokenList = Object.entries(tokens).map(([name, value]) => ({ name, value, rgb: fromHex(value) }));
    const nearestToken = (c) => {
      let best;
      for (const t of tokenList) {
        const d = deltaE(c, t.rgb);
        if (!best || d < best.deltaE - 0.01) best = { names: [t.name], value: t.value, deltaE: d };
        else if (Math.abs(d - best.deltaE) <= 0.01 && t.value === best.value) best.names.push(t.name);
      }
      return best && { token: best.names.join("|"), value: best.value, deltaE: +best.deltaE.toFixed(1) };
    };

    const root = opts.root ? document.querySelector(opts.root) : document.body;
    if (!root) throw new Error("root " + opts.root + " matched nothing");
    const skipAlso = [window.__geometry?.overlay, opts.exclude].filter(Boolean).map((sel) => ", " + sel).join("");
    const skipped = (el) => el.closest("script, style, noscript, template" + skipAlso);
    const styleCache = new Map();
    const style = (el, pseudo) => {
      const key = pseudo ? null : el;
      let cs = key && styleCache.get(key);
      if (!cs) {
        cs = getComputedStyle(el, pseudo);
        if (key) styleCache.set(key, cs);
      }
      return cs;
    };
    const shown = (el) => (el.checkVisibility ? el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : style(el).visibility !== "hidden");
    const selectorOf = (el) => {
      const parts = [];
      for (let a = el; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
        if (a.id) {
          parts.unshift("#" + CSS.escape(a.id));
          return parts.join(" > ");
        }
        const same = [...a.parentElement.children].filter((c) => c.tagName === a.tagName);
        parts.unshift(same.length > 1 ? a.tagName.toLowerCase() + ":nth-of-type(" + (same.indexOf(a) + 1) + ")" : a.tagName.toLowerCase());
      }
      return ["body", ...parts].join(" > ");
    };
    const ownText = (el) => [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join(" ").replace(/\s+/g, " ").trim();

    const all = [root, ...root.querySelectorAll("*")].filter((el) => !skipped(el));
    const big = (r) => r.width > 1 && r.height > 1;
    // An element with display: contents has no box of its own, so its text is measured instead.
    const textShown = (el) =>
      [...el.childNodes].some((n) => {
        if (n.nodeType !== 3 || !n.textContent.trim()) return false;
        const range = document.createRange();
        range.selectNodeContents(n);
        return big(range.getBoundingClientRect());
      });
    // An svg shape, such as a straight line, can have no area of its own; its svg's box stands in.
    const inSvg = (el) => !!el.parentElement?.closest("svg");
    const visible = all.filter((el) =>
      style(el).display === "contents" ? (!el.parentElement || shown(el.parentElement)) && textShown(el)
        : inSvg(el) ? shown(el) && big(el.closest("svg").getBoundingClientRect())
          : shown(el) && big(el.getBoundingClientRect()));
    const boxes = visible.filter((el) => !inSvg(el));
    const html = boxes.filter((el) => el.tagName.toLowerCase() !== "svg");
    // A select shows its chosen option's text, and a button input its value, in its own box.
    const BUTTON_INPUT = 'input[type="submit"], input[type="button"], input[type="reset"]';
    const FIELD = 'input:not([type]), input[type="text"], input[type="search"], input[type="email"], input[type="url"], input[type="tel"], input[type="number"], input[type="password"]';
    const textOf = (el) => ownText(el) || (el.matches("select") ? el.selectedOptions[0]?.text.trim() : el.matches(BUTTON_INPUT + ", " + FIELD) ? el.value.trim() : "") || "";
    const textEls = html.filter(textOf);
    const findings = [];
    const report = (check, message, els, measured = {}) =>
      findings.push({ check, where: els[0] ? selectorOf(els[0]) : "page", message, measured: { count: els.length, selectors: els.slice(0, SAMPLES).map(selectorOf), ...measured } });

    // What the browser paints at a point inside an element. From the page down, each element paints
    // its fill, its descendants paint over it, and its opacity fades that whole group over what lies
    // beneath; `top` is painted last, inside the element, and `fill` stands in for its own fill.
    // A gradient, or an image that tiles or covers, makes the result unknown (null); one unrepeated
    // image, such as a select's chevron, does not.
    const WHITE = { r: 255, g: 255, b: 255, a: 1 };
    const pre = (c) => ({ r: c.r * c.a, g: c.g * c.a, b: c.b * c.a, a: c.a });
    const overPre = (top, bottom) => ({
      r: top.r + bottom.r * (1 - top.a),
      g: top.g + bottom.g * (1 - top.a),
      b: top.b + bottom.b * (1 - top.a),
      a: top.a + bottom.a * (1 - top.a),
    });
    const unknown = (el) => {
      const cs = style(el);
      if (cs.backgroundImage === "none") return false;
      if (/gradient\(/.test(cs.backgroundImage)) return true;
      // Only an unrepeated image sized as an icon, up to ICON px wide, leaves the fill showing.
      if (!/^no-repeat(, no-repeat)*$/.test(cs.backgroundRepeat)) return true;
      return cs.backgroundSize.split(",").some((layer) => {
        const width = layer.trim().split(/\s+/)[0];
        return !/^[\d.]+px$/.test(width) || parseFloat(width) > ICON;
      });
    };
    // A positioned layer or a picture under the element's centre, other than its ancestors, such as a
    // scrim or a photo behind a caption, also makes what it sits on unknown.
    const PICTURE = "img, video, canvas, picture, iframe";
    const layers = boxes.filter((b) => b.matches(PICTURE) || (/absolute|fixed/.test(style(b).position) &&
      (rgba(style(b).backgroundColor).a > 0 || style(b).backgroundImage !== "none")));
    const overLayer = (el) => {
      const r = (style(el).display === "contents" ? el.parentElement : el).getBoundingClientRect();
      const x = r.left + r.width / 2;
      const y = r.top + r.height / 2;
      return layers.some((b) => {
        if (b === el || b.contains(el) || el.contains(b)) return false;
        const q = b.getBoundingClientRect();
        return x >= q.left && x <= q.right && y >= q.top && y <= q.bottom;
      });
    };
    function paint(el, { top, fill } = {}) {
      const chain = [];
      for (let a = el; a; a = a.parentElement) chain.push(a);
      if (chain.some((a) => (a !== el || !fill) && unknown(a)) || overLayer(el)) return null;
      let layer = top ? pre(top) : { r: 0, g: 0, b: 0, a: 0 };
      for (const a of chain) {
        layer = overPre(layer, pre(a === el && fill ? fill : rgba(style(a).backgroundColor)));
        const o = parseFloat(style(a).opacity);
        layer = { r: layer.r * o, g: layer.g * o, b: layer.b * o, a: layer.a * o };
      }
      const out = overPre(layer, WHITE);
      return { r: Math.round(out.r), g: Math.round(out.g), b: Math.round(out.b), a: 1 };
    }

    // Colour census by role.
    const endless = (el) => style(el).animationName !== "none" && /infinite/.test(style(el).animationIterationCount);
    // An endless animation changes its colours from frame to frame: it is reported as the animation, not measured.
    const looping = (el) => {
      for (let a = el; a; a = a.parentElement) if (endless(a)) return true;
      return false;
    };
    // `authored` keeps the colour as written: one translucent colour over two surfaces paints two.
    const roles = { text: new Map(), fill: new Map(), border: new Map(), icon: new Map(), mark: new Map(), gradient: new Map() };
    const add = (role, c, el, authored) => {
      if (looping(el)) return;
      const h = hex(c);
      let e = roles[role].get(h);
      if (!e) roles[role].set(h, (e = { hex: h, rgb: c, els: [], authored: new Set() }));
      e.els.push(el);
      if (authored) e.authored.add(authored);
    };
    for (const el of textEls) {
      const fg = rgba(style(el).color);
      const painted = paint(el, { top: fg });
      if (painted) add("text", painted, el, style(el).color);
    }
    for (const el of html) {
      const cs = style(el);
      if (rgba(cs.backgroundColor).a > 0) {
        const fill = paint(el);
        if (fill) add("fill", fill, el);
      }
      const sides = ["Top", "Right", "Bottom", "Left"].filter((s) => parseFloat(cs["border" + s + "Width"]) > 0 && cs["border" + s + "Style"] !== "none");
      for (const c of new Set(sides.map((s) => cs["border" + s + "Color"]))) {
        const b = rgba(c);
        const painted = b.a > 0 && paint(el, { top: b });
        if (painted) add("border", painted, el, c);
      }
    }
    // An svg no larger than ICON is an icon in the interface's colours; a larger one is a chart, whose marks are data.
    const isIcon = (el) => {
      const r = el.closest("svg").getBoundingClientRect();
      return r.width <= ICON && r.height <= ICON;
    };
    for (const el of visible.filter((e) => e.matches(MARKS) && inSvg(e))) {
      const cs = style(el);
      // A line has no area, so its fill paints nothing.
      for (const p of el.matches("line") ? [cs.stroke] : [cs.fill, cs.stroke]) {
        if (!p || p === "none" || p.startsWith("url(")) continue;
        const c = rgba(p);
        const painted = c.a > 0 && paint(el, { top: c });
        if (painted) add(isIcon(el) ? "icon" : "mark", painted, el);
      }
    }
    // A gradient's stops are colour too, though no fill carries them.
    for (const el of boxes) {
      const image = style(el).backgroundImage;
      if (!/gradient\(/.test(image)) continue;
      for (const stop of image.match(/(rgba?|oklch|oklab|lab|lch|hsla?|color)\([^()]*\)|#[0-9a-f]{3,8}\b/gi) || []) {
        const c = rgba(stop);
        const painted = c.a > 0 && paint(el, { fill: c });
        if (painted) add("gradient", painted, el);
      }
    }
    const colours = {};
    for (const [role, map] of Object.entries(roles)) {
      colours[role] = [...map.values()].sort((a, b) => b.els.length - a.els.length).map((e) => ({
        hex: e.hex,
        count: e.els.length,
        ...(tokenList.length ? nearestToken(e.rgb) : {}),
        selectors: e.els.slice(0, 3).map(selectorOf),
      }));
    }
    if (tokenList.length) {
      // Marks are data: their hues come from chart-1 to chart-3 and the dataviz palette, so they are counted, not checked.
      for (const role of ["text", "fill", "border", "icon"]) {
        for (const e of roles[role].values()) {
          const n = nearestToken(e.rgb);
          if (n.deltaE > ON_TOKEN) report("colour-off-token", role + " colour " + e.hex + " on " + count(e.els.length, "element") + " is no token; nearest is " + n.token + " " + n.value + " (ΔE " + n.deltaE + ")", e.els, { role, hex: e.hex, ...n });
        }
      }
    } else {
      for (const role of ["text", "border"]) {
        const list = [...roles[role].values()];
        for (let i = 0; i < list.length; i++) {
          for (let j = i + 1; j < list.length; j++) {
            const d = deltaE(list[i].rgb, list[j].rgb);
            const oneColour = [...list[i].authored].some((a) => list[j].authored.has(a));
            if (d > 0 && d <= DRIFT && !oneColour) {
              const [a, b] = [list[i], list[j]].sort((x, y) => y.els.length - x.els.length);
              report("colour-drift", role + " colours " + a.hex + " (" + a.els.length + ") and " + b.hex + " (" + b.els.length + ") are ΔE " + d.toFixed(1) + " apart; pick one", b.els, { role, hex: [a.hex, b.hex], deltaE: +d.toFixed(1) });
            }
          }
        }
      }
    }
    const hues = new Map();
    for (const [role, map] of Object.entries(roles)) {
      for (const e of map.values()) {
        if (chroma(e.rgb) < CHROMATIC) continue;
        const h = hues.get(e.hex) || { hex: e.hex, rgb: e.rgb, roles: {}, els: new Set() };
        h.roles[role] = (h.roles[role] || 0) + e.els.length;
        e.els.forEach((el) => h.els.add(el));
        hues.set(e.hex, h);
      }
    }
    for (const h of hues.values()) {
      if ((tokenList.length && nearestToken(h.rgb).deltaE <= ON_TOKEN) || Object.keys(h.roles).every((role) => role === "mark")) continue;
      const near = TEMPLATE_VIOLETS.find((v) => deltaE(h.rgb, fromHex(v)) <= TEMPLATE_NEAR);
      if (near) report("template-violet", h.hex + " on " + count(h.els.size, "element") + " is a template indigo or violet" + (near === h.hex ? "" : " (near " + near + ")") + " and no token", [...h.els], { hex: h.hex });
    }

    // Typefaces. A family is available once a face of it has loaded, or, with no face declared,
    // when text set in it measures differently from two generic fallbacks.
    const availability = new Map();
    function available(family) {
      const key = family.toLowerCase();
      if (GENERIC.has(key)) return true;
      if (availability.has(key)) return availability.get(key);
      const faces = [...document.fonts].filter((f) => f.family.replace(/^["']|["']$/g, "").toLowerCase() === key);
      let ok;
      if (faces.length) ok = faces.some((f) => f.status === "loaded");
      else {
        const probe = "mmmmmmmmmmlli10OQ@#";
        ok = ["monospace", "serif"].some((generic) => {
          ctx.font = "72px " + generic;
          const base = ctx.measureText(probe).width;
          ctx.font = '72px "' + family + '", ' + generic;
          return ctx.measureText(probe).width !== base;
        });
      }
      availability.set(key, ok);
      return ok;
    }
    const familiesOf = (el) => style(el).fontFamily.split(",").map((f) => f.trim().replace(/^["']|["']$/g, "")).filter(Boolean);
    const rendered = (el) => familiesOf(el).find(available) || "(browser default)";
    const fontUse = new Map();
    const fallbacks = new Map();
    const offStyle = new Map();
    // Build tools rename faces they load (next/font declares "__GeistSans_3a0388"), so a family matches a
    // style face whose name it starts with once the hash, "Variable" and punctuation are removed.
    const fontKey = (f) => f.toLowerCase().replace(/_fallback_[0-9a-f]+$|_[0-9a-f]{6,}$/, "").replace(/variable/g, "").replace(/[^a-z0-9]/g, "");
    const isOneOf = (family, list) => list.some((f) => fontKey(family).startsWith(fontKey(f)));
    const styleFonts = opts.fonts || [];
    const styleFallbacks = opts.fallbacks || [];
    // An icon font draws pictures from ligatures: it is the icon set, not a typeface.
    const iconFont = (family) => /icon|symbol/i.test(family);
    for (const el of textEls) {
      const [first] = familiesOf(el);
      const face = rendered(el);
      if (first && !available(first)) {
        const f = fallbacks.get(first) || { into: new Set(), els: [] };
        f.into.add(face);
        f.els.push(el);
        fallbacks.set(first, f);
      }
      if (iconFont(face) || (first && iconFont(first))) continue;
      const u = fontUse.get(face) || { family: face, els: [] };
      u.els.push(el);
      fontUse.set(face, u);
      if (styleFonts.length && first && !GENERIC.has(first.toLowerCase()) && !isOneOf(first, styleFonts)) {
        const o = offStyle.get(first) || [];
        o.push(el);
        offStyle.set(first, o);
      }
    }
    for (const [family, f] of fallbacks) report("font-fallback", family + " is not available; text on " + count(f.els.length, "element") + " falls back to " + [...f.into].join(", "), f.els, { family });
    for (const [family, els] of offStyle) {
      const where = family + " on " + count(els.length, "text element");
      report("font-off-style", isOneOf(family, styleFallbacks)
        ? where + " is the style's fallback, not its face; declare " + opts.fonts[0] + " first"
        : where + " is not the style's " + opts.fonts.join(" or "), els, { family });
    }
    const families = [...fontUse.values()].sort((a, b) => b.els.length - a.els.length);
    if (families.length > 2) report("font-families", families.length + " typefaces render: " + families.map((f) => f.family + " (" + f.els.length + ")").join(", ") + "; use at most two", families.flatMap((f) => f.els.slice(0, 1)), { families: families.map((f) => f.family) });

    // Text contrast, WCAG 1.4.3: 4.5:1, or 3:1 at 24px or 18.66px bold. Disabled controls are exempt.
    const pairs = new Map();
    const checkContrast = (el, colour, placeholder) => {
      if (el.closest(":disabled, [aria-disabled=true], [inert]") || looping(el)) return;
      const bg = paint(el);
      const painted = bg && paint(el, { top: rgba(colour) });
      if (!painted) return;
      const size = parseFloat(style(el).fontSize);
      const large = size >= 24 || (size >= 18.66 && parseInt(style(el).fontWeight) >= 700);
      const ratio = contrast(painted, bg);
      if (ratio >= (large ? 3 : 4.5)) return;
      const key = hex(painted) + " on " + hex(bg) + (placeholder ? " (placeholder)" : "");
      const p = pairs.get(key) || { ratio, els: [] };
      p.els.push(el);
      pairs.set(key, p);
    };
    for (const el of textEls) checkContrast(el, style(el).color, false);
    for (const el of html.filter((e) => e.matches("input[placeholder], textarea[placeholder]") && !e.value)) checkContrast(el, style(el, "::placeholder").color, true);
    for (const [pair, p] of pairs) report("text-contrast", pair + " is " + p.ratio.toFixed(2) + ":1 on " + count(p.els.length, "element"), p.els, { ratio: +p.ratio.toFixed(2) });

    // Decoration, references/tells.md.
    const group = (check, scope, test, message) => {
      const els = scope.filter(test);
      if (els.length) report(check, message(els.length), els);
    };
    group("gradient", boxes, (el) => /gradient\(/.test(style(el).backgroundImage), (n) => "a gradient on " + count(n, "element") + "; use a flat fill");
    group("blur", boxes, (el) => (style(el).backdropFilter || style(el).webkitBackdropFilter || "none") !== "none" || /blur\(/.test(style(el).filter), (n) => "a blur on " + count(n, "element") + "; use an opaque surface");
    const busy = (el) => el.closest('[aria-busy="true"], [role="progressbar"], [role="status"]');
    // Read over every box, not only visible ones: a blink can be caught at opacity 0.
    const animated = all.filter((el) => endless(el) && (!el.checkVisibility || el.checkVisibility({ visibilityProperty: true })) && big(el.getBoundingClientRect()));
    group("endless-animation", animated, (el) => !busy(el),
      (n) => "an endless animation on " + count(n, "element") + (matchMedia("(prefers-reduced-motion: reduce)").matches ? ", running under reduced motion" : "") + ", outside a busy or progress region; animate only a process while it runs");

    const letters = (t) => t.replace(/[^\p{L}]/gu, "");
    // Typed capitals count from `min` letters, so a short code such as "ID" or "USD" is not a label in capitals.
    const caps = (el, min = 5) => {
      if (style(el).textTransform === "uppercase") return true;
      const l = letters(ownText(el));
      return l.length >= min && l === l.toUpperCase() && l !== l.toLowerCase();
    };
    const tracked = (el) => caps(el) && (parseFloat(style(el).letterSpacing) || 0) > 0;
    const trackedEls = textEls.filter(tracked);
    if (trackedEls.length > 1) report("tracked-uppercase", count(trackedEls.length, "tracked uppercase label") + ": " + trackedEls.slice(0, SAMPLES).map((el) => '"' + ownText(el) + '"').join(", ") + "; at most one per screen", trackedEls);
    const headers = textEls.filter((el) => el.closest('th, [role="columnheader"]') && caps(el, 4));
    if (headers.length) report("uppercase-header", count(headers.length, "table header") + " in uppercase; use sentence case", headers);

    const mono = (el) => /mono|code|courier|consolas|menlo/i.test(rendered(el)) || rendered(el) === "monospace";
    const nextHeading = (el) => {
      let n = el.nextElementSibling;
      while (n && !n.textContent.trim()) n = n.nextElementSibling;
      return n && n.matches(HEADING);
    };
    const eyebrows = textEls.filter((el) => {
      if (el.matches(HEADING)) return false;
      const t = ownText(el);
      if (el.closest("pre, code, kbd, samp")) return false;
      if (/^(\/\/|\/\*)/.test(t)) return true;
      // Monospace is allowed for IDs and keys, which carry a digit, "-" or "_".
      return nextHeading(el) && (tracked(el) || caps(el) || (mono(el) && !/[\d_-]/.test(t)) || /^(0\d\b|\d{1,2}\.?$)/.test(t));
    });
    if (eyebrows.length) report("eyebrow", count(eyebrows.length, "label") + " over a heading as an eyebrow or carrying slashes: " + eyebrows.slice(0, SAMPLES).map((el) => '"' + ownText(el) + '"').join(", "), eyebrows);

    // Copy, references/tells.md. Each hit is a string to judge against the ladder, not a verdict.
    // Copy is read per block, with inline elements joined, so "Super<b>charge</b>" is one word.
    // inline-block, inline-flex and the like are boxes of their own, such as buttons and chips.
    const inline = (el) => style(el).display === "inline" || style(el).display === "contents";
    const flowText = (el) => [...el.childNodes].map((n) => (n.nodeType === 3 ? n.textContent : n.nodeType === 1 && inline(n) && !skipped(n) ? flowText(n) : " ")).join("");
    const blockOf = (el) => {
      let a = el;
      while (a !== root && inline(a) && a.parentElement) a = a.parentElement;
      return a;
    };
    const blocks = [...new Set(textEls.filter((el) => !el.matches("select, input")).map(blockOf))];
    const strings = [...blocks.map((el) => [el, flowText(el).replace(/\s+/g, " ").trim()]),
      ...textEls.filter((el) => el.matches("select, " + BUTTON_INPUT)).map((el) => [el, textOf(el)]),
      ...html.filter((el) => el.matches("input[placeholder], textarea[placeholder]")).map((el) => [el, el.placeholder])];
    const emoji = strings.filter(([, t]) => EMOJI.test(t));
    if (emoji.length) report("emoji", count(emoji.length, "string") + " with emoji: " + emoji.slice(0, SAMPLES).map(([, t]) => '"' + t + '"').join(", "), emoji.map(([el]) => el));
    for (const { check, re, what } of COPY) {
      const hits = strings.map(([el, t]) => [el, t, t.match(re)]).filter(([, , m]) => m);
      if (hits.length) report(check, count(hits.length, "string") + " with " + what + ": " + hits.slice(0, SAMPLES).map(([, t, m]) => '"' + m[0] + '" in "' + t.slice(0, 60) + '"').join(", "), hits.map(([el]) => el), { matches: hits.map(([, , m]) => m[0]) });
    }

    return {
      meta: { url: location.href, viewport: { width: innerWidth, height: innerHeight }, colourTokens: tokens, unusedTokens, fonts: opts.fonts || [] },
      findings,
      fonts: families.map((f) => ({ family: f.family, count: f.els.length })),
      colours,
      hues: [...hues.values()].sort((a, b) => b.els.size - a.els.size).map((h) => ({ hex: h.hex, count: h.els.size, roles: h.roles })),
    };
  };
})();
