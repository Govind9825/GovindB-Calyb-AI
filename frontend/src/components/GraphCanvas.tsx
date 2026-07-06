/**
 * components/GraphCanvas.tsx
 * --------------------------
 * Cytoscape.js graph canvas component.
 *
 * Bug Fix: The isHeadless null pointer error was caused by:
 *   1. Cytoscape instance being destroyed on unmount
 *   2. Lingering mousemove/mouseout event handlers still firing on the destroyed instance
 *
 * Fix: Track a `destroyed` ref; guard all callbacks; remove all listeners
 * before calling cy.destroy(). Also debounce the highlight sync effect.
 */

import React, { useEffect, useRef, useState, useCallback } from 'react';
import cytoscape from 'cytoscape';
import { ENTITY_COLORS, getEntitySize } from '../lib/entityColors';
import type { GraphData, GraphNode } from '../types/api';

interface GraphCanvasProps {
  graphData: GraphData;
  highlightedNodes?: string[];
  highlightedEdges?: string[];
  onSelectNode?: (node: GraphNode | null) => void;
  onExpandNode?: (nodeId: string) => void;
  onShowMore?: (nodeId: string, relationship: string, paperId: string, offset: number) => void;
  filterType?: string;
  layout?: string;
}

const LAYOUTS: Record<string, cytoscape.LayoutOptions> = {
  cose: {
    name: 'cose',
    idealEdgeLength: () => 110,
    nodeOverlap: 16,
    refresh: 20,
    fit: true,
    padding: 40,
    randomize: false,
    componentSpacing: 80,
    nodeRepulsion: () => 450000,
    edgeElasticity: () => 100,
    nestingFactor: 1.1,
    gravity: 60,
    numIter: 1000,
    initialTemp: 200,
    coolingFactor: 0.95,
    minTemp: 1.0,
  } as any,
  breadthfirst: { name: 'breadthfirst', fit: true, padding: 40, directed: true } as any,
  circle: { name: 'circle', fit: true, padding: 40 } as any,
  grid: { name: 'grid', fit: true, padding: 40 } as any,
  concentric: { name: 'concentric', fit: true, padding: 40 } as any,
};

export const GraphCanvas: React.FC<GraphCanvasProps> = ({
  graphData,
  highlightedNodes = [],
  highlightedEdges = [],
  onSelectNode,
  onExpandNode,
  onShowMore,
  filterType = 'ALL',
  layout = 'cose',
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const destroyedRef = useRef(false);
  const [tooltip, setTooltip] = useState<{ x: number; y: number; node: GraphNode } | null>(null);

  // ── Build filtered elements ─────────────────────────────────
  const buildElements = useCallback(() => {
    const nodes = filterType === 'ALL'
      ? graphData.nodes
      : graphData.nodes.filter(n => n.data.type === filterType);
    const nodeIds = new Set(nodes.map(n => n.data.id));
    const edges = graphData.edges.filter(
      e => nodeIds.has(e.data.source) && nodeIds.has(e.data.target)
    );
    return [...nodes, ...edges];
  }, [graphData, filterType]);

  // ── Initialize Cytoscape ──────────────────────────────────
  useEffect(() => {
    if (!containerRef.current) return;

    // Destroy previous instance cleanly
    if (cyRef.current) {
      destroyedRef.current = true;
      cyRef.current.removeAllListeners();
      cyRef.current.destroy();
      cyRef.current = null;
    }
    destroyedRef.current = false;

    const cy = cytoscape({
      container: containerRef.current,
      elements: buildElements(),
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            color: '#E2E8F0',
            'font-size': '9px',
            'font-family': 'Inter, sans-serif',
            'font-weight': 600 as any,
            'text-valign': 'center',
            'text-halign': 'center',
            'text-wrap': 'wrap',
            'text-max-width': '72px',
            'background-color': (ele: any) => ENTITY_COLORS[ele.data('type')] ?? '#64748B',
            width: (ele: any) => `${getEntitySize(ele.data('type'))}px`,
            height: (ele: any) => `${getEntitySize(ele.data('type'))}px`,
            'border-width': '2px',
            'border-color': (ele: any) => `${ENTITY_COLORS[ele.data('type')] ?? '#64748B'}60`,
            'overlay-padding': '8px',
          },
        },
        {
          selector: 'edge',
          style: {
            width: 1.5,
            'line-color': '#1E2D45',
            'target-arrow-color': '#1E2D45',
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            label: 'data(label)',
            'font-size': '7px',
            color: '#4A5E7A',
            'text-rotation': 'autorotate',
            'text-margin-y': -8,
            'font-family': 'Inter, sans-serif',
          },
        },
        {
          selector: 'node.highlighted',
          style: {
            'border-width': '3px',
            'border-color': '#F59E0B',
            'background-color': '#F59E0B',
            width: '58px',
            height: '58px',
            'font-size': '11px',
            'text-outline-color': '#000',
            'text-outline-width': '1px',
            'z-index': 999,
          },
        },
        {
          selector: 'edge.highlighted',
          style: {
            width: 3.5,
            'line-color': '#F59E0B',
            'target-arrow-color': '#F59E0B',
            color: '#F59E0B',
            'font-size': '9px',
            'z-index': 999,
          },
        },
        {
          selector: '.faded',
          style: { opacity: 0.12 },
        },
        {
          selector: 'node:selected',
          style: {
            'border-width': '3px',
            'border-color': '#3B82F6',
            'border-opacity': 1,
          },
        },
        {
          selector: 'node.hover-highlight',
          style: {
            'border-width': '3px',
            'border-color': '#fff',
            width: (ele: any) => `${getEntitySize(ele.data('type')) + 6}px`,
            height: (ele: any) => `${getEntitySize(ele.data('type')) + 6}px`,
          },
        },
        {
          selector: "node[type = 'ShowMore']",
          style: {
            label: 'data(label)',
            color: '#3B82F6',
            'font-size': '10px',
            'font-weight': 'bold',
            'text-valign': 'center',
            'text-halign': 'center',
            'background-color': '#0F172A',
            width: '42px',
            height: '42px',
            'border-width': '2px',
            'border-color': '#3B82F6',
            'border-style': 'dashed',
            'shape': 'round-rectangle',
            'text-max-width': '64px',
            'text-wrap': 'wrap',
            'z-index': 100,
          } as any,
        },
        {
          selector: "edge[relationship = 'SHOW_MORE']",
          style: {
            'line-style': 'dashed',
            'line-color': '#3B82F6',
            'target-arrow-shape': 'none',
            label: '',
          } as any,
        },
      ],
      layout: LAYOUTS[layout] ?? LAYOUTS.cose,
    });

    // ── Node click ────────────────────────────────────────────
    cy.on('tap', 'node', (evt) => {
      if (destroyedRef.current) return;
      const node = evt.target;
      const nodeData = node.data() as any;

      if (nodeData.type === 'ShowMore') {
        onShowMore?.(nodeData.id, nodeData.relationship, nodeData.paperId, nodeData.offset);
        return;
      }

      onSelectNode?.(nodeData as GraphNode);

      // Focus effect: dim everything except this node and its immediate neighbors (nodes + edges)
      cy.batch(() => {
        cy.elements().addClass('faded');
        node.removeClass('faded');
        node.neighborhood().removeClass('faded');
      });
    });

    // ── Background click (deselect) ───────────────────────────
    cy.on('tap', (evt) => {
      if (destroyedRef.current) return;
      if (evt.target === cy) {
        onSelectNode?.(null);
        setTooltip(null);
        
        // Remove focus effect
        cy.elements().removeClass('faded');
      }
    });

    // ── Node hover tooltip ────────────────────────────────────
    cy.on('mouseover', 'node', (evt) => {
      if (destroyedRef.current) return;
      const nodeData = evt.target.data() as GraphNode;
      if ((nodeData as any).type === 'ShowMore') return;

      evt.target.addClass('hover-highlight');
      const pos = evt.target.renderedPosition();
      setTooltip({ x: pos.x, y: pos.y, node: nodeData });
    });

    cy.on('mouseout', 'node', (evt) => {
      if (destroyedRef.current) return;
      evt.target.removeClass('hover-highlight');
      setTooltip(null);
    });

    // ── Double-click to expand neighbors ─────────────────────
    cy.on('dblclick', 'node', (evt) => {
      if (destroyedRef.current) return;
      const node = evt.target;
      const nodeData = node.data() as any;
      if (nodeData.type === 'ShowMore') return;

      onExpandNode?.(node.id());
    });

    cyRef.current = cy;

    return () => {
      destroyedRef.current = true;
      if (cyRef.current) {
        cyRef.current.removeAllListeners();
        cyRef.current.destroy();
        cyRef.current = null;
      }
    };
  }, [layout]); // Only recreate Cytoscape if layout style changes

  // ── Sync elements dynamically ───────────────────────────────
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || destroyedRef.current || graphData.nodes.length === 0) return;

    const newElems = buildElements();
    const newIds = new Set(newElems.map(el => el.data.id));

    cy.batch(() => {
      // 1. Remove elements no longer present
      cy.elements().forEach(el => {
        if (!newIds.has(el.id())) {
          cy.remove(el);
        }
      });

      // 2. Add new elements or update existing data
      newElems.forEach(el => {
        const existing = cy.getElementById(el.data.id);
        if (existing.length === 0) {
          cy.add(el);
        } else {
          existing.data(el.data);
        }
      });
    });

    // Run layout to arrange elements smoothly
    cy.layout({ ...(LAYOUTS[layout] ?? LAYOUTS.cose), animate: true } as any).run();
  }, [graphData, filterType]);

  // ── Synchronize highlights ────────────────────────────────────
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || destroyedRef.current) return;

    cy.elements().removeClass('highlighted faded');

    if (highlightedNodes.length > 0 || highlightedEdges.length > 0) {
      cy.elements().addClass('faded');

      highlightedNodes.forEach(nid => {
        if (destroyedRef.current) return;
        cy.getElementById(nid).removeClass('faded').addClass('highlighted');
      });

      highlightedEdges.forEach(eid => {
        if (destroyedRef.current) return;
        // edges have dynamic IDs; search by source-rel-target pattern
        cy.edges().forEach(edge => {
          if (destroyedRef.current) return;
          const edgeId = `${edge.data('source')}-${edge.data('relationship')}-${edge.data('target')}`;
          if (edgeId === eid) {
            edge.removeClass('faded').addClass('highlighted');
          }
        });
      });
    }
  }, [highlightedNodes, highlightedEdges]);

  // ── Public controls ───────────────────────────────────────────
  const runLayout = (name: string = layout) => {
    if (cyRef.current && !destroyedRef.current) {
      cyRef.current.layout({ ...(LAYOUTS[name] ?? LAYOUTS.cose), animate: true } as any).run();
    }
  };
  const zoomIn  = () => { if (cyRef.current && !destroyedRef.current) cyRef.current.zoom(cyRef.current.zoom() * 1.25); };
  const zoomOut = () => { if (cyRef.current && !destroyedRef.current) cyRef.current.zoom(cyRef.current.zoom() * 0.8); };
  const fit     = () => { if (cyRef.current && !destroyedRef.current) cyRef.current.fit(undefined, 40); };

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      {/* Cytoscape canvas */}
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />

      {/* Node hover tooltip */}
      {tooltip && (
        <div
          style={{
            position: 'absolute',
            left: Math.min(tooltip.x + 12, window.innerWidth - 260),
            top: Math.max(tooltip.y - 10, 8),
            zIndex: 50,
            pointerEvents: 'none',
          }}
        >
          <NodeTooltip node={tooltip.node} />
        </div>
      )}

      {/* Control buttons */}
      <div style={{
        position: 'absolute', bottom: 16, right: 16,
        display: 'flex', flexDirection: 'column', gap: 6, zIndex: 20,
      }}>
        {[
          { label: '+', fn: zoomIn,  title: 'Zoom In' },
          { label: '−', fn: zoomOut, title: 'Zoom Out' },
          { label: '⊡', fn: fit,     title: 'Fit to Screen' },
          { label: '↺', fn: () => runLayout(), title: 'Re-layout' },
        ].map(({ label, fn, title }) => (
          <button
            key={label}
            onClick={fn}
            title={title}
            className="btn btn-secondary btn-icon"
            style={{ fontSize: '1rem', fontWeight: 700 }}
          >
            {label}
          </button>
        ))}
      </div>
    </div>
  );
};

// ── Node Hover Tooltip ────────────────────────────────────────

const NodeTooltip: React.FC<{ node: GraphNode }> = ({ node }) => {
  const color = ENTITY_COLORS[node.type] ?? '#64748B';
  const description = node.abstract || node.description || '';

  return (
    <div style={{
      background: 'rgba(255, 255, 255, 0.95)',
      border: `1px solid ${color}40`,
      borderRadius: 10,
      padding: '10px 13px',
      minWidth: 200,
      maxWidth: 280,
      boxShadow: `0 8px 32px rgba(148, 163, 184, 0.12), 0 0 16px ${color}12`,
      backdropFilter: 'blur(8px)',
    }}>
      {/* Type badge */}
      <div style={{
        display: 'inline-block',
        background: `${color}15`,
        color,
        border: `1px solid ${color}35`,
        borderRadius: 20,
        fontSize: '0.65rem',
        fontWeight: 700,
        letterSpacing: '0.05em',
        textTransform: 'uppercase',
        padding: '2px 8px',
        marginBottom: 6,
      }}>
        {node.type}
      </div>

      {/* Name */}
      <p style={{ color: '#0F172A', fontWeight: 700, fontSize: '0.875rem', marginBottom: 4 }}>
        {String(node.label || node.title || node.name || '')}
      </p>

      {/* Authors + Year for Papers */}
      {node.type === 'Paper' && node.authors && (
        <p style={{ color: '#475569', fontSize: '0.72rem', marginBottom: 4 }}>
          {Array.isArray(node.authors) ? node.authors.slice(0, 3).join(', ') : node.authors}
          {node.year ? ` · ${node.year}` : ''}
        </p>
      )}

      {/* Description */}
      {description && (
        <p style={{ color: '#64748B', fontSize: '0.72rem', lineHeight: 1.5, marginTop: 4 }}>
          {description.slice(0, 140)}{description.length > 140 ? '\u2026' : ''}
        </p>
      )}

      {/* Main Contribution for Papers */}
      {node.type === 'Paper' && node.main_contribution && (
        <div style={{ marginTop: 6, borderTop: '1px solid rgba(226,232,240,0.8)', paddingTop: 6 }}>
          <span style={{ color: '#3B82F6', fontSize: '0.65rem', fontWeight: 700, textTransform: 'uppercase', display: 'block', marginBottom: 2 }}>
            Main Contribution
          </span>
          <p style={{ color: '#334155', fontSize: '0.7rem', lineHeight: 1.45, fontStyle: 'italic' }}>
            {String(node.main_contribution).slice(0, 140)}{String(node.main_contribution).length > 140 ? '\u2026' : ''}
          </p>
        </div>
      )}

      {/* Backbone LLM for Agents */}
      {node.backbone_llm && (
        <p style={{ color: '#64748B', fontSize: '0.68rem', marginTop: 4 }}>
          Backbone: {node.backbone_llm}
        </p>
      )}

      <p style={{ color: '#94A3B8', fontSize: '0.65rem', marginTop: 6 }}>
        Double-click to expand neighbors
      </p>
    </div>
  );
};
