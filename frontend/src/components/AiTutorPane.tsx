import { useEffect, useRef, useState } from 'react';
import { Bot, Send, Sparkles } from 'lucide-react';
import type { ChatMessage, DiagnosticItem } from '../types';

interface AiTutorPaneProps {
  diagnostics: DiagnosticItem[];
  messages: ChatMessage[];
  loading: boolean;
  onSendMessage: (text: string) => void;
  onFocusBlock: (blockId: string) => void;
}

const QUICK_PROMPTS = [
  '今のプログラムを見て',
  '壁にぶつかる原因は？',
  'ヒントをちょうだい',
];

export function AiTutorPane({
  diagnostics,
  messages,
  loading,
  onSendMessage,
  onFocusBlock,
}: AiTutorPaneProps) {
  const [draft, setDraft] = useState('');
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages.length, loading]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim() || loading) return;
    onSendMessage(draft);
    setDraft('');
  };

  return (
    <section className="pane" aria-label="ルールベース診断とAIチャット">
      <div className="pane-header">
        <div className="pane-title">
          <Bot size={15} />
          診断 &amp; AIチューター
        </div>
        <span style={{ fontSize: 11, color: 'var(--ink-muted)', fontWeight: 600 }}>
          AST解析 + ローカルLLM
        </span>
      </div>

      <div className="diagnostics-section" aria-label="ルールベース診断">
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 5,
            fontSize: 11,
            fontWeight: 700,
            color: 'var(--ink-secondary)',
          }}
        >
          <Sparkles size={12} />
          自動ルール診断（{diagnostics.length}件）
        </div>
        {diagnostics.length === 0 ? (
          <div className="diag-card sev-info">ブロックを配置すると自動チェックされます。</div>
        ) : (
          diagnostics.map((item, idx) => {
            const firstBlockId = item.block_ids?.[0];
            return (
              <button
                key={`${item.code}-${idx}`}
                type="button"
                className={`diag-card sev-${item.severity} ${firstBlockId ? 'clickable' : ''}`}
                onClick={() => {
                  if (firstBlockId) onFocusBlock(firstBlockId);
                }}
              >
                <div className="diag-title">
                  <span>{item.title}</span>
                  {firstBlockId && <span className="diag-jump">ブロック表示 →</span>}
                </div>
                <div>{item.message}</div>
              </button>
            );
          })
        )}
      </div>

      <div className="chat-section">
        <div className="chat-quick-bar">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              className="quick-chip"
              disabled={loading}
              onClick={() => onSendMessage(q)}
            >
              {q}
            </button>
          ))}
        </div>

        <div id="chat-messages" className="chat-messages" aria-live="polite">
          {messages.map((msg, idx) => (
            <div key={idx} className={`chat-bubble ${msg.role}`}>
              {msg.role === 'assistant' && msg.source && (
                <div>
                  <span className={`chat-source-tag ${msg.source === 'local_llm' ? 'llm' : ''}`}>
                    {msg.source === 'local_llm'
                      ? `ローカルLLM (${msg.model ?? 'OpenAI互換'})`
                      : 'ルールベース応答'}
                  </span>
                </div>
              )}
              {msg.content}
            </div>
          ))}
          {loading && (
            <div className="chat-bubble assistant">
              考え中です...（ASTと実況ログを確認中）
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form className="chat-input-form" onSubmit={submit}>
          <input
            id="chat-input"
            type="text"
            className="chat-input"
            placeholder="AI先生に質問する..."
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            disabled={loading}
          />
          <button
            id="btn-chat-send"
            type="submit"
            className="btn btn-primary"
            disabled={loading || !draft.trim()}
            aria-label="送信"
          >
            <Send size={14} />
          </button>
        </form>
      </div>
    </section>
  );
}
