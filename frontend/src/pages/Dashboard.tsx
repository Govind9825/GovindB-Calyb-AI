/**
 * pages/Dashboard.tsx
 * --------------------
 * Overview dashboard for the Agentic AI Research Knowledge Engine.
 * Shows corpus stats, entity distribution, recent papers, and quick-start chips.
 */

import React, { useEffect, useState } from 'react';
import { BookOpen, Network, Share2, AlertCircle, ExternalLink, Zap, Brain, Target, Wrench } from 'lucide-react';
import { fetchStats, fetchPapers } from '../lib/api';
import { getEntityColor, getEntityLabel } from '../lib/entityColors';
import type { StatsData, PaperSummary } from '../types/api';

// ─── Props ─────────────────────────────────────────────────────────────────────

interface DashboardProps {
  onQuerySelect: (query: string) => void;
  onNavigate: (page: string) => void;
}

// ─── Quick-start query chips config ────────────────────────────────────────────

const QUERY_CHIPS: { label: string; icon: React.ReactNode }[] = [
  { label: 'Compare ReAct and Reflexion',                            icon: <Share2 size={13} /> },
  { label: 'How do modern agents implement memory?',                 icon: <Brain size={13} /> },
  { label: 'Which benchmarks evaluate coding agents?',               icon: <Target size={13} /> },
  { label: 'What research gaps exist in multi-agent collaboration?', icon: <AlertCircle size={13} /> },
  { label: 'Suggest a reading path for Agentic AI',                 icon: <BookOpen size={13} /> },
  { label: 'What tools do LLM agents commonly use?',                icon: <Wrench size={13} /> },
];

// ─── Stat Card ─────────────────────────────────────────────────────────────────

interface StatCardProps {
  icon: React.ReactNode;
  value: number | string;
  label: string;
  accentColor: string;
  glowColor: string;
  loading?: boolean;
}

function StatCard({ icon, value, label, accentColor, glowColor, loading }: StatCardProps) {
  const [hovered, setHovered] = useState(false);

  const cardStyle: React.CSSProperties = {
    flex: 1,
    minWidth: 0,
    background: 'var(--color-surface)',
    border: `1px solid ${hovered ? accentColor + '55' : 'var(--color-border)'}`,
    borderRadius: 'var(--radius-lg)',
    padding: '24px',
    display: 'flex',
    flexDirection: 'column',
    gap: '12px',
    position: 'relative',
    overflow: 'hidden',
    cursor: 'default',
    transition: 'all 0.25s ease',
    transform: hovered ? 'translateY(-4px)' : 'translateY(0)',
    boxShadow: hovered
      ? `0 8px 32px ${glowColor}, 0 2px 8px rgba(0,0,0,0.4)`
      : '0 2px 8px rgba(0,0,0,0.3)',
  };

  const iconWrapStyle: React.CSSProperties = {
    width: 44,
    height: 44,
    borderRadius: 'var(--radius-md)',
    background: accentColor + '18',
    border: `1px solid ${accentColor}33`,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    color: accentColor,
  };

  const glowAccentStyle: React.CSSProperties = {
    position: 'absolute',
    top: -30,
    right: -30,
    width: 120,
    height: 120,
    borderRadius: '50%',
    background: glowColor,
    filter: 'blur(40px)',
    opacity: hovered ? 0.6 : 0.25,
    transition: 'opacity 0.25s ease',
    pointerEvents: 'none',
  };

  return (
    <div
      style={cardStyle}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <div style={glowAccentStyle} />
      <div style={iconWrapStyle}>{icon}</div>

      {loading ? (
        <div className="skeleton" style={{ height: 40, width: '60%', borderRadius: 8 }} />
      ) : (
        <div style={{
          fontSize: '2rem',
          fontWeight: 800,
          color: 'var(--color-text-primary)',
          lineHeight: 1,
          letterSpacing: '-0.03em',
        }}>
          {typeof value === 'number' ? value.toLocaleString() : value}
        </div>
      )}

      <div style={{
        fontSize: '0.8rem',
        fontWeight: 500,
        color: 'var(--color-text-secondary)',
        letterSpacing: '0.02em',
      }}>
        {label}
      </div>
    </div>
  );
}

// ─── Paper Card ────────────────────────────────────────────────────────────────

function PaperCard({ paper }: { paper: PaperSummary }) {
  const [hovered, setHovered] = useState(false);

  const authorStr = paper.authors.length > 3
    ? `${paper.authors.slice(0, 3).join(', ')} +${paper.authors.length - 3} more`
    : paper.authors.join(', ');

  return (
    <div
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        background: 'var(--color-surface)',
        border: `1px solid ${hovered ? 'var(--color-border-light)' : 'var(--color-border)'}`,
        borderRadius: 'var(--radius-lg)',
        padding: '20px',
        display: 'flex',
        flexDirection: 'column',
        gap: '10px',
        transition: 'all 0.2s ease',
        boxShadow: hovered ? '0 8px 24px rgba(0,0,0,0.4)' : '0 2px 8px rgba(0,0,0,0.2)',
      }}
    >
      {/* Year badge + venue */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        {paper.year && (
          <span style={{
            background: 'var(--color-blue-glow)',
            color: 'var(--color-blue)',
            border: '1px solid var(--color-blue-border)',
            borderRadius: 'var(--radius-full)',
            padding: '2px 10px',
            fontSize: '0.7rem',
            fontWeight: 700,
            letterSpacing: '0.04em',
          }}>
            {paper.year}
          </span>
        )}
        {paper.venue && (
          <span style={{
            fontSize: '0.7rem',
            color: 'var(--color-text-muted)',
            fontWeight: 500,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
            maxWidth: 160,
          }}>
            {paper.venue}
          </span>
        )}
      </div>

      {/* Title */}
      <div style={{
        fontSize: '0.875rem',
        fontWeight: 700,
        color: 'var(--color-text-primary)',
        lineHeight: 1.4,
        display: '-webkit-box',
        WebkitLineClamp: 2,
        WebkitBoxOrient: 'vertical',
        overflow: 'hidden',
      }}>
        {paper.title}
      </div>

      {/* Authors */}
      <div style={{
        fontSize: '0.75rem',
        color: 'var(--color-text-secondary)',
        overflow: 'hidden',
        textOverflow: 'ellipsis',
        whiteSpace: 'nowrap',
      }}>
        {authorStr || 'Unknown Authors'}
      </div>

      {/* ArXiv link + source count */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 'auto', paddingTop: 4 }}>
        {paper.arxiv_id ? (
          <a
            href={`https://arxiv.org/abs/${paper.arxiv_id}`}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              fontSize: '0.72rem',
              fontWeight: 600,
              color: 'var(--color-blue)',
              textDecoration: 'none',
              transition: 'color 0.15s',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#93C5FD'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--color-blue)'; }}
          >
            <ExternalLink size={11} />
            arXiv:{paper.arxiv_id}
          </a>
        ) : <span />}

        <span style={{
          fontSize: '0.7rem',
          color: 'var(--color-text-muted)',
          background: 'var(--color-surface-2)',
          padding: '2px 8px',
          borderRadius: 'var(--radius-full)',
          border: '1px solid var(--color-border)',
        }}>
          {paper.source_count} sources
        </span>
      </div>
    </div>
  );
}

// ─── Entity Distribution Chart ─────────────────────────────────────────────────

function EntityDistributionChart({ distribution }: { distribution: Record<string, number> }) {
  const sorted = Object.entries(distribution)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 12);
  const max = sorted[0]?.[1] ?? 1;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <style>{`
        @keyframes dash-entity-fill {
          from { width: 0%; opacity: 0; }
          to   { opacity: 1; }
        }
      `}</style>
      {sorted.map(([type, count], idx) => {
        const color = getEntityColor(type);
        const pct = (count / max) * 100;
        return (
          <div key={type} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, width: 168, flexShrink: 0 }}>
              <span style={{
                width: 8, height: 8, borderRadius: '50%',
                background: color, flexShrink: 0,
                boxShadow: `0 0 6px ${color}80`,
              }} />
              <span style={{
                fontSize: '0.8rem',
                color: 'var(--color-text-secondary)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}>
                {getEntityLabel(type)}
              </span>
            </div>

            <div style={{
              flex: 1, height: 8,
              background: 'var(--color-surface-3)',
              borderRadius: 'var(--radius-full)',
              overflow: 'hidden',
            }}>
              <div style={{
                height: '100%',
                width: `${pct}%`,
                borderRadius: 'var(--radius-full)',
                background: `linear-gradient(90deg, ${color}CC, ${color})`,
                animation: `dash-entity-fill 0.8s ${idx * 0.06}s cubic-bezier(0.4,0,0.2,1) both`,
              }} />
            </div>

            <span style={{
              fontSize: '0.8rem',
              fontWeight: 600,
              color: 'var(--color-text-primary)',
              width: 36,
              textAlign: 'right',
              flexShrink: 0,
            }}>
              {count}
            </span>
          </div>
        );
      })}
    </div>
  );
}

// ─── Query Chip ────────────────────────────────────────────────────────────────

function QueryChip({ label, icon, onClick }: { label: string; icon: React.ReactNode; onClick: () => void }) {
  const [hovered, setHovered] = useState(false);

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 8,
        padding: '10px 16px',
        borderRadius: 'var(--radius-full)',
        background: hovered ? 'rgba(59,130,246,0.08)' : 'var(--color-bg-secondary)',
        border: `1px solid ${hovered ? 'rgba(59,130,246,0.4)' : 'var(--color-border)'}`,
        backdropFilter: 'blur(12px)',
        color: hovered ? 'var(--color-blue)' : 'var(--color-text-secondary)',
        fontSize: '0.8rem',
        fontWeight: 500,
        cursor: 'pointer',
        transition: 'all 0.2s ease',
        boxShadow: hovered ? '0 0 16px rgba(59,130,246,0.12)' : 'none',
        fontFamily: 'var(--font-sans)',
        textAlign: 'left',
        width: '100%',
      }}
    >
      <span style={{ color: hovered ? 'var(--color-blue)' : 'var(--color-text-muted)', flexShrink: 0 }}>
        {icon}
      </span>
      {label}
    </button>
  );
}

// ─── Skeleton row helpers ──────────────────────────────────────────────────────

function PaperSkeleton() {
  return (
    <div style={{
      background: 'var(--color-surface)',
      border: '1px solid var(--color-border)',
      borderRadius: 'var(--radius-lg)',
      padding: '20px',
      display: 'flex',
      flexDirection: 'column',
      gap: 10,
    }}>
      <div className="skeleton" style={{ height: 20, width: '40%', borderRadius: 4 }} />
      <div className="skeleton" style={{ height: 14, width: '90%', borderRadius: 4 }} />
      <div className="skeleton" style={{ height: 14, width: '75%', borderRadius: 4 }} />
      <div className="skeleton" style={{ height: 12, width: '55%', borderRadius: 4, marginTop: 4 }} />
    </div>
  );
}

// ─── Section Header ────────────────────────────────────────────────────────────

function SectionHeader({ icon, title, subtitle }: { icon: React.ReactNode; title: string; subtitle?: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, marginBottom: 24 }}>
      <div style={{
        width: 36, height: 36,
        borderRadius: 'var(--radius-md)',
        background: 'var(--color-surface-2)',
        border: '1px solid var(--color-border)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        color: 'var(--color-blue)', flexShrink: 0,
      }}>
        {icon}
      </div>
      <div>
        <h2 style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--color-text-primary)', margin: 0 }}>
          {title}
        </h2>
        {subtitle && (
          <p style={{ fontSize: '0.8rem', color: 'var(--color-text-muted)', margin: '2px 0 0' }}>
            {subtitle}
          </p>
        )}
      </div>
    </div>
  );
}

// ─── Main Dashboard ────────────────────────────────────────────────────────────

export const Dashboard: React.FC<DashboardProps> = ({ onQuerySelect }) => {
  const [stats, setStats] = useState<StatsData | null>(null);
  const [papers, setPapers] = useState<PaperSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [s, p] = await Promise.all([fetchStats(), fetchPapers(12, 0)]);
        setStats(s);
        setPapers(p);
      } catch (err) {
        console.error('Dashboard fetch error:', err);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const researchGapCount = stats?.entity_type_distribution?.ResearchGap ?? 0;

  return (
    <div
      className="animate-fade-in overflow-y-auto"
      style={{ padding: '32px 40px', maxWidth: 1400, margin: '0 auto', width: '100%' }}
    >
      {/* ── Page heading ── */}
      <div style={{ marginBottom: 40 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
          <div style={{
            width: 10, height: 10, borderRadius: '50%',
            background: 'var(--color-blue)',
            boxShadow: '0 0 10px var(--color-blue)',
          }} />
          <span style={{
            fontSize: '0.75rem', fontWeight: 600,
            color: 'var(--color-blue)',
            textTransform: 'uppercase', letterSpacing: '0.1em',
          }}>
            Knowledge Engine
          </span>
        </div>
        <h1 style={{
          fontSize: '2rem', fontWeight: 800,
          color: 'var(--color-text-primary)',
          letterSpacing: '-0.03em', margin: 0,
        }}>
          Research Dashboard
        </h1>
        <p style={{ color: 'var(--color-text-muted)', fontSize: '0.9rem', marginTop: 6 }}>
          Explore Agentic AI knowledge — entities, papers, reasoning gaps.
        </p>
      </div>

      {/* ── Hero stat cards ── */}
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 48 }}>
        <StatCard
          icon={<BookOpen size={20} />}
          value={loading ? '—' : (stats?.papers_indexed ?? 0)}
          label="Papers Indexed"
          accentColor="#F43F5E"
          glowColor="rgba(244,63,94,0.15)"
          loading={loading}
        />
        <StatCard
          icon={<Network size={20} />}
          value={loading ? '—' : (stats?.node_count ?? 0)}
          label="Total Entities"
          accentColor="#3B82F6"
          glowColor="rgba(59,130,246,0.15)"
          loading={loading}
        />
        <StatCard
          icon={<Share2 size={20} />}
          value={loading ? '—' : (stats?.edge_count ?? 0)}
          label="Relationships"
          accentColor="#10B981"
          glowColor="rgba(16,185,129,0.15)"
          loading={loading}
        />
        <StatCard
          icon={<AlertCircle size={20} />}
          value={loading ? '—' : researchGapCount}
          label="Research Gaps"
          accentColor="#F59E0B"
          glowColor="rgba(245,158,11,0.15)"
          loading={loading}
        />
      </div>

      {/* ── Entity distribution + Quick queries ── */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1fr 360px',
        gap: 24,
        marginBottom: 48,
        alignItems: 'start',
      }}>
        {/* Entity distribution */}
        <div style={{
          background: 'var(--color-surface)',
          border: '1px solid var(--color-border)',
          borderRadius: 'var(--radius-lg)',
          padding: '28px',
        }}>
          <SectionHeader
            icon={<Network size={17} />}
            title="Entity Type Distribution"
            subtitle="Breakdown of all knowledge graph node types by count"
          />
          {loading ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {Array.from({ length: 8 }).map((_, i) => (
                <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <div className="skeleton" style={{ width: 160, height: 14, borderRadius: 4, flexShrink: 0 }} />
                  <div className="skeleton" style={{ flex: 1, height: 8, borderRadius: 8 }} />
                  <div className="skeleton" style={{ width: 30, height: 14, borderRadius: 4 }} />
                </div>
              ))}
            </div>
          ) : stats?.entity_type_distribution ? (
            <EntityDistributionChart distribution={stats.entity_type_distribution} />
          ) : (
            <div className="empty-state">
              <Network size={32} />
              <p>No entity data available</p>
            </div>
          )}
        </div>

        {/* Quick-start chips */}
        <div style={{
          background: 'var(--color-surface)',
          border: '1px solid var(--color-border)',
          borderRadius: 'var(--radius-lg)',
          padding: '28px',
        }}>
          <SectionHeader
            icon={<Zap size={17} />}
            title="Quick Queries"
            subtitle="Click any chip to run a pre-built question"
          />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {QUERY_CHIPS.map(({ label, icon }) => (
              <QueryChip
                key={label}
                label={label}
                icon={icon}
                onClick={() => onQuerySelect(label)}
              />
            ))}
          </div>
        </div>
      </div>

      {/* ── Recent papers grid ── */}
      <div style={{
        background: 'var(--color-surface)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-lg)',
        padding: '28px',
      }}>
        <SectionHeader
          icon={<BookOpen size={17} />}
          title="Recent Papers"
          subtitle={loading ? 'Loading…' : `${papers.length} papers in the knowledge base`}
        />
        {loading ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 16 }}>
            {Array.from({ length: 9 }).map((_, i) => <PaperSkeleton key={i} />)}
          </div>
        ) : papers.length > 0 ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 16 }}>
            {papers.map((p) => (
              <PaperCard key={p.id} paper={p} />
            ))}
          </div>
        ) : (
          <div className="empty-state">
            <BookOpen size={40} />
            <p>No papers found in the knowledge base.</p>
          </div>
        )}
      </div>
    </div>
  );
};
