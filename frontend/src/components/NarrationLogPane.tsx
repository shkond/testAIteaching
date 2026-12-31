import { useEffect, useRef } from 'react';
import { Activity, Eraser } from 'lucide-react';
import type { ExecutionLogEntry, StepResult } from '../types';
import { StageMiniMap } from './StageMiniMap';

interface NarrationLogPaneProps {
  worldState: StepResult | null;
  logs: ExecutionLogEntry[];
  onClearLogs: () => void;
  onFocusBlock: (blockId: string) => void;
}

export function NarrationLogPane({
  worldState,
  logs,
  onClearLogs,
  onFocusBlock,
}: NarrationLogPaneProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [logs.length]);

  return (
    <section className="pane" aria-label="ステージ状況と実況ログ">
      <div className="pane-header">
        <div className="pane-title">
          <Activity size={15} />
          ステージ状況 &amp; 実況ログ
        </div>
        <button
          id="btn-clear-logs"
          type="button"
          className="btn btn-ghost"
          onClick={onClearLogs}
          title="実況ログを消去します"
        >
          <Eraser size={13} />
          ログ消去
        </button>
      </div>

      <StageMiniMap worldState={worldState} />

      <div id="narration-log-list" className="log-list" aria-live="polite">
        {logs.length === 0 ? (
          <div className="log-empty">
            「▶ 実行」または「⏭ 1ステップ」を押すと、
            <br />
            今動かしているブロックの実行内容と
            <br />
            条件判定の結果（TRUE / FALSE）が
            <br />
            ここにリアルタイムで実況されます。
          </div>
        ) : (
          logs.map((entry, idx) => {
            const clickable = Boolean(entry.block_id);
            return (
              <div
                key={`${entry.step}-${idx}-${entry.timestamp}`}
                className={`log-item cat-${entry.category} ${clickable ? 'clickable' : ''}`}
                onClick={() => {
                  if (entry.block_id) onFocusBlock(entry.block_id);
                }}
                title={clickable ? 'クリックして該当ブロックを強調表示' : undefined}
              >
                <div className="log-meta">
                  {entry.step > 0 && <span className="log-step">#{entry.step}</span>}
                  <span className="log-block-badge">{entry.block_label}</span>
                  {entry.condition_result === true && (
                    <span className="bool-pill true">TRUE (はい)</span>
                  )}
                  {entry.condition_result === false && (
                    <span className="bool-pill false">FALSE (いいえ)</span>
                  )}
                </div>
                <div className="log-message">{entry.message}</div>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>
    </section>
  );
}
