/**
 * pages/KnowledgeGraphPage.tsx
 * ----------------------------
 * Full-screen, interactive knowledge graph explorer.
 * Redesigned into a navigation-first experience.
 */

import React, { useEffect, useState, useCallback, useRef } from 'react';
import {
  fetchFullGraph,
  fetchEntitySubgraph,
  searchEntities,
  fetchPapers,
  fetchPaperNeighborsInitial,
  fetchPaperNeighborsPaginated,
} from '../lib/api';
import { GraphCanvas } from '../components/GraphCanvas';
import { getEntityColor, getEntityLabel, ENTITY_COLORS } from '../lib/entityColors';
import type { GraphData, GraphNode, SearchResult, CytoscapeNode, CytoscapeEdge, PaperSummary } from '../types/api';

// ── Types ──────────────────────────────────────────────────────────────────────

interface KnowledgeGraphPageProps {
  highlightedNodes?: string[];
  highlightedEdges?: string[];
}

const LAYOUT_OPTIONS = [
  { value: 'cose',         label: 'Force-directed' },
  { value: 'breadthfirst', label: 'Breadth-first' },
  { value: 'circle',       label: 'Circle' },
  { value: 'concentric',   label: 'Concentric' },
  { value: 'grid',         label: 'Grid' },
];

const ALL_ENTITY_TYPES = Object.keys(ENTITY_COLORS);

// ── Inline style constants ─────────────────────────────────────────────────────

const TOOLBAR_STYLE: React.CSSProperties = {
  position: 'relative',
  zIndex: 30,
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
  padding: '10px 18px',
  background: 'rgba(255, 255, 255, 0.85)',
  backdropFilter: 'blur(18px)',
  WebkitBackdropFilter: 'blur(18px)',
  borderBottom: '1px solid var(--color-border)',
  boxShadow: '0 4px 24px rgba(148, 163, 184, 0.06)',
  flexShrink: 0,
};

const INPUT_STYLE: React.CSSProperties = {
  flex: '1 1 260px',
  minWidth: 0,
  maxWidth: 380,
  height: 36,
  padding: '0 14px 0 38px',
  background: 'var(--color-bg-secondary)',
  border: '1px solid var(--color-border)',
  borderRadius: 10,
  color: 'var(--color-text-primary)',
  fontSize: '0.875rem',
  outline: 'none',
  transition: 'border-color 0.2s',
  fontFamily: 'Inter, sans-serif',
};

const SELECT_STYLE: React.CSSProperties = {
  height: 36,
  padding: '0 10px',
  background: 'var(--color-bg-secondary)',
  border: '1px solid var(--color-border)',
  borderRadius: 10,
  color: 'var(--color-text-secondary)',
  fontSize: '0.8rem',
  outline: 'none',
  cursor: 'pointer',
  fontFamily: 'Inter, sans-serif',
  minWidth: 130,
};

const BADGE_STYLE: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  padding: '4px 12px',
  background: 'rgba(59,130,246,0.12)',
  border: '1px solid rgba(59,130,246,0.25)',
  borderRadius: 20,
  fontSize: '0.75rem',
  color: '#93C5FD',
  fontWeight: 600,
  whiteSpace: 'nowrap',
  fontFamily: 'Inter, sans-serif',
};

// ── Component ──────────────────────────────────────────────────────────────────

export const KnowledgeGraphPage: React.FC<KnowledgeGraphPageProps> = ({
  highlightedNodes = [],
  highlightedEdges = [],
}) => {
  // ── State ──────────────────────────────────────────────────────
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], edges: [] });
  const [filteredData, setFilteredData] = useState<GraphData>({ nodes: [], edges: [] });
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [filterType, setFilterType] = useState<string>('ALL');
  const [selectedLayout, setSelectedLayout] = useState<string>('cose');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [searchOpen, setSearchOpen] = useState<boolean>(false);
  const [expandingId, setExpandingId] = useState<string | null>(null);
  const [panelVisible, setPanelVisible] = useState<boolean>(false);

  // Redesign: Navigation-First parameters
  const [viewMode, setViewMode] = useState<'selector' | 'focused' | 'full'>('selector');
  const [centerPaperId, setCenterPaperId] = useState<string | null>(null);
  const [allPapers, setAllPapers] = useState<PaperSummary[]>([]);
  const [dropdownSearch, setDropdownSearch] = useState<string>('');
  const [dropdownOpen, setDropdownOpen] = useState<boolean>(false);
  
  const [relationshipCounts, setRelationshipCounts] = useState<Record<string, number>>({});

  const [papersOnly, setPapersOnly] = useState<boolean>(true);
  const [expandedRelations, setExpandedRelations] = useState<Record<string, string[]>>({});

  const handleToggleRelation = useCallback((nodeId: string, rel: string) => {
    setExpandedRelations(prev => {
      const current = prev[nodeId] || [];
      const updated = current.includes(rel)
        ? current.filter(r => r !== rel)
        : [...current, rel];
      return { ...prev, [nodeId]: updated };
    });
  }, []);

  const searchRef = useRef<HTMLDivElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const searchDebounce = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ── Load Paper list for dropdown ────────────────────────────────
  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchPapers(2000)
      .then((papers) => {
        setAllPapers(papers);
        setLoading(false);
      })
      .catch((err) => {
        setError(err?.message ?? 'Failed to load papers list');
        setLoading(false);
      });
  }, []);

  // ── Close combobox on outside click ──────────────────────
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  // ── handleCenterPaper ──────────────────────────────────────────
  const handleCenterPaper = useCallback(async (paperId: string) => {
    setLoading(true);
    setError(null);
    setSelectedNode(null);
    try {
      const res = await fetchPaperNeighborsInitial(paperId);
      
      const nodes: CytoscapeNode[] = [...res.nodes];
      const edges: CytoscapeEdge[] = [...res.edges];
      const initialOffsets: Record<string, number> = {};

      // Create dummy ShowMore nodes for relationship types with > 10 connected nodes
      Object.entries(res.counts).forEach(([rel, count]) => {
        if (count > 10) {
          const showMoreId = `show-more-${paperId}-${rel}`;
          nodes.push({
            data: {
              id: showMoreId,
              label: `+ ${count - 10} More`,
              type: 'ShowMore' as any,
              relationship: rel,
              paperId: paperId,
              offset: 10,
            }
          });
          edges.push({
            data: {
              id: `edge-${showMoreId}`,
              source: paperId,
              target: showMoreId,
              relationship: 'SHOW_MORE' as any,
              label: '',
              confidence: 1.0,
            }
          });
          initialOffsets[rel] = 10;
        }
      });

      setRelationshipCounts(res.counts);
      setCenterPaperId(paperId);
      setGraphData({ nodes, edges });
      setViewMode('focused');
    } catch (err: any) {
      setError(err?.message ?? 'Failed to load paper neighborhood');
    } finally {
      setLoading(false);
    }
  }, []);

  // ── handleShowMore ─────────────────────────────────────────────
  const handleShowMore = useCallback(async (
    nodeId: string,
    relationship: string,
    paperId: string,
    offset: number
  ) => {
    if (expandingId) return;
    setExpandingId(nodeId);
    try {
      const res = await fetchPaperNeighborsPaginated(paperId, relationship, 10, offset);

      setGraphData(prev => {
        const cleanNodes = prev.nodes.filter(n => n.data.id !== nodeId);
        const cleanEdges = prev.edges.filter(e => e.data.target !== nodeId);

        const existingNodeIds = new Set(cleanNodes.map(n => n.data.id));
        const existingEdgeIds = new Set(cleanEdges.map(e => e.data.id));

        const newNodes = res.nodes.filter(n => !existingNodeIds.has(n.data.id));
        const newEdges = res.edges.filter(e => !existingEdgeIds.has(e.data.id));

        const nextNodes = [...cleanNodes, ...newNodes];
        const nextEdges = [...cleanEdges, ...newEdges];

        const nextOffset = offset + res.nodes.length;
        const total = relationshipCounts[relationship] || 0;

        if (nextOffset < total && res.has_more) {
          nextNodes.push({
            data: {
              id: nodeId,
              label: `+ ${total - nextOffset} More`,
              type: 'ShowMore' as any,
              relationship,
              paperId,
              offset: nextOffset,
            }
          });
          nextEdges.push({
            data: {
              id: `edge-${nodeId}`,
              source: paperId,
              target: nodeId,
              relationship: 'SHOW_MORE' as any,
              label: '',
              confidence: 1.0,
            }
          });
        }

        return { nodes: nextNodes, edges: nextEdges };
      });
    } catch (err) {
      console.error('Failed to load more neighbors', err);
    } finally {
      setExpandingId(null);
    }
  }, [expandingId, relationshipCounts]);

  // ── handleLoadFullGraph ────────────────────────────────────────
  const handleLoadFullGraph = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchFullGraph();
      setGraphData(data);
      setViewMode('full');
    } catch (err: any) {
      setError(err?.message ?? 'Failed to load full graph');
    } finally {
      setLoading(false);
    }
  }, []);

  // ── Derived filtered data ───────────────────────────────────────
  useEffect(() => {
    if (viewMode === 'focused' || viewMode === 'full') {
      if (filterType === 'ALL') {
        setFilteredData(graphData);
      } else {
        const nodes = graphData.nodes.filter(
          n => n.data.type === filterType || n.data.id === centerPaperId || (n.data.type as string) === 'ShowMore'
        );
        const nodeIds = new Set(nodes.map(n => n.data.id));
        const edges = graphData.edges.filter(
          e => nodeIds.has(e.data.source) && nodeIds.has(e.data.target)
        );
        setFilteredData({ nodes, edges });
      }
    }
  }, [graphData, filterType, viewMode, centerPaperId]);

  // ── Selected node → panel ───────────────────────────────────────
  useEffect(() => {
    if (selectedNode) {
      setPanelVisible(true);
    } else {
      setPanelVisible(false);
    }
  }, [selectedNode]);

  // ── Search debounce ─────────────────────────────────────────────
  useEffect(() => {
    if (searchDebounce.current) clearTimeout(searchDebounce.current);
    if (!searchQuery.trim()) {
      setSearchResults([]);
      setSearchOpen(false);
      return;
    }
    searchDebounce.current = setTimeout(async () => {
      try {
        const results = await searchEntities(searchQuery.trim(), undefined, 12);
        setSearchResults(results);
        setSearchOpen(true);
      } catch {
        setSearchResults([]);
      }
    }, 280);
    return () => { if (searchDebounce.current) clearTimeout(searchDebounce.current); };
  }, [searchQuery]);

  // ── Close search dropdown on outside click ──────────────────────
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  // ── handleExpandNode ────────────────────────────────────────────
  const handleExpandNode = useCallback(async (nodeId: string) => {
    if (expandingId === nodeId) return;
    setExpandingId(nodeId);

    try {
      const subgraph = await fetchEntitySubgraph(nodeId, 2);

      setGraphData(prev => {
        const existingNodeIds = new Set(prev.nodes.map(n => n.data.id));
        const existingEdgeIds = new Set(prev.edges.map(e => e.data.id));

        const newNodes: CytoscapeNode[] = subgraph.nodes.filter(
          n => !existingNodeIds.has(n.data.id)
        );
        const newEdges: CytoscapeEdge[] = subgraph.edges.filter(
          e => !existingEdgeIds.has(e.data.id)
        );

        if (newNodes.length === 0 && newEdges.length === 0) return prev;

        return {
          nodes: [...prev.nodes, ...newNodes],
          edges: [...prev.edges, ...newEdges],
        };
      });
    } catch (err) {
      console.warn('Failed to expand node', nodeId, err);
    } finally {
      setExpandingId(null);
    }
  }, [expandingId]);

  // ── Search result click → select node ──────────────────────────
  const handleSearchSelect = useCallback((result: SearchResult) => {
    setSearchQuery(result.name);
    setSearchOpen(false);

    const found = graphData.nodes.find(n => n.data.id === result.id);
    if (found) {
      setSelectedNode(found.data);
    }
  }, [graphData]);

  // ── Node Selection with center navigation ─────────────────────
  const handleSelectNode = useCallback((node: GraphNode | null) => {
    setSelectedNode(node);
    if (node && node.type === 'Paper' && node.id !== centerPaperId && viewMode === 'focused') {
      handleCenterPaper(node.id);
    }
  }, [centerPaperId, viewMode, handleCenterPaper]);

  // ── Stats ───────────────────────────────────────────────────────
  const paperCount = graphData.nodes.filter(n => n.data.type === 'Paper').length;
  const totalNodes = filteredData.nodes.filter(n => (n.data.type as string) !== 'ShowMore').length;
  const totalEdges = filteredData.edges.filter(e => (e.data.relationship as string) !== 'SHOW_MORE').length;

  // ── WELCOME SCREEN (Selector View) ──────────────────────────────
  if (viewMode === 'selector') {
    const filteredPapers = allPapers.filter(paper => {
      const q = dropdownSearch.toLowerCase();
      return (
        paper.title.toLowerCase().includes(q) ||
        paper.authors.some(a => a.toLowerCase().includes(q)) ||
        (paper.year && String(paper.year).includes(q))
      );
    });

    return (
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        width: '100%',
        height: '100%',
        background: 'radial-gradient(circle at center, #F1F5F9 0%, #F8FAFC 100%)',
        color: 'var(--color-text-primary)',
        padding: '24px',
        position: 'relative',
        overflowY: 'auto'
      }}>
        <div style={{
          position: 'absolute',
          width: '500px',
          height: '500px',
          borderRadius: '50%',
          background: 'rgba(59, 130, 246, 0.04)',
          filter: 'blur(80px)',
          zIndex: 1,
          pointerEvents: 'none'
        }} />

        <div style={{
          width: '100%',
          maxWidth: '580px',
          background: 'rgba(255, 255, 255, 0.65)',
          border: '1px solid rgba(255, 255, 255, 0.7)',
          borderRadius: '20px',
          padding: '40px',
          boxShadow: '0 20px 50px rgba(148, 163, 184, 0.08)',
          backdropFilter: 'blur(20px)',
          zIndex: 2,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center'
        }}>
          <div style={{
            width: '64px',
            height: '64px',
            borderRadius: '16px',
            background: 'linear-gradient(135deg, #3B82F6 0%, #6366F1 100%)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '24px',
            boxShadow: '0 0 20px rgba(99, 102, 241, 0.4)'
          }}>
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2">
              <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
              <polyline points="3.27 6.96 12 12.01 20.73 6.96"/>
              <line x1="12" y1="22.08" x2="12" y2="12"/>
            </svg>
          </div>

          <h1 style={{
            fontSize: '1.8rem',
            fontWeight: 800,
            background: 'linear-gradient(135deg, #0F172A 0%, #475569 100%)',
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent',
            marginBottom: '10px',
            letterSpacing: '-0.02em'
          }}>
            Research Knowledge Explorer
          </h1>
          <p style={{
            fontSize: '0.92rem',
            color: '#475569',
            lineHeight: 1.5,
            marginBottom: '32px',
            maxWidth: '440px'
          }}>
            Navigate the explicit knowledge graph of Agentic AI research threads. Select a paper to begin focused, Wikipedia-style relationship browsing.
          </p>

          <div ref={dropdownRef} style={{ position: 'relative', width: '100%', marginBottom: '24px' }}>
            <div style={{ position: 'relative' }}>
              <input
                type="text"
                placeholder="Search papers by title or author..."
                value={dropdownSearch}
                onChange={e => {
                  setDropdownSearch(e.target.value);
                  setDropdownOpen(true);
                }}
                onFocus={() => setDropdownOpen(true)}
                style={{
                  width: '100%',
                  height: '48px',
                  padding: '0 16px 0 44px',
                  background: 'var(--color-bg-secondary)',
                  border: '1px solid var(--color-border)',
                  borderRadius: '12px',
                  color: 'var(--color-text-primary)',
                  fontSize: '0.95rem',
                  outline: 'none',
                  transition: 'all 0.2s',
                  boxShadow: dropdownOpen ? '0 0 0 2px rgba(59, 130, 246, 0.2)' : 'none',
                  borderColor: dropdownOpen ? 'rgba(59, 130, 246, 0.4)' : 'var(--color-border)'
                }}
              />
              <svg style={{
                position: 'absolute', left: 14, top: '50%', transform: 'translateY(-50%)',
                width: 18, height: 18, pointerEvents: 'none'
              }} viewBox="0 0 24 24" fill="none" stroke="#64748B" strokeWidth="2.5">
                <circle cx="11" cy="11" r="8"/>
                <line x1="21" y1="21" x2="16.65" y2="16.65"/>
              </svg>
            </div>

            {dropdownOpen && (
              <div style={{
                position: 'absolute',
                top: 'calc(100% + 8px)',
                left: 0,
                right: 0,
                background: 'rgba(255, 255, 255, 0.98)',
                border: '1px solid var(--color-border)',
                borderRadius: '12px',
                boxShadow: '0 20px 40px rgba(148, 163, 184, 0.15)',
                backdropFilter: 'blur(16px)',
                zIndex: 100,
                maxHeight: '260px',
                overflowY: 'auto',
                padding: '6px'
              }}>
                {filteredPapers.length > 0 ? (
                  filteredPapers.map(paper => (
                    <div
                      key={paper.id}
                      onClick={() => {
                        handleCenterPaper(paper.id);
                        setDropdownOpen(false);
                      }}
                      style={{
                        padding: '10px 14px',
                        cursor: 'pointer',
                        borderRadius: '8px',
                        transition: 'background 0.15s',
                        textAlign: 'left'
                      }}
                      onMouseEnter={e => (e.currentTarget.style.background = 'rgba(59, 130, 246, 0.15)')}
                      onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                    >
                       <div style={{ color: 'var(--color-text-primary)', fontSize: '0.85rem', fontWeight: 600, marginBottom: '2px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {paper.title}
                      </div>
                      <div style={{ color: '#64748B', fontSize: '0.72rem' }}>
                        {paper.authors.slice(0, 2).join(', ')} {paper.authors.length > 2 ? 'et al.' : ''} &middot; {paper.year}
                      </div>
                    </div>
                  ))
                ) : (
                  <div style={{ padding: '12px', color: '#64748B', fontSize: '0.82rem' }}>
                    No papers found matching query
                  </div>
                )}
              </div>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', width: '100%', margin: '12px 0' }}>
            <div style={{ flex: 1, height: '1px', background: 'var(--color-border)' }} />
            <span style={{ margin: '0 16px', fontSize: '0.75rem', color: '#475569', textTransform: 'uppercase', letterSpacing: '0.05em' }}>or</span>
            <div style={{ flex: 1, height: '1px', background: 'var(--color-border)' }} />
          </div>

          <button
            onClick={handleLoadFullGraph}
            style={{
              padding: '12px 24px',
              background: 'var(--color-bg-secondary)',
              border: '1px solid var(--color-border)',
              borderRadius: '12px',
              color: 'var(--color-text-secondary)',
              fontSize: '0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'all 0.2s',
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '8px'
            }}
            onMouseEnter={e => {
              e.currentTarget.style.background = 'var(--color-surface-2)';
              e.currentTarget.style.borderColor = 'var(--color-blue)';
              e.currentTarget.style.color = 'var(--color-text-primary)';
            }}
            onMouseLeave={e => {
              e.currentTarget.style.background = 'var(--color-bg-secondary)';
              e.currentTarget.style.borderColor = 'var(--color-border)';
              e.currentTarget.style.color = 'var(--color-text-secondary)';
            }}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10" />
              <line x1="2" y1="12" x2="22" y2="12" />
              <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
            </svg>
            Load Entire Knowledge Graph
          </button>
          <span style={{ fontSize: '0.72rem', color: '#475569', marginTop: '8px' }}>
            May be slow for large datasets
          </span>
        </div>
      </div>
    );
  }

  // ── MAIN EXPLORER VIEW ──────────────────────────────────────────
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        width: '100%',
        height: '100%',
        background: 'var(--color-bg)',
        overflow: 'hidden',
        fontFamily: 'Inter, sans-serif',
        position: 'relative',
      }}
    >
      {/* ── Toolbar ─────────────────────────────────────────── */}
      <div style={TOOLBAR_STYLE}>
        {/* selector back button */}
        <button
          onClick={() => {
            setViewMode('selector');
            setCenterPaperId(null);
            setGraphData({ nodes: [], edges: [] });
            setSelectedNode(null);
          }}
          title="Back to Selector"
          style={{
            height: 36,
            padding: '0 12px',
            background: 'var(--color-bg-secondary)',
            border: '1px solid var(--color-border)',
            borderRadius: 10,
            color: 'var(--color-text-secondary)',
            fontSize: '0.8rem',
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            cursor: 'pointer',
            fontFamily: 'Inter, sans-serif',
            transition: 'background 0.2s',
          }}
          onMouseEnter={e => e.currentTarget.style.background = 'var(--color-surface-2)'}
          onMouseLeave={e => e.currentTarget.style.background = 'var(--color-bg-secondary)'}
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            <line x1="19" y1="12" x2="5" y2="12" />
            <polyline points="12 19 5 12 12 5" />
          </svg>
          Selector
        </button>

        {/* Search box */}
        <div ref={searchRef} style={{ position: 'relative', flex: '1 1 260px', maxWidth: 380 }}>
          <svg
            style={{
              position: 'absolute', left: 11, top: '50%', transform: 'translateY(-50%)',
              width: 15, height: 15, pointerEvents: 'none',
            }}
            viewBox="0 0 24 24" fill="none" stroke="#64748B" strokeWidth="2.5"
          >
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>

          <input
            id="kg-search-input"
            type="text"
            placeholder="Search nodes..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            onFocus={() => searchResults.length > 0 && setSearchOpen(true)}
            style={INPUT_STYLE}
            autoComplete="off"
          />

          {searchOpen && searchResults.length > 0 && (
            <div
              style={{
                position: 'absolute',
                top: 'calc(100% + 6px)',
                left: 0,
                right: 0,
                background: 'rgba(10, 16, 30, 0.97)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: 10,
                boxShadow: '0 16px 48px rgba(0,0,0,0.7)',
                backdropFilter: 'blur(12px)',
                zIndex: 100,
                overflow: 'hidden',
                maxHeight: 360,
                overflowY: 'auto',
              }}
            >
              {searchResults.map((result) => {
                const color = getEntityColor(result.type);
                return (
                  <div
                    key={result.id}
                    onClick={() => handleSearchSelect(result)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 10,
                      padding: '9px 14px',
                      cursor: 'pointer',
                      borderBottom: '1px solid rgba(255,255,255,0.04)',
                      transition: 'background 0.15s',
                    }}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.06)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                  >
                    <span style={{
                      width: 8, height: 8, borderRadius: '50%',
                      background: color, flexShrink: 0,
                    }} />
                    <div style={{ minWidth: 0 }}>
                      <div style={{
                        color: '#E2E8F0', fontSize: '0.82rem', fontWeight: 600,
                        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                      }}>
                        {result.name}
                      </div>
                      <div style={{ color: '#4A5E7A', fontSize: '0.68rem', marginTop: 1 }}>
                        {getEntityLabel(result.type)}
                      </div>
                    </div>
                    <div style={{
                      marginLeft: 'auto', flexShrink: 0,
                      fontSize: '0.65rem', color: '#2D3F58',
                    }}>
                      {(result.score * 100).toFixed(0)}%
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Type filter */}
        <select
          id="kg-type-filter"
          value={filterType}
          onChange={e => setFilterType(e.target.value)}
          style={SELECT_STYLE}
        >
          <option value="ALL">All Types</option>
          {ALL_ENTITY_TYPES.map(type => (
            <option key={type} value={type}>{getEntityLabel(type)}</option>
          ))}
        </select>

        {/* Layout selector */}
        <select
          id="kg-layout-select"
          value={selectedLayout}
          onChange={e => setSelectedLayout(e.target.value)}
          style={SELECT_STYLE}
        >
          {LAYOUT_OPTIONS.map(opt => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>

        {/* Focus on Papers Checkbox (Only in full view) */}
        {viewMode === 'full' && (
          <label style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            cursor: 'pointer',
            userSelect: 'none',
            fontSize: '0.8rem',
            color: '#CBD5E1',
            marginRight: '8px',
            fontFamily: 'Inter, sans-serif',
          }}>
            <input
              type="checkbox"
              checked={papersOnly}
              onChange={e => {
                setPapersOnly(e.target.checked);
                if (!e.target.checked) {
                  setExpandedRelations({});
                }
              }}
              style={{
                cursor: 'pointer',
                accentColor: '#3B82F6',
                width: '15px',
                height: '15px',
              }}
            />
            <span>Focus on Papers</span>
          </label>
        )}

        {/* Node/edge count badge */}
        <div style={BADGE_STYLE}>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none"
            stroke="currentColor" strokeWidth="2.5">
            <circle cx="12" cy="12" r="4" />
            <circle cx="4" cy="6" r="2.5" />
            <circle cx="20" cy="6" r="2.5" />
            <circle cx="4" cy="18" r="2.5" />
            <circle cx="20" cy="18" r="2.5" />
            <line x1="8" y1="12" x2="6.5" y2="7.5" />
            <line x1="16" y1="12" x2="17.5" y2="7.5" />
            <line x1="8" y1="12" x2="6.5" y2="16.5" />
            <line x1="16" y1="12" x2="17.5" y2="16.5" />
          </svg>
          <span>{totalNodes.toLocaleString()} nodes</span>
          <span style={{ color: '#1D3557' }}>·</span>
          <span>{totalEdges.toLocaleString()} edges</span>
        </div>

        {/* Loading spinner */}
        {loading && (
          <div style={{
            width: 20, height: 20, borderRadius: '50%', flexShrink: 0,
            border: '2px solid rgba(59,130,246,0.3)',
            borderTopColor: '#3B82F6',
            animation: 'kg-spin 0.7s linear infinite',
          }} />
        )}
      </div>

      {/* ── Main area ────────────────────────────────────────── */}
      <div style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>

        {/* Loading overlay */}
        {loading && graphData.nodes.length === 0 && (
          <div style={{
            position: 'absolute', inset: 0, zIndex: 20,
            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
            background: 'rgba(6,11,24,0.85)',
            gap: 16,
          }}>
            <div style={{
              width: 40, height: 40, borderRadius: '50%',
              border: '3px solid rgba(59,130,246,0.2)',
              borderTopColor: '#3B82F6',
              animation: 'kg-spin 0.7s linear infinite',
            }} />
            <p style={{ color: '#4A5E7A', fontSize: '0.875rem' }}>Loading knowledge graph...</p>
          </div>
        )}

        {/* Error overlay */}
        {error && (
          <div style={{
            position: 'absolute', inset: 0, zIndex: 20,
            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
            gap: 12,
          }}>
            <div style={{
              padding: '16px 28px',
              background: 'rgba(239,68,68,0.1)',
              border: '1px solid rgba(239,68,68,0.3)',
              borderRadius: 12,
              color: '#FCA5A5',
              fontSize: '0.875rem',
              textAlign: 'center',
            }}>
              <div style={{ fontWeight: 700, marginBottom: 4 }}>Failed to load graph</div>
              <div style={{ color: '#94A3B8', fontSize: '0.78rem' }}>{error}</div>
            </div>
          </div>
        )}

        {/* Graph Canvas */}
        {!error && (
          <GraphCanvas
            graphData={filteredData}
            highlightedNodes={highlightedNodes}
            highlightedEdges={highlightedEdges}
            onSelectNode={handleSelectNode}
            onExpandNode={handleExpandNode}
            onShowMore={handleShowMore}
            filterType={filterType}
            layout={selectedLayout}
          />
        )}

        {/* Expanding node indicator */}
        {expandingId && (
          <div style={{
            position: 'absolute', top: 16, left: '50%', transform: 'translateX(-50%)',
            zIndex: 50,
            display: 'flex', alignItems: 'center', gap: 8,
            background: 'rgba(255, 255, 255, 0.9)',
            border: '1px solid rgba(59,130,246,0.3)',
            borderRadius: 20,
            backdropFilter: 'blur(12px)',
            color: '#93C5FD',
            fontSize: '0.78rem',
            fontWeight: 600,
          }}>
            <div style={{
              width: 12, height: 12, borderRadius: '50%',
              border: '2px solid rgba(147,197,253,0.3)',
              borderTopColor: '#93C5FD',
              animation: 'kg-spin 0.7s linear infinite',
            }} />
            Expanding subgraph...
          </div>
        )}

        {/* ── Side Panel ─────────────────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            top: 0,
            right: 0,
            bottom: 0,
            width: 380,
            zIndex: 40,
            transform: panelVisible ? 'translateX(0)' : 'translateX(100%)',
            transition: 'transform 0.32s cubic-bezier(0.22, 1, 0.36, 1)',
            display: 'flex',
            background: 'rgba(255, 255, 255, 0.96)',
            borderLeft: '1px solid var(--color-border)',
            backdropFilter: 'blur(20px)',
            WebkitBackdropFilter: 'blur(20px)',
            boxShadow: '-8px 0 40px rgba(0,0,0,0.5)',
          }}
        >
          {selectedNode && (
            <NodeDetailPanel
              node={selectedNode}
              graphData={graphData}
              onClose={() => setSelectedNode(null)}
              onExpand={handleExpandNode}
              expanding={expandingId === selectedNode.id}
              papersOnly={papersOnly}
              expandedRelations={expandedRelations}
              onToggleRelation={handleToggleRelation}
            />
          )}
        </div>

        {/* ── Bottom stats strip ─────────────────────────────── */}
        <div style={{
          position: 'absolute',
          bottom: 16,
          left: '50%',
          transform: 'translateX(-50%)',
          zIndex: 20,
          pointerEvents: 'none',
          display: 'flex',
          alignItems: 'center',
          gap: 16,
          background: 'rgba(255,255,255,0.85)',
          border: '1px solid var(--color-border)',
          borderRadius: 20,
          backdropFilter: 'blur(10px)',
          fontSize: '0.73rem',
          color: '#4A5E7A',
          fontWeight: 500,
          whiteSpace: 'nowrap',
        }}>
          <StatItem icon="node" value={totalNodes} label="nodes" color="#3B82F6" />
          <StatDot />
          <StatItem icon="edge" value={totalEdges} label="edges" color="#6366F1" />
          <StatDot />
          <StatItem icon="paper" value={paperCount} label="papers" color="#F43F5E" />
        </div>
      </div>

      {/* ── Spin keyframes injected via style tag ─────────── */}
      <style>{`
        @keyframes kg-spin {
          from { transform: rotate(0deg); }
          to   { transform: rotate(360deg); }
        }
        @keyframes kg-panel-pop-in {
          from { opacity: 0; transform: translateY(6px); }
          to   { opacity: 1; transform: translateY(0); }
        }
        #kg-search-input:focus {
          border-color: rgba(59,130,246,0.5) !important;
          background: rgba(59,130,246,0.06) !important;
        }
        #kg-type-filter:focus,
        #kg-layout-select:focus {
          border-color: rgba(99,102,241,0.5);
        }
        .kg-tag-pill {
          display: inline-block;
          padding: 2px 9px;
          border-radius: 20px;
          font-size: 0.65rem;
          font-weight: 700;
          letter-spacing: 0.04em;
          text-transform: uppercase;
        }
        .kg-conn-row {
          display: flex;
          align-items: flex-start;
          gap: 8px;
          padding: 7px 0;
          border-bottom: 1px solid rgba(255,255,255,0.04);
          cursor: default;
          transition: background 0.12s;
          border-radius: 6px;
        }
        .kg-conn-row:hover {
          background: rgba(255,255,255,0.03);
        }
        .kg-section-heading {
          font-size: 0.65rem;
          font-weight: 700;
          letter-spacing: 0.1em;
          text-transform: uppercase;
          color: #2D3F58;
          margin: 16px 0 8px;
        }
        .kg-arxiv-btn {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          margin-top: 10px;
          padding: 6px 14px;
          background: rgba(244,63,94,0.12);
          border: 1px solid rgba(244,63,94,0.3);
          border-radius: 8px;
          color: #FDA4AF;
          font-size: 0.78rem;
          font-weight: 600;
          cursor: pointer;
          text-decoration: none;
          transition: background 0.15s, border-color 0.15s;
          font-family: Inter, sans-serif;
        }
        .kg-arxiv-btn:hover {
          background: rgba(244,63,94,0.2);
          border-color: rgba(244,63,94,0.5);
        }
        .kg-expand-btn {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 8px;
          width: 100%;
          padding: 10px 0;
          background: rgba(59,130,246,0.12);
          border: 1px solid rgba(59,130,246,0.25);
          border-radius: 10px;
          color: #93C5FD;
          font-size: 0.82rem;
          font-weight: 600;
          cursor: pointer;
          transition: background 0.15s, border-color 0.15s;
          font-family: Inter, sans-serif;
          margin-top: 12px;
        }
        .kg-expand-btn:hover:not(:disabled) {
          background: rgba(59,130,246,0.22);
          border-color: rgba(59,130,246,0.45);
        }
        .kg-expand-btn:disabled {
          opacity: 0.55;
          cursor: not-allowed;
        }
      `}</style>
    </div>
  );
};

// ── StatItem ──────────────────────────────────────────────────────────────────

interface StatItemProps {
  icon: string;
  value: number;
  label: string;
  color: string;
}

const StatItem: React.FC<StatItemProps> = ({ value, label, color }) => (
  <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
    <span style={{
      width: 7, height: 7, borderRadius: '50%', background: color, flexShrink: 0,
    }} />
    <span style={{ color: '#8B9EC0', fontWeight: 700 }}>{value.toLocaleString()}</span>
    <span style={{ color: '#2D3F58' }}>{label}</span>
  </span>
);

const StatDot: React.FC = () => (
  <span style={{ color: '#1A2840', fontSize: '0.5rem' }}>&#9679;</span>
);

// ── NodeDetailPanel ───────────────────────────────────────────────────────────

interface NodeDetailPanelProps {
  node: GraphNode;
  graphData: GraphData;
  onClose: () => void;
  onExpand: (id: string) => void;
  expanding: boolean;
  papersOnly: boolean;
  expandedRelations: Record<string, string[]>;
  onToggleRelation: (nodeId: string, rel: string) => void;
}

const NodeDetailPanel: React.FC<NodeDetailPanelProps> = ({
  node, graphData, onClose, onExpand, expanding, papersOnly, expandedRelations, onToggleRelation,
}) => {
  const color = getEntityColor(node.type);
  const displayName = node.label || node.title || (node.name as string) || node.id;
  const [activeTab, setActiveTab] = useState<'metadata' | 'evidence' | 'relationships'>('metadata');
  const [expandedEdgeId, setExpandedEdgeId] = useState<string | null>(null);

  // Filter edges connected to this node
  const connectedEdges = React.useMemo(() => {
    return graphData.edges.filter(e => e.data.source === node.id || e.data.target === node.id);
  }, [graphData.edges, node.id]);

  const incoming = React.useMemo(() => {
    return graphData.edges
      .filter(e => e.data.target === node.id)
      .map(e => {
        const srcNode = graphData.nodes.find(n => n.data.id === e.data.source);
        return {
          id: e.data.source,
          name: srcNode?.data.label || srcNode?.data.title || (srcNode?.data.name as string) || e.data.source,
          type: srcNode?.data.type ?? 'Method',
          relationship: e.data.relationship,
          direction: 'incoming' as const,
        };
      });
  }, [graphData.edges, graphData.nodes, node.id]);

  const outgoing = React.useMemo(() => {
    return graphData.edges
      .filter(e => e.data.source === node.id)
      .map(e => {
        const tgtNode = graphData.nodes.find(n => n.data.id === e.data.target);
        return {
          id: e.data.target,
          name: tgtNode?.data.label || tgtNode?.data.title || (tgtNode?.data.name as string) || e.data.target,
          type: tgtNode?.data.type ?? 'Method',
          relationship: e.data.relationship,
          direction: 'outgoing' as const,
        };
      });
  }, [graphData.edges, graphData.nodes, node.id]);

  // Extract structural entities
  const paperContributions = React.useMemo(() => {
    return graphData.edges
      .filter(e => e.data.source === node.id && e.data.relationship === 'CLAIMS_CONTRIBUTION')
      .map(e => graphData.nodes.find(n => n.data.id === e.data.target))
      .filter(Boolean) as CytoscapeNode[];
  }, [graphData, node.id]);

  const paperFindings = React.useMemo(() => {
    return graphData.edges
      .filter(e => e.data.source === node.id && e.data.relationship === 'CONTAINS_FINDING')
      .map(e => graphData.nodes.find(n => n.data.id === e.data.target))
      .filter(Boolean) as CytoscapeNode[];
  }, [graphData, node.id]);

  const paperGaps = React.useMemo(() => {
    return graphData.edges
      .filter(e => e.data.source === node.id && e.data.relationship === 'IDENTIFIES_GAP')
      .map(e => graphData.nodes.find(n => n.data.id === e.data.target))
      .filter(Boolean) as CytoscapeNode[];
  }, [graphData, node.id]);

  const description = node.abstract || node.description || '';
  const isPaper = node.type === 'Paper';
  const isAgent = node.type === 'Agent';
  const isBenchmark = node.type === 'Benchmark';

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100%',
      animation: 'kg-panel-pop-in 0.22s ease both',
    }}>
      {/* Panel header */}
      <div style={{
        display: 'flex',
        alignItems: 'flex-start',
        gap: 10,
        padding: '16px 16px 12px',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
        flexShrink: 0,
      }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          <span
            className="kg-tag-pill"
            style={{
              background: `${color}18`,
              color,
              border: `1px solid ${color}35`,
              marginBottom: 8,
            }}
          >
            {getEntityLabel(node.type)}
          </span>
          <div style={{
            color: '#F0F4FF',
            fontWeight: 700,
            fontSize: '1rem',
            lineHeight: 1.35,
            marginTop: 4,
            wordBreak: 'break-word',
          }}>
            {displayName}
          </div>
        </div>
        <button
          onClick={onClose}
          title="Close panel"
          style={{
            flexShrink: 0,
            width: 28,
            height: 28,
            borderRadius: 7,
            background: 'rgba(255,255,255,0.05)',
            border: '1px solid rgba(255,255,255,0.08)',
            color: '#64748B',
            cursor: 'pointer',
            fontSize: '1rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transition: 'background 0.15s, color 0.15s',
            fontFamily: 'Inter, sans-serif',
          }}
          onMouseEnter={e => {
            e.currentTarget.style.background = 'rgba(239,68,68,0.15)';
            e.currentTarget.style.color = '#FCA5A5';
          }}
          onMouseLeave={e => {
            e.currentTarget.style.background = 'rgba(255,255,255,0.05)';
            e.currentTarget.style.color = '#64748B';
          }}
        >
          &#215;
        </button>
      </div>

      {/* Tabs Nav */}
      <div style={{
        display: 'flex',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
        background: 'rgba(255,255,255,0.02)',
        flexShrink: 0,
      }}>
        {[
          { id: 'metadata', label: 'Metadata' },
          { id: 'evidence', label: `Evidence (${connectedEdges.filter(e => (e.data.relationship as string) !== 'SHOW_MORE').length})` },
          { id: 'relationships', label: 'Graph' }
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            style={{
              flex: 1,
              padding: '12px 0',
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === tab.id ? '2px solid #3B82F6' : '2px solid transparent',
              color: activeTab === tab.id ? '#F8FAFC' : '#64748B',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'all 0.15s',
              fontFamily: 'Inter, sans-serif',
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Scrollable Tab Body */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '16px' }}>
        {activeTab === 'metadata' && (
          <div>
            {/* Description */}
            {description && (
              <p style={{
                color: '#CBD5E1',
                fontSize: '0.82rem',
                lineHeight: 1.6,
                marginBottom: 16,
              }}>
                {description}
              </p>
            )}

            {/* Paper details */}
            {isPaper && (
              <>
                {node.authors && (
                  <div style={{ marginBottom: 12 }}>
                    <div className="kg-section-heading">Authors</div>
                    <p style={{ color: '#94A3B8', fontSize: '0.78rem', lineHeight: 1.4 }}>
                      {Array.isArray(node.authors) ? (node.authors as string[]).join(', ') : String(node.authors)}
                      {node.year ? <span style={{ color: '#475569' }}> &middot; {node.year}</span> : null}
                    </p>
                  </div>
                )}
                {node.venue && (
                  <div style={{ marginBottom: 12 }}>
                    <div className="kg-section-heading">Venue</div>
                    <p style={{ color: '#94A3B8', fontSize: '0.78rem' }}>{String(node.venue)}</p>
                  </div>
                )}
                {node.arxiv_id && (
                  <a
                    href={`https://arxiv.org/abs/${node.arxiv_id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="kg-arxiv-btn"
                    style={{ marginBottom: 16 }}
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                      <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                      <polyline points="15 3 21 3 21 9" />
                      <line x1="10" y1="14" x2="21" y2="3" />
                    </svg>
                    View on arXiv &middot; {String(node.arxiv_id)}
                  </a>
                )}

                {/* Contributions */}
                {paperContributions.length > 0 && (
                  <div style={{ marginTop: 16 }}>
                    <div className="kg-section-heading">Main Contributions</div>
                    <ul style={{ paddingLeft: 16, margin: '6px 0 0 0', color: '#94A3B8', fontSize: '0.78rem' }}>
                      {paperContributions.map((contrib, i) => (
                        <li key={i} style={{ marginBottom: 6, lineHeight: 1.4 }}>
                          {(contrib.data as any).statement || contrib.data.description}
                          <span style={{ color: '#475569', fontSize: '0.7rem', marginLeft: 4 }}>
                            ({(contrib.data as any).contribution_type || 'Empirical'})
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Findings */}
                {paperFindings.length > 0 && (
                  <div style={{ marginTop: 16 }}>
                    <div className="kg-section-heading">Key Findings</div>
                    <ul style={{ paddingLeft: 16, margin: '6px 0 0 0', color: '#94A3B8', fontSize: '0.78rem' }}>
                      {paperFindings.map((finding, i) => (
                        <li key={i} style={{ marginBottom: 6, lineHeight: 1.4 }}>
                          {(finding.data as any).statement || finding.data.description}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Gaps */}
                {paperGaps.length > 0 && (
                  <div style={{ marginTop: 16 }}>
                    <div className="kg-section-heading">Identified Gaps</div>
                    <ul style={{ paddingLeft: 16, margin: '6px 0 0 0', color: '#E11D48', fontSize: '0.78rem' }}>
                      {paperGaps.map((gap, i) => (
                        <li key={i} style={{ marginBottom: 6, lineHeight: 1.4 }}>
                          {(gap.data as any).statement || gap.data.description}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}

            {/* Agent Details */}
            {isAgent && (
              <>
                {node.backbone_llm && (
                  <div style={{ marginBottom: 12 }}>
                    <div className="kg-section-heading">Backbone LLM</div>
                    <p style={{ color: '#94A3B8', fontSize: '0.78rem' }}>{String(node.backbone_llm)}</p>
                  </div>
                )}
                {node.capabilities && Array.isArray(node.capabilities) && node.capabilities.length > 0 && (
                  <div style={{ marginBottom: 12 }}>
                    <div className="kg-section-heading">Capabilities</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginTop: 4 }}>
                      {(node.capabilities as string[]).map((cap, i) => (
                        <span key={i} className="kg-tag-pill" style={{ background: 'rgba(59,130,246,0.1)', color: '#93C5FD', border: '1px solid rgba(59,130,246,0.2)' }}>
                          {cap}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}

            {/* Benchmark Details */}
            {isBenchmark && node.tasks && Array.isArray(node.tasks) && node.tasks.length > 0 && (
              <div style={{ marginBottom: 12 }}>
                <div className="kg-section-heading">Benchmark Tasks</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginTop: 4 }}>
                  {(node.tasks as string[]).map((task, i) => (
                    <span key={i} className="kg-tag-pill" style={{ background: 'rgba(245,158,11,0.1)', color: '#FCD34D', border: '1px solid rgba(245,158,11,0.2)' }}>
                      {task}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'evidence' && (
          <div>
            <div className="kg-section-heading" style={{ marginTop: 0 }}>Grounding Evidence Quotes</div>
            {connectedEdges.filter(e => (e.data.relationship as string) !== 'SHOW_MORE').length === 0 ? (
              <p style={{ color: '#475569', fontSize: '0.78rem', fontStyle: 'italic' }}>No relationships present for this node.</p>
            ) : (
              connectedEdges
                .filter(e => (e.data.relationship as string) !== 'SHOW_MORE')
                .map(edge => {
                  const isSrc = edge.data.source === node.id;
                  const otherId = isSrc ? edge.data.target : edge.data.source;
                  const otherNode = graphData.nodes.find(n => n.data.id === otherId);
                  const otherName = (otherNode?.data.label || otherNode?.data.title || (otherNode?.data.name as string) || otherId) as string;
                  const label = edge.data.relationship.replace(/_/g, ' ');
                  const isExpanded = expandedEdgeId === edge.data.id;

                  return (
                    <div
                      key={edge.data.id}
                      style={{
                        background: 'rgba(255,255,255,0.02)',
                        border: isExpanded ? '1px solid rgba(59,130,246,0.3)' : '1px solid rgba(255,255,255,0.05)',
                        borderRadius: '8px',
                        padding: '10px 12px',
                        marginBottom: '8px',
                        cursor: 'pointer',
                        transition: 'all 0.15s'
                      }}
                      onClick={() => setExpandedEdgeId(isExpanded ? null : edge.data.id)}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                        <div style={{ flex: 1, minWidth: 0 }}>
                          <span style={{
                            fontSize: '0.62rem',
                            fontWeight: 700,
                            color: isSrc ? '#10B981' : '#6366F1',
                            textTransform: 'uppercase',
                            letterSpacing: '0.05em'
                          }}>
                            {isSrc ? '→ ' : '← '} {label}
                          </span>
                          <div style={{ color: '#E2E8F0', fontSize: '0.78rem', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', marginTop: 2 }}>
                            {otherName}
                          </div>
                        </div>
                        <span style={{
                          fontSize: '0.68rem',
                          background: 'rgba(59,130,246,0.12)',
                          color: '#93C5FD',
                          padding: '2px 6px',
                          borderRadius: '6px',
                          marginLeft: '8px'
                        }}>
                          {Math.round((edge.data.confidence || 0.85) * 100)}%
                        </span>
                      </div>

                      {isExpanded && (
                        <div style={{ marginTop: '10px', borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: '8px' }}>
                          <div style={{ color: '#475569', fontSize: '0.62rem', fontWeight: 700, textTransform: 'uppercase', marginBottom: 4 }}>Evidence Quote</div>
                          <blockquote style={{
                            margin: '0 0 8px 0',
                            paddingLeft: '10px',
                            borderLeft: '2px solid #3B82F6',
                            color: '#94A3B8',
                            fontSize: '0.72rem',
                            lineHeight: 1.45,
                            fontStyle: 'italic'
                          }}>
                            "{edge.data.evidence || 'No direct quote available.'}"
                          </blockquote>
                          {edge.data.reason && (
                            <>
                              <div style={{ color: '#475569', fontSize: '0.62rem', fontWeight: 700, textTransform: 'uppercase', marginBottom: 4 }}>Reasoning History</div>
                              <p style={{ color: '#64748B', fontSize: '0.72rem', margin: 0, lineHeight: 1.4 }}>
                                {edge.data.reason}
                              </p>
                            </>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })
            )}
          </div>
        )}

        {activeTab === 'relationships' && (
          <div>
            {/* Relation toggles for focused graph */}
            {(() => {
              const availableRelations = (() => {
                const rels = new Set<string>();
                graphData.edges.forEach(e => {
                  if ((e.data.source === node.id || e.data.target === node.id) && (e.data.relationship as string) !== 'SHOW_MORE') {
                    rels.add(e.data.relationship);
                  }
                });
                return Array.from(rels).sort();
              })();

              const activeRels = expandedRelations[node.id] || [];

              if (papersOnly && availableRelations.length > 0) {
                return (
                  <div style={{ marginBottom: 16 }}>
                    <div className="kg-section-heading" style={{ marginTop: 0, marginBottom: 8 }}>
                      Toggle Relationships On Graph
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {availableRelations.map(rel => {
                        const isActive = activeRels.includes(rel);
                        const relLabel = rel.replace(/_/g, ' ').toLowerCase();
                        return (
                          <button
                            key={rel}
                            onClick={() => onToggleRelation(node.id, rel)}
                            style={{
                              padding: '4px 10px',
                              borderRadius: 14,
                              fontSize: '0.68rem',
                              fontWeight: 600,
                              cursor: 'pointer',
                              border: '1px solid',
                              borderColor: isActive ? 'rgba(59,130,246,0.5)' : 'rgba(255,255,255,0.08)',
                              background: isActive ? 'rgba(59,130,246,0.18)' : 'rgba(255,255,255,0.03)',
                              color: isActive ? '#93C5FD' : '#8B9EC0',
                              transition: 'all 0.15s ease',
                              textTransform: 'capitalize',
                              fontFamily: 'Inter, sans-serif',
                            }}
                          >
                            {isActive ? '✓ ' : '+ '}
                            {relLabel}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              }
              return null;
            })()}

            <div className="kg-section-heading">Connected Entities</div>
            {outgoing.length > 0 && (
              <div style={{ marginBottom: 12 }}>
                <div style={{ fontSize: '0.7rem', color: '#10B981', fontWeight: 700, textTransform: 'uppercase', marginBottom: '6px' }}>Outgoing Edges</div>
                {outgoing.map((conn, i) => (
                  <ConnectionRow key={`out-${i}`} conn={conn} />
                ))}
              </div>
            )}

            {incoming.length > 0 && (
              <div>
                <div style={{ fontSize: '0.7rem', color: '#6366F1', fontWeight: 700, textTransform: 'uppercase', marginBottom: '6px' }}>Incoming Edges</div>
                {incoming.map((conn, i) => (
                  <ConnectionRow key={`in-${i}`} conn={conn} />
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Load Subgraph button at the very bottom */}
      <div style={{ padding: '12px 16px', borderTop: '1px solid rgba(255,255,255,0.06)', flexShrink: 0 }}>
        <button
          className="kg-expand-btn"
          onClick={() => onExpand(node.id)}
          disabled={expanding}
          style={{ margin: 0 }}
        >
          {expanding ? (
            <>
              <div style={{
                width: 13, height: 13, borderRadius: '50%',
                border: '2px solid rgba(147,197,253,0.3)',
                borderTopColor: '#93C5FD',
                animation: 'kg-spin 0.7s linear infinite',
              }} />
              Expanding...
            </>
          ) : (
            <>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <circle cx="12" cy="12" r="3" />
                <circle cx="3" cy="6" r="2" />
                <circle cx="21" cy="6" r="2" />
                <circle cx="3" cy="18" r="2" />
                <circle cx="21" cy="18" r="2" />
                <line x1="5" y1="6" x2="9" y2="11" />
                <line x1="19" y1="6" x2="15" y2="11" />
                <line x1="5" y1="18" x2="9" y2="13" />
                <line x1="19" y1="18" x2="15" y2="13" />
              </svg>
              Load Subgraph (2 hops)
            </>
          )}
        </button>
      </div>
    </div>
  );
};

// ── ConnectionRow ─────────────────────────────────────────────────────────────

interface ConnectionEntry {
  id: string;
  name: string;
  type: string;
  relationship: string;
  direction: 'incoming' | 'outgoing';
}

const ConnectionRow: React.FC<{ conn: ConnectionEntry }> = ({ conn }) => {
  const color = getEntityColor(conn.type);
  const isIncoming = conn.direction === 'incoming';

  return (
    <div className="kg-conn-row">
      <span style={{
        flexShrink: 0, marginTop: 2,
        color: isIncoming ? '#6366F1' : '#10B981',
        fontSize: '0.7rem', fontWeight: 700,
      }}>
        {isIncoming ? '\u2190' : '\u2192'}
      </span>

      <div style={{ minWidth: 0, flex: 1 }}>
        <div style={{
          fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em',
          textTransform: 'uppercase',
          color: isIncoming ? '#4338CA' : '#059669',
          marginBottom: 2,
        }}>
          {conn.relationship.replace(/_/g, ' ')}
        </div>
        <div style={{
          fontSize: '0.78rem', color: '#C0CCDF', fontWeight: 600,
          overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
        }}>
          {conn.name}
        </div>
      </div>

      <span
        className="kg-tag-pill"
        style={{
          flexShrink: 0,
          background: `${color}18`,
          color,
          border: `1px solid ${color}30`,
          fontSize: '0.58rem',
        }}
      >
        {conn.type}
      </span>
    </div>
  );
};

export default KnowledgeGraphPage;
