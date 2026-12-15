import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, Send, User } from 'lucide-react';
import { apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import PortalLayout from '../../components/PortalLayout';

const QUICK_PROMPTS = [
  'How do I reset my password?',
  'My VPN client cannot connect',
  'Laptop screen keeps flickering',
  'How to check my SLA status?',
];

export default function ChatbotPage() {
  const { addToast } = useAuth();
  const [messages, setMessages] = useState([
    {
      sender: 'bot',
      text: 'Hello! I am the SmartDesk AI IT Assistant. Ask a troubleshooting question about Hardware, Software, VPN, or Access, or select a common topic below.',
    },
  ]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);

  const sendMessage = async (text) => {
    const q = text.trim();
    if (!q || busy) return;
    setMessages((prev) => [...prev, { sender: 'user', text: q }]);
    setInput('');
    setBusy(true);
    try {
      const res = await apiPost('/api/chatbot/ask', { message: q });
      setMessages((prev) => [...prev, { sender: 'bot', text: res.response || 'No guidance returned.' }]);
    } catch (err) {
      addToast(err.message || 'Assistant unavailable.', 'error');
      setMessages((prev) => [...prev, { sender: 'bot', text: err.message || 'Unable to process your question right now.' }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <PortalLayout portalRole="user">
      <div className="page-header">
        <div>
          <div className="breadcrumb">
            <Link to="/user/dashboard">My Tickets</Link> &rsaquo; <span>IT Assistant</span>
          </div>
          <h1 className="page-title">AI IT Assistant</h1>
          <p className="page-subtitle">Get instant troubleshooting steps before opening an IT support ticket.</p>
        </div>
        <Link to="/ticket/create" className="btn btn-primary">Create Support Ticket</Link>
      </div>

      <section className="card" style={{ maxWidth: 880 }}>
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Bot size={18} color="var(--brand-600)" />
            <h2 className="card-title">Interactive Troubleshooting Chat</h2>
          </div>
        </div>
        <div className="card-body">
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 14 }}>
            {QUICK_PROMPTS.map((q) => (
              <button key={q} type="button" className="btn btn-secondary btn-sm" onClick={() => sendMessage(q)}>
                {q}
              </button>
            ))}
          </div>

          <div
            style={{
              minHeight: 320,
              maxHeight: 460,
              overflowY: 'auto',
              padding: 14,
              borderRadius: 10,
              background: 'var(--bg-subtle)',
              border: '1px solid var(--border-subtle)',
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
              marginBottom: 14,
            }}
          >
            {messages.map((m, idx) => (
              <div
                key={idx}
                style={{
                  display: 'flex',
                  gap: 10,
                  alignItems: 'flex-start',
                  justifyContent: m.sender === 'user' ? 'flex-end' : 'flex-start',
                }}
              >
                {m.sender === 'bot' && (
                  <span style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--brand-600)', color: '#fff', display: 'grid', placeItems: 'center', flexShrink: 0 }}>
                    <Bot size={15} />
                  </span>
                )}
                <div
                  style={{
                    maxWidth: '78%',
                    padding: '10px 14px',
                    borderRadius: 10,
                    background: m.sender === 'user' ? 'var(--brand-600)' : 'var(--bg-surface)',
                    color: m.sender === 'user' ? '#fff' : 'var(--text-primary)',
                    border: m.sender === 'user' ? 'none' : '1px solid var(--border-subtle)',
                    fontSize: 13.5,
                    whiteSpace: 'pre-wrap',
                    lineHeight: 1.55,
                  }}
                >
                  {m.text}
                </div>
                {m.sender === 'user' && (
                  <span style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--border-strong)', color: 'var(--text-primary)', display: 'grid', placeItems: 'center', flexShrink: 0 }}>
                    <User size={15} />
                  </span>
                )}
              </div>
            ))}
            {busy && <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>Thinking...</div>}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input);
            }}
            style={{ display: 'flex', gap: 10 }}
          >
            <input
              className="form-control"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about VPN, email sync, printers, account unlocks..."
            />
            <button type="submit" className="btn btn-primary" disabled={busy || !input.trim()}>
              <Send size={15} /> Ask
            </button>
          </form>
        </div>
      </section>
    </PortalLayout>
  );
}
