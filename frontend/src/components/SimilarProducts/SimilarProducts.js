// frontend/src/components/SimilarProducts/SimilarProducts.js
import React, { Component } from 'react'
import { Link } from 'react-router-dom'
import { API_BASE } from '../../api'

class SimilarProducts extends Component {
  render() {
    const { products = [] } = this.props
    if (!products.length) return null

    return (
      <div style={{ marginTop: 48 }}>
        <h3 style={{ marginBottom: 20, fontSize: 18, fontWeight: 600 }}>Produits similaires</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: 16 }}>
          {products.map((p) => (
            <Link key={p.id} to={`/overfitted/product/${p.id}`} style={{ textDecoration: 'none', color: 'inherit' }}>
              <div
                style={{ borderRadius: 8, overflow: 'hidden', border: '1px solid #eee', transition: 'box-shadow 0.2s' }}
                onMouseEnter={(e) => (e.currentTarget.style.boxShadow = '0 4px 16px rgba(0,0,0,0.1)')}
                onMouseLeave={(e) => (e.currentTarget.style.boxShadow = 'none')}
              >
                <img
                  src={p.image_urls && p.image_urls[0] ? `${API_BASE}${p.image_urls[0]}` : ''}
                  alt={p.name}
                  style={{ width: '100%', height: 180, objectFit: 'cover' }}
                />
                <div style={{ padding: '8px 10px' }}>
                  <div style={{ fontSize: 13, fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.name}</div>
                  <div style={{ fontSize: 13, color: '#555' }}>{Number(p.price).toFixed(2)} TND</div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </div>
    )
  }
}

export default SimilarProducts
