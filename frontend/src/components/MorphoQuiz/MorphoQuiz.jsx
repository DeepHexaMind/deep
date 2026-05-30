import React, { useState, useRef, useMemo } from 'react'
import {
  analyzePhoto, analyzeQuiz, fetchMorphoPack,
  getSessionId,
  FASHIONAI_MORPHO_DONE_KEY,
  FASHIONAI_MORPHO_BT_KEY,
} from '../../services/morphoApi'

/* ── tokens ──────────────────────────────────────────────────────────────── */
const T = {
  teal:      '#0d9488',
  tealLight: '#f0fdfa',
  tealBorder:'#99f6e4',
  ink:       '#1a1410',
  dark:      '#18171a',
  muted:     '#78716c',
  warm:      '#faf8f5',
  border:    '#e5e2db',
  white:     '#ffffff',
  red:       '#b91c1c',
  redBg:     '#fff5f5',
  redBorder: '#fca5a5',
  amber:     '#b45309',
  amberBg:   '#fffbeb',
  amberBorder:'#fde68a',
}

/* ── body type info (fallback when loaded from localStorage) ─────────────── */
const BT_INFO = {
  hourglass:         { icon: '⌛', label: 'Hourglass',          description: 'Balanced shoulders and hips with a well-defined waist.', fits: ['fitted','wrap','belted','bodycon','a-line'] },
  pear:              { icon: '🍐', label: 'Pear',               description: 'Hips wider than shoulders with a defined waist.',         fits: ['a-line','bootcut','empire','off-shoulder'] },
  apple:             { icon: '🍎', label: 'Apple',              description: 'Fuller midsection with slimmer legs.',                    fits: ['empire','wrap','v-neck','flowy'] },
  rectangle:         { icon: '▭',  label: 'Rectangle',          description: 'Shoulders and hips roughly the same width.',              fits: ['peplum','ruffles','belted','layered'] },
  inverted_triangle: { icon: '▽',  label: 'Inverted triangle',  description: 'Broader shoulders tapering to narrower hips.',            fits: ['wide-leg','a-line','flared','low-rise'] },
}

const ALL_TYPES = Object.entries(BT_INFO).map(([key, v]) => ({ key, ...v }))

/* ── gate helpers ────────────────────────────────────────────────────────── */
function unlockProductRecoGate(bodyType) {
  localStorage.setItem(FASHIONAI_MORPHO_DONE_KEY, '1')
  if (bodyType) localStorage.setItem(FASHIONAI_MORPHO_BT_KEY, bodyType)
  window.dispatchEvent(new CustomEvent('fashionai-morpho-complete', { detail: { bodyType } }))
}

function clearProductRecoGate() {
  localStorage.removeItem(FASHIONAI_MORPHO_DONE_KEY)
  localStorage.removeItem(FASHIONAI_MORPHO_BT_KEY)
  window.dispatchEvent(new CustomEvent('fashionai-morpho-reset'))
}

/* ── reusable button ─────────────────────────────────────────────────────── */
function Btn({ active = true, small = false, style: extra = {}, ...rest }) {
  return (
    <button style={{
      background:   active ? T.teal  : T.white,
      color:        active ? T.white : T.teal,
      border:       `2px solid ${T.teal}`,
      borderRadius: small ? 8 : 10,
      padding:      small ? '6px 16px' : '13px 28px',
      fontSize:     small ? 12 : 14,
      fontWeight:   700,
      cursor:       'pointer',
      lineHeight:   1.4,
      fontFamily:   'inherit',
      ...extra,
    }} {...rest} />
  )
}

/* ── method picker ───────────────────────────────────────────────────────── */
function MethodPicker({ onPick }) {
  return (
    <div>
      <p style={{ fontSize: 13, color: T.ink, marginBottom: 16 }}>Pick one path — both take under a minute.</p>
      <div style={{ display: 'flex', gap: 14 }}>
        <button onClick={() => onPick('photo')} style={{ flex: 1, padding: '20px 22px', background: T.white, color: T.ink, border: `1px solid ${T.border}`, borderRadius: 10, cursor: 'pointer', textAlign: 'left' }}>
          <div style={{ fontSize: 10, fontWeight: 700, letterSpacing: 1.5, textTransform: 'uppercase', color: T.muted, marginBottom: 8 }}>Option A</div>
          <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 8 }}>Photo</div>
          <div style={{ fontSize: 13, color: T.muted, lineHeight: 1.5 }}>Full-body frame. Pose landmarks only — image not stored.</div>
        </button>
        <button onClick={() => onPick('quiz')} style={{ flex: 1, padding: '20px 22px', background: T.white, color: T.ink, border: `1px solid ${T.border}`, borderRadius: 10, cursor: 'pointer', textAlign: 'left' }}>
        <div style={{ fontSize: 22, marginBottom: 6 }}>📝</div>
          <div style={{ fontSize: 10, fontWeight: 700, letterSpacing: 1.5, textTransform: 'uppercase', color: T.muted, marginBottom: 8 }}>Option B</div>
          <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 8 }}>Quick quiz</div>
          <div style={{ fontSize: 13, color: T.muted, lineHeight: 1.5 }}>Three choices: narrow / medium / wide for shoulders, waist and hips.</div>
        </button>
      </div>
    </div>
  )
}

/* ── photo upload ────────────────────────────────────────────────────────── */
function PhotoUpload({ onResult, onBack, onSwitchToQuiz, sessionId }) {
  const [preview, setPreview] = useState(null)
  const [b64,     setB64]     = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState(null)
  const mounted = useRef(true)
  const inputRef = useRef()
  React.useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])

  const handleFile = e => {
    const file = e.target.files[0]; if (!file) return
    const reader = new FileReader()
    reader.onload = ev => { setPreview(ev.target.result); setB64(ev.target.result); setError(null) }
    reader.readAsDataURL(file)
  }

  const handleAnalyze = async () => {
    if (!b64) return
    setLoading(true); setError(null)
    try { if (mounted.current) onResult(await analyzePhoto(b64, sessionId)) }
    catch (err) { if (mounted.current) setError(err.message || 'Analysis failed. Try a front-facing full-body photo.') }
    finally { if (mounted.current) setLoading(false) }
  }

  return (
    <div>
      <p style={{ fontSize: 12, color: T.muted, marginBottom: 12 }}>Front-facing, full-body photo works best. Your photo is never stored.</p>
      <div onClick={() => inputRef.current.click()} style={{ border: `2px dashed ${T.tealBorder}`, borderRadius: 10, minHeight: 160, display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', marginBottom: 12, overflow: 'hidden', background: T.tealLight }}>
        {preview
          ? <img src={preview} alt="preview" style={{ maxHeight: 200, maxWidth: '100%', objectFit: 'contain' }} />
          : <span style={{ color: T.muted, fontSize: 13 }}>Click to choose a photo</span>}
      </div>
      <input ref={inputRef} type="file" accept="image/*" style={{ display: 'none' }} onChange={handleFile} />
      {error && (
        <div style={{ background: T.redBg, border: `1px solid ${T.redBorder}`, borderRadius: 8, padding: '10px 14px', marginBottom: 10, fontSize: 12, color: T.red }}>
          ⚠ {error}
        </div>
      )}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <Btn active={false} small onClick={onBack}>← Back</Btn>
        <Btn active={!!b64 && !loading} onClick={handleAnalyze} disabled={!b64 || loading} style={{ opacity: (!b64 || loading) ? .5 : 1 }}>
          {loading ? 'Analyzing…' : 'Analyze →'}
        </Btn>
        {error && <Btn active={false} small onClick={onSwitchToQuiz} style={{ borderColor: '#aaa', color: '#555' }}>Use Quiz instead →</Btn>}
      </div>
    </div>
  )
}

/* ── quiz form ───────────────────────────────────────────────────────────── */
function QuizForm({ onResult, onBack, sessionId }) {
  const [ans, setAns]   = useState({ shoulder: '', waist: '', hips: '' })
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState(null)
  const ready = ans.shoulder && ans.waist && ans.hips
  const set = k => v => setAns(a => ({ ...a, [k]: v }))

  const handleSubmit = async () => {
    setLoading(true); setError(null)
    try { onResult(await analyzeQuiz(ans.shoulder, ans.waist, ans.hips, sessionId)) }
    catch (err) { setError(err.message || 'Quiz failed. Please try again.') }
    finally { setLoading(false) }
  }

  function Q({ label, k, emoji }) {
    return (
      <div style={{ marginBottom: 14 }}>
        <p style={{ fontWeight: 600, fontSize: 13, marginBottom: 6 }}>{emoji} {label}</p>
        <div style={{ display: 'flex', gap: 6 }}>
          {['narrow', 'medium', 'wide'].map(opt => (
            <button key={opt} onClick={() => set(k)(opt)} style={{ flex: 1, padding: '8px 0', fontWeight: 600, fontSize: 12, textTransform: 'capitalize', borderRadius: 8, cursor: 'pointer', border: `2px solid ${ans[k] === opt ? T.teal : T.border}`, background: ans[k] === opt ? T.teal : T.white, color: ans[k] === opt ? T.white : T.ink }}>
              {opt}
            </button>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div>
      <p style={{ fontSize: 12, color: T.muted, marginBottom: 16 }}>Describe your body shape relative to your overall frame.</p>
      <Q label="Shoulders" k="shoulder" emoji="🤷" />
      <Q label="Waist"     k="waist"    emoji="⌛" />
      <Q label="Hips"      k="hips"     emoji="🍑" />
      {error && <p style={{ color: T.red, fontSize: 12, marginBottom: 8 }}>{error}</p>}
      <div style={{ display: 'flex', gap: 8 }}>
        <Btn active={false} small onClick={onBack}>← Back</Btn>
        <Btn active={ready && !loading} onClick={handleSubmit} disabled={!ready || loading} style={{ opacity: (!ready || loading) ? .5 : 1 }}>
          {loading ? 'Analyzing…' : 'Find My Style →'}
        </Btn>
      </div>
    </div>
  )
}

/* ── body type result card ───────────────────────────────────────────────── */
function BodyTypeCard({ result, override, onOverride, onRecommend, onSkip, loadingPack }) {
  const activeKey  = override || result.body_type
  const activeInfo = BT_INFO[activeKey] || BT_INFO.hourglass
  const detectedInfo = BT_INFO[result.body_type] || BT_INFO.hourglass
  const fits       = (override ? BT_INFO[override]?.fits : null) || result.recommended_fits || detectedInfo.fits || []
  const ratios     = result.ratios || null

  return (
    <div>
      {/* Dark hero */}
      <div style={{ background: T.dark, color: T.white, borderRadius: 14, padding: '22px 26px', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 20 }}>
        <span style={{ fontSize: 52, lineHeight: 1, flexShrink: 0 }}>{activeInfo.icon}</span>
        <div>
          <div style={{ fontSize: 10, color: '#a09898', textTransform: 'uppercase', letterSpacing: 2, marginBottom: 4, fontWeight: 600 }}>
            Your body type
          </div>
          <div style={{ fontSize: 28, fontWeight: 700, fontFamily: "'Georgia', serif", textTransform: 'capitalize', marginBottom: 4, lineHeight: 1.1 }}>
            {activeInfo.label}
          </div>
          <div style={{ fontSize: 13, color: '#c5bebe', lineHeight: 1.5 }}>
            {override ? activeInfo.description : result.description || activeInfo.description}
          </div>
        </div>
      </div>

      {/* Override chips */}
      <div style={{ background: T.white, border: `1px solid ${T.border}`, borderRadius: 12, padding: '14px 16px', marginBottom: 16 }}>
        <p style={{ fontSize: 12, color: T.muted, marginBottom: 10 }}>Not quite right? Pick yours:</p>
        <div style={{ display: 'flex', gap: 7, flexWrap: 'wrap' }}>
          {ALL_TYPES.map(t => {
            const active = t.key === activeKey
            return (
              <button
                key={t.key}
                onClick={() => onOverride(t.key === result.body_type && !override ? null : active ? null : t.key)}
                style={{
                  background:   active ? T.teal : T.white,
                  color:        active ? T.white : T.ink,
                  border:       `1.5px solid ${active ? T.teal : T.border}`,
                  borderRadius: 20,
                  padding:      '5px 14px',
                  fontSize:     12,
                  cursor:       'pointer',
                  fontWeight:   active ? 700 : 400,
                  display:      'flex',
                  alignItems:   'center',
                  gap:          5,
                }}
              >
                <span>{t.icon}</span> {t.label}
              </button>
            )
          })}
        </div>
      </div>

      {/* Best fits */}
      {fits.length > 0 && (
        <div style={{ marginBottom: 16 }}>
          <p style={{ fontSize: 12, color: T.muted, marginBottom: 8 }}>Best fits for you:</p>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {fits.map(f => (
              <span key={f} style={{ border: `1px solid ${T.border}`, borderRadius: 20, padding: '4px 12px', fontSize: 12, color: T.ink, background: T.white }}>
                {f}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Detected measurements */}
      {ratios && (
        <div style={{ background: '#f5f4f1', border: `1px solid ${T.border}`, borderRadius: 10, padding: '10px 14px', marginBottom: 14, fontSize: 12, color: T.muted }}>
          <div style={{ fontWeight: 600, color: T.ink, marginBottom: 4 }}>📄 Detected measurements</div>
          <span style={{ marginRight: 16 }}>Shoulder/Hip: <strong>{Number(ratios.shoulder_hip || 0).toFixed(2)}</strong></span>
          <span style={{ marginRight: 16 }}>Waist/Hip: <strong>{Number(ratios.waist_hip || 0).toFixed(2)}</strong></span>
          {ratios.torso_leg != null && <span style={{ marginRight: 16 }}>Torso/Leg: <strong>{Number(ratios.torso_leg).toFixed(2)}</strong></span>}
          {result.confidence != null && <span>Confidence: <strong>{Math.round(result.confidence * 100)}%</strong></span>}
        </div>
      )}
      {!ratios && result.confidence != null && (
        <div style={{ background: '#f5f4f1', border: `1px solid ${T.border}`, borderRadius: 10, padding: '10px 14px', marginBottom: 14, fontSize: 12, color: T.muted }}>
          Confidence: <strong>{Math.round(result.confidence * 100)}%</strong>
        </div>
      )}

      {/* Disclaimer */}
      {result.estimate_disclaimer && (
        <div style={{ background: T.amberBg, border: `1px solid ${T.amberBorder}`, borderRadius: 10, padding: '12px 16px', marginBottom: 20, fontSize: 12, color: '#92400e', lineHeight: 1.6 }}>
          <div style={{ fontWeight: 700, color: T.amber, marginBottom: 4 }}>How to read this</div>
          {result.estimate_disclaimer}
        </div>
      )}

      {/* CTAs */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'flex-start' }}>
        <Btn active onClick={() => onRecommend(activeKey)} disabled={loadingPack} style={{ opacity: loadingPack ? .6 : 1, fontSize: 15 }}>
          {loadingPack ? 'Loading pack…' : 'See my personalised outfit pack →'}
        </Btn>
        <button
          onClick={() => onSkip(activeKey)}
          style={{ fontSize: 13, color: T.teal, background: 'none', border: 'none', cursor: 'pointer', padding: 0, textDecoration: 'none', borderBottom: `1px solid ${T.tealBorder}` }}
        >
          Skip outfit pack — unlock and refresh Complete the Look for this product
        </button>
      </div>
    </div>
  )
}

/* ── outfit pack (morpho-specific, inline) ───────────────────────────────── */
const API_BASE_URL = process.env.REACT_APP_API_BASE || 'http://127.0.0.1:8000'

function FitBadge({ score }) {
  const { label, bg } =
    score >= 0.75 ? { label: 'Perfect fit', bg: '#16a34a' } :
    score >= 0.55 ? { label: 'Great fit',   bg: '#2563eb' } :
    score >= 0.38 ? { label: 'Good match',  bg: '#d97706' } :
                   { label: 'Available',   bg: '#6b7280' }
  return <span style={{ background: bg, color: '#fff', borderRadius: 20, padding: '3px 9px', fontSize: 10, fontWeight: 700 }}>{label}</span>
}

function OutfitPack({ pack, onReset }) {
  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <span style={{ fontSize: 15, fontWeight: 700 }}>
          Outfit for <span style={{ color: T.teal, textTransform: 'capitalize' }}>{(pack.body_type || '').replace('_', ' ')}</span>
          <span style={{ fontSize: 12, color: T.muted, fontWeight: 400, marginLeft: 10 }}>€{Number(pack.total_price).toFixed(2)} total</span>
        </span>
        <Btn active={false} small onClick={onReset}>Start over</Btn>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {pack.items.length === 0 && <p style={{ color: T.muted, fontSize: 13 }}>No products found. Publish products in tops, bottoms, shoes, bags.</p>}
        {pack.items.map((item, i) => {
          const img = item.product.image_urls?.[0] ? `${API_BASE_URL}${item.product.image_urls[0]}` : null
          return (
            <div key={i} style={{ background: T.white, border: `1px solid ${T.border}`, borderRadius: 10, padding: 12, display: 'flex', gap: 12, alignItems: 'center' }}>
              {img && <img src={img} alt={item.product.name} style={{ width: 60, height: 60, objectFit: 'cover', borderRadius: 8, flexShrink: 0 }} onError={e => { e.target.style.display = 'none' }} />}
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 600, fontSize: 13 }}>{item.product.name}</div>
                <div style={{ fontSize: 11, color: T.muted, textTransform: 'capitalize' }}>{item.slot} · €{Number(item.product.price).toFixed(2)}</div>
              </div>
              <FitBadge score={item.score} />
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* ── main component ──────────────────────────────────────────────────────── */
export default function MorphoQuiz() {
  const sessionId   = useMemo(() => getSessionId(), [])
  const storedBt    = localStorage.getItem(FASHIONAI_MORPHO_BT_KEY)
  const alreadyDone = !!localStorage.getItem(FASHIONAI_MORPHO_DONE_KEY)

  // If silhouette already saved, open straight to the result card
  const [step, setStep] = useState(() => alreadyDone && storedBt ? 'bodytype' : 'method')
  const [bodyResult, setBodyResult] = useState(() => {
    if (alreadyDone && storedBt) {
      const info = BT_INFO[storedBt] || {}
      return { body_type: storedBt, confidence: null, description: info.description || '', recommended_fits: info.fits || [], ratios: null, source: 'saved' }
    }
    return null
  })
  const [override,  setOverride]  = useState(null)
  const [pack,      setPack]      = useState(null)
  const [loadPack,  setLoadPack]  = useState(false)
  const [packError, setPackError] = useState(null)

  const handleResult = result => { setBodyResult(result); setOverride(null); setStep('bodytype') }

  const handleSkip = activeType => { unlockProductRecoGate(activeType) }

  const handleRecommend = async activeType => {
    unlockProductRecoGate(activeType)
    setLoadPack(true); setPackError(null)
    try { const p = await fetchMorphoPack(activeType); setPack(p); setStep('pack') }
    catch { setPackError('Could not load recommendations. Is the backend running?') }
    finally { setLoadPack(false) }
  }

  const reset = () => {
    clearProductRecoGate()
    setStep('method'); setBodyResult(null); setOverride(null); setPack(null); setPackError(null)
  }

  return (
    <div style={{ fontFamily: "'Helvetica Neue', Arial, sans-serif", maxWidth: 700, margin: '0 auto', color: T.ink, background: T.warm, border: `1px solid ${T.border}`, borderRadius: 14, padding: '28px 32px' }}>

      {/* Saved silhouette banner */}
      {alreadyDone && (
        <div style={{ background: T.white, border: `1px solid ${T.border}`, borderRadius: 10, padding: '11px 16px', marginBottom: 22, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, fontSize: 13, color: T.ink }}>
          <span>Silhouette saved for this browser — <strong>Complete the Look</strong> below uses it.</span>
          <button
            onClick={reset}
            style={{ fontSize: 12, color: T.teal, background: 'none', border: `1.5px solid ${T.teal}`, borderRadius: 8, padding: '5px 14px', cursor: 'pointer', whiteSpace: 'nowrap', fontWeight: 600 }}
          >
            Change body type
          </button>
        </div>
      )}

      {/* Kicker */}
      <div style={{ fontSize: 10, fontWeight: 700, textTransform: 'uppercase', letterSpacing: 2, color: T.muted, marginBottom: 8 }}>
        Step 1 · Fit guide
      </div>

      {/* Heading */}
      <h2 style={{ fontSize: 26, fontWeight: 700, margin: '0 0 10px', color: T.ink, lineHeight: 1.2 }}>
        Find cuts that flatter your shape
      </h2>

      {/* Subtitle */}
      <p style={{ fontSize: 13, color: T.muted, margin: '0 0 22px', lineHeight: 1.65, maxWidth: 460 }}>
        We save your shape in this browser so <strong style={{ color: T.ink }}>Complete the Look</strong> can rank outfits for your silhouette — then scroll down for stylist picks.
      </p>

      {/* Step content */}
      {step === 'method'   && <MethodPicker onPick={setStep} />}
      {step === 'photo'    && <PhotoUpload  onResult={handleResult} onBack={() => setStep('method')} onSwitchToQuiz={() => setStep('quiz')} sessionId={sessionId} />}
      {step === 'quiz'     && <QuizForm     onResult={handleResult} onBack={() => setStep('method')} sessionId={sessionId} />}
      {step === 'bodytype' && bodyResult && (
        <div>
          <BodyTypeCard
            result={bodyResult}
            override={override}
            onOverride={setOverride}
            onRecommend={handleRecommend}
            onSkip={handleSkip}
            loadingPack={loadPack}
          />
          {packError && <p style={{ color: T.red, fontSize: 12, marginTop: 10 }}>{packError}</p>}
        </div>
      )}
      {step === 'pack' && pack && <OutfitPack pack={pack} onReset={reset} />}
    </div>
  )
}
