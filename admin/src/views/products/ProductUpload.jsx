import React, { useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CCard, CCardBody, CCardHeader, CForm, CFormLabel, CFormInput,
  CFormTextarea, CFormSelect, CButton, CRow, CCol, CAlert, CSpinner, CBadge,
} from '@coreui/react'
import { API_BASE } from '../../api'

const CATEGORIES = ['tops', 'bottoms', 'dresses', 'outerwear', 'shoes', 'accessories']

const STEPS = ['Product Info & Images', 'Review Description', 'Published']

export default function ProductUpload() {
  const navigate = useNavigate()
  const fileRef = useRef()

  const [step, setStep] = useState(0)
  const [form, setForm] = useState({ name: '', price: '', category: 'tops', tags: '' })
  const [files, setFiles] = useState([])
  const [previews, setPreviews] = useState([])
  const [productId, setProductId] = useState(null)
  const [description, setDescription] = useState('')
  const [loading, setLoading] = useState('')
  const [error, setError] = useState('')

  const field = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const handleFiles = (e) => {
    const selected = Array.from(e.target.files)
    setFiles(selected)
    setPreviews(selected.map((f) => URL.createObjectURL(f)))
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    setError('')
    if (!files.length) { setError('Please select at least one image.'); return }
    if (!form.name.trim()) { setError('Product name is required.'); return }
    if (!form.price || Number(form.price) <= 0) { setError('Enter a valid price.'); return }

    setLoading('Uploading images...')
    const fd = new FormData()
    fd.append('name', form.name.trim())
    fd.append('price', form.price)
    fd.append('category', form.category)
    fd.append('tags', form.tags)
    files.forEach((f) => fd.append('images', f))

    try {
      const res = await fetch(`${API_BASE}/api/products/upload`, { method: 'POST', body: fd })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? 'Upload failed')
      setProductId(data.id)
      // Auto-generate description immediately after upload
      await generateDescription(data.id)
      setStep(1)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  const generateDescription = async (id) => {
    setLoading('Generating AI description...')
    try {
      const res = await fetch(`${API_BASE}/api/products/generate-description`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: id }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? 'Generation failed')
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

  const handlePublish = async () => {
    if (!productId || !description.trim()) return
    setLoading('Publishing...')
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
        <strong>Add New Product</strong>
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
                <CFormLabel>Product Name *</CFormLabel>
                <CFormInput required value={form.name} onChange={field('name')} placeholder="e.g. Slim Fit Blazer" />
              </CCol>
              <CCol md={3}>
                <CFormLabel>Price ($) *</CFormLabel>
                <CFormInput type="number" step="0.01" min="0.01" required value={form.price} onChange={field('price')} placeholder="49.99" />
              </CCol>
              <CCol md={3}>
                <CFormLabel>Category *</CFormLabel>
                <CFormSelect value={form.category} onChange={field('category')}>
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c.charAt(0).toUpperCase() + c.slice(1)}</option>)}
                </CFormSelect>
              </CCol>
            </CRow>

            <CRow className="mb-3">
              <CCol md={8}>
                <CFormLabel>Tags <small className="text-muted">(comma separated — e.g. cotton, slim-fit, navy)</small></CFormLabel>
                <CFormInput value={form.tags} onChange={field('tags')} placeholder="e.g. cotton, casual, blue" />
              </CCol>
            </CRow>

            <CRow className="mb-4">
              <CCol>
                <CFormLabel>
                  Product Images *
                  <small className="text-muted ms-2">(upload front, back, side views for 360° rotation)</small>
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
                    ? <span className="text-muted">Click to select images</span>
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
                  <small className="text-muted">{files.length} image{files.length > 1 ? 's' : ''} selected — click the box to change</small>
                )}
              </CCol>
            </CRow>

            <CButton type="submit" color="primary" disabled={!!loading}>
              {loading ? <><CSpinner size="sm" className="me-2" />{loading}</> : 'Upload & Generate Description'}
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
                  <strong>AI-Generated Description</strong>
                  <small className="text-muted ms-2">— edit freely before publishing</small>
                </CFormLabel>
                <CFormTextarea
                  rows={5}
                  value={loading ? '' : description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder={loading ? loading : 'Description will appear here...'}
                  disabled={!!loading}
                />
              </CCol>
            </CRow>

            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <CButton color="secondary" variant="outline" onClick={handleRegenerate} disabled={!!loading}>
                {loading.includes('AI') ? <CSpinner size="sm" className="me-2" /> : null}
                Regenerate
              </CButton>
              <CButton
                color="success"
                onClick={handlePublish}
                disabled={!!loading || !description.trim()}
              >
                {loading === 'Publishing...' ? <><CSpinner size="sm" className="me-2" />Publishing...</> : 'Publish Product'}
              </CButton>
              <CButton color="link" onClick={() => setStep(0)} disabled={!!loading} style={{ color: '#999' }}>
                &larr; Back
              </CButton>
            </div>
          </div>
        )}

        {/* ── Step 2: Published ── */}
        {step === 2 && (
          <div className="text-center py-5">
            <div style={{ fontSize: 48, marginBottom: 12 }}>&#10003;</div>
            <h4>Product Published!</h4>
            <p className="text-muted">{form.name} is now live on the store.</p>
            <div style={{ display: 'flex', gap: 12, justifyContent: 'center', marginTop: 20 }}>
              <CButton color="primary" onClick={() => navigate('/products')}>
                View All Products
              </CButton>
              <CButton color="secondary" variant="outline" onClick={() => {
                setStep(0)
                setForm({ name: '', price: '', category: 'tops', tags: '' })
                setFiles([])
                setPreviews([])
                setProductId(null)
                setDescription('')
              }}>
                Add Another Product
              </CButton>
            </div>
          </div>
        )}
      </CCardBody>
    </CCard>
  )
}
