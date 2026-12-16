import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react'

/**
 * Paket rasmini Mini App ramkasiga moslab kesish.
 *
 * Mini App'da rasm ikki joyda, ikki xil shaklda chiqadi: katalog kartasi 7:3, paket sahifasi ~17:10.
 * Shuning uchun rasm o'rtacha 2:1 nisbatda kesiladi; ikkala joyda ham chetlardan ozgina kesiladi.
 * Pastdagi ikkita kichik oyna aynan qanday ko'rinishini ko'rsatadi.
 */
export const CROP_ASPECT = 2
export const CROP_OUT_WIDTH = 1600 // natija: 1600×800
const MAX_ZOOM = 4
const LOW_RES_WIDTH = 1000 // kesilgan qism bundan tor bo'lsa — sifat past bo'lishi mumkin

// Mini App'dagi haqiqiy o'lchamlar (DESIGN.md: katalog kartasi 350×150, paket sahifasi 390×230), yarmida
const PREVIEWS = [
  { label: 'Katalog kartasi', w: 175, h: 75 },
  { label: 'Paket sahifasi', w: 195, h: 115 },
]

type Props = {
  src: string
  fileName: string
  /** "Kesmasdan yuklash" tugmasi (yangi fayl uchun). Mavjud rasmni qayta kesishda yo'q. */
  allowSkip?: boolean
  onDone: (file: File) => void
  onSkip?: () => void
  onCancel: () => void
}

type Crop = { sx: number; sy: number; sw: number; sh: number }

export function ImageCropper({ src, fileName, allowSkip, onDone, onSkip, onCancel }: Props) {
  const frameRef = useRef<HTMLDivElement>(null)
  const imgRef = useRef<HTMLImageElement | null>(null)
  const drag = useRef<{ x: number; y: number; ox: number; oy: number } | null>(null)
  const [img, setImg] = useState<{ w: number; h: number } | null>(null)
  const [frameW, setFrameW] = useState(0)
  const [zoom, setZoom] = useState(1)
  const [pos, setPos] = useState({ x: 0, y: 0 })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const frameH = frameW / CROP_ASPECT
  const base = img && frameW ? Math.max(frameW / img.w, frameH / img.h) : 1
  const scale = base * zoom

  // Rasm ramkani har doim to'liq qoplasin (bo'sh joy qolmasin)
  const clamp = useCallback(
    (x: number, y: number, s: number) => {
      if (!img) return { x, y }
      return {
        x: Math.min(0, Math.max(frameW - img.w * s, x)),
        y: Math.min(0, Math.max(frameH - img.h * s, y)),
      }
    },
    [img, frameW, frameH],
  )

  useEffect(() => {
    const el = new Image()
    el.onload = () => {
      imgRef.current = el
      setImg({ w: el.naturalWidth, h: el.naturalHeight })
    }
    el.onerror = () => setError("Rasmni ochib bo'lmadi")
    el.src = src
  }, [src])

  useLayoutEffect(() => {
    const el = frameRef.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setFrameW(Math.round(e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // Rasm yoki ramka o'lchami o'zgarganda — markazga
  useEffect(() => {
    if (!img || !frameW) return
    setZoom(1)
    const s = Math.max(frameW / img.w, frameH / img.h)
    setPos({ x: (frameW - img.w * s) / 2, y: (frameH - img.h * s) / 2 })
  }, [img, frameW, frameH])

  function setZoomKeepCenter(z: number) {
    const nz = Math.min(MAX_ZOOM, Math.max(1, z))
    const ns = base * nz
    const cx = frameW / 2
    const cy = frameH / 2
    const nx = cx - ((cx - pos.x) / scale) * ns
    const ny = cy - ((cy - pos.y) / scale) * ns
    setZoom(nz)
    setPos(clamp(nx, ny, ns))
  }

  function onPointerDown(e: PointerEvent<HTMLDivElement>) {
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current = { x: e.clientX, y: e.clientY, ox: pos.x, oy: pos.y }
  }
  function onPointerMove(e: PointerEvent<HTMLDivElement>) {
    const d = drag.current
    if (!d) return
    setPos(clamp(d.ox + e.clientX - d.x, d.oy + e.clientY - d.y, scale))
  }
  function onKey(e: KeyboardEvent<HTMLDivElement>) {
    const step = e.shiftKey ? 40 : 10
    const moves: Record<string, [number, number]> = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }
    if (moves[e.key]) {
      e.preventDefault()
      setPos(clamp(pos.x + moves[e.key][0], pos.y + moves[e.key][1], scale))
    } else if (e.key === '+' || e.key === '=') setZoomKeepCenter(zoom + 0.1)
    else if (e.key === '-') setZoomKeepCenter(zoom - 0.1)
  }

  const crop: Crop | null = img && frameW ? { sx: -pos.x / scale, sy: -pos.y / scale, sw: frameW / scale, sh: frameH / scale } : null
  const lowRes = crop !== null && crop.sw < LOW_RES_WIDTH

  async function done() {
    if (!crop || !imgRef.current) return
    setBusy(true)
    try {
      const outW = Math.round(Math.min(CROP_OUT_WIDTH, crop.sw))
      const outH = Math.round(outW / CROP_ASPECT)
      const canvas = document.createElement('canvas')
      canvas.width = outW
      canvas.height = outH
      const ctx = canvas.getContext('2d')
      if (!ctx) throw new Error('canvas')
      ctx.imageSmoothingQuality = 'high'
      ctx.drawImage(imgRef.current, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, outW, outH)
      const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r, 'image/jpeg', 0.92))
      if (!blob) throw new Error('blob')
      onDone(new File([blob], fileName.replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' }))
    } catch {
      setError("Rasmni kesib bo'lmadi. «Kesmasdan yuklash» ni tanlang yoki boshqa rasm oling")
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="cropper">
      <div className="cropper-head">
        <strong>Rasmni ramkaga moslang</strong>
        <span className="muted small">{fileName}</span>
      </div>
      <div
        ref={frameRef}
        className="crop-frame"
        style={{ height: frameH || undefined }}
        tabIndex={0}
        role="application"
        aria-label="Rasm ramkasi: sichqoncha yoki strelkalar bilan suring, + va − bilan kattalashtiring"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
        onKeyDown={onKey}
      >
        {img && (
          <img
            src={src}
            alt=""
            draggable={false}
            style={{ width: img.w * scale, height: img.h * scale, transform: `translate(${pos.x}px, ${pos.y}px)` }}
          />
        )}
        {!img && !error && <span className="muted small crop-loading">Yuklanmoqda…</span>}
      </div>

      <div className="crop-controls">
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setZoomKeepCenter(zoom - 0.25)} disabled={zoom <= 1} aria-label="Kichraytirish">−</button>
        <input
          type="range"
          min={1}
          max={MAX_ZOOM}
          step={0.01}
          value={zoom}
          onChange={(e) => setZoomKeepCenter(Number(e.target.value))}
          aria-label="Kattalashtirish"
        />
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setZoomKeepCenter(zoom + 0.25)} disabled={zoom >= MAX_ZOOM} aria-label="Kattalashtirish">＋</button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => img && setZoomKeepCenter(1)}>Asl holi</button>
      </div>

      {crop && img && (
        <div className="crop-previews" aria-label="Mini App'da qanday ko'rinadi">
          {PREVIEWS.map((p) => (
            <div key={p.label} className="crop-preview">
              <div className="crop-preview-box" style={{ width: p.w, height: p.h, ...previewStyle(src, img, crop, p.w, p.h) }} />
              <span className="muted small">{p.label}</span>
            </div>
          ))}
        </div>
      )}

      {lowRes && (
        <p className="small warn-text">
          Kesilgan qism {Math.round(crop!.sw)} px kenglikda — telefonda xira ko'rinishi mumkin. Kamroq kattalashtiring yoki kattaroq rasm oling.
        </p>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}

      <div className="crop-actions">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>Bekor qilish</button>
        {allowSkip && onSkip && <button type="button" className="btn" onClick={onSkip}>Kesmasdan yuklash</button>}
        <button type="button" className="btn btn-primary" onClick={done} disabled={!crop || busy}>
          {busy ? 'Tayyorlanmoqda…' : 'Tayyor'}
        </button>
      </div>
    </div>
  )
}

/** Kesilgan qism Mini App'dagi `object-fit: cover` bilan W×H oynada qanday ko'rinishi. */
function previewStyle(src: string, img: { w: number; h: number }, c: Crop, W: number, H: number): CSSProperties {
  const s = Math.max(W / c.sw, H / c.sh)
  const ox = (W - c.sw * s) / 2 - c.sx * s
  const oy = (H - c.sh * s) / 2 - c.sy * s
  return {
    backgroundImage: `url("${src}")`,
    backgroundSize: `${img.w * s}px ${img.h * s}px`,
    backgroundPosition: `${ox}px ${oy}px`,
    backgroundRepeat: 'no-repeat',
  }
}
