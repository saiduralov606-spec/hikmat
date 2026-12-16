import { useSyncExternalStore } from 'react'

/**
 * Lotin ↔ Kirill (o'zbek). Ilova matnlari lotinda yoziladi; mijoz "Кирилл" ni tanlasa,
 * ekrandagi hamma matn (paket nomlari, istoriya matni ham) shu yerda kirillga o'giriladi.
 *
 * Qanday ishlaydi: DOM'dagi matn tugunlari va placeholder/aria-label atributlari o'giriladi,
 * asl lotin matni eslab qolinadi (orqaga qaytarish uchun). MutationObserver React chizgan
 * yangi matnlarni ham ushlaydi. `data-latin` belgili element ichiga tegilmaydi (brend nomi,
 * telefon, @username, bron kodi va h.k.). Input qiymatlari (foydalanuvchi yozgani) o'zgarmaydi.
 */

export type Script = 'lat' | 'cyr'

const KEY = 'ht_script'

const SINGLE: Record<string, string> = {
  a: 'а', b: 'б', c: 'ц', d: 'д', e: 'е', f: 'ф', g: 'г', h: 'ҳ', i: 'и', j: 'ж', k: 'к', l: 'л',
  m: 'м', n: 'н', o: 'о', p: 'п', q: 'қ', r: 'р', s: 'с', t: 'т', u: 'у', v: 'в', w: 'в', x: 'х',
  y: 'й', z: 'з',
}
const APOS = /[ʻʼ‘’`]/g
const isLetter = (ch: string | undefined) => !!ch && /[a-zA-Zа-яА-ЯўғқҳЎҒҚҲёЁ]/.test(ch)
const upper = (src: string, out: string) => (src[0] === src[0].toUpperCase() && src[0] !== src[0].toLowerCase() ? out[0].toUpperCase() + out.slice(1) : out)

/** Bitta so'z (faqat lotin harflari va tutuq belgisi). */
function word(w: string): string {
  let out = ''
  let i = 0
  const lower = w.toLowerCase()
  const allCaps = w.length > 1 && w === w.toUpperCase()
  while (i < w.length) {
    const c = lower[i]
    const n = lower[i + 1]
    const src = w.slice(i, i + 2)
    let piece: string
    let len = 1
    if ((c === 'o' || c === 'g') && n === "'") {
      piece = c === 'o' ? 'ў' : 'ғ'
      len = 2
    } else if (c === 's' && n === 'h') {
      piece = 'ш'
      len = 2
    } else if (c === 'c' && n === 'h') {
      piece = 'ч'
      len = 2
    } else if (c === 'y' && (n === 'o' || n === 'u' || n === 'a' || n === 'e') && !(n === 'o' && lower[i + 2] === "'")) {
      piece = { o: 'ё', u: 'ю', a: 'я', e: 'е' }[n]!
      len = 2
    } else if (c === 'e' && i === 0) {
      piece = 'э'
    } else if (c === "'") {
      piece = isLetter(lower[i - 1]) && isLetter(lower[i + 1]) ? 'ъ' : "'"
    } else {
      piece = SINGLE[c] ?? w[i]
    }
    out += allCaps ? piece.toUpperCase() : upper(src, piece)
    i += len
  }
  return out
}

/** Bir qator matn. URL, @username, e-pochta va raqam aralash kodlar (HT-2027-0001) o'zgarmaydi. */
export function toCyrillic(text: string): string {
  return text.replace(APOS, "'").replace(/\S*(?:@|:\/\/|www\.)\S*|[A-Za-z]+-?\d[\w-]*|[A-Za-z][A-Za-z']*/g, (m) => {
    if (m.includes('@') || m.includes('://') || m.startsWith('www.') || /\d/.test(m)) return m
    if (m === 'USD' || m === 'UZS') return m
    return word(m)
  })
}

/* ---------- Holat ---------- */

let current: Script = (() => {
  try {
    return localStorage.getItem(KEY) === 'cyr' ? 'cyr' : 'lat'
  } catch {
    return 'lat'
  }
})()
const listeners = new Set<(s: Script) => void>()

export function script(): Script {
  return current
}

/** Matnni joriy yozuvga moslash (DOM'dan tashqaridagi matnlar uchun: Telegram MainButton, alert). */
export function tr(text: string): string {
  return current === 'cyr' ? toCyrillic(text) : text
}

export function onScriptChange(fn: (s: Script) => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

/* ---------- DOM ---------- */

const originals = new WeakMap<Text, string>()
const ATTRS = ['placeholder', 'aria-label', 'title', 'alt'] as const
let observer: MutationObserver | null = null
let busy = false

function skip(node: Node): boolean {
  const el = node.nodeType === Node.ELEMENT_NODE ? (node as Element) : node.parentElement
  if (!el) return true
  return !!el.closest('[data-latin],script,style,textarea,code')
}

function convertText(t: Text) {
  if (skip(t)) return
  const value = t.nodeValue ?? ''
  if (!/[A-Za-z]/.test(value)) return
  originals.set(t, value)
  const next = toCyrillic(value)
  if (next !== value) t.nodeValue = next
}

function convertAttrs(el: Element) {
  if (el.closest('[data-latin]')) return
  for (const a of ATTRS) {
    const v = el.getAttribute(a)
    if (!v || !/[A-Za-z]/.test(v)) continue
    el.setAttribute(`data-lat-${a}`, v)
    el.setAttribute(a, toCyrillic(v))
  }
}

function convertTree(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) return convertText(root as Text)
  if (root.nodeType !== Node.ELEMENT_NODE) return
  convertAttrs(root as Element)
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT)
  let n: Node | null
  while ((n = walker.nextNode())) {
    if (n.nodeType === Node.TEXT_NODE) convertText(n as Text)
    else convertAttrs(n as Element)
  }
}

function restoreTree(root: Element) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT)
  let n: Node | null
  while ((n = walker.nextNode())) {
    if (n.nodeType === Node.TEXT_NODE) {
      const o = originals.get(n as Text)
      if (o !== undefined) (n as Text).nodeValue = o
    } else {
      const el = n as Element
      for (const a of ATTRS) {
        const o = el.getAttribute(`data-lat-${a}`)
        if (o !== null) {
          el.setAttribute(a, o)
          el.removeAttribute(`data-lat-${a}`)
        }
      }
    }
  }
}

function startObserver() {
  if (observer) return
  observer = new MutationObserver((records) => {
    if (busy) return
    busy = true
    try {
      for (const r of records) {
        if (r.type === 'characterData') convertText(r.target as Text)
        else if (r.type === 'attributes' && r.target instanceof Element && !r.attributeName?.startsWith('data-lat-')) {
          const a = r.attributeName as (typeof ATTRS)[number]
          const v = r.target.getAttribute(a)
          if (v && /[A-Za-z]/.test(v) && !r.target.closest('[data-latin]')) {
            r.target.setAttribute(`data-lat-${a}`, v)
            r.target.setAttribute(a, toCyrillic(v))
          }
        } else r.addedNodes.forEach(convertTree)
      }
    } finally {
      // O'zimiz qilgan o'zgarishlar keyingi navbatda kelmasligi uchun
      observer?.takeRecords()
      busy = false
    }
  })
  observer.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: [...ATTRS] })
}

export function applyScript(s: Script) {
  current = s
  try {
    localStorage.setItem(KEY, s)
  } catch {
    /* saqlab bo'lmasa ham shu sessiyada ishlaydi */
  }
  document.documentElement.lang = s === 'cyr' ? 'uz-Cyrl' : 'uz'
  if (s === 'cyr') {
    convertTree(document.body)
    startObserver()
  } else {
    observer?.disconnect()
    observer = null
    restoreTree(document.body)
  }
  listeners.forEach((fn) => fn(s))
}

/** Ilova ochilganda: avval tanlangan yozuv. */
export function initScript() {
  if (current === 'cyr') applyScript('cyr')
}

/** React: joriy yozuv (o'zgarsa komponent qayta chiziladi). */
export function useScript(): Script {
  return useSyncExternalStore(onScriptChange, script, script)
}
