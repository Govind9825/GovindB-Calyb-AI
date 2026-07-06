/**
 * pages/DemoPage.tsx
 * ------------------
 * Interactive Demo Page presenting canonical queries and reasoning engine responses.
 * Designed in a clean light-mode theme with glassmorphic cards and soft shadows.
 */

import React, { useState } from 'react';
import { Brain, Layers, Quote, AlertTriangle, BookOpen, ChevronRight, Zap } from 'lucide-react';

interface PredefinedQuery {
  id: string;
  query: string;
  category: string;
  confidence: number;
  steps: number;
  nodesTraversed: number;
  matchedConcepts: string[];
  papers: string[];
  findingsOrGaps?: string;
  evidence: string[];
  resultsTitle: string;
  results: {
    title: string;
    description: string;
    type?: string;
  }[];
}

const DEMO_QUERIES: PredefinedQuery[] = [
  {
    id: 'react-reflexion',
    query: 'Compare ReAct and Reflexion',
    category: 'Agent Frameworks',
    confidence: 77,
    steps: 119,
    nodesTraversed: 129,
    matchedConcepts: [
      'ReAct',
      'Reflexion',
      'Reflexion: Language Agents with Verbal Reinforcement Learning',
      'ReAct: Synergizing Reasoning and Acting in Language Models'
    ],
    papers: [
      'A Survey on Large Language Model based Autonomous Agents',
      'OpenHands: An Open Platform for AI Agents',
      'A Dynamic LLM-Powered Agent Database & Evaluation Network'
    ],
    findingsOrGaps: 'Limited exploration of value learning in natural language and off-policy exploration techniques for language agents.',
    evidence: [
      'Evaluation record: Reflexion on HumanEval',
      'Evaluation record: Reflexion on HumanEval',
      'However, it remains challenging for these language agents to quickly and efficiently learn from trial-and-error as traditional reinforcement learning methods require extensive training samples and experience.'
    ],
    resultsTitle: 'Comparison Breakdown',
    results: [
      {
        title: 'OUTPERFORMS: GPT-4',
        description: 'Reflexion achieves a 91% pass@1 accuracy on the HumanEval coding benchmark, surpassing the previous state-of-the-art GPT-4 that achieves 80%.'
      },
      {
        title: 'OUTPERFORMS: Claude-3',
        description: 'gpt-4 presents the best performance on 6 out of 8 datasets in AGENTBENCH.'
      },
      {
        title: 'OUTPERFORMS: GPT-3.5',
        description: 'We show that SELF-REFINE outperforms direct generation from strong LLMs like GPT-3.5 (text-davinci-003 and gpt-3.5-turbo; OpenAI; Ouyang et al., 2022).'
      }
    ]
  },
  {
    id: 'memory-implementation',
    query: 'How do modern agents implement memory?',
    category: 'Architecture',
    confidence: 74,
    steps: 49,
    nodesTraversed: 57,
    matchedConcepts: [
      'Long-term Reasoning in Agents',
      'MemGPT',
      'Historical Execution Memory',
      'Long-term Memory',
      'Short-term Memory'
    ],
    papers: [
      'A Survey on Large Language Model based Autonomous Agents',
      'OpenHands: An Open Platform for AI Agents',
      'AgentBench: Evaluating LLMs as Agents'
    ],
    findingsOrGaps: undefined,
    evidence: [
      'Working context is a fixed-size read/write block of unstructured text, writeable only via MemGPT function calls.',
      'The queue manager writes both the incoming message and the generated LLM output to recall storage (the MemGPT message database).',
      'The LLM is prompted to use MemGPT functions to store important information contained in the FIFO queue to working context or archival storage (a read/write database storing arbitrary length text objects).'
    ],
    resultsTitle: 'Memory Mechanisms',
    results: [
      {
        title: 'Working Context',
        description: 'Working context is a fixed-size read/write block of unstructured text, writeable only via MemGPT function calls.'
      },
      {
        title: 'Recall Storage',
        description: 'The queue manager writes both the incoming message and the generated LLM output to recall storage (the MemGPT message database).'
      },
      {
        title: 'Archival Storage',
        description: 'Enables the LLM to use MemGPT functions to store important information contained in the FIFO queue to working context or archival storage.'
      },
      {
        title: 'FIFO Queue',
        description: 'The FIFO queue stores a rolling history of messages, including messages between the agent and user, as well as system messages.'
      }
    ]
  },
  {
    id: 'coding-benchmarks',
    query: 'Which benchmarks evaluate coding agents?',
    category: 'Benchmarks & Evaluation',
    confidence: 72,
    steps: 76,
    nodesTraversed: 84,
    matchedConcepts: [
      'Greedy Decoding',
      'OSWORLD: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments',
      'Turing Test',
      'AgentBench',
      'Code Optimization'
    ],
    papers: [
      'A Survey on Large Language Model based Autonomous Agents',
      'OpenHands: An Open Platform for AI Agents',
      'AgentBench: Evaluating LLMs as Agents'
    ],
    findingsOrGaps: 'Agents lack interaction commonsense knowledge and domain-specific feature understanding.',
    evidence: [
      "Paper proposes agent 'Claude-3-Opus'.",
      "Paper proposes agent 'Gemini-Pro-1.5'.",
      "Paper proposes agent 'CogAgent'."
    ],
    resultsTitle: 'Relevant Benchmarks',
    results: [
      {
        title: 'OSWORLD Benchmark',
        description: "Paper proposes benchmark 'OSWORLD Benchmark'."
      },
      {
        title: 'SWE-bench',
        description: "Paper proposes benchmark 'SWE-bench'."
      },
      {
        title: 'GAIA',
        description: "Paper proposes benchmark 'GAIA'."
      },
      {
        title: 'WebArena',
        description: "Paper proposes environment 'WebArena'."
      },
      {
        title: 'M3ToolEval',
        description: "Paper proposes benchmark 'M3ToolEval'."
      }
    ]
  },
  {
    id: 'multiagent-gaps',
    query: 'What research gaps exist in multi-agent collaboration?',
    category: 'Research Gaps',
    confidence: 73,
    steps: 48,
    nodesTraversed: 56,
    matchedConcepts: [
      'Multi-Agent Collaboration',
      'ResearchGap-9c780e-0',
      'Multi-Agent Systems',
      'Ineffective Multi-Agent Collaboration',
      'Multi-Agent Coordination'
    ],
    papers: [
      'OpenHands: An Open Platform for AI Agents',
      'A Survey on Large Language Model based Autonomous Agents',
      'AgentBench: Evaluating LLMs as Agents'
    ],
    findingsOrGaps: 'Limited knowledge about optimal strategies for code training in agent development.',
    evidence: [
      "Paper proposes agent 'AgentVerse'.",
      "Paper proposes agent 'ReAct'.",
      "Paper proposes agent 'AutoGPT'."
    ],
    resultsTitle: 'Research Gaps',
    results: [
      {
        title: 'Optimal Code Training Strategies',
        description: 'Limited knowledge about optimal strategies for code training in agent development.'
      },
      {
        title: 'Generalizability and Scope Narrowness',
        description: 'Narrow focus in existing multi-agent research on specific and limited tasks, leaving generalizability uncertain.'
      }
    ]
  }
];

export const DemoPage: React.FC = () => {
  const [selectedId, setSelectedId] = useState<string>(DEMO_QUERIES[0].id);
  const currentQuery = DEMO_QUERIES.find(q => q.id === selectedId) || DEMO_QUERIES[0];

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100%',
      gap: 16,
      overflow: 'hidden',
      background: '#F8FAFC',
      padding: '24px',
      borderRadius: '20px',
      fontFamily: 'Inter, sans-serif',
    }}>
      {/* Header section */}
      <div style={{ flexShrink: 0 }}>
        <h1 style={{
          fontSize: '1.35rem',
          fontWeight: 800,
          color: '#0F172A',
          letterSpacing: '-0.02em',
          marginBottom: 6,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
        }}>
          <span style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: 30,
            height: 30,
            borderRadius: 8,
            background: 'linear-gradient(135deg, #3B82F6 0%, #8B5CF6 100%)',
            color: '#FFFFFF',
            fontSize: '1.05rem',
            boxShadow: '0 4px 12px rgba(59,130,246,0.2)',
          }}>◈</span>
          Reasoning Engine Demo
        </h1>
        <p style={{ fontSize: '0.82rem', color: '#475569', lineHeight: 1.5, maxWidth: '900px' }}>
          This page presents pre-computed execution results for key questions in the Agentic AI domain. Since our knowledge source is a curated research corpus, asking queries formatted similarly to these on the <strong>Research Assistant</strong> page will yield the most detailed and deterministic answers.
        </p>
      </div>

      {/* Main Grid */}
      <div style={{
        flex: 1,
        display: 'grid',
        gridTemplateColumns: '340px 1fr',
        gap: 20,
        minHeight: 0,
      }}>
        {/* Sidebar - Predefined Queries */}
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          overflowY: 'auto',
          paddingRight: 4,
        }}>
          {DEMO_QUERIES.map(q => {
            const isSelected = q.id === selectedId;
            return (
              <button
                key={q.id}
                onClick={() => setSelectedId(q.id)}
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'flex-start',
                  textAlign: 'left',
                  padding: '16px 18px',
                  borderRadius: '16px',
                  border: isSelected ? '1.5px solid #3B82F6' : '1px solid rgba(226, 232, 240, 0.8)',
                  background: isSelected 
                    ? 'rgba(255, 255, 255, 0.9)' 
                    : 'rgba(255, 255, 255, 0.45)',
                  boxShadow: isSelected 
                    ? '0 10px 25px -5px rgba(59, 130, 246, 0.15)' 
                    : '0 4px 15px -3px rgba(148, 163, 184, 0.05)',
                  backdropFilter: 'blur(12px)',
                  cursor: 'pointer',
                  transition: 'all 0.25s cubic-bezier(0.4, 0, 0.2, 1)',
                  outline: 'none',
                }}
              >
                <span style={{
                  fontSize: '0.65rem',
                  fontWeight: 700,
                  textTransform: 'uppercase',
                  color: isSelected ? '#3B82F6' : '#64748B',
                  letterSpacing: '0.06em',
                  marginBottom: 6,
                }}>
                  {q.category}
                </span>
                <span style={{
                  fontSize: '0.85rem',
                  fontWeight: 700,
                  color: isSelected ? '#0F172A' : '#334155',
                  lineHeight: 1.4,
                }}>
                  {q.query}
                </span>
                <div style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  marginTop: 12,
                  fontSize: '0.7rem',
                  color: '#64748B',
                  fontWeight: 500,
                }}>
                  <span style={{ color: isSelected ? '#10B981' : '#64748B', fontWeight: 600 }}>{q.confidence}% confidence</span>
                  <span style={{ color: '#E2E8F0' }}>•</span>
                  <span>{q.steps} steps</span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Query Output Area (Glassmorphic Container) */}
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          background: 'rgba(255, 255, 255, 0.65)',
          backdropFilter: 'blur(12px)',
          border: '1px solid rgba(255, 255, 255, 0.7)',
          boxShadow: '0 20px 40px -15px rgba(148, 163, 184, 0.12)',
          borderRadius: '24px',
          overflow: 'hidden',
          minHeight: 0,
        }}>
          {/* Header of details panel */}
          <div style={{
            padding: '20px 24px',
            borderBottom: '1px solid rgba(226, 232, 240, 0.8)',
            background: 'rgba(255, 255, 255, 0.4)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexShrink: 0,
          }}>
            <div>
              <span style={{
                fontSize: '0.65rem',
                fontWeight: 700,
                color: '#3B82F6',
                textTransform: 'uppercase',
                background: 'rgba(59, 130, 246, 0.08)',
                padding: '3px 10px',
                borderRadius: '8px',
                letterSpacing: '0.04em',
              }}>
                Active Query
              </span>
              <h2 style={{
                fontSize: '1.05rem',
                fontWeight: 800,
                color: '#0F172A',
                marginTop: 8,
                letterSpacing: '-0.01em',
              }}>
                {currentQuery.query}
              </h2>
            </div>

            {/* Confidence Badge */}
            <div style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'flex-end',
            }}>
              <span style={{
                fontSize: '1.35rem',
                fontWeight: 800,
                color: '#10B981',
                display: 'flex',
                alignItems: 'center',
                gap: 4,
              }}>
                <Zap size={15} fill="currentColor" /> {currentQuery.confidence}%
              </span>
              <span style={{ fontSize: '0.68rem', color: '#64748B', fontWeight: 500, marginTop: 2 }}>
                Reasoning Confidence
              </span>
            </div>
          </div>

          {/* Body of details panel - Scrollable */}
          <div style={{
            flex: 1,
            overflowY: 'auto',
            padding: '24px',
            display: 'flex',
            flexDirection: 'column',
            gap: 22,
          }}>
            {/* Quick Metrics */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(3, 1fr)',
              gap: 16,
            }}>
              {[
                { label: 'Matched Concepts', val: `${currentQuery.matchedConcepts.length} entities` },
                { label: 'Reasoning Search Path', val: `${currentQuery.steps} steps` },
                { label: 'Nodes Traversed', val: `${currentQuery.nodesTraversed} nodes` }
              ].map((m, idx) => (
                <div
                  key={idx}
                  style={{
                    padding: '12px 16px',
                    background: 'rgba(255, 255, 255, 0.8)',
                    border: '1px solid rgba(255, 255, 255, 0.9)',
                    borderRadius: '12px',
                    boxShadow: '0 4px 12px rgba(148, 163, 184, 0.04)',
                  }}
                >
                  <div style={{ fontSize: '0.68rem', color: '#64748B', fontWeight: 500, marginBottom: 2 }}>{m.label}</div>
                  <div style={{ fontSize: '0.85rem', fontWeight: 700, color: '#0F172A' }}>{m.val}</div>
                </div>
              ))}
            </div>

            {/* Matched Concepts */}
            <div>
              <div style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                color: '#64748B',
                textTransform: 'uppercase',
                marginBottom: 8,
                letterSpacing: '0.06em',
                display: 'flex',
                alignItems: 'center',
                gap: 5,
              }}>
                <Brain size={13} style={{ color: '#3B82F6' }} /> Matched Ontology Concepts
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {currentQuery.matchedConcepts.map((concept, i) => (
                  <span
                    key={i}
                    style={{
                      fontSize: '0.72rem',
                      fontWeight: 600,
                      background: 'rgba(255, 255, 255, 0.9)',
                      color: '#334155',
                      border: '1px solid rgba(226, 232, 240, 0.8)',
                      padding: '4px 10px',
                      borderRadius: '8px',
                      boxShadow: '0 2px 6px rgba(148, 163, 184, 0.03)',
                    }}
                  >
                    {concept}
                  </span>
                ))}
              </div>
            </div>

            {/* Main Results */}
            <div>
              <div style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                color: '#64748B',
                textTransform: 'uppercase',
                marginBottom: 10,
                letterSpacing: '0.06em',
                display: 'flex',
                alignItems: 'center',
                gap: 5,
              }}>
                <Layers size={13} style={{ color: '#3B82F6' }} /> {currentQuery.resultsTitle}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {currentQuery.results.map((res, i) => (
                  <div
                    key={i}
                    style={{
                      padding: '14px 16px',
                      background: 'rgba(255, 255, 255, 0.7)',
                      border: '1px solid rgba(255, 255, 255, 0.9)',
                      borderRadius: '14px',
                      boxShadow: '0 4px 15px rgba(148, 163, 184, 0.03)',
                    }}
                  >
                    <div style={{
                      fontSize: '0.8rem',
                      fontWeight: 750,
                      color: '#3B82F6',
                      marginBottom: 4,
                    }}>
                      • {res.title}
                    </div>
                    <div style={{
                      fontSize: '0.8rem',
                      color: '#334155',
                      lineHeight: 1.5,
                    }}>
                      {res.description}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Evidence Block */}
            <div>
              <div style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                color: '#64748B',
                textTransform: 'uppercase',
                marginBottom: 10,
                letterSpacing: '0.06em',
                display: 'flex',
                alignItems: 'center',
                gap: 5,
              }}>
                <Quote size={13} style={{ color: '#3B82F6' }} /> Grounding Evidence Quotes
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {currentQuery.evidence.map((ev, i) => (
                  <blockquote
                    key={i}
                    style={{
                      margin: 0,
                      padding: '10px 14px',
                      background: 'rgba(59, 130, 246, 0.03)',
                      borderLeft: '3px solid #3B82F6',
                      borderRadius: '0 8px 8px 0',
                      color: '#475569',
                      fontSize: '#0.78rem',
                      lineHeight: 1.5,
                      fontStyle: 'italic',
                    }}
                  >
                    "{ev}"
                  </blockquote>
                ))}
              </div>
            </div>

            {/* Findings & Gaps */}
            {currentQuery.findingsOrGaps && (
              <div style={{
                padding: '14px 16px',
                background: 'rgba(239, 68, 68, 0.03)',
                border: '1px solid rgba(239, 68, 68, 0.1)',
                borderRadius: '14px',
                display: 'flex',
                gap: 12,
                alignItems: 'flex-start',
              }}>
                <AlertTriangle size={16} style={{ color: '#EF4444', flexShrink: 0, marginTop: 1 }} />
                <div>
                  <div style={{
                    fontSize: '0.7rem',
                    fontWeight: 700,
                    color: '#EF4444',
                    textTransform: 'uppercase',
                    letterSpacing: '0.04em',
                    marginBottom: 2,
                  }}>
                    Identified Research Gap
                  </div>
                  <p style={{
                    fontSize: '0.78rem',
                    color: '#475569',
                    lineHeight: 1.45,
                    margin: 0,
                  }}>
                    {currentQuery.findingsOrGaps}
                  </p>
                </div>
              </div>
            )}

            {/* Papers Cited */}
            <div>
              <div style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                color: '#64748B',
                textTransform: 'uppercase',
                marginBottom: 8,
                letterSpacing: '0.06em',
                display: 'flex',
                alignItems: 'center',
                gap: 5,
              }}>
                <BookOpen size={13} style={{ color: '#3B82F6' }} /> Source Papers Cited
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {currentQuery.papers.map((paper, i) => (
                  <div
                    key={i}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      fontSize: '0.76rem',
                      color: '#475569',
                      padding: '4px 0',
                    }}
                  >
                    <ChevronRight size={12} style={{ color: '#3B82F6', flexShrink: 0 }} />
                    <span style={{ textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                      {paper}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
