import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { DEFAULT_EDIT, StoryEditor, type StoryEdit } from '../components/StoryEditor'
import { Badge, Dialog, ErrorText } from '../components/ui'
import { api, storyUrl, uploadWithProgress } from '../lib/api'
import { dateTime } from '../lib/format'
import type { Package, Story, StoryReaction } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

/**
 * Mini App istoriyalari. Faol istoriya bo'lsa, Mini App katalogidagi logotip atrofida rangli halqa chiqadi;
 * mijoz bosganda istoriyalar ketma-ket ko'rsatiladi (eskisidan yangisiga).
 */

const IMAGE_MB = 10
const VIDEO_MB = 100
const ACCEPT = 'image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm'
const EXPIRY: { hours: number; label: string }[] = [
  { hours: 24, label: '24 soat' },
  { hours: 72, label: '3 kun' },
  { hours: 168, label: '7 kun' },
  { hours: 0, label: 'Muddatsiz' },
]

type State = { label: string; tone: 'good' | 'muted' | 'neutral' }

function stateOf(s: Story, now: number): State {
  if (!s.is_active) return { label: 'Yashirilgan', tone: 'muted' }
  if (s.expires_at && new Date(s.expires_at).getTime() <= now) return { label: "Muddati o'tgan", tone: 'muted' }
  return { label: "Mini App'da ko'rinmoqda", tone: 'good' }
}

function leftText(expires: string | null, now: number): string {
  if (!expires) return 'Muddatsiz'
  const ms = new Date(expires).getTime() - now
  if (ms <= 0) return `Tugagan: ${dateTime(expires)}`
  const h = Math.floor(ms / 3_600_000)
  return h >= 24 ? `${Math.floor(h / 24)} kun ${h % 24} soat qoldi` : h > 0 ? `${h} soat qoldi` : `${Math.max(1, Math.round(ms / 60_000))} daqiqa qoldi`
}

export function StoriesPage() {
  const { data, error, reload } = useApi<Story[]>('/stories')
  const packages = useApi<Package[]>('/packages')
  const [adding, setAdding] = useState(false)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const now = Date.now()
  const pkgName = (id: number | null) => packages.data?.find((p) => p.id === id)?.name
  const live = (data ?? []).filter((s) => stateOf(s, now).tone === 'good').length
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') ?? 'stories') as 'stories' | 'comments' | 'likes'
  const storyFilter = params.get('story') ?? ''
  const go = (t: string, story = '') => setParams(Object.fromEntries(Object.entries({ tab: t === 'stories' ? '' : t, story }).filter(([, v]) => v)))
  const totalLikes = (data ?? []).reduce((n, s) => n + s.likes_count, 0)
  const totalComments = (data ?? []).reduce((n, s) => n + s.comments_count, 0)

  async function act(s: Story, run: () => Promise<unknown>) {
    setBusyId(s.id)
    setActionError(null)
    try {
      await run()
      await reload()
    } catch (e) {
      setActionError(errText(e))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1 className="page-title">Istoriyalar</h1>
          <p className="muted small">
            Mini App'da logotip ustida ko'rinadi. {live > 0 ? `Hozir ${live} ta istoriya ko'rinmoqda — logotip atrofida rangli halqa bor.` : "Hozir ko'rinayotgan istoriya yo'q."}
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setAdding(true)}>+ Istoriya qo'shish</button>
      </div>

      <div className="segmented story-tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'stories'} onClick={() => go('stories')}>Istoriyalar <span className="tab-n">{data?.length ?? 0}</span></button>
        <button role="tab" aria-selected={tab === 'comments'} onClick={() => go('comments', storyFilter)}>Izohlar <span className="tab-n">{totalComments}</span></button>
        <button role="tab" aria-selected={tab === 'likes'} onClick={() => go('likes', storyFilter)}>Like'lar <span className="tab-n">{totalLikes}</span></button>
      </div>

      {error && <p className="form-error">{error}</p>}
      <ErrorText error={actionError} />
      {tab !== 'stories' && (
        <Reactions kind={tab} stories={data ?? []} storyId={storyFilter} onStory={(id) => go(tab, id)} onChanged={reload} />
      )}
      {tab === 'stories' && data?.length === 0 && (
        <div className="card">
          <p className="muted">Hali istoriya yo'q. Rasm yoki video qo'shing — mijozlar Mini App'da logotipni bosib ko'radi.</p>
        </div>
      )}

      {tab === 'stories' && <div className="story-grid">
        {data?.map((s) => {
          const st = stateOf(s, now)
          return (
            <article key={s.id} className={`story-card ${st.tone === 'good' ? '' : 'is-off'}`}>
              <div className="story-media">
                {s.media_type === 'video' ? (
                  <video src={storyUrl(s.file)} muted playsInline preload="metadata" controls />
                ) : (
                  <img src={storyUrl(s.file)} alt={s.caption ?? 'Istoriya'} loading="lazy" />
                )}
                <span className="story-kind">{s.media_type === 'video' ? 'Video' : 'Rasm'}</span>
              </div>
              <div className="story-body">
                <Badge tone={st.tone}>{st.label}</Badge>
                {s.caption && <p className="story-caption">{s.caption}</p>}
                <dl className="story-meta small">
                  <div><dt>Muddati</dt><dd>{leftText(s.expires_at, now)}</dd></div>
                  {s.package_id && <div><dt>Tugma</dt><dd>{pkgName(s.package_id) ?? `Paket #${s.package_id}`}</dd></div>}
                  <div><dt>Qo'yilgan</dt><dd>{dateTime(s.created_at)}</dd></div>
                </dl>
                <div className="story-reacts">
                  <button type="button" className="story-react" onClick={() => go('likes', String(s.id))} title="Like bosganlar">
                    <HeartIcon /> {s.likes_count}
                  </button>
                  <button type="button" className="story-react" onClick={() => go('comments', String(s.id))} title="Izohlar">
                    <CommentIcon /> {s.comments_count}
                  </button>
                </div>
                <div className="story-actions">
                  <button className="btn btn-sm" disabled={busyId === s.id}
                    onClick={() => act(s, () => api(`/stories/${s.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !s.is_active }) }))}>
                    {s.is_active ? 'Yashirish' : "Ko'rsatish"}
                  </button>
                  {st.label === "Muddati o'tgan" && (
                    <button className="btn btn-sm" disabled={busyId === s.id}
                      onClick={() => act(s, () => api(`/stories/${s.id}`, { method: 'PATCH', body: JSON.stringify({ expires_hours: 24, is_active: true }) }))}>
                      Yana 24 soat
                    </button>
                  )}
                  <button className="btn btn-danger-ghost btn-sm" disabled={busyId === s.id}
                    onClick={() => { if (confirm("Istoriya o'chirilsinmi? Fayl ham o'chadi.")) void act(s, () => api(`/stories/${s.id}`, { method: 'DELETE' })) }}>
                    O'chirish
                  </button>
                </div>
              </div>
            </article>
          )
        })}
      </div>}

      <Dialog wide open={adding} title="Yangi istoriya" onClose={() => setAdding(false)}>
        {adding && <StoryForm packages={packages.data ?? []} onSaved={async () => { setAdding(false); await reload() }} />}
      </Dialog>
    </section>
  )
}

function StoryForm({ packages, onSaved }: { packages: Package[]; onSaved: () => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [caption, setCaption] = useState('')
  const [packageId, setPackageId] = useState('')
  const [hours, setHours] = useState(24)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [edit, setEdit] = useState<StoryEdit>(DEFAULT_EDIT)
  const isVideo = file?.type.startsWith('video/') ?? false

  useEffect(() => {
    if (!file) return
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function pick(f: File | undefined) {
    setError(null)
    if (!f) return
    const video = f.type.startsWith('video/')
    if (!ACCEPT.split(',').includes(f.type)) return setError('Faqat rasm (JPG, PNG, WEBP) yoki video (MP4, MOV, WEBM)')
    const limit = video ? VIDEO_MB : IMAGE_MB
    if (f.size > limit * 1024 * 1024) return setError(`${video ? 'Video' : 'Rasm'} ${limit} MB dan katta`)
    setEdit(DEFAULT_EDIT)
    setFile(f)
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!file) return setError('Rasm yoki video tanlang')
    const fd = new FormData()
    fd.append('file', file)
    if (caption.trim()) fd.append('caption', caption.trim())
    if (packageId) fd.append('package_id', packageId)
    fd.append('expires_hours', String(hours))
    fd.append('fit', edit.fit)
    fd.append('zoom', edit.zoom.toFixed(3))
    fd.append('focus_x', edit.focus_x.toFixed(4))
    fd.append('focus_y', edit.focus_y.toFixed(4))
    if (isVideo) {
      fd.append('trim_start', edit.trim_start.toFixed(2))
      if (edit.trim_end !== null) fd.append('trim_end', edit.trim_end.toFixed(2))
      fd.append('mute', String(edit.mute))
    }
    setError(null)
    setProgress(0)
    try {
      await uploadWithProgress<Story>('/stories', fd, setProgress)
      onSaved()
    } catch (err) {
      setError(errText(err))
      setProgress(null)
    }
  }

  const busy = progress !== null

  return (
    <form className="form" onSubmit={submit}>
      {file && preview ? (
        <>
          <StoryEditor url={preview} isVideo={isVideo} edit={edit} onChange={setEdit} disabled={busy} />
          <div className="story-pick-info">
            <span className="muted small">
              <strong>{file.name}</strong> · {(file.size / 1024 / 1024).toFixed(1)} MB · {isVideo ? 'video' : 'rasm'}{' '}
              <button type="button" className="link-btn small" disabled={busy} onClick={() => input.current?.click()}>Boshqasini tanlash</button>
            </span>
          </div>
        </>
      ) : (
        <div className="story-pick">
          <button type="button" className="photo-add story-add" onClick={() => input.current?.click()}>
            <span aria-hidden>＋</span>
            Rasm yoki video tanlash
          </button>
          <p className="muted small">
            Istalgan o'lchamdagi rasm yoki videoni tanlang — keyingi qadamda uni telefon ekraniga (9:16) moslaysiz,
            videoning keragini kesib olasiz. Rasm {IMAGE_MB} MB gacha, video {VIDEO_MB} MB gacha.
            Video serverda MP4 ga o'tkaziladi va siqiladi — barcha telefonlarda ochiladi.
          </p>
        </div>
      )}
      <input ref={input} type="file" accept={ACCEPT} hidden onChange={(e) => { pick(e.target.files?.[0]); e.target.value = '' }} />

      <label className="field"><span>Matn (ixtiyoriy)</span>
        <textarea className="input" rows={2} maxLength={300} value={caption} onChange={(e) => setCaption(e.target.value)}
          placeholder="Masalan: Yanvar guruhiga oxirgi 5 joy qoldi!" />
      </label>

      <label className="field"><span>"Paketni ko'rish" tugmasi (ixtiyoriy)</span>
        <select className="input" value={packageId} onChange={(e) => setPackageId(e.target.value)}>
          <option value="">Tugmasiz</option>
          {packages.filter((p) => p.is_active).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>

      <fieldset className="plain">
        <legend className="small muted">Qancha vaqt ko'rinsin</legend>
        <div className="segmented" role="radiogroup" aria-label="Muddati">
          {EXPIRY.map((o) => (
            <button key={o.hours} type="button" role="radio" aria-checked={hours === o.hours} aria-selected={hours === o.hours}
              onClick={() => setHours(o.hours)}>
              {o.label}
            </button>
          ))}
        </div>
      </fieldset>

      <ErrorText error={error} />
      {busy && (
        <div className="upload-progress" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
          <div className="upload-track"><div style={{ width: `${progress}%` }} /></div>
          <span className="small muted">{progress! < 100 ? `Yuklanmoqda… ${progress}%` : isVideo ? 'Video tayyorlanmoqda (9:16, MP4)… bu 1 daqiqagacha cho\'zilishi mumkin' : 'Saqlanmoqda…'}</span>
        </div>
      )}
      <button className="btn btn-primary" disabled={busy || !file}>{busy ? 'Yuklanmoqda…' : 'Joylash'}</button>
    </form>
  )
}


/** Izohlar yoki like'lar ro'yxati (alohida tablarda). Istoriya bo'yicha saralash mumkin. */
function Reactions({ kind, stories, storyId, onStory, onChanged }: {
  kind: 'comments' | 'likes'
  stories: Story[]
  storyId: string
  onStory: (id: string) => void
  onChanged: () => void
}) {
  const { data, error, reload } = useApi<StoryReaction[]>(`/stories/${kind}${storyId ? `?story_id=${storyId}` : ''}`)
  const [busy, setBusy] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const isComments = kind === 'comments'
  const label = (s: Story) => `#${s.id} · ${s.media_type === 'video' ? 'Video' : 'Rasm'}${s.caption ? ` — ${s.caption.slice(0, 40)}` : ''}`

  async function remove(c: StoryReaction) {
    if (!confirm("Izoh o'chirilsinmi?")) return
    setBusy(c.id)
    setActionError(null)
    try {
      await api(`/stories/comments/${c.id}`, { method: 'DELETE' })
      await reload()
      onChanged()
    } catch (e) {
      setActionError(errText(e))
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="card story-reactions">
      <div className="story-reactions-head">
        <select className="input select-inline" value={storyId} onChange={(e) => onStory(e.target.value)} aria-label="Istoriya">
          <option value="">Barcha istoriyalar</option>
          {stories.map((s) => <option key={s.id} value={s.id}>{label(s)}</option>)}
        </select>
        <span className="muted small">
          {isComments ? 'Izohlar faqat sizga ko\'rinadi, boshqa mijozlarga emas.' : "Like bosgan mijozlar (eng yangisi tepada)."}
        </span>
      </div>
      {error && <p className="form-error">{error}</p>}
      <ErrorText error={actionError} />
      {data?.length === 0 && <p className="muted">{isComments ? "Hali izoh yo'q." : "Hali like yo'q."}</p>}

      <ul className="reaction-list">
        {data?.map((r) => (
          <li key={r.id} className="reaction">
            <button type="button" className="reaction-thumb" onClick={() => onStory(String(r.story_id))} title="Shu istoriya bo'yicha saralash">
              {r.story_media_type === 'video'
                ? <video src={storyUrl(r.story_file)} muted preload="metadata" />
                : <img src={storyUrl(r.story_file)} alt="" loading="lazy" />}
            </button>
            <div className="reaction-body">
              <div className="reaction-who">
                <strong>{r.author_name}</strong>
                {r.username && <a href={`https://t.me/${r.username}`} target="_blank" rel="noreferrer" className="small">@{r.username}</a>}
                {r.client_id
                  ? <Link to={`/clients/${r.client_id}`} className="small">Mijoz: {r.client_name}{r.client_phone ? ` · ${r.client_phone}` : ''}</Link>
                  : <span className="muted small">ro'yxatdan o'tmagan</span>}
              </div>
              {isComments ? <p className="reaction-text">{r.text}</p> : <p className="reaction-text muted small"><HeartIcon /> like bosdi</p>}
              <span className="muted small">{dateTime(r.created_at)} · istoriya #{r.story_id}</span>
            </div>
            {isComments && (
              <button className="btn btn-danger-ghost btn-sm" disabled={busy === r.id} onClick={() => remove(r)}>O'chirish</button>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

function HeartIcon() {
  return (
    <svg className="react-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden>
      <path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />
    </svg>
  )
}

function CommentIcon() {
  return (
    <svg className="react-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden>
      <path d="M4 5h16v11H9l-5 4z" />
    </svg>
  )
}
