import { useCallback, useMemo, useRef, useState } from 'react';
import { SAMPLE_PROGRAMS } from './blockly/samplePrograms';
import { AiTutorPane } from './components/AiTutorPane';
import { BlocklyPane, type BlocklyPaneHandle } from './components/BlocklyPane';
import { HeaderBar } from './components/HeaderBar';
import { NarrationLogPane } from './components/NarrationLogPane';
import { SettingsModal } from './components/SettingsModal';
import { useDebugSession } from './hooks/useDebugSession';
import type { ConnectionStatus, ProgramAST, StepResult } from './types';

export function App() {
  const blocklyRef = useRef<BlocklyPaneHandle | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const session = useDebugSession();

  const currentStage = useMemo(
    () => session.stages.find((s) => s.id === session.currentStageId),
    [session.stages, session.currentStageId],
  );

  const handleWorkspaceChange = useCallback(
    (ast: ProgramAST) => {
      session.analyzeWorkspace(ast);
    },
    [session],
  );

  const handleSelectStage = (stageId: string) => {
    session.resetStage(stageId);
    const ast = blocklyRef.current?.getAST();
    if (ast) {
      session.analyzeWorkspace({ ...ast, stage_id: stageId }, true, {
        logs: [],
        worldState: null,
      });
    }
  };

  const handleRun = () => {
    const ast = blocklyRef.current?.getAST();
    if (!ast) return;
    session.runProgram(ast, false);
  };

  const handleStep = () => {
    const ast = blocklyRef.current?.getAST();
    session.stepNext(ast);
  };

  const handlePauseToggle = () => {
    if (session.runState === 'paused') {
      session.resume();
    } else if (session.runState === 'running') {
      session.pause();
    }
  };

  const handleReset = () => {
    session.resetStage(session.currentStageId);
    const ast = blocklyRef.current?.getAST();
    if (ast) {
      session.analyzeWorkspace(ast, true, { logs: [], worldState: null });
    }
  };

  const handleLoadSample = (sampleId: string) => {
    const sample = SAMPLE_PROGRAMS.find((s) => s.id === sampleId);
    if (!sample) return;
    session.resetStage(sample.stageId);
    blocklyRef.current?.loadWorkspaceJson(sample.workspace, sample.stageId);
  };

  const handleFocusBlock = (blockId: string) => {
    blocklyRef.current?.focusBlock(blockId);
  };

  const handleSendChat = (text: string) => {
    const ast = blocklyRef.current?.getAST() ?? {
      stage_id: session.currentStageId,
      entry_blocks: [],
      orphan_trees: [],
      total_blocks: 0,
      has_start_block: false,
    };
    void session.sendChat(text, ast);
  };

  const handleSettingsSaved = (state: StepResult | null, conn?: ConnectionStatus) => {
    session.applyWorldSnapshot(state, conn);
    void session.refreshSettings();
  };

  return (
    <div className="studio-shell">
      <HeaderBar
        stages={session.stages}
        currentStageId={session.currentStageId}
        runState={session.runState}
        stepDelayMs={session.stepDelayMs}
        connection={session.connection}
        wsOpen={session.wsOpen}
        onSelectStage={handleSelectStage}
        onRun={handleRun}
        onStep={handleStep}
        onPauseToggle={handlePauseToggle}
        onStop={session.stop}
        onReset={handleReset}
        onDelayChange={session.updateDelayMs}
        onOpenSettings={() => setSettingsOpen(true)}
      />

      <main className="studio-grid">
        <BlocklyPane
          ref={blocklyRef}
          stage={currentStage}
          stageId={session.currentStageId}
          runState={session.runState}
          activeBlockId={session.activeBlockId}
          pseudocode={session.pseudocode}
          onWorkspaceChange={handleWorkspaceChange}
          onLoadSample={handleLoadSample}
        />

        <NarrationLogPane
          worldState={session.worldState}
          logs={session.logs}
          onClearLogs={session.clearLogs}
          onFocusBlock={handleFocusBlock}
        />

        <AiTutorPane
          diagnostics={session.diagnostics}
          messages={session.chatMessages}
          loading={session.chatLoading}
          onSendMessage={handleSendChat}
          onFocusBlock={handleFocusBlock}
        />
      </main>

      <SettingsModal
        open={settingsOpen}
        settings={session.settings}
        onClose={() => setSettingsOpen(false)}
        onSaved={handleSettingsSaved}
      />
    </div>
  );
}

export default App;
