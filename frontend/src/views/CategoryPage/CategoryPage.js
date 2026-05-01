// frontend/src/views/CategoryPage/CategoryPage.js
import React, { Component } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch, API_BASE } from '../../api'

class CategoryPage extends Component {
  constructor(props) {
    super(props)
    this.state = {
      products: [],
      loading: true,
    }
  }

  componentDidMount() {
    this.loadProducts()
  }

  componentDidUpdate(prevProps) {
    const prevName = prevProps.match && prevProps.match.params && prevProps.match.params.name
    const nextName = this.props.match && this.props.match.params && this.props.match.params.name
    if (prevName !== nextName) {
      this.loadProducts()
    }
  }

  loadProducts() {
    const name = this.props.match && this.props.match.params && this.props.match.params.name
    this.setState({ loading: true })
    apiFetch(`/api/products?category=${encodeURIComponent(name)}&limit=50`)
      .then((products) => this.setState({ products, loading: false }))
      .catch(() => this.setState({ loading: false }))
  }

  render() {
    const name = this.props.match && this.props.match.params && this.props.match.params.name
    const { products, loading } = this.state

    return (
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '40px 20px' }}>
        <h2 style={{ textTransform: 'capitalize', marginBottom: 28, fontSize: 22, fontWeight: 600 }}>{name}</h2>
        {loading && <p style={{ color: '#999' }}>Loading...</p>}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 20 }}>
          {products.map((p) => (
            <Link key={p.id} to={`/fashion-cube/product/${p.id}`} style={{ textDecoration: 'none', color: 'inherit' }}>
              <div style={{ borderRadius: 8, overflow: 'hidden', border: '1px solid #eee' }}>
                <img
                  src={p.image_urls && p.image_urls[0] ? `${API_BASE}${p.image_urls[0]}` : ''}
                  alt={p.name}
                  style={{ width: '100%', height: 260, objectFit: 'cover' }}
                />
                <div style={{ padding: '12px 14px' }}>
                  <div style={{ fontWeight: 500, marginBottom: 4 }}>{p.name}</div>
                  <div style={{ color: '#555', fontSize: 14 }}>${Number(p.price).toFixed(2)}</div>
                </div>
              </div>
            </Link>
          ))}
          {!loading && !products.length && (
            <p style={{ color: '#888', gridColumn: '1/-1' }}>No products in this category yet.</p>
          )}
        </div>
      </div>
    )
  }
}

export default CategoryPage
