import React, { useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CCard, CCardBody, CCardHeader, CForm, CFormLabel, CFormInput,
  CFormTextarea, CFormSelect, CButton, CRow, CCol, CAlert, CSpinner, CBadge,
} from '@coreui/react'
import { API_BASE } from '../../api'

const CATEGORIES = ['tops', 'bottoms', 'dresses', 'outerwear', 'shoes', 'accessories', 'glasses', 'bags', 'jewelry']

const STEPS = ['Infos & Images', 'Vérifier la description', 'Publié']

export default function ProductUpload() {
  const navigate = useNavigate()
  const fileRef = useRef()

  const [step, setStep] = useState(0)
  const [form, setForm] = useState({ name: '', price: '', category: 'tops', tags: '', colors: '' })
  const [files, setFiles] = useState([])
  const [previews, setPreviews] = useState([])
  const [productId, setProductId] = useState(null)
  const [description, setDescription] = useState('')
  const [loading, setLoading] = useState('')
  const [error, setError] = useState('')

  // Caption states
  const [instagramCaption, setInstagramCaption] = useState('')
  const [facebookCaption, setFacebookCaption] = useState('')
  const [captionLoading, setCaptionLoading] = useState(false)

  const field = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const handleFiles = (e) => {
    const selected = Array.from(e.target.files)
    setFiles(selected)
    setPreviews(selected.map((f) => URL.createObjectURL(f)))
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    setError('')
    if (!files.length) { setError('Veuillez sélectionner au moins une image.'); return }
    if (!form.name.trim()) { setError('Le nom du produit est requis.'); return }
    if (!form.price || Number(form.price) <= 0) { setError('Entrez un prix valide.'); return }

    setLoading('Téléchargement des images...')
    const fd = new FormData()
    fd.append('name', form.name.trim())
    fd.append('price', form.price)
    fd.append('category', form.category)
    fd.append('tags', form.tags)
    fd.append('colors', form.colors)
    files.forEach((f) => fd.append('images', f))

    try {
      const res = await fetch(`${API_BASE}/api/products/upload`, { method: 'POST', body: fd })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? 'Échec du téléchargement')
      setProductId(data.id)
      setLoading('')
      setStep(1)
      // Generate description in background — don't block the UI
      generateDescription(data.id)
    } catch (err) {
      setError(err.message)
      setLoading('')
    }
  }

  const generateDescription = async (id) => {
    setDescription('')
    setLoading('Génération de la description...')
    try {
      const res = await fetch(`${API_BASE}/api/products/generate-description`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: id }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? 'Échec de la génération')
      setDescription(data.description)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  const handleRegenerate = () => {
    if (productId) generateDescription(productId)
  }

  const generateCaption = async (platform) => {
    if (!productId || !description.trim()) {
      setError('Veuillez d\'abord générer une description')
      return
    }
    setError('')
    setCaptionLoading(true)
    try {
      const res = await fetch(`${API_BASE}/api/products/generate-caption`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId, platform, description }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? 'Échec de la génération de la légende')
      if (platform === 'instagram') setInstagramCaption(data.caption)
      if (platform === 'facebook') setFacebookCaption(data.caption)
    } catch (err) {
      setError(err.message)
    } finally {
      setCaptionLoading(false)
    }
  }

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text)
  }

  const handlePublish = async () => {
    if (!productId || !description.trim()) return
    setLoading('Publication...')
    setError('')
    try {
      const res = await fetch(`${API_BASE}/api/products/publish`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId, description }),
      })
      if (!res.ok) { const d = await res.json(); throw new Error(d.detail ?? 'Publish failed') }
      setStep(2)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  return (
    <CCard>
      <CCardHeader className="d-flex justify-content-between align-items-center">
        <strong>Ajouter un nouveau produit</strong>
        <div style={{ display: 'flex', gap: 8 }}>
          {STEPS.map((s, i) => (
            <CBadge
              key={i}
              color={i < step ? 'success' : i === step ? 'primary' : 'secondary'}
              style={{ fontSize: 12, padding: '5px 12px' }}
            >
              {i + 1}. {s}
            </CBadge>
          ))}
        </div>
      </CCardHeader>

      <CCardBody>
        {error && <CAlert color="danger" dismissible onClose={() => setError('')}>{error}</CAlert>}

        {/* ── Step 0: Info + Images ── */}
        {step === 0 && (
          <CForm onSubmit={handleUpload}>
            <CRow className="mb-3">
              <CCol md={6}>
                <CFormLabel>Nom du produit *</CFormLabel>
                <CFormInput required value={form.name} onChange={field('name')} placeholder="ex : Blazer Slim Fit" />
              </CCol>
              <CCol md={3}>
                <CFormLabel>Prix (TND) *</CFormLabel>
                <CFormInput type="number" step="0.01" min="0.01" required value={form.price} onChange={field('price')} placeholder="49.99" />
              </CCol>
              <CCol md={3}>
                <CFormLabel>Catégorie *</CFormLabel>
                <CFormSelect value={form.category} onChange={field('category')}>
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c.charAt(0).toUpperCase() + c.slice(1)}</option>)}
                </CFormSelect>
              </CCol>
            </CRow>

            <CRow className="mb-3">
              <CCol md={8}>
                <CFormLabel>Étiquettes <small className="text-muted">(séparées par des virgules — ex : coton, slim-fit, marine)</small></CFormLabel>
                <CFormInput value={form.tags} onChange={field('tags')} placeholder="ex : coton, casual, bleu" />
              </CCol>
              <CCol md={4}>
                <CFormLabel>Couleurs <small className="text-muted">(séparées par des virgules)</small></CFormLabel>
                <CFormInput value={form.colors} onChange={field('colors')} placeholder="ex : rouge, noir, blanc" />
              </CCol>
            </CRow>

            <CRow className="mb-4">
              <CCol>
                <CFormLabel>
                  Images du produit *
                  <small className="text-muted ms-2">(téléchargez les vues avant, arrière et côté pour la rotation 360°)</small>
                </CFormLabel>
                <div
                  onClick={() => fileRef.current.click()}
                  style={{
                    border: '2px dashed #ccc', borderRadius: 8, padding: '20px 16px',
                    cursor: 'pointer', textAlign: 'center', background: '#fafafa',
                    marginBottom: 8,
                  }}
                >
                  {previews.length === 0
                    ? <span className="text-muted">Cliquez pour sélectionner des images</span>
                    : (
                      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center' }}>
                        {previews.map((src, i) => (
                          <img key={i} src={src} alt="" style={{ width: 90, height: 90, objectFit: 'cover', borderRadius: 6, border: '1px solid #ddd' }} />
                        ))}
                      </div>
                    )
                  }
                </div>
                <input ref={fileRef} type="file" accept="image/*" multiple onChange={handleFiles} style={{ display: 'none' }} />
                {previews.length > 0 && (
                  <small className="text-muted">{files.length} image{files.length > 1 ? 's' : ''} sélectionnée{files.length > 1 ? 's' : ''} — cliquez pour changer</small>
                )}
              </CCol>
            </CRow>

            <CButton type="submit" color="primary" disabled={!!loading}>
              {loading ? <><CSpinner size="sm" className="me-2" />{loading}</> : 'Télécharger & Générer la description'}
            </CButton>
          </CForm>
        )}

        {/* ── Step 1: Review Description ── */}
        {step === 1 && (
          <div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 20 }}>
              {previews.map((src, i) => (
                <img key={i} src={src} alt="" style={{ width: 90, height: 90, objectFit: 'cover', borderRadius: 6, border: '1px solid #ddd' }} />
              ))}
              <div style={{ marginLeft: 12, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
                <strong>{form.name}</strong>
                <span className="text-muted" style={{ fontSize: 13 }}>{form.category} · ${Number(form.price).toFixed(2)}</span>
                {form.tags && <span className="text-muted" style={{ fontSize: 12 }}>{form.tags}</span>}
              </div>
            </div>

            <CRow className="mb-3">
              <CCol>
                <CFormLabel>
                  <strong>Description générée par l'IA</strong>
                  <small className="text-muted ms-2">— modifiable avant publication</small>
                  {loading === 'Generating description...' && (
                    <CSpinner size="sm" className="ms-2" />
                  )}
                </CFormLabel>
                <CFormTextarea
                  rows={5}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder={loading === 'Génération de la description...' ? "L'IA analyse votre image..." : 'La description apparaîtra ici — ou tapez la vôtre'}
                  disabled={loading === 'Génération de la description...'}
                />
              </CCol>
            </CRow>

            {/* Social Media Captions */}
            <div className="mb-4 p-3 rounded" style={{ background: '#fff3cd', border: '1px solid #ffeaa7' }}>
              <strong>Générer des légendes pour les réseaux sociaux</strong>
              <p className="mb-3" style={{ marginTop: 8, fontSize: 14 }}>
                Créez des légendes prêtes à l'emploi pour Instagram et Facebook basées sur votre produit.
              </p>
              <div className="d-flex gap-2 mb-3">
                <CButton
                  color="primary"
                  variant="outline"
                  onClick={() => generateCaption('instagram')}
                  disabled={!productId || captionLoading}
                >
                  {captionLoading ? <><CSpinner size="sm" className="me-2" />Génération...</> : '📸 Générer légende Instagram'}
                </CButton>
                <CButton
                  color="info"
                  variant="outline"
                  onClick={() => generateCaption('facebook')}
                  disabled={!productId || captionLoading}
                >
                  {captionLoading ? <><CSpinner size="sm" className="me-2" />Génération...</> : '📘 Générer légende Facebook'}
                </CButton>
              </div>
              {instagramCaption && (
                <div className="mb-3">
                  <strong>Légende Instagram :</strong>
                  <div className="p-2 rounded" style={{ background: '#f8f9fa', border: '1px solid #dee2e6', whiteSpace: 'pre-wrap', marginBottom: 10, color: '#212529' }}>
                    {instagramCaption}
                  </div>
                  <div className="d-flex gap-2">
                    <CButton size="sm" color="success" onClick={() => copyToClipboard(instagramCaption)}>
                      📋 Copier la légende
                    </CButton>
                    <CButton size="sm" color="primary" onClick={() => window.open('https://www.instagram.com/', '_blank')}>
                      📸 Ouvrir Instagram
                    </CButton>
                  </div>
                </div>
              )}
              {facebookCaption && (
                <div className="mb-0">
                  <strong>Légende Facebook :</strong>
                  <div className="p-2 rounded" style={{ background: '#f8f9fa', border: '1px solid #dee2e6', whiteSpace: 'pre-wrap', marginBottom: 10, color: '#212529' }}>
                    {facebookCaption}
                  </div>
                  <div className="d-flex gap-2">
                    <CButton size="sm" color="success" onClick={() => copyToClipboard(facebookCaption)}>
                      📋 Copier la légende
                    </CButton>
                    <CButton size="sm" color="info" onClick={() => window.open('https://www.facebook.com/', '_blank')}>
                      📘 Ouvrir Facebook
                    </CButton>
                  </div>
                </div>
              )}
            </div>

            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <CButton color="secondary" variant="outline" onClick={handleRegenerate} disabled={!!loading}>
                {loading.includes('IA') ? <CSpinner size="sm" className="me-2" /> : null}
                Régénérer
              </CButton>
              <CButton
                color="success"
                onClick={handlePublish}
                disabled={loading === 'Publication...' || loading === 'Téléchargement des images...' || !description.trim()}
              >
                {loading === 'Publication...' ? <><CSpinner size="sm" className="me-2" />Publication...</> : 'Publier le produit'}
              </CButton>
              <CButton color="link" onClick={() => setStep(0)} disabled={!!loading} style={{ color: '#999' }}>
                &larr; Retour
              </CButton>
            </div>
          </div>
        )}

        {/* ── Step 2: Published ── */}
        {step === 2 && (
          <div className="text-center py-5">
            <div style={{ fontSize: 48, marginBottom: 12 }}>&#10003;</div>
            <h4>Produit publié !</h4>
            <p className="text-muted">{form.name} est maintenant en ligne sur la boutique.</p>
            <div style={{ display: 'flex', gap: 12, justifyContent: 'center', marginTop: 20 }}>
              <CButton color="primary" onClick={() => navigate('/products')}>
                Voir tous les produits
              </CButton>
              <CButton color="secondary" variant="outline" onClick={() => {
                setStep(0)
                setForm({ name: '', price: '', category: 'tops', tags: '', colors: '' })
                setFiles([])
                setPreviews([])
                setProductId(null)
                setDescription('')
                setInstagramCaption('')
                setFacebookCaption('')
              }}>
                Ajouter un autre produit
              </CButton>
            </div>
          </div>
        )}
      </CCardBody>
    </CCard>
  )
}
