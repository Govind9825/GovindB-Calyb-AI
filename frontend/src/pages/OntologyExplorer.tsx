/**
 * pages/OntologyExplorer.tsx
 * ---------------------------
 * Full-page ontology browser for the Agentic AI Research Knowledge Engine.
 * Sections: Entity Type Cards · Relationship Rules Table · Entity Browser + Detail Panel
 */

import React, { useEffect, useState, useMemo } from 'react';
import {
  Layers, Network, Search, ChevronDown, ChevronUp, X, ArrowRight,
  ArrowLeft, Database, BookOpen, Tag,
} from 'lucide-react';
import { fetchOntology, fetchEntities, fetchEntity } from '../lib/api';
import { getEntityColor, getEntityLabel } from '../lib/entityColors';
import type { OntologyData, EntitySummary, EntityDetail } from '../types/api';

// ─── Props ─────────────────────────────────────────────────────────────────────

interface OntologyExplorerProps {}

// ─── Helpers ───────────────────────────────────────────────────────────────────

/** Colored type badge, pill-shaped */
function TypeBadge({ type, small }: { type: string; small?: boolean }) {
  const color = getEntityColor(type);
  return (
    <span style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: 4,
      padding: small ? '2px 8px' : '3px 10px',
      borderRadius: 9999,
      fontSize: small ? '0.65rem' : '0.72rem',
      fontWeight: 700,
      letterSpacing: '0.04em',
      textTransform: 'uppercase',
      whiteSpace: 'nowrap',
      background: color + '18',
      color: color,
      border: `1px solid ${color}35`,
    }}>
      {getEntityLabel(type)}
    </span>
  );
}

/** Small colored circular letter icon */
function TypeCircle({ type }: { type: string }) {
  const color = getEntityColor(type);
  const label = getEntityLabel(type);
  return (
    <div style={{
      width: 40, height: 40, borderRadius: '50%',
      background: color + '20',
      border: `2px solid ${color}50`,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      fontSize: '0.85rem', fontWeight: 800,
      color: color,
      flexShrink: 0,
      boxShadow: `0 0 10px ${color}30`,
      textTransform: 'uppercase',
    }}>
      {label.charAt(0)}
    </div>
  );
}

/** Section header with icon strip */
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

// ─── Entity Type Card ──────────────────────────────────────────────────────────

function EntityTypeCard({
  type,
  count,
  onClick,
}: {
  type: string;
  count: number;
  onClick?: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const color = getEntityColor(type);

  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        background: 'var(--color-surface)',
        border: `1px solid ${hovered ? color + '55' : 'var(--color-border)'}`,
        borderRadius: 'var(--radius-lg)',
        padding: '20px 18px',
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
        cursor: onClick ? 'pointer' : 'default',
        transition: 'all 0.22s ease',
        transform: hovered ? 'translateY(-3px)' : 'translateY(0)',
        boxShadow: hovered ? `0 6px 24px ${color}25` : '0 2px 6px rgba(0,0,0,0.2)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <TypeCircle type={type} />
        <span style={{
          fontSize: '1.5rem', fontWeight: 800,
          color: 'var(--color-text-primary)',
          letterSpacing: '-0.03em',
        }}>
          {count}
        </span>
      </div>
      <div>
        <div style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--color-text-primary)' }}>
          {getEntityLabel(type)}
        </div>
        <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', marginTop: 2 }}>
          Ontology node class
        </div>
      </div>
    </div>
  );
}

// ─── Relationship Rules Table ──────────────────────────────────────────────────

interface ValidRelation {
  source: string;
  relationship: string;
  target: string;
}

function RelationshipTable({ relations }: { relations: ValidRelation[] }) {
  const [expanded, setExpanded] = useState(false);
  const [sortAsc, setSortAsc] = useState(true);

  const sorted = useMemo(() => {
    return [...relations].sort((a, b) =>
      sortAsc
        ? a.source.localeCompare(b.source)
        : b.source.localeCompare(a.source),
    );
  }, [relations, sortAsc]);

  const visible = expanded ? sorted : sorted.slice(0, 40);

  return (
    <div>
      {/* Table header */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '200px 1fr 200px',
        gap: 12,
        padding: '10px 16px',
        background: 'var(--color-surface-2)',
        borderRadius: 'var(--radius-md)',
        marginBottom: 4,
        alignItems: 'center',
      }}>
        <button
          onClick={() => setSortAsc((x) => !x)}
          style={{
            background: 'none', border: 'none', cursor: 'pointer',
            display: 'flex', alignItems: 'center', gap: 6,
            color: 'var(--color-text-muted)',
            fontSize: '0.72rem', fontWeight: 700,
            letterSpacing: '0.06em', textTransform: 'uppercase',
            fontFamily: 'var(--font-sans)',
          }}
        >
          Source {sortAsc ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
        </button>
        <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--color-text-muted)', letterSpacing: '0.06em', textTransform: 'uppercase', textAlign: 'center' }}>
          Relationship
        </span>
        <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--color-text-muted)', letterSpacing: '0.06em', textTransform: 'uppercase', textAlign: 'right' }}>
          Target
        </span>
      </div>

      {/* Rows */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
        {visible.map((rel, idx) => (
          <RelationshipRow key={idx} rel={rel} />
        ))}
      </div>

      {/* Expand button */}
      {relations.length > 40 && (
        <button
          onClick={() => setExpanded((x) => !x)}
          style={{
            marginTop: 12,
            width: '100%',
            padding: '10px',
            background: 'var(--color-surface-2)',
            border: '1px solid var(--color-border)',
            borderRadius: 'var(--radius-md)',
            color: 'var(--color-text-secondary)',
            fontSize: '0.8rem',
            fontWeight: 600,
            cursor: 'pointer',
            transition: 'all 0.15s',
            fontFamily: 'var(--font-sans)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 6,
          }}
          onMouseEnter={(e) => { e.currentTarget.style.background = 'var(--color-surface-3)'; e.currentTarget.style.color = 'var(--color-text-primary)'; }}
          onMouseLeave={(e) => { e.currentTarget.style.background = 'var(--color-surface-2)'; e.currentTarget.style.color = 'var(--color-text-secondary)'; }}
        >
          {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          {expanded ? 'Show less' : `Show all ${relations.length} rules`}
        </button>
      )}
    </div>
  );
}

function RelationshipRow({ rel }: { rel: ValidRelation }) {
  const [hovered, setHovered] = useState(false);

  return (
    <div
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        display: 'grid',
        gridTemplateColumns: '200px 1fr 200px',
        gap: 12,
        padding: '9px 16px',
        borderRadius: 'var(--radius-md)',
        background: hovered ? 'var(--color-surface-2)' : 'transparent',
        border: `1px solid ${hovered ? 'var(--color-border)' : 'transparent'}`,
        transition: 'all 0.15s',
        alignItems: 'center',
      }}
    >
      <div><TypeBadge type={rel.source} small /></div>

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8 }}>
        <div style={{ flex: 1, height: 1, background: 'var(--color-border)' }} />
        <span style={{
          fontFamily: 'var(--font-mono)',
          fontSize: '0.7rem',
          color: 'var(--color-emerald)',
          background: 'rgba(16,185,129,0.10)',
          border: '1px solid rgba(16,185,129,0.25)',
          borderRadius: 'var(--radius-sm)',
          padding: '2px 8px',
          whiteSpace: 'nowrap',
          fontWeight: 600,
          letterSpacing: '0.03em',
        }}>
          {rel.relationship}
        </span>
        <div style={{ flex: 1, height: 1, background: 'var(--color-border)' }} />
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <TypeBadge type={rel.target} small />
      </div>
    </div>
  );
}

// ─── Entity Browser ────────────────────────────────────────────────────────────

function EntityBrowserRow({
  entity,
  selected,
  onClick,
}: {
  entity: EntitySummary;
  selected: boolean;
  onClick: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const color = getEntityColor(entity.type);
  const active = selected || hovered;

  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        padding: '10px 14px',
        borderRadius: 'var(--radius-md)',
        background: selected ? color + '12' : hovered ? 'var(--color-surface-2)' : 'transparent',
        border: `1px solid ${selected ? color + '40' : hovered ? 'var(--color-border)' : 'transparent'}`,
        cursor: 'pointer',
        transition: 'all 0.15s',
      }}
    >
      {/* Colored type dot */}
      <span style={{
        width: 8, height: 8, borderRadius: '50%',
        background: color, flexShrink: 0,
        boxShadow: active ? `0 0 6px ${color}` : 'none',
      }} />

      {/* Name + description */}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{
          fontSize: '0.85rem',
          fontWeight: 600,
          color: selected ? color : 'var(--color-text-primary)',
          overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
          transition: 'color 0.15s',
        }}>
          {entity.name}
        </div>
        {entity.description && (
          <div style={{
            fontSize: '0.73rem',
            color: 'var(--color-text-muted)',
            overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            marginTop: 2,
          }}>
            {entity.description}
          </div>
        )}
      </div>

      {/* Type badge + source count */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
        <TypeBadge type={entity.type} small />
        <span style={{
          fontSize: '0.68rem',
          color: 'var(--color-text-muted)',
          background: 'var(--color-surface-3)',
          padding: '1px 6px',
          borderRadius: 'var(--radius-full)',
          border: '1px solid var(--color-border)',
          fontWeight: 600,
        }}>
          {entity.source_count}
        </span>
      </div>
    </div>
  );
}

// ─── Entity Detail Panel ───────────────────────────────────────────────────────

function EntityDetailPanel({
  entity,
  onClose,
}: {
  entity: EntitySummary;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<EntityDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const color = getEntityColor(entity.type);

  useEffect(() => {
    setDetail(null);
    setLoadingDetail(true);
    fetchEntity(entity.id)
      .then(setDetail)
      .catch((err) => console.error('Entity detail fetch error:', err))
      .finally(() => setLoadingDetail(false));
  }, [entity.id]);

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        top: 0, right: 0, bottom: 0,
        width: 420,
        left: 'auto',
        background: 'var(--color-surface)',
        borderLeft: `1px solid ${color}40`,
        boxShadow: `-8px 0 40px rgba(0,0,0,0.5)`,
        zIndex: 100,
        display: 'flex',
        flexDirection: 'column',
        animation: 'slideInRight 0.28s cubic-bezier(0.4,0,0.2,1)',
      }}
    >
      <style>{`
        @keyframes slideInRight {
          from { transform: translateX(100%); opacity: 0; }
          to   { transform: translateX(0);   opacity: 1; }
        }
      `}</style>

      {/* Header */}
      <div style={{
        padding: '24px 20px 20px',
        borderBottom: '1px solid var(--color-border)',
        display: 'flex', flexDirection: 'column', gap: 10,
      }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 10 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <TypeBadge type={entity.type} />
            <h3 style={{
              fontSize: '1.1rem', fontWeight: 800,
              color: 'var(--color-text-primary)',
              marginTop: 8, letterSpacing: '-0.02em',
              lineHeight: 1.3,
            }}>
              {entity.name}
            </h3>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'var(--color-surface-2)',
              border: '1px solid var(--color-border)',
              borderRadius: 'var(--radius-md)',
              width: 32, height: 32,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              cursor: 'pointer', color: 'var(--color-text-muted)',
              transition: 'all 0.15s', flexShrink: 0,
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.color = 'var(--color-text-primary)';
              e.currentTarget.style.borderColor = 'var(--color-border-light)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.color = 'var(--color-text-muted)';
              e.currentTarget.style.borderColor = 'var(--color-border)';
            }}
          >
            <X size={15} />
          </button>
        </div>
      </div>

      {/* Body */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '20px' }}>
        {loadingDetail ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="skeleton" style={{ height: 16, borderRadius: 4, width: `${70 + i * 5}%` }} />
            ))}
          </div>
        ) : detail ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
            {/* Description */}
            {detail.description && (
              <div>
                <div style={subheadStyle}>Description</div>
                <p style={{ fontSize: '0.85rem', color: 'var(--color-text-secondary)', lineHeight: 1.6, margin: 0 }}>
                  {detail.description}
                </p>
              </div>
            )}

            {/* Aliases */}
            {detail.aliases && detail.aliases.length > 0 && (
              <div>
                <div style={subheadStyle}>Aliases</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {detail.aliases.map((alias, idx) => (
                    <span key={idx} style={{
                      fontSize: '0.75rem',
                      color: 'var(--color-text-secondary)',
                      background: 'var(--color-surface-2)',
                      border: '1px solid var(--color-border)',
                      padding: '3px 10px',
                      borderRadius: 'var(--radius-full)',
                      fontWeight: 500,
                    }}>
                      {alias}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Properties */}
            {detail.properties && Object.keys(detail.properties).length > 0 && (
              <div>
                <div style={subheadStyle}>Properties</div>
                <div style={{
                  background: 'var(--color-surface-2)',
                  border: '1px solid var(--color-border)',
                  borderRadius: 'var(--radius-md)',
                  overflow: 'hidden',
                }}>
                  {Object.entries(detail.properties).map(([k, v], idx) => (
                    <div key={k} style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      padding: '8px 12px',
                      borderBottom: idx < Object.keys(detail.properties).length - 1 ? '1px solid var(--color-border)' : 'none',
                      gap: 12,
                    }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)', fontWeight: 500 }}>
                        {k.replace(/_/g, ' ')}
                      </span>
                      <span style={{
                        fontSize: '0.75rem',
                        color: 'var(--color-text-primary)',
                        fontWeight: 600,
                        maxWidth: 200,
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}>
                        {String(v)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Sources count */}
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '10px 14px',
              background: 'var(--color-surface-2)',
              border: '1px solid var(--color-border)',
              borderRadius: 'var(--radius-md)',
            }}>
              <BookOpen size={14} style={{ color: 'var(--color-blue)' }} />
              <span style={{ fontSize: '0.8rem', color: 'var(--color-text-secondary)' }}>
                Referenced in <strong style={{ color: 'var(--color-text-primary)' }}>{detail.source_count}</strong> papers
              </span>
            </div>

            {/* Outgoing connections */}
            {detail.outgoing && detail.outgoing.length > 0 && (
              <div>
                <div style={subheadStyle}>
                  Outgoing Connections ({detail.outgoing.length})
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {detail.outgoing.slice(0, 10).map((conn, idx) => (
                    <div key={idx} style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      padding: '7px 10px',
                      background: 'var(--color-surface-2)',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--color-border)',
                    }}>
                      <ArrowRight size={11} style={{ color: 'var(--color-emerald)', flexShrink: 0 }} />
                      <span style={{ fontSize: '0.72rem', color: 'var(--color-emerald)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
                        {conn.relationship}
                      </span>
                      <span style={{ flex: 1, fontSize: '0.78rem', color: 'var(--color-text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {conn.name}
                      </span>
                      <TypeBadge type={conn.type} small />
                    </div>
                  ))}
                  {detail.outgoing.length > 10 && (
                    <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', textAlign: 'center', paddingTop: 4 }}>
                      +{detail.outgoing.length - 10} more connections
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Incoming connections */}
            {detail.incoming && detail.incoming.length > 0 && (
              <div>
                <div style={subheadStyle}>
                  Incoming Connections ({detail.incoming.length})
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {detail.incoming.slice(0, 10).map((conn, idx) => (
                    <div key={idx} style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      padding: '7px 10px',
                      background: 'var(--color-surface-2)',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--color-border)',
                    }}>
                      <ArrowLeft size={11} style={{ color: 'var(--color-violet)', flexShrink: 0 }} />
                      <span style={{ fontSize: '0.72rem', color: 'var(--color-violet)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
                        {conn.relationship}
                      </span>
                      <span style={{ flex: 1, fontSize: '0.78rem', color: 'var(--color-text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {conn.name}
                      </span>
                      <TypeBadge type={conn.type} small />
                    </div>
                  ))}
                  {detail.incoming.length > 10 && (
                    <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', textAlign: 'center', paddingTop: 4 }}>
                      +{detail.incoming.length - 10} more connections
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="empty-state">
            <Database size={28} />
            <p>No detail available</p>
          </div>
        )}
      </div>
    </div>
  );
}

const subheadStyle: React.CSSProperties = {
  fontSize: '0.68rem',
  fontWeight: 700,
  color: 'var(--color-text-muted)',
  textTransform: 'uppercase',
  letterSpacing: '0.08em',
  marginBottom: 8,
};

// ─── Main Component ────────────────────────────────────────────────────────────

export const OntologyExplorer: React.FC<OntologyExplorerProps> = () => {
  const [ontology, setOntology] = useState<OntologyData | null>(null);
  const [entities, setEntities] = useState<EntitySummary[]>([]);
  const [filteredType, setFilteredType] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedEntity, setSelectedEntity] = useState<EntitySummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [entityCounts, setEntityCounts] = useState<Record<string, number>>({});

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [ont, ents] = await Promise.all([fetchOntology(), fetchEntities(undefined, 500)]);
        setOntology(ont);
        setEntities(ents);
        // Count entities per type
        const counts: Record<string, number> = {};
        ents.forEach((e) => {
          counts[e.type] = (counts[e.type] ?? 0) + 1;
        });
        setEntityCounts(counts);
      } catch (err) {
        console.error('OntologyExplorer fetch error:', err);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  // Filter entities by type + search query
  const filteredEntities = useMemo(() => {
    return entities.filter((e) => {
      const matchesType = !filteredType || e.type === filteredType;
      const q = searchQuery.toLowerCase();
      const matchesSearch =
        !q ||
        e.name.toLowerCase().includes(q) ||
        (e.description?.toLowerCase().includes(q) ?? false);
      return matchesType && matchesSearch;
    });
  }, [entities, filteredType, searchQuery]);

  // Unique entity types from loaded entities
  const entityTypes = useMemo(
    () => (ontology?.entity_types ?? []).sort(),
    [ontology],
  );

  // ── Skeleton loaders ───────────────────────────────────────────────────────

  if (loading) {
    return (
      <div style={{ padding: '32px 40px', maxWidth: 1400, margin: '0 auto', width: '100%' }}>
        {/* Heading skeleton */}
        <div style={{ marginBottom: 40 }}>
          <div className="skeleton" style={{ height: 32, width: 300, borderRadius: 6, marginBottom: 10 }} />
          <div className="skeleton" style={{ height: 16, width: 220, borderRadius: 4 }} />
        </div>
        {/* Card grid skeleton */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 48 }}>
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="skeleton" style={{ height: 100, borderRadius: 14 }} />
          ))}
        </div>
        {/* Table skeleton */}
        <div style={{ marginBottom: 48 }}>
          <div className="skeleton" style={{ height: 300, borderRadius: 14 }} />
        </div>
        {/* Browser skeleton */}
        <div className="skeleton" style={{ height: 400, borderRadius: 14 }} />
      </div>
    );
  }

  return (
    <>
      <div
        className="animate-fade-in overflow-y-auto"
        style={{
          padding: '32px 40px',
          maxWidth: 1400,
          margin: '0 auto',
          width: '100%',
          // Push content away from slide-in panel when open
          transition: 'margin-right 0.28s cubic-bezier(0.4,0,0.2,1)',
          marginRight: selectedEntity ? 440 : 'auto',
        }}
      >
        {/* ── Page heading ── */}
        <div style={{ marginBottom: 40 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
            <div style={{
              width: 10, height: 10, borderRadius: '50%',
              background: '#8B5CF6',
              boxShadow: '0 0 10px #8B5CF6',
            }} />
            <span style={{ fontSize: '0.75rem', fontWeight: 600, color: '#8B5CF6', textTransform: 'uppercase', letterSpacing: '0.1em' }}>
              Knowledge Schema
            </span>
          </div>
          <h1 style={{ fontSize: '2rem', fontWeight: 800, color: 'var(--color-text-primary)', letterSpacing: '-0.03em', margin: 0 }}>
            Ontology Explorer
          </h1>
          <p style={{ color: 'var(--color-text-muted)', fontSize: '0.9rem', marginTop: 6 }}>
            Browse entity types, allowed relationship rules, and search the entity catalog.
          </p>
        </div>

        {/* ── Section 1: Entity Type Cards ── */}
        <div style={{
          background: 'var(--color-surface)',
          border: '1px solid var(--color-border)',
          borderRadius: 'var(--radius-lg)',
          padding: '28px',
          marginBottom: 32,
        }}>
          <SectionHeader
            icon={<Layers size={17} />}
            title="Entity Types"
            subtitle={`${entityTypes.length} ontology node classes defined`}
          />
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))',
            gap: 14,
          }}>
            {entityTypes.map((type) => (
              <EntityTypeCard
                key={type}
                type={type}
                count={entityCounts[type] ?? 0}
                onClick={() => {
                  setFilteredType((prev) => prev === type ? '' : type);
                  // Scroll to browser section
                  document.getElementById('entity-browser-section')?.scrollIntoView({ behavior: 'smooth' });
                }}
              />
            ))}
          </div>
        </div>

        {/* ── Section 2: Relationship Rules Table ── */}
        <div style={{
          background: 'var(--color-surface)',
          border: '1px solid var(--color-border)',
          borderRadius: 'var(--radius-lg)',
          padding: '28px',
          marginBottom: 32,
        }}>
          <SectionHeader
            icon={<Network size={17} />}
            title="Relationship Schema"
            subtitle={`${ontology?.valid_relations?.length ?? 0} valid triples defined in the ontology`}
          />
          {ontology?.valid_relations && ontology.valid_relations.length > 0 ? (
            <RelationshipTable relations={ontology.valid_relations} />
          ) : (
            <div className="empty-state">
              <Network size={32} />
              <p>No relationship rules found</p>
            </div>
          )}
        </div>

        {/* ── Section 3: Entity Browser ── */}
        <div
          id="entity-browser-section"
          style={{
            background: 'var(--color-surface)',
            border: '1px solid var(--color-border)',
            borderRadius: 'var(--radius-lg)',
            padding: '28px',
          }}
        >
          <SectionHeader
            icon={<Search size={17} />}
            title="Entity Browser"
            subtitle={`${filteredEntities.length} of ${entities.length} entities shown`}
          />

          {/* Search + filter row */}
          <div style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
            {/* Search input */}
            <div style={{ position: 'relative', flex: 1, minWidth: 220 }}>
              <Search
                size={15}
                style={{
                  position: 'absolute', left: 12, top: '50%',
                  transform: 'translateY(-50%)',
                  color: 'var(--color-text-muted)',
                  pointerEvents: 'none',
                }}
              />
              <input
                className="input"
                type="text"
                placeholder="Search entities by name or description…"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                style={{ paddingLeft: 36 }}
              />
            </div>

            {/* Type filter dropdown */}
            <select
              className="input"
              value={filteredType}
              onChange={(e) => setFilteredType(e.target.value)}
              style={{ width: 200, flexShrink: 0 }}
            >
              <option value="">All Types</option>
              {entityTypes.map((t) => (
                <option key={t} value={t}>
                  {getEntityLabel(t)} ({entityCounts[t] ?? 0})
                </option>
              ))}
            </select>

            {/* Clear filters */}
            {(filteredType || searchQuery) && (
              <button
                className="btn btn-secondary"
                onClick={() => { setFilteredType(''); setSearchQuery(''); }}
              >
                <X size={13} />
                Clear
              </button>
            )}
          </div>

          {/* Active type filter pill */}
          {filteredType && (
            <div style={{ marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)' }}>Filtering by:</span>
              <TypeBadge type={filteredType} />
              <button
                onClick={() => setFilteredType('')}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--color-text-muted)', display: 'flex', alignItems: 'center' }}
              >
                <X size={12} />
              </button>
            </div>
          )}

          {/* Entity list */}
          {filteredEntities.length > 0 ? (
            <div style={{
              maxHeight: 480,
              overflowY: 'auto',
              display: 'flex',
              flexDirection: 'column',
              gap: 3,
              paddingRight: 4,
            }}>
              {filteredEntities.map((entity) => (
                <EntityBrowserRow
                  key={entity.id}
                  entity={entity}
                  selected={selectedEntity?.id === entity.id}
                  onClick={() => setSelectedEntity((prev) => prev?.id === entity.id ? null : entity)}
                />
              ))}
            </div>
          ) : (
            <div className="empty-state" style={{ padding: '48px 0' }}>
              <Tag size={32} />
              <p>No entities match your search or filter.</p>
            </div>
          )}
        </div>
      </div>

      {/* ── Entity detail side panel ── */}
      {selectedEntity && (
        <EntityDetailPanel
          entity={selectedEntity}
          onClose={() => setSelectedEntity(null)}
        />
      )}
    </>
  );
};
