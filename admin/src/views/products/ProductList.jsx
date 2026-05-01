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
  const [error, setError] = useState('')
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

  return (
    <CCard>
      <CCardHeader className="d-flex justify-content-between align-items-center">
        <strong>Products</strong>
        <div style={{ display: 'flex', gap: 8 }}>
          <CButton color="secondary" variant="outline" size="sm" onClick={load}>Refresh</CButton>
          <CButton color="primary" onClick={() => navigate('/products/new')}>+ Add Product</CButton>
        </div>
      </CCardHeader>
      <CCardBody>
        {error && <CAlert color="danger" dismissible onClose={() => setError('')}>{error}</CAlert>}
        {loading && <div className="text-center py-4"><CSpinner /></div>}
        {!loading && (
          <CTable hover responsive>
            <CTableHead>
              <CTableRow>
                <CTableHeaderCell>Image</CTableHeaderCell>
                <CTableHeaderCell>Name</CTableHeaderCell>
                <CTableHeaderCell>Category</CTableHeaderCell>
                <CTableHeaderCell>Price</CTableHeaderCell>
                <CTableHeaderCell>Status</CTableHeaderCell>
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
                  <CTableDataCell>${Number(p.price).toFixed(2)}</CTableDataCell>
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
                          ? <><CSpinner size="sm" className="me-1" />Publishing...</>
                          : 'Publish'
                        }
                      </CButton>
                    )}
                    {p.status === 'published' && (
                      <a
                        href={`http://localhost:3000/fashion-cube/product/${p.id}`}
                        target="_blank"
                        rel="noreferrer"
                        style={{ fontSize: 13 }}
                      >
                        View &rarr;
                      </a>
                    )}
                  </CTableDataCell>
                </CTableRow>
              ))}
              {products.length === 0 && (
                <CTableRow>
                  <CTableDataCell colSpan={6} className="text-center text-muted py-4">
                    No products yet. Click &quot;+ Add Product&quot; to get started.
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
