import {
  Pause,
  Play,
  RotateCcw,
  Settings,
  SkipForward,
  Square,
} from 'lucide-react';
import type { ConnectionStatus, RunState, StageSummary } from '../types';

interface HeaderBarProps {
  stages: StageSummary[];
  currentStageId: string;
  runState: RunState;
  stepDelayMs: number;
  connection: ConnectionStatus;
  wsOpen: boolean;
  onSelectStage: (stageId: string) => void;
  onRun: () => void;
  onStep: () => void;
  onPauseToggle: () => void;
  onStop: () => void;
  onReset: () => void;
  onDelayChange: (ms: number) => void;
  onOpenSettings: () => void;
}

export function HeaderBar({
  stages,
  currentStageId,
  runState,
  stepDelayMs,
  connection,
  wsOpen,
  onSelectStage,
  onRun,
  onStep,
  onPauseToggle,
  onStop,
  onReset,
  onDelayChange,
  onOpenSettings,
}: HeaderBarProps) {
  const isRunning = runState === 'running';
  const isPaused = runState === 'paused';
  const isBusy = isRunning || isPaused;

  const connLabel =
    !wsOpen
      ? 'バックエンド未接続'
      : connection.mode === 'papermc'
        ? connection.connected
          ? 'PaperMC 接続中'
          : 'PaperMC 未接続'
        : '内蔵シミュレーター';

  const connOk = wsOpen && (connection.mode === 'simulator' || connection.connected);

  return (
    <header className="header-bar">
      <div className="header-brand">
        <div className="brand-mark" aria-hidden="true">
          C
        </div>
        <div className="brand-titles">
          <h1>CraftDebug Studio</h1>
          <p className="brand-subtitle">Minecraft × Blockly デバッグ学習環境</p>
        </div>
      </div>

      <div className="header-controls">
        <select
          id="stage-select"
          className="control-select stage-select"
          aria-label="ステージ選択"
          value={currentStageId}
          onChange={(e) => onSelectStage(e.target.value)}
        >
          {stages.length === 0 ? (
            <option value="stage1_basic">ステージ1: はじめての移動</option>
          ) : (
            stages.map((stage) => (
              <option key={stage.id} value={stage.id}>
                {stage.name}
              </option>
            ))
          )}
        </select>

        <button
          id="btn-run"
          type="button"
          className="btn btn-primary"
          onClick={onRun}
          disabled={isRunning}
          title="プログラムを自動ウェイト付きで実行します"
        >
          <Play size={14} fill="currentColor" />
          実行
        </button>

        <button
          id="btn-step"
          type="button"
          className="btn btn-step"
          onClick={onStep}
          title="1ブロックずつ進めて確認します"
        >
          <SkipForward size={14} />
          1ステップ
        </button>

        <button
          id="btn-pause"
          type="button"
          className="btn btn-amber"
          onClick={onPauseToggle}
          disabled={!isBusy}
          title={isPaused ? '実行を再開します' : '一時停止します'}
        >
          {isPaused ? <Play size={14} /> : <Pause size={14} />}
          {isPaused ? '再開' : '一時停止'}
        </button>

        <button
          id="btn-stop"
          type="button"
          className="btn btn-danger"
          onClick={onStop}
          disabled={!isBusy}
          title="実行を停止します"
        >
          <Square size={13} fill="currentColor" />
          停止
        </button>

        <button
          id="btn-reset"
          type="button"
          className="btn btn-secondary"
          onClick={onReset}
          title="ステージ内のブロックとエージェント位置を初期化します"
        >
          <RotateCcw size={14} />
          リセット
        </button>

        <select
          id="speed-select"
          className="control-select speed-select"
          aria-label="1ステップ待機時間"
          value={stepDelayMs}
          onChange={(e) => onDelayChange(Number(e.target.value))}
          title="1アクションごとの自動ウェイト時間"
        >
          <option value={200}>ウェイト: 0.2秒</option>
          <option value={500}>ウェイト: 0.5秒</option>
          <option value={1000}>ウェイト: 1.0秒</option>
          <option value={1500}>ウェイト: 1.5秒</option>
        </select>
      </div>

      <div className="header-right">
        <span
          id="connection-badge"
          className={`conn-badge ${connOk ? 'ok' : 'err'}`}
          title={connection.error ?? connection.ws_url}
        >
          <span className="conn-dot" />
          {connLabel}
        </span>

        <button
          id="btn-settings"
          type="button"
          className="btn btn-secondary"
          onClick={onOpenSettings}
          title="PaperMC接続・ローカルLLM設定"
        >
          <Settings size={14} />
          設定
        </button>
      </div>
    </header>
  );
}
