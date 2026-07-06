/**
 * App.tsx
 * -------
 * Root application component. Manages global navigation and page routing.
 *
 * Pages:
 *   dashboard   — Corpus overview, stats, quick-start queries
 *   assistant   — Research chat + synchronized knowledge graph
 *   graph       — Full-screen interactive graph explorer
 *   ontology    — Ontology browser and entity explorer
 */

import React, { useState, lazy, Suspense } from 'react';
import './index.css';

// ── Lazy-load pages to keep initial bundle small ───────────────
const Dashboard        = lazy(() => import('./pages/Dashboard').then(m => ({ default: m.Dashboard })));
const ResearchAssistant = lazy(() => import('./pages/ResearchAssistant').then(m => ({ default: m.ResearchAssistant })));
const KnowledgeGraphPage = lazy(() => import('./pages/KnowledgeGraphPage').then(m => ({ default: m.KnowledgeGraphPage })));
const OntologyExplorer  = lazy(() => import('./pages/OntologyExplorer').then(m => ({ default: m.OntologyExplorer })));
const DemoPage          = lazy(() => import('./pages/DemoPage').then(m => ({ default: m.DemoPage })));

type Page = 'dashboard' | 'assistant' | 'graph' | 'ontology' | 'demo';

const NAV_ITEMS: { id: Page; icon: string; label: string; desc: string }[] = [
  { id: 'dashboard',  icon: '⬡',  label: 'Overview',          desc: 'Corpus stats & quick start' },
  { id: 'assistant',  icon: '✦',  label: 'Research Assistant', desc: 'Graph-grounded reasoning' },
  { id: 'graph',      icon: '◎',  label: 'Knowledge Graph',    desc: 'Interactive graph explorer' },
  { id: 'ontology',   icon: '⊞',  label: 'Ontology',           desc: 'Entity & relationship browser' },
  { id: 'demo',       icon: '⬢',  label: 'Reasoning Demo',     desc: 'Pre-computed queries & outputs' },
];

// ── Spinner ───────────────────────────────────────────────────────
const PageSpinner: React.FC = () => (
  <div style={{
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    height: '100%', width: '100%',
  }}>
    <div className="spinner" style={{ width: 40, height: 40 }} />
  </div>
);

// ── App ───────────────────────────────────────────────────────────
function App() {
  const [activePage, setActivePage] = useState<Page>('dashboard');



  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden' }}>
      {/* ── Top Navigation Bar ────────────────────────────────── */}
      <header style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 24px',
        height: 56,
        background: 'rgba(255, 255, 255, 0.92)',
        backdropFilter: 'blur(20px)',
        borderBottom: '1px solid var(--color-border)',
        flexShrink: 0,
        zIndex: 100,
        position: 'sticky', top: 0,
      }}>
        {/* Logo */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{
            width: 34, height: 34, borderRadius: 8,
            background: 'linear-gradient(135deg, var(--color-blue) 0%, var(--color-violet) 100%)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: '1rem',
            boxShadow: '0 0 20px rgba(59,130,246,0.4)',
          }}>◈</div>
          <div>
            <p style={{
              fontWeight: 800, fontSize: '0.875rem',
              color: 'var(--color-text-primary)',
              letterSpacing: '-0.02em',
            }}>Research Knowledge Engine</p>
            <p style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)' }}>
              Agentic AI · Explicit Knowledge Graph
            </p>
          </div>
        </div>

        {/* Navigation tabs */}
        <nav style={{
          display: 'flex', gap: 2,
          background: 'var(--color-surface)',
          border: '1px solid var(--color-border)',
          borderRadius: 10,
          padding: '3px',
        }}>
          {NAV_ITEMS.map(item => {
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActivePage(item.id)}
                title={item.desc}
                style={{
                  display: 'flex', alignItems: 'center', gap: 6,
                  padding: '6px 14px',
                  borderRadius: 7,
                  border: 'none',
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  transition: 'all 0.15s ease',
                  background: isActive
                    ? 'linear-gradient(135deg, var(--color-blue), var(--color-blue-dim))'
                    : 'transparent',
                  color: isActive ? '#fff' : 'var(--color-text-muted)',
                  boxShadow: isActive ? '0 2px 12px rgba(59,130,246,0.35)' : 'none',
                }}
                onMouseEnter={e => {
                  if (!isActive) {
                    (e.currentTarget as HTMLElement).style.color = 'var(--color-text-primary)';
                    (e.currentTarget as HTMLElement).style.background = 'var(--color-surface-2)';
                  }
                }}
                onMouseLeave={e => {
                  if (!isActive) {
                    (e.currentTarget as HTMLElement).style.color = 'var(--color-text-muted)';
                    (e.currentTarget as HTMLElement).style.background = 'transparent';
                  }
                }}
              >
                <span style={{ fontSize: '0.85rem' }}>{item.icon}</span>
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Right side badge */}
        <div style={{
          display: 'flex', alignItems: 'center', gap: 6,
          fontSize: '0.68rem', color: 'var(--color-text-muted)',
        }}>
          <span style={{
            width: 7, height: 7, borderRadius: '50%',
            background: 'var(--color-emerald)',
            display: 'inline-block',
            boxShadow: '0 0 8px var(--color-emerald)',
          }} />
          Agentic AI Research
        </div>
      </header>

      {/* ── Page Content ────────────────────────────────────────── */}
      <main style={{
        flex: 1,
        overflow: activePage === 'graph' ? 'hidden' : 'hidden',
        padding: activePage === 'graph' ? 0 : '16px 20px',
        display: 'flex',
        flexDirection: 'column',
      }}>
        <Suspense fallback={<PageSpinner />}>
          {activePage === 'dashboard' && (
            <Dashboard
              onQuerySelect={() => {
                setActivePage('assistant');
              }}
              onNavigate={(page) => setActivePage(page as Page)}
            />
          )}
          {activePage === 'assistant' && (
            <ResearchAssistant />
          )}
          {activePage === 'graph' && (
            <div style={{ flex: 1, height: '100%' }}>
              <KnowledgeGraphPage />
            </div>
          )}
          {activePage === 'ontology' && (
            <OntologyExplorer />
          )}
          {activePage === 'demo' && (
            <DemoPage />
          )}
        </Suspense>
      </main>
    </div>
  );
}

export default App;
