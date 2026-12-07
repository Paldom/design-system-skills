// snapshot.js: what a rendered page actually shows, as JSON for `ds_lint.py render`.
//
// The whole file is one expression. Evaluate it in the page (the browser console, a browser
// tool's evaluate call, Playwright's `page.evaluate(source)`) and save the string it returns
// as a .json file, one per view and viewport width. A tool that wants a function takes
// `() => (<this file>)`. It reads the DOM and computed styles. It changes nothing, loads
// nothing and sends nothing, and the result carries no address and no page text.
//
// ponytail: styles are grouped, so a finding names the first element of a group, not all of
// them. Not seen: canvas, images, iframes, closed shadow roots, pseudo-elements, SVG text,
// outlines and shadows, an element that covers another without being its ancestor, and any
// state nobody put the page into. Where the colour behind a text cannot be known (an image, a
// gradient, a painted pseudo-element, opacity, a blend mode, a filter) the backdrop is null and
// nothing is claimed. axe-core calls the same cases incomplete.
(() => {
  try {
    const CAP = 60; // groups per list: enough for one page, small enough to copy out of a tool result
    const MIN_TARGET = 24; // CSS px, WCAG 2.2 SC 2.5.8
    const GENERIC = /^(serif|sans-serif|monospace|cursive|fantasy|system-ui|ui-[a-z-]+|emoji|math|fangsong|-apple-system|blinkmacsystemfont)$/i;
    const CONTROL =
      "a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=radio]," +
      "[role=switch],[role=tab],[role=menuitem],[role=combobox],[role=textbox],[role=slider]";
    const root = document.documentElement;
    const up = (node) => node.parentElement || (node.getRootNode() instanceof ShadowRoot ? node.getRootNode().host : null);

    // A CSS colour as [r, g, b, alpha]. rgb() is read as written; any other notation (oklch(),
    // color-mix(), a name) is painted on a canvas and read back as the sRGB bytes the browser
    // uses. null when the browser's canvas does not take the notation.
    const dot = document.createElement("canvas");
    dot.width = dot.height = 1;
    const ink = dot.getContext("2d", { willReadFrequently: true });
    const seen = new Map();
    const rgba = (css) => {
      if (seen.has(css)) return seen.get(css);
      let colour = null;
      const plain = /^rgba?\(([^)]+)\)$/.exec(css);
      if (plain) {
        const parts = plain[1].split(/[\s,/]+/).filter(Boolean).map(parseFloat);
        colour = [Math.round(parts[0]), Math.round(parts[1]), Math.round(parts[2]), parts.length > 3 ? parts[3] : 1];
      } else if (ink) {
        ink.fillStyle = "#010203"; // a sentinel: an unparsed colour leaves it in place
        ink.fillStyle = css;
        if (ink.fillStyle !== "#010203") {
          ink.clearRect(0, 0, 1, 1);
          ink.fillRect(0, 0, 1, 1);
          const d = ink.getImageData(0, 0, 1, 1).data;
          colour = [d[0], d[1], d[2], d[3] / 255];
        }
      }
      seen.set(css, colour);
      return colour;
    };
    const hex = (c) =>
      "#" + [c[0], c[1], c[2], ...(c[3] < 1 ? [Math.round(c[3] * 255)] : [])].map((v) => v.toString(16).padStart(2, "0")).join("");
    const over = (top, under) => [0, 1, 2].map((i) => Math.round(top[i] * top[3] + under[i] * (1 - top[3]))).concat(1);

    // A ::before or ::after that paints (an overlay, a tint) may sit between text and background.
    const paints = new WeakMap();
    const overlaid = (node) => {
      if (!paints.has(node))
        paints.set(
          node,
          ["::before", "::after"].some((pseudo) => {
            const style = getComputedStyle(node, pseudo);
            const fill = rgba(style.backgroundColor);
            return !/^(none|normal)$/.test(style.content) && (style.backgroundImage !== "none" || !fill || fill[3] > 0);
          })
        );
      return paints.get(node);
    };

    // The colour behind an element's content, or null when it cannot be known from styles.
    const darkCanvas = /dark/.test(getComputedStyle(root).colorScheme) && matchMedia("(prefers-color-scheme: dark)").matches;
    const backdrop = (el) => {
      const layers = [];
      let solid = false;
      for (let node = el; node; node = up(node)) {
        const style = getComputedStyle(node);
        if (+style.opacity < 1 || style.mixBlendMode !== "normal" || style.filter !== "none") return null;
        if (solid) continue; // above the first opaque layer only opacity, blending and filters matter
        const colour = rgba(style.backgroundColor);
        if (style.backgroundImage !== "none" || !colour || overlaid(node)) return null;
        if (colour[3] > 0) layers.push(colour);
        solid = colour[3] === 1;
      }
      if (!solid && darkCanvas) return null; // the browser's own dark canvas colour is not ours to guess
      let base = solid ? layers.pop() : [255, 255, 255, 1];
      while (layers.length) base = over(layers.pop(), base);
      return base;
    };

    // Is the family really there, in this weight and style? A missing face measures exactly like
    // its fallback. A font of the same name installed on the machine counts as present.
    const probe = document.createElement("canvas").getContext("2d");
    const wide = (face, stack) => ((probe.font = `${face} 72px ${stack}`), probe.measureText("mmmmmmmmlli 0123").width);
    const faces = new Map();
    const shown = (family, face) => {
      if (!faces.has(face + family))
        faces.set(face + family, !probe || GENERIC.test(family) || ["monospace", "serif"].some((g) => wide(face, `"${family}", ${g}`) !== wide(face, g)));
      return faces.get(face + family);
    };

    const label = (node) => {
      const kind = node.tagName.toLowerCase();
      return node.id ? `${kind}#${node.id}` : kind + Array.from(node.classList, (name) => "." + name).slice(0, 2).join("");
    };
    const path = (el) => {
      const parts = [];
      for (let node = el; node && node !== document.body && parts.length < 3; node = up(node)) parts.unshift(label(node));
      return (parts.join(" > ") || label(el)).slice(0, 90);
    };
    const said = (node) => (node ? (node.innerText || node.textContent || "").trim() : "");
    // ponytail: an approximation of the accessible-name computation that errs towards "has one".
    const named = (el) => {
      const field = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName);
      const byId = (el.getAttribute("aria-labelledby") || "").split(/\s+/).some((id) => id && said(el.getRootNode().getElementById(id)));
      const inner = [...el.querySelectorAll("img[alt],[aria-label],svg title")];
      return Boolean(
        (!field && said(el)) || (el.getAttribute("aria-label") || "").trim() || byId || el.title || el.placeholder || el.alt ||
          [...(el.labels || [])].some(said) || inner.some((n) => (n.getAttribute("alt") || n.getAttribute("aria-label") || n.textContent || "").trim()) ||
          (el.tagName === "INPUT" && (/^(submit|reset)$/.test(el.type) || (el.type === "button" && el.value)))
      );
    };

    const groups = new Map();
    const add = (list, key, el, facts) => {
      const group = groups.get(list + "|" + key);
      if (group) group.n += 1;
      else groups.set(list + "|" + key, { list, sel: path(el), n: 1, ...facts });
    };
    const headings = [];
    const targets = [];
    const page = root.clientWidth;
    let widest = null; // the element that reaches furthest past the right edge

    const all = [root];
    const collect = (scope) => {
      for (const el of scope.querySelectorAll("*")) {
        all.push(el);
        if (el.shadowRoot) collect(el.shadowRoot);
      }
    };
    collect(document.body);
    all.splice(1, 0, document.body);

    for (const el of all) {
      const tag = el.tagName.toLowerCase();
      if (/^(script|style|noscript|template|br|wbr)$/.test(tag) || (el.closest("svg") && tag !== "svg")) continue;
      const style = getComputedStyle(el);
      if (style.display === "none" || style.visibility === "hidden") continue;
      const level = /^h[1-6]$/.test(tag) ? +tag[1] : el.getAttribute("role") === "heading" ? +el.getAttribute("aria-level") || 2 : 0;
      if (level) headings.push(level);
      if (tag === "img" && !el.hasAttribute("alt")) add("noAlt", path(el), el, {});

      const box = el.getBoundingClientRect();
      const there = el.checkVisibility
        ? el.checkVisibility({ opacityProperty: true, visibilityProperty: true, checkOpacity: true, checkVisibilityCSS: true })
        : +style.opacity > 0;
      // zero-sized, clipped to a pixel, off the page or faded out: not something a reader sees
      if (!(box.width > 1 && box.height > 1 && box.right > 0 && box.bottom + scrollY > 0 && there)) continue;
      if (box.right + scrollX > page + 1 && (!widest || box.right + scrollX > widest.right)) widest = { sel: path(el), right: Math.round(box.right + scrollX) };

      const typed = tag === "textarea" || tag === "select" || (tag === "input" && !/^(checkbox|radio|range|color|file|image|hidden)$/.test(el.type));
      const colour = rgba(style.color);
      if (colour && colour[3] > 0 && (typed || [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()))) {
        const weight = parseInt(style.fontWeight, 10) || 400;
        const family = /^\s*["']?([^,"']+)/.exec(style.fontFamily)[1].trim(); // the first family of the stack
        const behind = backdrop(el);
        const facts = { color: hex(colour), bg: behind && hex(behind), font: family };
        facts.available = shown(family, `${style.fontStyle === "italic" ? "italic" : "normal"} ${weight}`);
        facts.size = +parseFloat(style.fontSize).toFixed(2);
        facts.weight = weight;
        if (el.closest(":disabled,[aria-disabled=true]")) facts.inactive = true;
        add("text", Object.values(facts).join("|"), el, facts);
      }
      const fill = rgba(style.backgroundColor);
      const filled = fill && fill[3] > 0;
      if (filled) add("fill", hex(fill), el, { color: hex(fill) });
      const edges = new Set();
      for (const side of ["Top", "Right", "Bottom", "Left"]) {
        const edge = parseFloat(style[`border${side}Width`]) > 0 && style[`border${side}Style`] !== "none" && rgba(style[`border${side}Color`]);
        if (edge && edge[3] > 0) edges.add(hex(edge));
      }
      for (const edge of edges) add("edge", edge, el, { color: edge });
      if (filled || edges.size) {
        const corners = ["TopLeft", "TopRight", "BottomRight", "BottomLeft"].map((c) => style[`border${c}Radius`]);
        for (const radius of new Set(corners)) if (/^[\d.]+px$/.test(radius) && parseFloat(radius) > 0) add("radius", radius, el, { px: parseFloat(radius) });
      }

      if (el.matches(CONTROL)) {
        // SC 2.5.8 leaves out a link inside a sentence and a control the browser sizes.
        const inText = style.display === "inline" && el.parentElement && el.parentElement.textContent.trim() !== el.textContent.trim();
        // ponytail: a form field that keeps the browser's appearance is taken as browser-sized.
        const native = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) && style.appearance !== "none";
        targets.push({ el, box, tiny: (box.width < MIN_TARGET || box.height < MIN_TARGET) && !inText && !native });
        if (!named(el)) add("noName", path(el), el, {});
      }
    }
    // SC 2.5.8, spacing: a small target passes when the 24 px circle around its centre stays clear
    // of every other target, and of the same circle around any other small one.
    const centre = (b) => [b.left + b.width / 2, b.top + b.height / 2];
    for (const t of targets.filter((x) => x.tiny)) {
      const [cx, cy] = centre(t.box);
      const crowded = targets.some((o) => {
        if (o === t || o.el.contains(t.el)) return false;
        const dx = Math.max(o.box.left - cx, 0, cx - o.box.right);
        const dy = Math.max(o.box.top - cy, 0, cy - o.box.bottom);
        const [ox, oy] = centre(o.box);
        return Math.hypot(dx, dy) < MIN_TARGET / 2 || (o.tiny && Math.hypot(ox - cx, oy - cy) < MIN_TARGET);
      });
      if (crowded) add("small", path(t.el), t.el, { w: Math.round(t.box.width), h: Math.round(t.box.height) });
    }

    const out = {
      v: 1,
      width: page,
      height: innerHeight,
      scrollWidth: root.scrollWidth,
      widest,
      rootFont: parseFloat(getComputedStyle(root).fontSize),
      fontsLoading: document.fonts.status === "loading",
      headings,
      truncated: false,
    };
    for (const name of ["text", "fill", "edge", "radius", "small", "noAlt", "noName"]) {
      const list = [...groups.values()].filter((g) => g.list === name).sort((a, b) => b.n - a.n);
      out.truncated = out.truncated || list.length > CAP;
      // over the cap, keep the commonest and the rarest: a stray style is a rare one
      const kept = list.length > CAP ? [...list.slice(0, CAP / 2), ...list.slice(-CAP / 2)] : list;
      out[name] = kept.map(({ list: _, ...rest }) => rest);
    }
    return JSON.stringify(out);
  } catch (error) {
    return JSON.stringify({ v: 1, error: String(error).slice(0, 200) });
  }
})()
