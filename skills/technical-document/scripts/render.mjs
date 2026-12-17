#!/usr/bin/env node
// Renders a Markdown document as one static HTML page for an artifact server that hosts comments.
// Usage: node render.mjs <document.md> <page.html>
// vendor/marked.esm.js is marked 18.4.2 (MIT, see vendor/marked.LICENSE), copied unmodified from npm.
import { mkdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs"
import { dirname } from "node:path"
import { fileURLToPath } from "node:url"
import { Marked, Parser, TextRenderer } from "./vendor/marked.esm.js"

const escapeHtml = text => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;")
const escapeText = text => text.replace(/&(?!#?\w+;)/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;")
const comment = /<!--[\s\S]*?-->/g
const named = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", colon: ":", tab: "\t", newline: "\n" }
const decodeEntities = text => text.replace(/&#(x?)([0-9a-f]+);/gi, (_, hex, n) => String.fromCodePoint(parseInt(n, hex ? 16 : 10))).replace(/&(\w+);/g, (whole, name) => named[name.toLowerCase()] ?? whole)
const allowedLink = href => {
	const scheme = href.replace(/[\x00-\x20]/g, "")
	return !/^[a-z][\w+.-]*:/i.test(scheme) || /^(https?|mailto):/i.test(scheme)
}

const plainText = tokens => new Parser().parseInline(tokens, new TextRenderer())
const MARK = String.fromCharCode(0xe000)

function dropComments(markdown, marked) {
	const found = new Map()
	marked.walkTokens(marked.lexer(markdown), token => {
		if (token.type === "html") for (const c of token.text.match(comment) ?? []) found.set(c, (found.get(c) ?? 0) + 1)
	})
	let text = markdown
	for (const [c, n] of found) if (text.split(c).length - 1 === n) text = text.split(c).join(MARK)
	return text.split("\n").filter(line => !line.includes(MARK) || line.split(MARK).join("").trim()).join("\n").split(MARK).join("")
}

function dropFrontMatter(markdown) {
	if (!markdown.startsWith("---\n")) return markdown
	const lines = markdown.split("\n")
	const end = lines.findIndex((l, k) => k > 0 && (l === "---" || l === "..."))
	const inner = lines.slice(1, end)
	const isYaml = end > 1 && inner.every(l => /^([\w-]+\s*:|\s+\S|#|\s*$)/.test(l)) && inner.some(l => /^[\w-]+\s*:/.test(l))
	return isYaml ? lines.slice(end + 1).join("\n") : markdown
}

export function render(markdown) {
	const slugs = new Map()
	const marked = new Marked({
		renderer: {
			html({ text, block }) {
				if (!block) return text.trim().startsWith("<!--") ? "" : escapeHtml(text)
				const rest = text.replace(comment, "")
				if (/^\s*<!--/.test(rest)) {
					const opener = rest.indexOf("<!--")
					return "<p>" + escapeHtml(rest.slice(0, opener + 4).trim()) + "</p>\n" + marked.parse(rest.slice(opener + 4))
				}
				return rest.trim() ? "<p>" + escapeHtml(rest.trim()) + "</p>\n" : ""
			},
			heading({ tokens, depth }) {
				const content = this.parser.parseInline(tokens)
				const base = plainText(tokens).toLowerCase().replace(/&#?\w+;/g, "").replace(/[^\p{L}\p{N}\s-]/gu, "").trim().replace(/\s+/g, "-") || "section"
				const n = slugs.get(base) ?? 0
				slugs.set(base, n + 1)
				return "<h" + depth + ' id="' + (n ? base + "-" + n : base) + '">' + content + "</h" + depth + ">\n"
			},
			link({ href, title, tokens }) {
				const label = this.parser.parseInline(tokens)
				const target = decodeEntities(href)
				if (!allowedLink(target)) return label
				return '<a href="' + escapeText(href) + '"' + (title ? ' title="' + escapeText(title) + '"' : "") + ">" + label + "</a>"
			},
			image({ text }) {
				return "<em>[image: " + escapeText(text) + "]</em>"
			},
		},
	})
	const tokens = marked.lexer(dropComments(dropFrontMatter(markdown.replace(/^\u{FEFF}/u, "").replace(/\r\n?/g, "\n")), marked))
	const first = tokens.find(t => t.type === "heading" && t.depth === 1)
	return { title: (first && plainText(first.tokens).trim()) || "Document", body: marked.parser(tokens).trim() }
}

const style = [
	":root{color-scheme:light dark;--fg:#1d1d1f;--muted:#5c5c66;--bg:#fff;--line:#d9d9de;--code:#f4f4f6}",
	"@media (prefers-color-scheme:dark){:root{--fg:#e8e8ec;--muted:#a0a0aa;--bg:#17171a;--line:#38383f;--code:#232328}}",
	"body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif}",
	"main{max-width:44rem;margin:0 auto;padding:3rem 1.25rem 6rem}",
	"h1,h2,h3,h4,h5,h6{line-height:1.25;margin:2.2em 0 .6em}h1{font-size:2rem;margin-top:0}h2{font-size:1.4rem;border-bottom:1px solid var(--line);padding-bottom:.3em}h3{font-size:1.15rem}",
	"p,ul,ol,blockquote,table,pre{margin:0 0 1em}li{margin:.25em 0}a{color:inherit;text-underline-offset:2px}",
	"blockquote{margin-left:0;padding-left:1em;border-left:3px solid var(--line);color:var(--muted)}",
	"code{font:.88em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--code);padding:.1em .3em;border-radius:4px}",
	"pre{background:var(--code);padding:1em;border-radius:6px;overflow-x:auto}pre code{padding:0;background:none}",
	"table{border-collapse:collapse;display:block;overflow-x:auto}th,td{border:1px solid var(--line);padding:.4em .7em;text-align:left;vertical-align:top}",
	"hr{border:0;border-top:1px solid var(--line);margin:2em 0}",
].join("\n")

export function page({ title, body }) {
	const search = "A technical document for review, titled " + title + ". Readers read it and comment on passages to give feedback on the draft. It is plain text with headings, lists, tables and code, like a design document or RFC."
	return '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>' + escapeText(title) +
		'</title>\n<meta name="claude:search" content="' + escapeText(search) + '">\n<style>\n' + style + "\n</style>\n</head>\n<body>\n<main>\n" + body + "\n</main>\n</body>\n</html>\n"
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
	const [source, target] = process.argv.slice(2)
	if (!source || !target) {
		process.stderr.write("usage: render.mjs <document.md> <page.html>\n")
		process.exit(2)
	}
	mkdirSync(dirname(target), { recursive: true })
	writeFileSync(target, page(render(readFileSync(source, "utf8"))))
}
