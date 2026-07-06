/**
 * pages/ResearchAssistant.tsx
 * ----------------------------
 * Research chat interface with synchronized knowledge graph highlighting.
 *
 * Layout:
 *   Left 42%  — Chat conversation panel
 *   Right 58% — Synchronized knowledge graph canvas
 *
 * When a query returns a ReasoningResult, the graph highlights all
 * traversed_node_ids and traversed_edge_ids so the user can see
 * the exact reasoning path the engine followed.
 */

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { submitQuery, fetchFullGraph } from '../lib/api';
import { GraphCanvas } from '../components/GraphCanvas';
import { getEntityColor, getEntityLabel } from '../lib/entityColors';
import type { ReasoningResult, GraphData, GraphNode } from '../types/api';

// ── Suggestion Chips ────────────────────────────────────────────

const SUGGESTION_CHIPS = [
  { icon: '⚖️', text: 'Compare ReAct and Reflexion' },
  { icon: '🧠', text: 'How do modern agents implement memory?' },
  { icon: '📊', text: 'Which benchmarks evaluate coding agents?' },
  { icon: '🔍', text: 'What research gaps exist in multi-agent collaboration?' },
  { icon: '📚', text: 'Suggest a reading path for Agentic AI' },
  { icon: '🔧', text: 'What tools do LLM agents commonly use?' },
];

// ── Message Types ────────────────────────────────────────────────

type MessageRole = 'user' | 'assistant' | 'error';

interface Message {
  id: string;
  role: MessageRole;
  content: string;
  result?: ReasoningResult;
  timestamp: Date;
}

// ── Props ────────────────────────────────────────────────────────

interface ResearchAssistantProps {
  onHighlightPath?: (nodeIds: string[], edgeIds: string[]) => void;
}

// ── Component ────────────────────────────────────────────────────

export const ResearchAssistant: React.FC<ResearchAssistantProps> = ({ onHighlightPath }) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], edges: [] });
  const [highlightedNodes, setHighlightedNodes] = useState<string[]>([]);
  const [highlightedEdges, setHighlightedEdges] = useState<string[]>([]);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [graphLoading, setGraphLoading] = useState(true);
  const [activeResult, setActiveResult] = useState<ReasoningResult | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Fetch graph data on mount
  useEffect(() => {
    fetchFullGraph()
      .then(setGraphData)
      .catch(console.error)
      .finally(() => setGraphLoading(false));
  }, []);

  // Auto-scroll to latest message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Submit a query
  const handleSubmit = useCallback(async (queryText: string) => {
    if (!queryText.trim() || loading) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: queryText,
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    setHighlightedNodes([]);
    setHighlightedEdges([]);
    setActiveResult(null);

    try {
      const result = await submitQuery(queryText);

      const assistantMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: result.answer,
        result,
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, assistantMsg]);

      // Sync graph highlights
      if (!result.no_results) {
        setHighlightedNodes(result.traversed_node_ids);
        setHighlightedEdges(result.traversed_edge_ids);
        setActiveResult(result);
        onHighlightPath?.(result.traversed_node_ids, result.traversed_edge_ids);
      }
    } catch (err: any) {
      const errMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'error',
        content: err?.message || 'Failed to connect to the reasoning engine.',
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, errMsg]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }, [loading, onHighlightPath]);

  const clearHighlights = () => {
    setHighlightedNodes([]);
    setHighlightedEdges([]);
    setActiveResult(null);
  };

  // Filter graphData to show only reasoning path nodes/edges if highlightedNodes is active
  const filteredGraphData = React.useMemo(() => {
    if (highlightedNodes.length === 0) {
      // Show only paper nodes by default in the idle state (makes it look clean and fast!)
      const paperNodes = graphData.nodes.filter(n => n.data.type === 'Paper');
      const paperNodeIds = new Set(paperNodes.map(n => n.data.id));
      const paperEdges = graphData.edges.filter(
        e => paperNodeIds.has(e.data.source) && paperNodeIds.has(e.data.target)
      );
      return { nodes: paperNodes, edges: paperEdges };
    }
    
    // Show ONLY traversed path nodes and edges when a query is active!
    const nodes = graphData.nodes.filter(n => highlightedNodes.includes(n.data.id));
    const nodeIds = new Set(nodes.map(n => n.data.id));
    
    // Keep edges that connect traversed nodes
    const edges = graphData.edges.filter(
      e => nodeIds.has(e.data.source) && nodeIds.has(e.data.target)
    );
    return { nodes, edges };
  }, [graphData, highlightedNodes]);

  // ── Render ────────────────────────────────────────────────────
  return (
    <div style={{ display: 'flex', width: '100%', height: '100%', gap: 16, overflow: 'hidden' }}>

      {/* ── Left: Chat Panel ──────────────────────────────────── */}
      <div style={{
        width: '42%', minWidth: 320, display: 'flex', flexDirection: 'column',
        gap: 0, height: '100%',
      }}>
        <div className="glass" style={{
          display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden',
          borderRadius: 14,
        }}>
          {/* Panel header */}
          <div style={{
            padding: '14px 18px',
            borderBottom: '1px solid var(--color-border)',
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <div style={{
                width: 32, height: 32, borderRadius: 8,
                background: 'var(--color-blue-glow)',
                border: '1px solid var(--color-blue-border)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: '1rem',
              }}>✨</div>
              <div>
                <p style={{ color: 'var(--color-text-primary)', fontWeight: 700, fontSize: '0.875rem' }}>
                  Reasoning Assistant
                </p>
                <p style={{ color: 'var(--color-text-muted)', fontSize: '0.7rem' }}>
                  Graph-grounded · Evidence-backed
                </p>
              </div>
            </div>
            {highlightedNodes.length > 0 && (
              <button className="btn btn-secondary" onClick={clearHighlights}
                style={{ fontSize: '0.7rem', padding: '4px 10px', gap: 4 }}>
                ✕ Clear trace
              </button>
            )}
          </div>

          {/* Messages */}
          <div style={{ flex: 1, overflowY: 'auto', padding: '16px 16px 0' }}>
            {messages.length === 0 && (
              <div style={{ marginBottom: 16 }}>
                <p style={{
                  color: 'var(--color-text-muted)', fontSize: '0.8rem',
                  textAlign: 'center', marginBottom: 16, marginTop: 24,
                }}>
                  Ask a research question. The engine will traverse the knowledge graph<br />
                  and highlight the reasoning path in real time.
                </p>
                {/* Suggestion chips */}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center' }}>
                  {SUGGESTION_CHIPS.map((chip, i) => (
                    <button
                      key={i}
                      onClick={() => handleSubmit(chip.text)}
                      disabled={loading}
                      style={{
                        background: 'var(--color-surface-2)',
                        border: '1px solid var(--color-border)',
                        borderRadius: 20,
                        color: 'var(--color-text-secondary)',
                        fontSize: '0.72rem',
                        padding: '6px 12px',
                        cursor: 'pointer',
                        display: 'flex', alignItems: 'center', gap: 5,
                        transition: 'all 0.15s ease',
                      }}
                      onMouseEnter={e => {
                        (e.currentTarget as HTMLElement).style.borderColor = 'var(--color-blue)';
                        (e.currentTarget as HTMLElement).style.color = 'var(--color-text-primary)';
                        (e.currentTarget as HTMLElement).style.background = 'var(--color-blue-glow)';
                      }}
                      onMouseLeave={e => {
                        (e.currentTarget as HTMLElement).style.borderColor = 'var(--color-border)';
                        (e.currentTarget as HTMLElement).style.color = 'var(--color-text-secondary)';
                        (e.currentTarget as HTMLElement).style.background = 'var(--color-surface-2)';
                      }}
                    >
                      <span>{chip.icon}</span>
                      <span>{chip.text}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                message={msg}
                isActive={activeResult?.query === msg.content}
              />
            ))}

            {loading && <ThinkingIndicator />}
            <div ref={messagesEndRef} />
          </div>

          {/* Input bar */}
          <div style={{
            padding: '12px 16px',
            borderTop: '1px solid var(--color-border)',
            display: 'flex', gap: 8,
          }}>
            <input
              ref={inputRef}
              className="input"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSubmit(input)}
              placeholder="Ask about agents, methods, benchmarks, gaps..."
              disabled={loading}
              style={{ flex: 1 }}
            />
            <button
              className="btn btn-primary"
              onClick={() => handleSubmit(input)}
              disabled={loading || !input.trim()}
              style={{ minWidth: 44, justifyContent: 'center', fontSize: '1rem' }}
            >
              {loading ? '⋯' : '→'}
            </button>
          </div>
        </div>
      </div>

      {/* ── Right: Graph Canvas ───────────────────────────────── */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0, height: '100%' }}>
        <div className="glass" style={{ flex: 1, position: 'relative', borderRadius: 14, overflow: 'hidden' }}>
          {/* Graph header */}
          {highlightedNodes.length > 0 && (
            <div style={{
              position: 'absolute', top: 12, left: 12, zIndex: 20,
              display: 'flex', alignItems: 'center', gap: 8,
            }}>
              <div style={{
                background: 'rgba(255, 255, 255, 0.85)',
                border: '1px solid var(--color-border)',
                borderRadius: 8,
                padding: '5px 10px',
                fontSize: '0.72rem',
                color: 'var(--color-text-muted)',
                display: 'flex', alignItems: 'center', gap: 5,
              }}>
                <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#F59E0B', display: 'inline-block' }} />
                {`${highlightedNodes.length} nodes in reasoning path`}
              </div>
            </div>
          )}

          {graphLoading ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
              <div className="spinner" style={{ width: 36, height: 36 }} />
            </div>
          ) : highlightedNodes.length === 0 ? (
            <div style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              height: '100%',
              padding: '24px',
              textAlign: 'center',
              color: 'var(--color-text-muted)',
              fontFamily: 'Inter, sans-serif'
            }}>
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--color-blue)" strokeWidth="1.5" style={{ opacity: 0.4, marginBottom: 16 }}>
                <circle cx="12" cy="12" r="10" />
                <line x1="2" y1="12" x2="22" y2="12" />
                <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
              </svg>
              <p style={{ fontSize: '0.9rem', fontWeight: 500, color: 'var(--color-text-secondary)', maxWidth: 280, margin: 0, lineHeight: 1.5 }}>
                Please run a query to see the live graph based on your query
              </p>
            </div>
          ) : (
            <GraphCanvas
              graphData={filteredGraphData}
              highlightedNodes={highlightedNodes}
              highlightedEdges={highlightedEdges}
              onSelectNode={setSelectedNode}
            />
          )}
        </div>

        {/* Active result meta strip */}
        {activeResult && !activeResult.no_results && (
          <ResultMetaStrip result={activeResult} />
        )}
      </div>

      {/* Selected node side panel */}
      {selectedNode && (
        <NodeDetailPanel node={selectedNode} onClose={() => setSelectedNode(null)} />
      )}
    </div>
  );
};

// ── Chat Message Component ───────────────────────────────────────

const ChatMessage: React.FC<{ message: Message; isActive: boolean }> = ({ message, isActive }) => {
  const [showPath, setShowPath] = useState(false);

  if (message.role === 'user') {
    return (
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12, animation: 'fadeIn 0.2s ease' }}>
        <div style={{
          maxWidth: '85%',
          background: 'var(--color-blue)',
          color: '#fff',
          borderRadius: '14px 14px 4px 14px',
          padding: '10px 14px',
          fontSize: '0.82rem',
          fontWeight: 500,
          boxShadow: '0 4px 16px rgba(59,130,246,0.3)',
        }}>
          {message.content}
        </div>
      </div>
    );
  }

  if (message.role === 'error') {
    return (
      <div style={{ marginBottom: 12 }}>
        <div style={{
          background: 'rgba(244,63,94,0.1)',
          border: '1px solid rgba(244,63,94,0.3)',
          borderRadius: 10,
          padding: '10px 14px',
          fontSize: '0.82rem',
          color: '#F43F5E',
        }}>
          ⚠ {message.content}
        </div>
      </div>
    );
  }

  // Assistant message
  const result = message.result;
  return (
    <div style={{ marginBottom: 16, animation: 'fadeIn 0.3s ease' }}>
      {/* Answer text */}
      <div style={{
        background: 'var(--color-surface-2)',
        border: `1px solid ${isActive ? 'var(--color-blue-border)' : 'var(--color-border)'}`,
        borderRadius: '4px 14px 14px 14px',
        padding: '12px 14px',
        fontSize: '0.82rem',
        color: 'var(--color-text-secondary)',
        lineHeight: 1.7,
        boxShadow: isActive ? 'var(--shadow-glow-blue)' : 'none',
        transition: 'all 0.3s ease',
      }}>
        <MarkdownText text={message.content} />
      </div>

      {/* Result metadata */}
      {result && !result.no_results && (
        <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 6 }}>
          {/* Confidence + concepts row */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <ConfidencePill value={result.confidence} />
            {result.concepts.slice(0, 3).map((c, i) => (
              <span key={i} style={{
                background: 'var(--color-surface-2)',
                border: '1px solid var(--color-border)',
                borderRadius: 20,
                fontSize: '0.65rem',
                color: 'var(--color-text-muted)',
                padding: '2px 8px',
              }}>{c}</span>
            ))}
          </div>

          {/* Expandable reasoning path */}
          {result.reasoning_path.length > 0 && (
            <button
              onClick={() => setShowPath(!showPath)}
              style={{
                background: 'none', border: 'none', cursor: 'pointer',
                color: 'var(--color-blue)', fontSize: '0.7rem',
                textAlign: 'left', padding: '2px 0',
              }}
            >
              {showPath ? '▾' : '▸'} {result.reasoning_path.length} reasoning steps · {result.traversed_node_ids.length} nodes traversed
            </button>
          )}

          {showPath && (
            <div style={{
              background: 'var(--color-surface)',
              border: '1px solid var(--color-border)',
              borderRadius: 8,
              padding: '8px 10px',
              display: 'flex', flexDirection: 'column', gap: 4,
              maxHeight: 160, overflowY: 'auto',
            }}>
              {result.reasoning_path.slice(0, 10).map((step, i) => (
                <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.68rem' }}>
                  <span style={{
                    color: getEntityColor(step.node_type),
                    fontWeight: 600,
                    width: 6, height: 6,
                    borderRadius: '50%',
                    background: getEntityColor(step.node_type),
                    display: 'inline-block', flexShrink: 0,
                  }} />
                  <span style={{ color: 'var(--color-text-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                    {step.relationship}
                  </span>
                  <span style={{ color: getEntityColor(step.node_type), fontWeight: 600 }}>
                    {step.node_name}
                  </span>
                  <span style={{ color: 'var(--color-text-disabled)', marginLeft: 'auto' }}>
                    {Math.round(step.confidence * 100)}%
                  </span>
                </div>
              ))}
            </div>
          )}

          {/* Related papers */}
          {result.related_papers.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 2 }}>
              <span style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', alignSelf: 'center' }}>Papers:</span>
              {result.related_papers.slice(0, 3).map((p, i) => (
                <a key={i} href={p.arxiv_id ? `https://arxiv.org/abs/${p.arxiv_id}` : '#'}
                  target="_blank" rel="noopener noreferrer"
                  style={{
                    fontSize: '0.65rem',
                    color: 'var(--color-blue)',
                    background: 'var(--color-blue-glow)',
                    border: '1px solid var(--color-blue-border)',
                    borderRadius: 20,
                    padding: '2px 8px',
                    textDecoration: 'none',
                    maxWidth: 180,
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}>
                  {p.title.slice(0, 35)}{p.title.length > 35 ? '…' : ''}
                </a>
              ))}
            </div>
          )}

          {/* Research gaps */}
          {result.research_gaps.length > 0 && (
            <div style={{
              background: 'rgba(239,68,68,0.05)',
              border: '1px solid rgba(239,68,68,0.15)',
              borderRadius: 6,
              padding: '6px 10px',
              fontSize: '0.68rem',
              color: '#EF4444',
            }}>
              🔍 Gap: {result.research_gaps[0].slice(0, 150)}{result.research_gaps[0].length > 150 ? '…' : ''}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// ── Thinking Indicator ────────────────────────────────────────────

const ThinkingIndicator: React.FC = () => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16, animation: 'fadeIn 0.2s ease' }}>
    <div style={{
      display: 'flex', gap: 4, padding: '10px 14px',
      background: 'var(--color-surface-2)',
      border: '1px solid var(--color-border)',
      borderRadius: '4px 14px 14px 14px',
    }}>
      {[0, 0.2, 0.4].map((delay, i) => (
        <span key={i} style={{
          width: 6, height: 6, borderRadius: '50%',
          background: 'var(--color-blue)',
          display: 'inline-block',
          animation: `pulse-glow 1.2s ease ${delay}s infinite`,
        }} />
      ))}
    </div>
    <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
      Traversing knowledge graph…
    </span>
  </div>
);

// ── Result Meta Strip ─────────────────────────────────────────────

const ResultMetaStrip: React.FC<{ result: ReasoningResult }> = ({ result }) => (
  <div className="glass" style={{
    borderRadius: 10, padding: '8px 14px',
    display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap',
  }}>
    <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
      Reasoning path:
    </span>
    <span style={{ fontSize: '0.7rem', color: 'var(--color-emerald)', fontWeight: 600 }}>
      {result.traversed_node_ids.length} nodes · {result.traversed_edge_ids.length} edges
    </span>
    <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
      Intent: <strong style={{ color: 'var(--color-blue)' }}>{result.intent}</strong>
    </span>
    {result.research_gaps.length > 0 && (
      <span style={{ fontSize: '0.7rem', color: '#EF4444' }}>
        {result.research_gaps.length} research gaps found
      </span>
    )}
  </div>
);

// ── Confidence Pill ───────────────────────────────────────────────

const ConfidencePill: React.FC<{ value: number }> = ({ value }) => {
  const pct = Math.round(value * 100);
  const color = pct >= 80 ? 'var(--color-emerald)' : pct >= 50 ? 'var(--color-amber)' : 'var(--color-rose)';
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 4,
      fontSize: '0.65rem', fontWeight: 700,
      color,
      background: `${color}18`,
      border: `1px solid ${color}35`,
      borderRadius: 20, padding: '2px 8px',
    }}>
      ◉ {pct}% confidence
    </span>
  );
};

// ── Node Detail Panel ─────────────────────────────────────────────

const NodeDetailPanel: React.FC<{ node: GraphNode; onClose: () => void }> = ({ node, onClose }) => {
  const color = getEntityColor(node.type);
  return (
    <div style={{
      position: 'fixed', right: 0, top: 0, bottom: 0, width: 320,
      background: 'rgba(255, 255, 255, 0.97)',
      borderLeft: `1px solid ${color}30`,
      boxShadow: `var(--shadow-lg), -4px 0 32px ${color}10`,
      zIndex: 200,
      display: 'flex', flexDirection: 'column',
      animation: 'fadeInLeft 0.25s ease',
      backdropFilter: 'blur(20px)',
    }}>
      {/* Header */}
      <div style={{
        padding: '16px 18px',
        borderBottom: '1px solid var(--color-border)',
        display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start',
      }}>
        <div>
          <div style={{
            display: 'inline-block',
            background: `${color}20`,
            color,
            border: `1px solid ${color}40`,
            borderRadius: 20,
            fontSize: '0.65rem', fontWeight: 700,
            letterSpacing: '0.04em', textTransform: 'uppercase',
            padding: '2px 8px', marginBottom: 6,
          }}>{getEntityLabel(node.type)}</div>
          <p style={{ color: 'var(--color-text-primary)', fontWeight: 700, fontSize: '0.95rem', lineHeight: 1.3 }}>
            {node.label || node.title || ''}
          </p>
        </div>
        <button className="btn btn-ghost btn-icon" onClick={onClose} style={{ flexShrink: 0 }}>✕</button>
      </div>

      {/* Content */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '16px 18px', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {/* Description */}
        {(node.abstract || node.description) && (
          <section>
            <p style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 6 }}>Abstract / Description</p>
            <p style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)', lineHeight: 1.6 }}>
              {((node.abstract || node.description) as string).slice(0, 350)}
              {((node.abstract || node.description) as string).length > 350 ? '…' : ''}
            </p>
          </section>
        )}

        {/* Paper specific */}
        {node.type === 'Paper' && (
          <section style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {node.authors && (
              <div>
                <p style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 4 }}>Authors</p>
                <p style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)' }}>
                  {Array.isArray(node.authors) ? node.authors.slice(0, 4).join(', ') : node.authors}
                </p>
              </div>
            )}
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {node.year && <span className="badge badge-blue">{node.year}</span>}
              {node.venue && <span className="badge badge-emerald">{(node.venue as string).slice(0, 20)}</span>}
            </div>
            {node.arxiv_id && (
              <a href={`https://arxiv.org/abs/${node.arxiv_id}`} target="_blank" rel="noopener noreferrer"
                className="btn btn-secondary"
                style={{ fontSize: '0.72rem', alignSelf: 'flex-start', textDecoration: 'none' }}>
                arXiv: {node.arxiv_id} ↗
              </a>
            )}
          </section>
        )}

        {/* Agent specific */}
        {node.type === 'Agent' && node.backbone_llm && (
          <section>
            <p style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 4 }}>Backbone LLM</p>
            <span className="badge badge-blue">{node.backbone_llm as string}</span>
          </section>
        )}

        {node.type === 'Agent' && node.capabilities && (node.capabilities as string[]).length > 0 && (
          <section>
            <p style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 6 }}>Capabilities</p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
              {(node.capabilities as string[]).map((cap, i) => (
                <span key={i} className="badge badge-emerald">{cap}</span>
              ))}
            </div>
          </section>
        )}

        {/* Aliases */}
        {node.aliases && node.aliases.length > 0 && (
          <section>
            <p style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 6 }}>Also known as</p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
              {node.aliases.slice(0, 6).map((alias, i) => (
                <span key={i} style={{
                  fontSize: '0.68rem', color: 'var(--color-text-muted)',
                  background: 'var(--color-surface-2)',
                  border: '1px solid var(--color-border)',
                  borderRadius: 4, padding: '2px 6px',
                }}>{alias}</span>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
};

// ── Minimal Markdown Renderer ────────────────────────────────────

const MarkdownText: React.FC<{ text: string }> = ({ text }) => {
  const lines = text.split('\n');
  return (
    <div className="prose" style={{ fontSize: '0.82rem' }}>
      {lines.map((line, i) => {
        if (line.startsWith('### ')) {
          return <h3 key={i} style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--color-text-primary)', marginTop: 12, marginBottom: 6 }}>{line.slice(4)}</h3>;
        }
        if (line.startsWith('## ')) {
          return <h2 key={i} style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--color-text-primary)', marginTop: 16, marginBottom: 8, borderBottom: '1px solid var(--color-border)', paddingBottom: 4 }}>{line.slice(3)}</h2>;
        }
        if (line.startsWith('# ')) {
          return <h1 key={i} style={{ fontSize: '1.15rem', fontWeight: 800, color: 'var(--color-text-primary)', marginTop: 20, marginBottom: 10 }}>{line.slice(2)}</h1>;
        }
        if (line.startsWith('**') && line.endsWith('**')) {
          return <p key={i} style={{ fontWeight: 700, color: 'var(--color-text-primary)' }}>{line.slice(2, -2)}</p>;
        }
        if (line.startsWith('> ')) {
          return (
            <blockquote key={i} style={{
              borderLeft: '3px solid var(--color-blue)',
              paddingLeft: 10, margin: '6px 0',
              color: 'var(--color-text-muted)', fontStyle: 'italic', fontSize: '0.78rem',
            }}>
              {line.slice(2)}
            </blockquote>
          );
        }
        if (line.startsWith('- ')) {
          return <p key={i} style={{ paddingLeft: 12, position: 'relative' }}>
            <span style={{ position: 'absolute', left: 0, color: 'var(--color-blue)' }}>·</span>
            <MarkdownInline text={line.slice(2)} />
          </p>;
        }
        if (!line.trim()) return <div key={i} style={{ height: 6 }} />;
        return <p key={i}><MarkdownInline text={line} /></p>;
      })}
    </div>
  );
};

const MarkdownInline: React.FC<{ text: string }> = ({ text }) => {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith('**') && part.endsWith('**')
          ? <strong key={i} style={{ color: 'var(--color-text-primary)', fontWeight: 600 }}>{part.slice(2, -2)}</strong>
          : <React.Fragment key={i}>{part}</React.Fragment>
      )}
    </>
  );
};
