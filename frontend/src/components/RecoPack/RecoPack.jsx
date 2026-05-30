import React, { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { API_BASE } from '../../api'
import {
  fetchRecoPack,
  trackRecoEvent,
  getSessionId,
  recordProductView,
  getViewedCount,
} from '../../services/recoPackApi'
import { FASHIONAI_MORPHO_DONE_KEY, FASHIONAI_MORPHO_BT_KEY } from '../../services/morphoApi'

const SILHOUETTE_LABEL = {
  hourglass:          'Hourglass silhouette',
  pear:               'Pear silhouette',
  apple:              'Apple silhouette',
  rectangle:          'Rectangle silhouette',
  inverted_triangle:  'Inverted triangle silhouette',
}

const NEEDED_VIEWS = 2

export { recordProductView }

/* ── shared styles ─────────────────────────────────────────────────────── */
const S = {
  root: {
    fontFamily: "'Georgia', 'Times New Roman', serif",
    background: '#faf8f5',
    borderRadius: 12,
    padding: '36px 40px 44px',
    marginTop: 48,
  },
  kicker: {
    fontSize: 11,
    fontWeight: 700,
    letterSpacing: 2,
    textTransform: 'uppercase',
    color: '#b5694a',
    marginBottom: 10,
    fontFamily: "'Helvetica Neue', sans-serif",
  },
  heading: {
    fontSize: 36,
    fontWeight: 400,
    margin: '0 0 10px',
    color: '#1a1410',
    lineHeight: 1.1,
  },
  subtitle: {
    fontSize: 14,
    color: '#5a4e44',
    margin: '0 0 0',
    lineHeight: 1.6,
    maxWidth: 520,
    fontFamily: "'Helvetica Neue', Arial, sans-serif",
  },
  totalLabel: {
    fontSize: 10,
    letterSpacing: 2,
    textTransform: 'uppercase',
    color: '#888',
    fontFamily: "'Helvetica Neue', sans-serif",
    textAlign: 'right',
  },
  totalValue: {
    fontSize: 32,
    fontWeight: 400,
    color: '#1a1410',
    textAlign: 'right',
    margin: 0,
    lineHeight: 1.15,
  },
  divider: {
    border: 'none',
    borderTop: '1px solid #e0d9d0',
    margin: '24px 0',
  },
  chipsRow: {
    display: 'flex',
    flexWrap: 'wrap',
    gap: 8,
    marginBottom: 28,
  },
  chip: {
    display: 'inline-block',
    border: '1px solid #ccc',
    borderRadius: 20,
    padding: '5px 14px',
    fontSize: 11,
    fontWeight: 600,
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: '#3a3028',
    background: 'transparent',
    fontFamily: "'Helvetica Neue', sans-serif",
  },
  grid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
    gap: 24,
  },
  card: {
    background: 'transparent',
    textDecoration: 'none',
    color: 'inherit',
    display: 'flex',
    flexDirection: 'column',
  },
  imgWrap: {
    position: 'relative',
    width: '100%',
    paddingBottom: '120%',
    overflow: 'hidden',
    background: '#ede8e0',
  },
  img: {
    position: 'absolute',
    inset: 0,
    width: '100%',
    height: '100%',
    objectFit: 'cover',
  },
  slotBadge: {
    position: 'absolute',
    top: 12,
    left: 12,
    background: '#fff',
    fontSize: 10,
    fontWeight: 700,
    letterSpacing: 1.5,
    textTransform: 'uppercase',
    padding: '4px 10px',
    fontFamily: "'Helvetica Neue', sans-serif",
    color: '#1a1410',
  },
  productName: {
    fontSize: 16,
    fontWeight: 400,
    margin: '14px 0 4px',
    color: '#1a1410',
    lineHeight: 1.3,
  },
  price: {
    fontSize: 13,
    color: '#1a1410',
    margin: '0 0 6px',
    fontFamily: "'Helvetica Neue', sans-serif",
  },
  reasonTags: {
    fontSize: 11,
    color: '#9e8e80',
    fontFamily: "'Helvetica Neue', sans-serif",
    lineHeight: 1.5,
  },
}

function GateBox({ kicker: k = 'AI Stylist', title: t = 'Complete the Look', children }) {
  return (
    <div style={{ ...S.root }}>
      <div style={{ ...S.kicker, color: '#b5694a' }}>{k}</div>
      <h2 style={S.heading}>{t}</h2>
      <div style={{ marginTop: 16 }}>{children}</div>
    </div>
  )
}

export default function RecoPack({
  currentProductId,
  budget             = null,
  template           = null,
  requireMorphoFirst = false,
  title              = 'Complete the Look',
  subtitle           = null,
  kicker             = 'AI Stylist',
  homepageLayout     = false,
}) {
  const sessionId    = useMemo(() => getSessionId(), [])
  const [morphoDone, setMorphoDone]   = useState(() => !!localStorage.getItem(FASHIONAI_MORPHO_DONE_KEY))
  const [skippedGate, setSkippedGate] = useState(false)
  const [viewedCount, setViewedCount] = useState(() => getViewedCount())
  const [st, setSt] = useState({ loading: false, error: '', pack: null })
  const alive = useRef(true)

  useEffect(() => {
    const onComplete = () => setMorphoDone(true)
    const onReset    = () => { setMorphoDone(false); setSkippedGate(false); setSt({ loading: false, error: '', pack: null }) }
    window.addEventListener('fashionai-morpho-complete', onComplete)
    window.addEventListener('fashionai-morpho-reset',    onReset)
    return () => {
      window.removeEventListener('fashionai-morpho-complete', onComplete)
      window.removeEventListener('fashionai-morpho-reset',    onReset)
    }
  }, [])

  useEffect(() => {
    if (currentProductId) { recordProductView(currentProductId); setViewedCount(getViewedCount()) }
    else setViewedCount(getViewedCount())
  }, [currentProductId])

  const gateOpen      = !requireMorphoFirst || morphoDone || skippedGate
  const homepageMode  = !currentProductId
  const homepageReady = !homepageMode || viewedCount >= NEEDED_VIEWS

  useEffect(() => {
    alive.current = true
    if (!gateOpen || !homepageReady) return
    async function load() {
      setSt({ loading: true, error: '', pack: null })
      try {
        if (currentProductId) {
          try { await trackRecoEvent({ sessionId, productId: currentProductId, eventType: 'view' }) } catch (_) {}
        }
        const pack = await fetchRecoPack({ sessionId, seedProductId: currentProductId || null, budget, template })
        if (alive.current) setSt({ loading: false, error: '', pack })
      } catch (e) {
        if (alive.current) setSt({ loading: false, error: e.message, pack: null })
      }
    }
    load()
    return () => { alive.current = false }
  }, [sessionId, currentProductId, budget, template, gateOpen, homepageReady])

  /* ── gates ──────────────────────────────────────────────────────────── */
  if (homepageMode && !homepageReady) {
    const rem = NEEDED_VIEWS - viewedCount
    return (
      <GateBox kicker={kicker} title={title}>
        <p style={{ fontSize: 14, color: '#5a4e44', fontFamily: 'sans-serif' }}>
          Browse <strong>{rem} more product{rem !== 1 ? 's' : ''}</strong> to unlock your personalised style pack.
        </p>
      </GateBox>
    )
  }

  if (requireMorphoFirst && !morphoDone && !skippedGate) {
    return (
      <GateBox kicker={kicker} title={title}>
        <p style={{ fontSize: 14, color: '#5a4e44', fontFamily: 'sans-serif', marginBottom: 12 }}>
          Complete the morphology guide above to unlock your AI-styled outfit pack matched to your silhouette.
        </p>
        <button
          onClick={() => setSkippedGate(true)}
          style={{ fontSize: 12, color: '#9e8e80', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline', padding: 0, fontFamily: 'sans-serif' }}
        >
          Skip — show generic recommendations
        </button>
      </GateBox>
    )
  }

  if (st.loading) {
    return (
      <GateBox kicker={kicker} title={title}>
        <p style={{ fontSize: 13, color: '#9e8e80', fontFamily: 'sans-serif' }}>Building your style pack…</p>
      </GateBox>
    )
  }

  if (st.error) {
    return (
      <GateBox kicker={kicker} title={title}>
        <p style={{ fontSize: 13, color: '#b00020', fontFamily: 'sans-serif' }}>Could not load pack: {st.error}</p>
      </GateBox>
    )
  }

  if (!st.pack || !st.pack.items?.length) return null

  const { pack } = st
  const bodyType       = pack.body_type || localStorage.getItem(FASHIONAI_MORPHO_BT_KEY)
  const missingSlots   = pack.missing_slots || []
  const occasionLabels = pack.seed_occasion_labels || []
  const formality      = typeof pack.seed_formality === 'number' ? pack.seed_formality : null
  const pdpSubtitle    = "Pieces our AI stylist hand-picked to complete this look — matched on visual coherence, occasion, color harmony and your morphology (after Step 1)."
  const homeSubtitle   = "A complete look from your browsing — add your shape on any product page (Step 1 · Fit guide) to rank packs for your silhouette."
  const displaySubtitle = subtitle || (homepageLayout ? homeSubtitle : pdpSubtitle)

  /* ── chips data ─────────────────────────────────────────────────────── */
  const chips = []
  if (pack.has_style_signal) chips.push('Personalised')
  if (bodyType)              chips.push(`For your ${SILHOUETTE_LABEL[bodyType] || bodyType.replace('_', ' ')}`)
  occasionLabels.forEach(l => chips.push(l))
  if (formality !== null)    chips.push(`Formality index ${Math.round(formality * 100)}%`)

  /* ── layout variants ────────────────────────────────────────────────── */
  const rootStyle  = homepageLayout
    ? { fontFamily: "'Georgia', 'Times New Roman', serif", padding: '48px 0 0', marginTop: 0 }
    : S.root
  const gridStyle  = homepageLayout
    ? { display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 20, marginTop: 0 }
    : S.grid
  const imgStyle   = homepageLayout
    ? { ...S.imgWrap, paddingBottom: '130%' }
    : S.imgWrap

  return (
    <div style={rootStyle}>
      {/* Header row */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div style={{ flex: 1 }}>
          <div style={{ ...S.kicker, color: '#b5694a' }}>{kicker}</div>
          <h2 style={{ ...S.heading, fontSize: homepageLayout ? 42 : 36 }}>{title}</h2>
          <p style={{ ...S.subtitle, maxWidth: homepageLayout ? 480 : 520 }}>{displaySubtitle}</p>
        </div>
        <div style={{ marginLeft: 32, flexShrink: 0, paddingTop: 4 }}>
          <div style={S.totalLabel}>Total</div>
          <p style={{ ...S.totalValue, fontSize: homepageLayout ? 36 : 32 }}>€{Number(pack.total_price).toFixed(2)}</p>
        </div>
      </div>

      <hr style={S.divider} />

      {/* Chips */}
      {chips.length > 0 && (
        <div style={S.chipsRow}>
          {chips.map(c => <span key={c} style={S.chip}>{c}</span>)}
        </div>
      )}

      {/* Missing slots */}
      {missingSlots.length > 0 && (
        <div style={{ fontSize: 12, color: '#92400e', background: '#fffbeb', border: '1px solid #fde68a', borderRadius: 8, padding: '8px 14px', marginBottom: 20, fontFamily: 'sans-serif' }}>
          ⚠ No products found for: <strong>{missingSlots.join(', ')}</strong>
        </div>
      )}

      {/* Grid */}
      <div style={gridStyle}>
        {pack.items.map(item => {
          const p    = item.product
          const tags = item.reason_tags || []
          return (
            <Link key={`${item.slot}-${p.id}`} to={`/overfitted/product/${p.id}`} style={S.card}>
              {/* Image */}
              <div style={imgStyle}>
                <img
                  src={p.image_urls?.[0] ? `${API_BASE}${p.image_urls[0]}` : ''}
                  alt={p.name}
                  style={S.img}
                  onError={e => { e.target.style.display = 'none' }}
                />
                <span style={S.slotBadge}>{item.slot}</span>
              </div>

              {/* Info */}
              <p style={S.productName}>{p.name}</p>
              <p style={S.price}>€{Number(p.price).toFixed(2)}</p>
              {tags.length > 0
                ? <p style={S.reasonTags}>{tags.join('  ')}</p>
                : item.reason
                  ? <p style={S.reasonTags}>{item.reason.split('·').map(r => r.trim()).filter(Boolean).slice(0, 3).join('  ')}</p>
                  : null
              }
            </Link>
          )
        })}
      </div>
    </div>
  )
}
