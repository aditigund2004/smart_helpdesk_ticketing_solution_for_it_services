import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, BookOpen, Cpu, Globe, HardDrive } from 'lucide-react';
import { apiGet } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';

const CATEGORIES = [
  { name: 'Hardware', desc: 'Laptops, monitors, printers, peripherals, and device troubleshooting.', icon: HardDrive },
  { name: 'Software', desc: 'Desktop apps, licensing, OS updates, email clients, and access.', icon: Cpu },
  { name: 'Network', desc: 'VPN setup, Wi-Fi connectivity, DNS, and firewall guidance.', icon: Globe },
];

export function KnowledgeBaseHomePage({ portalRole }) {
  const { addToast } = useAuth();
  const [allowed, setAllowed] = useState(true);
  const [errorReason, setErrorReason] = useState('');

  useEffect(() => {
    apiGet('/api/kb').catch((err) => {
      setAllowed(false);
      setErrorReason(err.message);
      addToast(err.message, 'error');
    });
  }, [addToast]);

  return (
    <PortalLayout portalRole={portalRole}>
      <div className="page-header">
        <div>
          <div className="breadcrumb"><span>Knowledge Base</span></div>
          <h1 className="page-title">IT Knowledge Base</h1>
          <p className="page-subtitle">Browse verified self-help guides and troubleshooting runbooks.</p>
        </div>
      </div>

      {!allowed ? (
        <div className="alert alert-error">{errorReason}</div>
      ) : (
        <div className="kpi-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))' }}>
          {CATEGORIES.map((cat) => {
            const Icon = cat.icon;
            return (
              <Link
                key={cat.name}
                to={`/knowledge-base/category/${encodeURIComponent(cat.name)}`}
                className="card"
                style={{ padding: 20, textDecoration: 'none', display: 'flex', flexDirection: 'column', gap: 10 }}
              >
                <span className="kpi-icon blue"><Icon size={18} /></span>
                <h3 style={{ margin: 0, fontSize: 16 }}>{cat.name}</h3>
                <p style={{ margin: 0, fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>{cat.desc}</p>
              </Link>
            );
          })}
        </div>
      )}
    </PortalLayout>
  );
}

export function KbCategoryPage() {
  const { category } = useParams();
  const { addToast } = useAuth();
  const [articles, setArticles] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiGet(`/api/kb/category/${encodeURIComponent(category)}`)
      .then((res) => setArticles(res.articles || []))
      .catch((err) => addToast(err.message || 'Unable to load articles.', 'error'))
      .finally(() => setLoading(false));
  }, [category, addToast]);

  return (
    <PortalLayout>
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/knowledge-base">Knowledge Base</Link> &rsaquo; <span>{category}</span>
          </div>
          <h1 className="page-title">{category} Articles</h1>
        </div>
        <Link to="/knowledge-base" className="btn btn-secondary">
          <ArrowLeft size={15} /> All Categories
        </Link>
      </div>

      <section className="card">
        <div className="card-body">
          {loading ? (
            <div className="empty-state">Loading articles...</div>
          ) : articles.length === 0 ? (
            <div className="empty-state">No Knowledge Base articles found in {category}.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {articles.map((art) => (
                <Link
                  key={art.id}
                  to={`/knowledge-base/article/${art.id}`}
                  className="ticket-row-card"
                  style={{ textDecoration: 'none' }}
                >
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 14.5, display: 'flex', alignItems: 'center', gap: 8 }}>
                      <BookOpen size={15} color="var(--brand-600)" /> {art.title}
                    </div>
                    <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 4 }}>
                      {(art.content || '').slice(0, 140)}...
                    </div>
                  </div>
                  <span className="btn btn-secondary btn-sm">Read</span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </section>
    </PortalLayout>
  );
}

export function KbArticlePage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const [article, setArticle] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiGet(`/api/kb/article/${id}`)
      .then((res) => setArticle(res.article || null))
      .catch((err) => addToast(err.message || 'Unable to load article.', 'error'))
      .finally(() => setLoading(false));
  }, [id, addToast]);

  return (
    <PortalLayout>
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/knowledge-base">Knowledge Base</Link> &rsaquo; <span>{article?.category || 'Article'}</span>
          </div>
          <h1 className="page-title">{article?.title || 'Knowledge Base Article'}</h1>
        </div>
        <Link to="/knowledge-base" className="btn btn-secondary">
          <ArrowLeft size={15} /> Back to KB
        </Link>
      </div>

      <section className="card">
        <div className="card-body">
          {loading ? (
            <div className="empty-state">Loading article...</div>
          ) : !article ? (
            <div className="empty-state">Article not found.</div>
          ) : (
            <article style={{ whiteSpace: 'pre-wrap', lineHeight: 1.7, fontSize: 14 }}>{article.content}</article>
          )}
        </div>
      </section>
    </PortalLayout>
  );
}
