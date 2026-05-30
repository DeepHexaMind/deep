import React, { Component } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch, API_BASE } from '../../api'

class FashionAIProducts extends Component {
  constructor(props) {
    super(props)
    this.state = {
      products: [],
      categories: [],
      selectedCategory: 'all',
      loading: true,
    }
  }

  componentDidMount() {
    this.loadAll()
  }

  loadAll() {
    Promise.all([
      apiFetch('/api/products?limit=24'),
      apiFetch('/api/products/categories'),
    ])
      .then(([products, categories]) => this.setState({ products, categories, loading: false }))
      .catch(() => this.setState({ loading: false }))
  }

  filtered() {
    const { products, selectedCategory } = this.state
    if (selectedCategory === 'all') return products
    return products.filter((p) => p.category === selectedCategory)
  }

  render() {
    const { categories, selectedCategory, loading } = this.state
    const products = this.filtered()

    if (loading) return (
      <div style={{ padding: '40px 20px', textAlign: 'center', color: '#999' }}>Chargement des produits...</div>
    )
    if (!this.state.products.length && !loading) return (
      <div style={{ padding: '40px 20px', textAlign: 'center', color: '#aaa', fontSize: 14 }}>
        Aucun produit publié pour l'instant. Ajoutez des produits dans le panneau admin et cliquez sur <strong>Publier</strong>.
      </div>
    )

    return (
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '40px 20px' }}>
        <h2 style={{ fontSize: 20, fontWeight: 700, marginBottom: 20, textAlign: 'center', textTransform: 'uppercase', letterSpacing: 2 }}>
          Notre Collection
        </h2>

        {/* Category filter pills */}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center', marginBottom: 28 }}>
          <button
            onClick={() => this.setState({ selectedCategory: 'all' })}
            style={pillStyle(selectedCategory === 'all')}
          >
            Tout
          </button>
          {categories.map((c) => (
            <button
              key={c.category}
              onClick={() => this.setState({ selectedCategory: c.category })}
              style={pillStyle(selectedCategory === c.category)}
            >
              {c.category} ({c.count})
            </button>
          ))}
        </div>

        {/* Product grid */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 20 }}>
          {products.map((p) => (
            <Link
              key={p.id}
              to={`/overfitted/product/${p.id}`}
              style={{ textDecoration: 'none', color: 'inherit' }}
            >
              <div style={cardStyle}>
                <div style={{ position: 'relative', overflow: 'hidden', height: 280 }}>
                  <img
                    src={p.image_urls && p.image_urls[0] ? `${API_BASE}${p.image_urls[0]}` : ''}
                    alt={p.name}
                    style={{ width: '100%', height: '100%', objectFit: 'cover', transition: 'transform 0.3s' }}
                    onMouseEnter={(e) => e.currentTarget.style.transform = 'scale(1.05)'}
                    onMouseLeave={(e) => e.currentTarget.style.transform = 'scale(1)'}
                  />
                  <span style={categoryBadge}>{p.category}</span>
                </div>
                <div style={{ padding: '12px 14px' }}>
                  <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 4, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {p.name}
                  </div>
                  <div style={{ color: '#c0392b', fontWeight: 700, fontSize: 15 }}>
                    {Number(p.price).toFixed(2)} TND
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </div>
    )
  }
}

const cardStyle = {
  borderRadius: 8,
  overflow: 'hidden',
  border: '1px solid #eee',
  background: '#fff',
  transition: 'box-shadow 0.2s',
  cursor: 'pointer',
}

const categoryBadge = {
  position: 'absolute',
  top: 8,
  left: 8,
  background: 'rgba(0,0,0,0.65)',
  color: '#fff',
  fontSize: 11,
  padding: '2px 8px',
  borderRadius: 20,
  textTransform: 'capitalize',
}

function pillStyle(active) {
  return {
    padding: '6px 18px',
    borderRadius: 24,
    border: active ? '1px solid #222' : '1px solid #ddd',
    background: active ? '#222' : '#fff',
    color: active ? '#fff' : '#555',
    cursor: 'pointer',
    fontSize: 13,
    textTransform: 'capitalize',
    fontWeight: active ? 600 : 400,
  }
}

export default FashionAIProducts
