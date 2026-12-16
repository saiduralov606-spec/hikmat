import { ArrowRight, Heart, Send, Volume2, VolumeX, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate } from 'react-router-dom'
import { cn } from '../lib/cn'
import { ago, canReact, markSeen, sendComment, setLike, storyFileUrl, type StoryWithLike } from '../lib/stories'
import { haptic, notify, setVerticalSwipes } from '../lib/telegram'

/**
 * Istoriyalarni to'liq ekranda ko'rsatish (Instagram'dagidek):
 * o'ng tomonni bosish — keyingisi, chap tomon — oldingisi, bosib turish — pauza, pastga surish — yopish.
 * Rasm 6 soniya turadi, video oxirigacha o'ynaydi.
 */

const IMAGE_MS = 6000
const HOLD_MS = 220

export function StoryViewer({ stories, start, onClose, onLiked }: {
  stories: StoryWithLike[]
  start: number
  onClose: () => void
  onLiked: (id: number, liked: boolean) => void
}) {
  const navigate = useNavigate()
  const [index, setIndex] = useState(start)
  const [progress, setProgress] = useState(0)
  const [ready, setReady] = useState(false)
  const [paused, setPaused] = useState(false)
  const [muted, setMuted] = useState(false)
  const [dragY, setDragY] = useState(0)
  const video = useRef<HTMLVideoElement>(null)
  const elapsed = useRef(0)
  const press = useRef<{ t: number; x: number; y: number; held: boolean; dismiss?: boolean } | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const storiesRef = useRef(stories)
  storiesRef.current = stories
  const story = stories[index]
  const reactable = canReact()
  const [text, setText] = useState('')
  const [typing, setTyping] = useState(false)
  const [sending, setSending] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [pop, setPop] = useState(false)
  const holdPause = paused || typing || sending

  const next = useCallback(() => {
    if (index >= stories.length - 1) onClose()
    else setIndex(index + 1)
  }, [index, stories.length, onClose])
  const prev = () => (index > 0 ? setIndex(index - 1) : (elapsed.current = 0))

  // Yangi istoriya: holat noldan, ko'rildi deb belgilanadi.
  // Faqat istoriya almashganda — like bosilib ro'yxat yangilansa, video qayta yuklanmasligi kerak.
  useEffect(() => {
    setProgress(0)
    setReady(false)
    elapsed.current = 0
    markSeen(story.id)
    // Keyingi rasmni oldindan yuklab qo'yamiz — almashganda kutilmasin
    const n = storiesRef.current[index + 1]
    if (n?.media_type === 'image') new Image().src = storyFileUrl(n.file)
  }, [story.id, index])

  // Ochiq paytda: sahifa aylanmaydi, Telegram pastga surishda yopilmaydi
  useEffect(() => {
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    setVerticalSwipes(false)
    return () => {
      document.body.style.overflow = prevOverflow
      setVerticalSwipes(true)
    }
  }, [])

  // Klaviatura (kompyuterdagi Telegram): Esc, ← →
  const keys = useRef({ next, prev, onClose })
  keys.current = { next, prev, onClose }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') keys.current.onClose()
      if (e.key === 'ArrowRight') keys.current.next()
      if (e.key === 'ArrowLeft') keys.current.prev()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // Rasm taymeri
  useEffect(() => {
    if (story.media_type !== 'image' || !ready || holdPause) return
    let last = performance.now()
    let raf = 0
    const tick = (t: number) => {
      elapsed.current += t - last
      last = t
      const p = Math.min(1, elapsed.current / IMAGE_MS)
      setProgress(p)
      if (p >= 1) next()
      else raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [story.media_type, ready, holdPause, next])

  // Video: pauza va ovoz
  useEffect(() => {
    const v = video.current
    if (!v || story.media_type !== 'video') return
    v.muted = muted
    if (holdPause || !ready) v.pause()
    else
      v.play().catch(() => {
        // Ovozli avtoijro taqiqlangan bo'lsa — ovozsiz davom etamiz
        v.muted = true
        setMuted(true)
        void v.play().catch(() => {})
      })
  }, [holdPause, ready, muted, story.media_type, story.id])

  function onPointerDown(e: React.PointerEvent) {
    // Izoh yozilayotgan bo'lsa: bosish faqat klaviaturani yopadi, istoriya almashmaydi
    if (typing || document.activeElement === input.current) {
      press.current = { t: Date.now(), x: e.clientX, y: e.clientY, held: false, dismiss: true }
      input.current?.blur()
      setTyping(false)
      return
    }
    press.current = { t: Date.now(), x: e.clientX, y: e.clientY, held: false }
    window.setTimeout(() => {
      if (press.current && !press.current.held && Date.now() - press.current.t >= HOLD_MS) {
        press.current.held = true
        setPaused(true)
      }
    }, HOLD_MS)
  }

  function onPointerMove(e: React.PointerEvent) {
    if (!press.current || press.current.dismiss) return
    const dy = e.clientY - press.current.y
    const dx = e.clientX - press.current.x
    // Yon tomonga surilayotganda (keyingi/oldingi istoriya) oyna pastga tushmaydi
    if (dy > 0 && dy > Math.abs(dx)) setDragY(dy)
  }

  function onPointerUp(e: React.PointerEvent) {
    const p = press.current
    press.current = null
    setPaused(false)
    if (!p) return
    if (p.dismiss) return setDragY(0)
    const dx = e.clientX - p.x
    const dy = e.clientY - p.y
    if (dy > 90 && dy > Math.abs(dx)) return onClose() // pastga surildi
    setDragY(0)
    // Chapga surish — keyingi istoriya, o'ngga — oldingisi
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) {
      haptic('light')
      return dx < 0 ? next() : prev()
    }
    if (p.held || Math.abs(dx) > 30) return
    haptic('light')
    if (e.clientX < window.innerWidth / 3) prev()
    else next()
  }

  useEffect(() => {
    if (!toast) return
    const t = window.setTimeout(() => setToast(null), 2200)
    return () => window.clearTimeout(t)
  }, [toast])

  async function toggleLike() {
    const next = !story.liked
    haptic(next ? 'medium' : 'light')
    if (next) {
      setPop(true)
      window.setTimeout(() => setPop(false), 450)
    }
    onLiked(story.id, next) // darhol ko'rinadi; xato bo'lsa qaytariladi
    try {
      await setLike(story.id, next)
    } catch {
      onLiked(story.id, !next)
      setToast("Like saqlanmadi. Qayta urinib ko'ring")
    }
  }

  async function submitComment(e: React.FormEvent) {
    e.preventDefault()
    const t = text.trim()
    if (!t || sending) return
    setSending(true)
    try {
      await sendComment(story.id, t)
      setText('')
      ;(document.activeElement as HTMLElement | null)?.blur()
      setTyping(false)
      notify('success')
      setToast('Izohingiz yuborildi ✓')
    } catch (err) {
      notify('error')
      setToast(err instanceof Error ? err.message : 'Yuborilmadi')
    } finally {
      setSending(false)
    }
  }

  function openPackage() {
    if (story.package_id == null) return
    haptic('light')
    onClose()
    navigate(`/packages/${story.package_id}`)
  }

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Istoriyalar"
      className="fixed inset-0 z-[1000] flex items-center justify-center bg-black"
      style={{ opacity: dragY ? Math.max(0.4, 1 - dragY / 400) : 1 }}
    >
      <div
        className="relative h-full w-full max-w-[480px] select-none overflow-hidden"
        style={{ transform: dragY ? `translateY(${dragY}px) scale(${1 - dragY / 2000})` : undefined, transition: dragY ? 'none' : 'transform 0.2s' }}
      >
        {/* Media */}
        <div
          className="absolute inset-0 touch-none"
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={() => {
            press.current = null
            setPaused(false)
            setDragY(0)
          }}
          onContextMenu={(e) => e.preventDefault()}
        >
          {story.media_type === 'video' ? (
            <video
              key={story.id}
              ref={video}
              src={storyFileUrl(story.file)}
              playsInline
              autoPlay
              preload="auto"
              className="h-full w-full object-contain"
              onCanPlay={() => setReady(true)}
              onTimeUpdate={(e) => {
                const v = e.currentTarget
                if (v.duration) setProgress(v.currentTime / v.duration)
              }}
              onEnded={next}
              onError={next}
            />
          ) : (
            <>
              {/* Rasm ekran shakliga mos kelmasa — bo'sh joyni o'sha rasmning xira nusxasi to'ldiradi */}
              <img key={`bg-${story.id}`} src={storyFileUrl(story.file)} alt="" aria-hidden draggable={false}
                className="absolute inset-0 h-full w-full scale-110 object-cover opacity-60 blur-2xl" />
            <img
              key={story.id}
              src={storyFileUrl(story.file)}
              alt={story.caption ?? 'Istoriya'}
              draggable={false}
              onLoad={() => setReady(true)}
              onError={next}
              className="relative h-full w-full object-contain"
            />
            </>
          )}
          {!ready && (
            <div className="absolute inset-0 flex items-center justify-center" aria-hidden>
              <span className="h-10 w-10 animate-spin rounded-full border-[3px] border-white/25 border-t-white" />
            </div>
          )}
        </div>

        {/* Tepa: chiziqlar va sarlavha */}
        <div className="pointer-events-none absolute inset-x-0 top-0 bg-gradient-to-b from-black/60 to-transparent px-3 pb-8 pt-[max(10px,env(safe-area-inset-top))]">
          <div className="flex gap-1" aria-hidden>
            {stories.map((s, i) => (
              <div key={s.id} className="h-[3px] flex-1 overflow-hidden rounded-full bg-white/35">
                <div className="h-full bg-white" style={{ width: `${i < index ? 100 : i === index ? progress * 100 : 0}%` }} />
              </div>
            ))}
          </div>
          <div className="mt-3 flex items-center gap-2.5">
            <img src="/logo.png" alt="" className="h-8 w-8 rounded-full object-cover ring-2 ring-white/70" />
            <span className="text-[15px] font-extrabold text-white">Hikmat Travel</span>
            <span className="text-[13px] text-white/70">{ago(story.created_at)}</span>
          </div>
        </div>
        <div className="absolute right-2 top-[max(22px,calc(env(safe-area-inset-top)+12px))] flex items-center">
          {story.media_type === 'video' && (
            <button
              type="button"
              aria-label={muted ? 'Ovozni yoqish' : "Ovozni o'chirish"}
              onClick={() => setMuted(!muted)}
              className="inline-flex h-11 w-11 items-center justify-center text-white"
            >
              {muted ? <VolumeX size={22} strokeWidth={2} /> : <Volume2 size={22} strokeWidth={2} />}
            </button>
          )}
          <button type="button" aria-label="Yopish" onClick={onClose} className="inline-flex h-11 w-11 items-center justify-center text-white">
            <X size={26} strokeWidth={2.2} />
          </button>
        </div>

        {/* Past: matn, paket tugmasi, izoh va like */}
        {(story.caption || story.package_id != null || reactable) && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-col gap-3 bg-gradient-to-t from-black/55 via-black/15 to-transparent px-4 pb-[max(14px,env(safe-area-inset-bottom))] pt-16">
            {story.caption && <p className="m-0 whitespace-pre-line text-[15px] font-semibold leading-snug text-white [text-shadow:0_1px_6px_rgba(0,0,0,0.6)]">{story.caption}</p>}
            {story.package_id != null && (
              <button
                type="button"
                onClick={openPackage}
                className="pointer-events-auto inline-flex h-12 items-center justify-center gap-2 rounded-btn border border-white/35 bg-white/15 px-5 text-[15px] font-extrabold text-white shadow-[0_4px_24px_rgba(0,0,0,0.18)] backdrop-blur-md backdrop-saturate-150 transition-colors active:bg-white/25"
              >
                Paketni ko'rish
                <ArrowRight size={18} strokeWidth={2.4} aria-hidden />
              </button>
            )}
            {reactable && (
              <form onSubmit={submitComment} className="pointer-events-auto flex items-center gap-2">
                <input
                  ref={input}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  onFocus={() => setTyping(true)}
                  onBlur={() => setTyping(false)}
                  maxLength={500}
                  enterKeyHint="send"
                  placeholder="Izoh yozing…"
                  aria-label="Izoh yozing"
                  className="h-12 min-w-0 flex-1 rounded-full border border-white/50 bg-black/25 px-4 text-[15px] text-white outline-none backdrop-blur-sm placeholder:text-white/70 focus:border-white"
                />
                {text.trim() ? (
                  <button
                    type="submit"
                    disabled={sending}
                    aria-label="Yuborish"
                    className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-sand text-sand-on disabled:opacity-60"
                  >
                    <Send size={20} strokeWidth={2.2} />
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={toggleLike}
                    aria-label={story.liked ? 'Like\'ni olib tashlash' : 'Like bosish'}
                    aria-pressed={!!story.liked}
                    className="inline-flex h-12 w-12 shrink-0 items-center justify-center text-white"
                  >
                    <Heart
                      size={30}
                      strokeWidth={2}
                      className={cn('transition-transform duration-200', story.liked && 'fill-like text-like', pop && 'scale-125')}
                    />
                  </button>
                )}
              </form>
            )}
          </div>
        )}

        {toast && (
          <div role="status" className="pointer-events-none absolute inset-x-0 top-1/2 flex justify-center">
            <span className="rounded-full bg-black/75 px-4 py-2.5 text-[15px] font-bold text-white">{toast}</span>
          </div>
        )}
      </div>
    </div>,
    document.body,
  )
}
