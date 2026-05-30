import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CCard, CCardBody, CCardHeader, CTable, CTableHead, CTableRow,
  CTableHeaderCell, CTableBody, CTableDataCell, CBadge, CButton, CAlert, CSpinner,
} from '@coreui/react'
import { API_BASE, apiFetch } from '../../api'

const STATUS_COLOR = { published: 'success', draft: 'warning' }

export default function ProductList() {
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [publishing, setPublishing] = useState(null)
  const [generatingAd, setGeneratingAd] = useState(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const navigate = useNavigate()

  const load = () => {
    setLoading(true)
    apiFetch('/api/products?limit=100&status=all')
      .then((data) => { setProducts(data); setLoading(false) })
      .catch((e) => { setError(e.message); setLoading(false) })
  }

  useEffect(() => { load() }, [])

  const quickPublish = async (p) => {
    setPublishing(p.id)
    setError('')
    try {
      // Generate description if missing
      let description = p.description
      if (!description) {
        const r = await fetch(`${API_BASE}/api/products/generate-description`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ product_id: p.id }),
        })
        const d = await r.json()
        description = d.description || p.name
      }
      // Publish
      const r2 = await fetch(`${API_BASE}/api/products/publish`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: p.id, description }),
      })
      if (!r2.ok) { const d = await r2.json(); throw new Error(d.detail || 'Publish failed') }
      load()
    } catch (e) {
      setError(e.message)
    } finally {
      setPublishing(null)
    }
  }

  const generateAd = async (p) => {
    setGeneratingAd(p.id)
    setError('')
    setSuccess('')
    try {
      const res = await fetch(`${API_BASE}/api/products/generate-advertisement-image`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: p.id }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Ad generation failed')
      setSuccess(`Publicité générée pour "${p.name}"`)
      // reload list so user sees updated state (even if not persisted)
      load()
      // open the generated image directly
      window.open(`${API_BASE}${data.ad_image_url}`, '_blank', 'noopener,noreferrer')
    } catch (e) {
      setError(e.message)
    } finally {
      setGeneratingAd(null)
    }
  }

  const openAd = (p) => {
    window.open(`${API_BASE}/static/products/${p.id}/advertisement.png`, '_blank', 'noopener,noreferrer')
  }

  return (
    <CCard>
      <CCardHeader className="d-flex justify-content-between align-items-center">
        <strong>Produits</strong>
        <div style={{ display: 'flex', gap: 8 }}>
          <CButton color="secondary" variant="outline" size="sm" onClick={load}>Actualiser</CButton>
          <CButton color="primary" onClick={() => navigate('/products/new')}>+ Ajouter un produit</CButton>
        </div>
      </CCardHeader>
      <CCardBody>
        {error && <CAlert color="danger" dismissible onClose={() => setError('')}>{error}</CAlert>}
        {success && <CAlert color="success" dismissible onClose={() => setSuccess('')}>{success}</CAlert>}
        {loading && <div className="text-center py-4"><CSpinner /></div>}
        {!loading && (
          <CTable hover responsive>
            <CTableHead>
              <CTableRow>
                <CTableHeaderCell>Image</CTableHeaderCell>
                <CTableHeaderCell>Nom</CTableHeaderCell>
                <CTableHeaderCell>Catégorie</CTableHeaderCell>
                <CTableHeaderCell>Prix</CTableHeaderCell>
                <CTableHeaderCell>Statut</CTableHeaderCell>
                <CTableHeaderCell>Action</CTableHeaderCell>
              </CTableRow>
            </CTableHead>
            <CTableBody>
              {products.map((p) => (
                <CTableRow key={p.id}>
                  <CTableDataCell>
                    {p.image_urls?.[0] && (
                      <img
                        src={`${API_BASE}${p.image_urls[0]}`}
                        alt={p.name}
                        style={{ width: 60, height: 60, objectFit: 'cover', borderRadius: 4 }}
                      />
                    )}
                  </CTableDataCell>
                  <CTableDataCell>{p.name}</CTableDataCell>
                  <CTableDataCell style={{ textTransform: 'capitalize' }}>{p.category}</CTableDataCell>
                  <CTableDataCell>{Number(p.price).toFixed(2)} TND</CTableDataCell>
                  <CTableDataCell>
                    <CBadge color={STATUS_COLOR[p.status] ?? 'secondary'}>{p.status}</CBadge>
                  </CTableDataCell>
                  <CTableDataCell>
                    {p.status === 'draft' && (
                      <CButton
                        size="sm"
                        color="success"
                        disabled={publishing === p.id}
                        onClick={() => quickPublish(p)}
                      >
                        {publishing === p.id
                          ? <><CSpinner size="sm" className="me-1" />Publication...</>
                          : 'Publier'
                        }
                      </CButton>
                    )}
                    {p.status === 'published' && (
                      <>
                        <CButton
                          size="sm"
                          color="primary"
                          variant="outline"
                          className="me-2"
                          disabled={generatingAd === p.id}
                          onClick={() => generateAd(p)}
                        >
                          {generatingAd === p.id
                            ? <><CSpinner size="sm" className="me-1" />Generating...</>
                            : '📢 Générer publicité'
                          }
                        </CButton>
                        <CButton
                          size="sm"
                          color="dark"
                          variant="ghost"
                          onClick={() => openAd(p)}
                        >
                          Voir publicité
                        </CButton>
                        <CButton
                          size="sm"
                          color="info"
                          variant="ghost"
                          className="ms-2"
                          onClick={() => window.open(`http://localhost:3000/overfitted/product/${p.id}`, '_blank')}
                        >
                          👁 Voir
                        </CButton>
                      </>
                    )}
                  </CTableDataCell>
                </CTableRow>
              ))}
              {products.length === 0 && (
                <CTableRow>
                  <CTableDataCell colSpan={6} className="text-center text-muted py-4">
                    Aucun produit pour l'instant. Cliquez sur &quot;+ Ajouter un produit&quot; pour commencer.
                  </CTableDataCell>
                </CTableRow>
              )}
            </CTableBody>
          </CTable>
        )}
      </CCardBody>
    </CCard>
  )
}
