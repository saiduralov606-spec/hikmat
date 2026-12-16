import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'

/**
 * Istoriyani 9:16 kadrga moslash oynasi. Ko'rinish serverdagi hisob bilan bir xil
 * (backend/app/services/story_media.py): nima ko'rsangiz, Mini App'da shu chiqadi.
 *
 * - "Ekranni to'ldirish": kadr to'liq to'ladi, ortiqchasi kesiladi; surib joyini, slayder bilan kattaligini tanlaysiz.
 * - "Butun kadr": rasm/video butunligicha, bo'sh joyni xira fon to'ldiradi.
 * - Video: boshi va oxirini kesish (ko'pi bilan 60 soniya), ovozsiz qilish.
 */

export type StoryEdit = {
  fit: 'cover' | 'contain'
  zoom: number
  focus_x: number
  focus_y: number
  trim_start: number
  trim_end: number | null
  mute: boolean
}

export const DEFAULT_EDIT: StoryEdit = { fit: 'contain', zoom: 1, focus_x: 0.5, focus_y: 0.5, trim_start: 0, trim_end: null, mute: false }

export const MAX_SECONDS = 60
const FRAME_W = 216
const FRAME_H = 384

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const sec = (s: number) => {
  const m = Math.floor(s / 60)
  const r = s - m * 60
  return m ? `${m}:${r.toFixed(1).padStart(4, '0')}` : `${r.toFixed(1)} s`
}

type Size = { w: number; h: number }

function coverBox(src: Size, zoom: number, fx: number, fy: number) {
  const scale = Math.max(FRAME_W / src.w, FRAME_H / src.h) * zoom
  const w = src.w * scale
  const h = src.h * scale
  return { w, h, left: -(w - FRAME_W) * fx, top: -(h - FRAME_H) * fy }
}

function containBox(src: Size) {
  const scale = Math.min(FRAME_W / src.w, FRAME_H / src.h)
  const w = src.w * scale
  const h = src.h * scale
  return { w, h, left: (FRAME_W - w) / 2, top: (FRAME_H - h) / 2 }
}

export function StoryEditor({ url, isVideo, edit, onChange, disabled }: {
  url: string
  isVideo: boolean
  edit: StoryEdit
  onChange: (e: StoryEdit) => void
  disabled?: boolean
}) {
  const [size, setSize] = useState<Size | null>(null)
  const [duration, setDuration] = useState<number | null>(null)
  const [failed, setFailed] = useState(false)
  const [playing, setPlaying] = useState(true)
  const video = useRef<HTMLVideoElement>(null)
  const bgVideo = useRef<HTMLVideoElement>(null)
  const drag = useRef<{ x: number; y: number; fx: number; fy: number } | null>(null)
  const latest = useRef(edit)
  latest.current = edit

  // Yangi fayl: o'lcham va davomiylik qaytadan aniqlanadi
  useEffect(() => {
    setSize(null)
    setDuration(null)
    setFailed(false)
  }, [url])

  function onSize(w: number, h: number) {
    if (!w || !h) return
    setSize({ w, h })
    // Tik (vertikal) kadr — to'ldirish, yotiq — butunligicha (boshlang'ich tanlov)
    onChange({ ...latest.current, fit: h / w >= 1.4 ? 'cover' : 'contain' })
  }

  function onMeta(v: HTMLVideoElement) {
    onSize(v.videoWidth, v.videoHeight)
    if (Number.isFinite(v.duration)) {
      setDuration(v.duration)
      onChange({ ...latest.current, fit: v.videoHeight / v.videoWidth >= 1.4 ? 'cover' : 'contain', trim_start: 0, trim_end: Math.min(v.duration, MAX_SECONDS) })
    }
  }

  // Video faqat tanlangan bo'lakda aylanadi
  function onTime(v: HTMLVideoElement) {
    const end = latest.current.trim_end ?? v.duration
    if (v.currentTime >= end - 0.05 || v.currentTime < latest.current.trim_start - 0.3) v.currentTime = latest.current.trim_start
    if (bgVideo.current && Math.abs(bgVideo.current.currentTime - v.currentTime) > 0.3) bgVideo.current.currentTime = v.currentTime
  }

  function seek(t: number) {
    for (const v of [video.current, bgVideo.current]) if (v) v.currentTime = t
  }

  function togglePlay() {
    const v = video.current
    if (!v) return
    if (v.paused) {
      void v.play()
      void bgVideo.current?.play()
      setPlaying(true)
    } else {
      v.pause()
      bgVideo.current?.pause()
      setPlaying(false)
    }
  }

  // Surib kadr joyini tanlash (faqat "to'ldirish" rejimida)
  function onDown(e: ReactPointerEvent) {
    if (edit.fit !== 'cover' || !size || disabled) return
    ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
    drag.current = { x: e.clientX, y: e.clientY, fx: edit.focus_x, fy: edit.focus_y }
  }
  function onMove(e: ReactPointerEvent) {
    const d = drag.current
    if (!d || !size) return
    const box = coverBox(size, edit.zoom, d.fx, d.fy)
    const spanX = box.w - FRAME_W
    const spanY = box.h - FRAME_H
    onChange({
      ...edit,
      focus_x: spanX > 1 ? clamp(d.fx - (e.clientX - d.x) / spanX, 0, 1) : 0.5,
      focus_y: spanY > 1 ? clamp(d.fy - (e.clientY - d.y) / spanY, 0, 1) : 0.5,
    })
  }
  const onUp = () => (drag.current = null)

  const fg = size ? (edit.fit === 'cover' ? coverBox(size, edit.zoom, edit.focus_x, edit.focus_y) : containBox(size)) : null
  const bg = size && edit.fit === 'contain' ? coverBox(size, 1, 0.5, 0.5) : null
  const mediaStyle = (b: { w: number; h: number; left: number; top: number }) =>
    ({ width: b.w, height: b.h, left: b.left, top: b.top }) as const

  const media = (ref: React.RefObject<HTMLVideoElement | null> | null, extra: string, style?: object) =>
    isVideo ? (
      <video
        ref={ref ?? undefined}
        src={url}
        muted // oldindan ko'rish ovozsiz; "Ovozsiz" belgisi faqat yakuniy videoga ta'sir qiladi
        playsInline
        autoPlay
        loop
        className={extra}
        style={style}
        onLoadedMetadata={ref === video ? (e) => onMeta(e.currentTarget) : undefined}
        onTimeUpdate={ref === video ? (e) => onTime(e.currentTarget) : undefined}
        onError={ref === video ? () => setFailed(true) : undefined}
      />
    ) : (
      <img
        src={url}
        alt=""
        draggable={false}
        className={extra}
        style={style}
        onLoad={ref === video ? (e) => onSize(e.currentTarget.naturalWidth, e.currentTarget.naturalHeight) : undefined}
        onError={ref === video ? () => setFailed(true) : undefined}
      />
    )

  const length = duration ? (edit.trim_end ?? duration) - edit.trim_start : null

  return (
    <div className="story-editor">
      <div
        className={`story-frame ${edit.fit === 'cover' && size ? 'is-draggable' : ''}`}
        style={{ width: FRAME_W, height: FRAME_H }}
        onPointerDown={onDown}
        onPointerMove={onMove}
        onPointerUp={onUp}
        onPointerCancel={onUp}
      >
        {failed ? (
          <div className="story-frame-msg small">
            Brauzer bu faylni ko'rsata olmadi (masalan, iPhone HEVC videosi). Baribir yuklashingiz mumkin — serverda MP4 ga o'tkaziladi va
            butun kadr usulida joylanadi.
          </div>
        ) : (
          <>
            {bg && media(isVideo ? bgVideo : null, 'story-frame-bg', mediaStyle(bg))}
            {media(video, 'story-frame-fg', fg ? mediaStyle(fg) : { opacity: 0 })}
            {edit.fit === 'cover' && size && <span className="story-frame-hint">Surib joyini tanlang</span>}
          </>
        )}
      </div>

      <div className="story-controls">
        <div className="segmented" role="radiogroup" aria-label="Kadrga moslash">
          {([['cover', "Ekranni to'ldirish"], ['contain', 'Butun kadr']] as const).map(([v, label]) => (
            <button key={v} type="button" role="radio" aria-checked={edit.fit === v} aria-selected={edit.fit === v} disabled={disabled || failed}
              onClick={() => onChange({ ...edit, fit: v, zoom: v === 'contain' ? 1 : edit.zoom })}>
              {label}
            </button>
          ))}
        </div>
        <p className="muted small">
          {edit.fit === 'cover'
            ? "Telefon ekrani to'liq to'ladi, chetlari kesiladi. Kadrni sichqoncha bilan surib, kerakli joyini tanlang."
            : "Rasm/video butunligicha ko'rinadi, tepa va pasti xira fon bilan to'ldiriladi (yotiq video uchun qulay)."}
        </p>

        {edit.fit === 'cover' && (
          <label className="field">
            <span>Kattalashtirish: {edit.zoom.toFixed(1)}×</span>
            <input type="range" min={1} max={3} step={0.05} value={edit.zoom} disabled={disabled}
              onChange={(e) => onChange({ ...edit, zoom: Number(e.target.value) })} />
          </label>
        )}
        {edit.fit === 'cover' && (edit.zoom !== 1 || edit.focus_x !== 0.5 || edit.focus_y !== 0.5) && (
          <button type="button" className="link-btn small" disabled={disabled}
            onClick={() => onChange({ ...edit, zoom: 1, focus_x: 0.5, focus_y: 0.5 })}>
            Markazga qaytarish
          </button>
        )}

        {isVideo && duration !== null && (
          <fieldset className="plain story-trim">
            <legend className="small muted">
              Videoni kesish · {sec(edit.trim_start)} – {sec(edit.trim_end ?? duration)} ({sec(length ?? 0)})
            </legend>
            <label className="field">
              <span>Boshlanishi</span>
              <input type="range" min={0} max={duration} step={0.1} value={edit.trim_start} disabled={disabled}
                onChange={(e) => {
                  const start = clamp(Number(e.target.value), 0, (edit.trim_end ?? duration) - 0.5)
                  const end = Math.min(edit.trim_end ?? duration, start + MAX_SECONDS)
                  onChange({ ...edit, trim_start: start, trim_end: end })
                  seek(start)
                }} />
            </label>
            <label className="field">
              <span>Tugashi</span>
              <input type="range" min={0} max={duration} step={0.1} value={edit.trim_end ?? duration} disabled={disabled}
                onChange={(e) => {
                  const end = clamp(Number(e.target.value), edit.trim_start + 0.5, duration)
                  const start = Math.max(edit.trim_start, end - MAX_SECONDS)
                  onChange({ ...edit, trim_start: start, trim_end: end })
                  seek(Math.max(start, end - 1.5))
                }} />
            </label>
            {duration > MAX_SECONDS && <p className="muted small">Istoriya ko'pi bilan {MAX_SECONDS} soniya — kerakli bo'lagini tanlang.</p>}
          </fieldset>
        )}

        {isVideo && !failed && (
          <div className="story-video-btns">
            <button type="button" className="btn btn-sm" onClick={togglePlay}>{playing ? 'Pauza' : "O'ynatish"}</button>
            <label className="check">
              <input type="checkbox" checked={edit.mute} disabled={disabled} onChange={(e) => onChange({ ...edit, mute: e.target.checked })} />
              <span>Ovozsiz</span>
            </label>
          </div>
        )}
      </div>
    </div>
  )
}
