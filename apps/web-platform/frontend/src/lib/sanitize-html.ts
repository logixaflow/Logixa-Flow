import createDOMPurify from "dompurify";

function getSanitizerWindow(): Window | undefined {
  if (typeof window !== "undefined") {
    return window;
  }

  if (typeof globalThis !== "undefined" && "document" in globalThis) {
    const globalDocument = (globalThis as { document?: Document }).document;
    if (globalDocument?.defaultView) {
      return globalDocument.defaultView;
    }
  }

  if (typeof process === "undefined" || !process.versions?.node) {
    return undefined;
  }

  try {
    type JSDOMLike = new (markup: string) => { window: Window };
    const dynamicRequire = new Function("return require('jsdom')") as () => {
      JSDOM: JSDOMLike;
    };
    const { JSDOM } = dynamicRequire();
    return new JSDOM("<!doctype html><html><body></body></html>").window as Window;
  } catch {
    return undefined;
  }
}

const SANITIZE_FORBIDDEN_TAGS = new Set([
  "script",
  "style",
  "iframe",
  "object",
  "embed",
  "svg",
  "math",
  "form",
  "input",
  "button",
  "video",
  "audio",
  "link",
  "meta",
  "base",
  "template",
]);

export const SANITIZE_ALLOWED_TAGS = [
  "p",
  "br",
  "strong",
  "b",
  "em",
  "i",
  "u",
  "s",
  "h2",
  "h3",
  "h4",
  "ul",
  "ol",
  "li",
  "blockquote",
  "pre",
  "code",
  "a",
  "img",
  "table",
  "thead",
  "tbody",
  "tr",
  "th",
  "td",
  "hr",
];

export const SANITIZE_ALLOWED_ATTR = [
  "class",
  "href",
  "title",
  "target",
  "rel",
  "src",
  "alt",
  "width",
  "height",
  "loading",
  "colspan",
  "rowspan",
];

const SAFE_URL_REGEXP = /^(?:https?:|mailto:|tel:|\/(?!\/)|#)/i;

function getTextContent(input: string): string {
  const sanitizerWindow = getSanitizerWindow() as (Window & { DOMParser?: typeof DOMParser }) | undefined;
  if (!sanitizerWindow?.DOMParser) {
    return input.trim();
  }
  const parser = new sanitizerWindow.DOMParser();
  const doc = parser.parseFromString(`<body>${input}</body>`, "text/html");
  return doc.body.textContent?.trim() ?? "";
}

function sanitizeFallback(input: string): string {
  const fallbackWindow = getSanitizerWindow() as (Window & { DOMParser?: typeof DOMParser }) | undefined;
  if (!fallbackWindow?.DOMParser || !fallbackWindow.document) {
    return input;
  }

  const parser = new fallbackWindow.DOMParser();
  const doc = parser.parseFromString(`<body>${input}</body>`, "text/html");
  const body = doc.body;

  const sanitizeNode = (node: Node): string => {
    if (node.nodeType === node.TEXT_NODE) {
      return node.textContent ?? "";
    }

    if (node.nodeType !== node.ELEMENT_NODE) {
      return "";
    }

    const element = node as Element;
    const tagName = element.tagName.toLowerCase();

    if (SANITIZE_FORBIDDEN_TAGS.has(tagName)) {
      return "";
    }

    if (!SANITIZE_ALLOWED_TAGS.includes(tagName)) {
      const childHtml = Array.from(element.childNodes).map(sanitizeNode).join("");
      return childHtml;
    }

    const safeElement = doc.createElement(tagName);

    for (const attribute of Array.from(element.attributes)) {
      const attributeName = attribute.name.toLowerCase();
      const attributeValue = attribute.value;

      if (attributeName.startsWith("on") || attributeName === "style" || !SANITIZE_ALLOWED_ATTR.includes(attributeName)) {
        continue;
      }

      if ((attributeName === "href" || attributeName === "src") && !SAFE_URL_REGEXP.test(attributeValue)) {
        continue;
      }

      if (attributeName === "target" && attributeValue.toLowerCase() === "_blank") {
        safeElement.setAttribute("rel", "noopener noreferrer");
        continue;
      }

      safeElement.setAttribute(attributeName, attributeValue);
    }

    safeElement.innerHTML = Array.from(element.childNodes).map(sanitizeNode).join("");
    return safeElement.outerHTML;
  };

  return Array.from(body.childNodes).map(sanitizeNode).join("");
}

function sanitizeWithoutDom(input: string): string {
  // Pure-JS SSR allowlist sanitizer used when no DOM/jsdom window is available
  // (e.g. Next.js standalone / Vercel serverless runtime). Strips forbidden tags
  // and their contents, removes event/style attributes, and restricts URLs.
  let output = input || "";

  for (const tag of SANITIZE_FORBIDDEN_TAGS) {
    const blockRe = new RegExp(`<${tag}\\b[^>]*>[\\s\\S]*?<\\/${tag}>`, "gi");
    const selfClosingRe = new RegExp(`<${tag}\\b[^>]*\\/?>`, "gi");
    output = output.replace(blockRe, "").replace(selfClosingRe, "");
  }

  return output.replace(/<(\/?)([a-zA-Z0-9-]+)([^>]*)>/g, (match, closing: string, rawTag: string, rawAttrs: string) => {
    const tag = rawTag.toLowerCase();
    if (!SANITIZE_ALLOWED_TAGS.includes(tag)) {
      return "";
    }
    if (closing) {
      return `</${tag}>`;
    }

    const safeAttrs: string[] = [];
    let isBlankTarget = false;
    const attrRe = /([a-zA-Z_:][a-zA-Z0-9_.:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/g;
    let attrMatch: RegExpExecArray | null;
    while ((attrMatch = attrRe.exec(rawAttrs)) !== null) {
      const name = attrMatch[1].toLowerCase();
      const val = (attrMatch[2] ?? attrMatch[3] ?? attrMatch[4] ?? "").trim();
      if (name.startsWith("on") || name === "style" || !SANITIZE_ALLOWED_ATTR.includes(name)) {
        continue;
      }
      if ((name === "href" || name === "src") && !SAFE_URL_REGEXP.test(val)) {
        continue;
      }
      if (name === "target" && val.toLowerCase() === "_blank") {
        isBlankTarget = true;
        continue;
      }
      const escaped = val.replace(/"/g, "&quot;");
      safeAttrs.push(`${name}="${escaped}"`);
    }
    if (tag === "a" && isBlankTarget) {
      safeAttrs.push('rel="noopener noreferrer"');
    }
    return safeAttrs.length > 0 ? `<${tag} ${safeAttrs.join(" ")}>` : `<${tag}>`;
  });
}

export function sanitizeHtml(input: string): string {
  const sanitizerWindow = getSanitizerWindow();
  if (!sanitizerWindow?.document) {
    return sanitizeWithoutDom(input);
  }

  const purifier = createDOMPurify(sanitizerWindow as unknown as Parameters<typeof createDOMPurify>[0]);
  if (typeof purifier?.addHook !== "function" || typeof purifier?.sanitize !== "function") {
    return sanitizeWithoutDom(input);
  }

  purifier.addHook("afterSanitizeAttributes", (node) => {
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const element = node as Element;
    if (element.tagName.toLowerCase() === "a" && element.getAttribute("target")?.toLowerCase() === "_blank") {
      element.setAttribute("rel", "noopener noreferrer");
    }
  });

  const sanitized = purifier.sanitize(input, {
    ALLOWED_TAGS: SANITIZE_ALLOWED_TAGS,
    ALLOWED_ATTR: SANITIZE_ALLOWED_ATTR,
    FORBID_TAGS: Array.from(SANITIZE_FORBIDDEN_TAGS),
    FORBID_ATTR: ["style"],
    ADD_ATTR: ["class"],
    KEEP_CONTENT: false,
  });

  if (getTextContent(input).length > 0 && getTextContent(sanitized).length === 0) {
    return sanitizeFallback(input);
  }

  return sanitized;
}
