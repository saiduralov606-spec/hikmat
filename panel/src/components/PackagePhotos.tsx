import { useEffect, useRef, useState } from 'react'
import { api, photoUrl } from '../lib/api'
import type { Package } from '../lib/types'
import { errText } from '../lib/useApi'
import { CROP_ASPECT, CROP_OUT_WIDTH, ImageCropper } from './ImageCropper'

export const MAX_PHOTOS = 8
const MAX_MB = 10
const ACCEPT = 'image/jpeg,image/png,image/webp'
const RECOMMENDED = `${CROP_OUT_WIDTH}×${CROP_OUT_WIDTH / CROP_ASPECT}`

/** Tanlangan fayllarni oldindan tekshirish (backend ham tekshiradi). Qaytaradi: [yaroqlilar, xato matni]. */
export function checkFiles(files: File[], room: number): [File[], string | null] {
  const ok: File[] = []
  const bad: string[] = []
  for (const f of files) {
    if (!ACCEPT.split(',').includes(f.type)) bad.push(`${f.name}: faqat JPG, PNG yoki WEBP`)
    else if (f.size > MAX_MB * 1024 * 1024) bad.push(`${f.name}: ${MAX_MB} MB dan katta`)
    else ok.push(f)
  }
  if (ok.length > room) {
    bad.push(`Ko'pi bilan ${MAX_PHOTOS} ta rasm: ${ok.length - room} tasi qo'shilmadi`)
    ok.length = Math.max(room, 0)
  }
  return [ok, bad.length ? bad.join('. ') : null]
}

function form(file: File): FormData {
  const fd = new FormData()
  fd.append('file', file)
  return fd
}

export async function uploadPhoto(packageId: number, file: File): Promise<Package> {
  return api<Package>(`/packages/${packageId}/photos`, { method: 'POST', body: form(file) })
}

/** Kesish oynasida nima turibdi: yangi tanlangan fayl, saqlanmagan fayl yoki paketdagi rasm. */
type CropTarget =
  | { kind: 'new'; file: File; url: string }
  | { kind: 'pending'; index: number; file: File; url: string }
  | { kind: 'saved'; name: string; url: string }

/**
 * Paket rasmlari. Birinchi rasm — asosiy: Mini App katalog kartasida va paket sahifasida shu chiqadi.
 * Har bir yangi rasm avval kesish oynasidan o'tadi (2:1, Mini App ramkasiga).
 * Mavjud paketda o'zgarish darhol saqlanadi. Yangi paketda fayllar paket saqlangach yuklanadi.
 */
export function PackagePhotos(props: {
  pkg?: Package
  pending: File[]
  onPendingChange: (files: File[]) => void
  onChanged: (pkg: Package) => void
}) {
  const { pkg, pending } = props
  const input = useRef<HTMLInputElement>(null)
  const [queue, setQueue] = useState<File[]>([]) // kesishni kutayotgan yangi fayllar
  const [target, setTarget] = useState<CropTarget | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const previews = usePreviews(pending)
  const count = (pkg?.photos.length ?? 0) + pending.length + queue.length

  // Navbatdagi faylni kesish oynasiga olib chiqish
  useEffect(() => {
    if (target || queue.length === 0) return
    const file = queue[0]
    setTarget({ kind: 'new', file, url: URL.createObjectURL(file) })
  }, [queue, target])

  function closeTarget() {
    if (target && target.kind !== 'saved') URL.revokeObjectURL(target.url)
    if (target?.kind === 'new') setQueue((q) => q.slice(1))
    setTarget(null)
  }

  function onPick(list: FileList | null) {
    const [files, problem] = checkFiles(Array.from(list ?? []), MAX_PHOTOS - count)
    setError(problem)
    if (input.current) input.current.value = ''
    if (files.length) setQueue((q) => [...q, ...files])
  }

  async function addFile(file: File) {
    if (!pkg) {
      props.onPendingChange([...pending, file])
      return
    }
    setBusy('Yuklanmoqda…')
    try {
      props.onChanged(await uploadPhoto(pkg.id, file))
    } catch (e) {
      setError(`${file.name}: ${errText(e)}`)
    } finally {
      setBusy(null)
    }
  }

  async function onCropped(file: File) {
    const t = target
    closeTarget()
    if (!t) return
    if (t.kind === 'new') await addFile(file)
    else if (t.kind === 'pending') props.onPendingChange(pending.map((f, i) => (i === t.index ? file : f)))
    else if (pkg) {
      setBusy('Saqlanmoqda…')
      try {
        props.onChanged(await api<Package>(`/packages/${pkg.id}/photos/${encodeURIComponent(t.name)}`, { method: 'PUT', body: form(file) }))
      } catch (e) {
        setError(errText(e))
      } finally {
        setBusy(null)
      }
    }
  }

  async function run(path: string, method: 'POST' | 'DELETE', label: string) {
    setBusy(label)
    setError(null)
    try {
      props.onChanged(await api<Package>(path, { method }))
    } catch (e) {
      setError(errText(e))
    } finally {
      setBusy(null)
    }
  }

  return (
    <fieldset className="plain photos-field">
      <legend className="small muted">Rasmlar (birinchisi — asosiy, Mini App'da shu ko'rinadi)</legend>

      {target ? (
        <ImageCropper
          key={target.url}
          src={target.url}
          fileName={target.kind === 'saved' ? 'rasm.jpg' : target.file.name}
          allowSkip={target.kind === 'new'}
          onDone={onCropped}
          onSkip={async () => {
            const t = target
            closeTarget()
            if (t.kind === 'new') await addFile(t.file)
          }}
          onCancel={closeTarget}
        />
      ) : (
        <div className="photo-grid">
          {pkg?.photos.map((name, i) => (
            <figure key={name} className="photo-tile">
              <img src={photoUrl(name)} alt={`${pkg.name}, ${i + 1}-rasm`} loading="lazy" />
              {i === 0 && <span className="photo-cover">Asosiy</span>}
              <figcaption>
                <button type="button" className="btn btn-ghost btn-sm" disabled={!!busy}
                  onClick={() => setTarget({ kind: 'saved', name, url: photoUrl(name) })}>
                  Kesish
                </button>
                {i > 0 && (
                  <button type="button" className="btn btn-ghost btn-sm" disabled={!!busy}
                    onClick={() => run(`/packages/${pkg.id}/photos/${encodeURIComponent(name)}/cover`, 'POST', 'Saqlanmoqda…')}>
                    Asosiy qilish
                  </button>
                )}
                <button type="button" className="btn btn-danger-ghost btn-sm" disabled={!!busy}
                  onClick={() => { if (confirm("Rasm o'chirilsinmi?")) void run(`/packages/${pkg.id}/photos/${encodeURIComponent(name)}`, 'DELETE', "O'chirilmoqda…") }}>
                  O'chirish
                </button>
              </figcaption>
            </figure>
          ))}
          {pending.map((f, i) => (
            <figure key={`${f.name}-${i}`} className="photo-tile">
              <img src={previews[i]} alt={f.name} />
              {i === 0 && !pkg?.photos.length && <span className="photo-cover">Asosiy</span>}
              <figcaption>
                <button type="button" className="btn btn-ghost btn-sm"
                  onClick={() => setTarget({ kind: 'pending', index: i, file: f, url: URL.createObjectURL(f) })}>
                  Kesish
                </button>
                <button type="button" className="btn btn-danger-ghost btn-sm"
                  onClick={() => props.onPendingChange(pending.filter((_, j) => j !== i))}>
                  Olib tashlash
                </button>
                <span className="muted small">Saqlanganda yuklanadi</span>
              </figcaption>
            </figure>
          ))}
          {count < MAX_PHOTOS && (
            <button type="button" className="photo-add" disabled={!!busy} onClick={() => input.current?.click()}>
              <span aria-hidden>＋</span>
              {busy ?? "Rasm qo'shish"}
            </button>
          )}
        </div>
      )}

      <input ref={input} type="file" accept={ACCEPT} multiple hidden onChange={(e) => onPick(e.target.files)} />
      <p className="muted small">
        Tavsiya: gorizontal rasm, <strong>{RECOMMENDED} px</strong> (2:1) yoki kattaroq. JPG, PNG yoki WEBP, {MAX_MB} MB gacha, ko'pi bilan {MAX_PHOTOS} ta.
        Yuklashdan oldin rasmni ramkaga moslaysiz: Mini App katalogida 7:3, paket sahifasida ~17:10 shaklda chiqadi.
      </p>
      {queue.length > 1 && <p className="muted small">Yana {queue.length - 1} ta rasm kesishni kutmoqda.</p>}
      {busy && <p className="muted small" role="status">{busy}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </fieldset>
  )
}

/** Hali yuklanmagan fayllar uchun vaqtinchalik ko'rinish (xotira bo'shatiladi). */
function usePreviews(files: File[]): string[] {
  const [urls, setUrls] = useState<string[]>([])
  useEffect(() => {
    const list = files.map((f) => URL.createObjectURL(f))
    setUrls(list)
    return () => list.forEach((u) => URL.revokeObjectURL(u))
  }, [files])
  return urls
}
