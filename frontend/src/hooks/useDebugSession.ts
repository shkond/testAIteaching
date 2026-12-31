import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  AnalyzeResponse,
  ChatMessage,
  ConnectionStatus,
  DiagnosticItem,
  ExecutionLogEntry,
  ProgramAST,
  PublicSettings,
  RunState,
  StageSummary,
  StepResult,
} from '../types';

function makeSessionId(): string {
  return `studio-${Math.random().toString(36).slice(2, 10)}`;
}

export function useDebugSession() {
  const [stages, setStages] = useState<StageSummary[]>([]);
  const [currentStageId, setCurrentStageId] = useState<string>('stage1_basic');
  const [worldState, setWorldState] = useState<StepResult | null>(null);
  const [connection, setConnection] = useState<ConnectionStatus>({
    mode: 'simulator',
    connected: false,
    ws_url: 'ws://127.0.0.1:8765',
  });
  const [wsOpen, setWsOpen] = useState(false);
  const [runState, setRunState] = useState<RunState>('idle');
  const [stepMode, setStepMode] = useState(false);
  const [stepDelayMs, setStepDelayMs] = useState<number>(500);
  const [activeBlockId, setActiveBlockId] = useState<string | null>(null);
  const [logs, setLogs] = useState<ExecutionLogEntry[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticItem[]>([]);
  const [pseudocode, setPseudocode] = useState<string>('');
  const [settings, setSettings] = useState<PublicSettings | null>(null);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([
    {
      role: 'assistant',
      content:
        'こんにちは！ブロックを組んだら「▶ 実行」や「⏭ 1ステップ」を押してみてください。0.5秒ごとの動きと判定ログを一緒に見ながらデバッグしましょう。',
      source: 'rule_fallback',
    },
  ]);
  const [chatLoading, setChatLoading] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const sessionIdRef = useRef<string>(makeSessionId());
  const logsRef = useRef<ExecutionLogEntry[]>([]);
  const worldStateRef = useRef<StepResult | null>(null);
  const analyzeTimerRef = useRef<number | null>(null);

  useEffect(() => {
    logsRef.current = logs;
  }, [logs]);

  useEffect(() => {
    worldStateRef.current = worldState;
  }, [worldState]);

  const loadMeta = useCallback(async () => {
    try {
      const [stagesRes, settingsRes] = await Promise.all([
        fetch('/api/stages'),
        fetch('/api/settings'),
      ]);
      if (stagesRes.ok) {
        const data = await stagesRes.json();
        setStages(data.stages ?? []);
      }
      if (settingsRes.ok) {
        const data = await settingsRes.json();
        setSettings(data.settings ?? null);
        if (data.connection) {
          setConnection(data.connection);
        }
      }
    } catch {
      // Backend might still be starting up; WebSocket reconnect handles recovery
    }
  }, []);

  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
      const url = `${proto}://${window.location.host}/ws/session/${sessionIdRef.current}`;
      const socket = new WebSocket(url);
      wsRef.current = socket;

      socket.onopen = () => {
        if (!unmounted) {
          setWsOpen(true);
        }
      };

      socket.onmessage = (event) => {
        if (unmounted) return;
        try {
          const msg = JSON.parse(event.data);
          switch (msg.type) {
            case 'hello':
              if (typeof msg.step_delay_ms === 'number') {
                setStepDelayMs(msg.step_delay_ms);
              }
              if (msg.connection) {
                setConnection(msg.connection);
              }
              break;
            case 'world_state':
              if (msg.state) {
                setWorldState(msg.state);
                if (msg.state.stage_id) {
                  setCurrentStageId(msg.state.stage_id);
                }
              }
              break;
            case 'connection':
              if (msg.connection) {
                setConnection(msg.connection);
              }
              break;
            case 'status':
              if (msg.run_state) {
                setRunState(msg.run_state);
              }
              if (typeof msg.step_mode === 'boolean') {
                setStepMode(msg.step_mode);
              }
              break;
            case 'block_highlight':
              setActiveBlockId(msg.block_id ?? null);
              break;
            case 'log':
              if (msg.entry) {
                setLogs((prev) => [...prev.slice(-199), msg.entry as ExecutionLogEntry]);
              }
              break;
            case 'diagnostics':
              if (msg.analysis) {
                const a = msg.analysis as AnalyzeResponse;
                setDiagnostics(a.diagnostics ?? []);
                setPseudocode(a.pseudocode ?? '');
              }
              break;
            case 'delay_updated':
              if (typeof msg.step_delay_ms === 'number') {
                setStepDelayMs(msg.step_delay_ms);
              }
              break;
          }
        } catch {
          // Ignore malformed frame
        }
      };

      socket.onclose = () => {
        if (unmounted) return;
        setWsOpen(false);
        wsRef.current = null;
        reconnectTimerRef.current = window.setTimeout(connect, 1500);
      };

      socket.onerror = () => {
        socket.close();
      };
    };

    connect();

    return () => {
      unmounted = true;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
    };
  }, []);

  const sendWs = useCallback((payload: Record<string, unknown>) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }, []);

  const runProgram = useCallback(
    (program: ProgramAST, asStepMode = false) => {
      setLogs([]);
      setActiveBlockId(null);
      sendWs({
        type: 'run_program',
        program,
        step_delay_ms: stepDelayMs,
        step_mode: asStepMode,
      });
    },
    [sendWs, stepDelayMs],
  );

  const stepNext = useCallback(
    (program?: ProgramAST) => {
      if (runState === 'running' || runState === 'paused') {
        sendWs({ type: 'step_next' });
      } else if (program) {
        setLogs([]);
        sendWs({
          type: 'run_program',
          program,
          step_delay_ms: stepDelayMs,
          step_mode: true,
        });
      }
    },
    [runState, sendWs, stepDelayMs],
  );

  const pause = useCallback(() => {
    sendWs({ type: 'pause' });
  }, [sendWs]);

  const resume = useCallback(() => {
    sendWs({ type: 'resume' });
  }, [sendWs]);

  const stop = useCallback(() => {
    sendWs({ type: 'stop' });
  }, [sendWs]);

  const resetStage = useCallback(
    (stageId: string) => {
      setCurrentStageId(stageId);
      setActiveBlockId(null);
      setLogs([]);
      logsRef.current = [];
      worldStateRef.current = null;
      const sent = sendWs({ type: 'reset_stage', stage_id: stageId });
      if (!sent) {
        fetch('/api/reset', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ stage_id: stageId }),
        })
          .then((r) => r.json())
          .then((data) => {
            if (data.state) setWorldState(data.state);
            if (data.connection) setConnection(data.connection);
          })
          .catch(() => {});
      }
    },
    [sendWs],
  );

  const updateDelayMs = useCallback(
    (ms: number) => {
      setStepDelayMs(ms);
      sendWs({ type: 'set_delay', step_delay_ms: ms });
    },
    [sendWs],
  );

  const clearLogs = useCallback(() => {
    setLogs([]);
    logsRef.current = [];
  }, []);

  const analyzeWorkspace = useCallback(
    (
      program: ProgramAST,
      immediate = false,
      overrides?: { logs?: ExecutionLogEntry[]; worldState?: StepResult | null },
    ) => {
      const exec = async () => {
        try {
          const targetLogs =
            overrides && 'logs' in overrides && overrides.logs !== undefined
              ? overrides.logs
              : logsRef.current.slice(-25);
          const targetWorld =
            overrides && 'worldState' in overrides
              ? overrides.worldState
              : worldStateRef.current;
          const res = await fetch('/api/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              program,
              recent_logs: targetLogs,
              world_state: targetWorld,
            }),
          });
          if (res.ok) {
            const data: AnalyzeResponse = await res.json();
            setDiagnostics(data.diagnostics ?? []);
            setPseudocode(data.pseudocode ?? '');
          }
        } catch {
          // Ignore transient network errors
        }
      };

      if (analyzeTimerRef.current !== null) {
        window.clearTimeout(analyzeTimerRef.current);
      }
      if (immediate) {
        void exec();
      } else {
        analyzeTimerRef.current = window.setTimeout(exec, 350);
      }
    },
    [],
  );

  const sendChat = useCallback(
    async (text: string, program: ProgramAST) => {
      const trimmed = text.trim();
      if (!trimmed || chatLoading) return;

      const userMsg: ChatMessage = { role: 'user', content: trimmed };
      const nextHistory = [...chatMessages, userMsg];
      setChatMessages(nextHistory);
      setChatLoading(true);

      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            messages: nextHistory.map((m) => ({ role: m.role, content: m.content })),
            program,
            recent_logs: logsRef.current.slice(-20),
            world_state: worldStateRef.current,
          }),
        });
        if (!res.ok) {
          const errText = await res.text().catch(() => '');
          const snippet = errText.replace(/\s+/g, ' ').trim().slice(0, 180);
          throw new Error(`HTTP ${res.status}${snippet ? ` (${snippet})` : ''}`);
        }
        const data = await res.json();
        if (Array.isArray(data.diagnostics)) {
          setDiagnostics(data.diagnostics);
        }
        setChatMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: data.reply,
            source: data.source,
            model: data.model,
            llm_error: data.llm_error,
          },
        ]);
      } catch (err) {
        setChatMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: `チャットサーバーとの通信に失敗しました: ${String(err)}`,
            source: 'rule_fallback',
          },
        ]);
      } finally {
        setChatLoading(false);
      }
    },
    [chatLoading, chatMessages],
  );

  const refreshSettings = useCallback(async () => {
    try {
      const res = await fetch('/api/settings');
      if (res.ok) {
        const data = await res.json();
        setSettings(data.settings ?? null);
        if (data.connection) setConnection(data.connection);
      }
    } catch {
      // ignore
    }
  }, []);

  const applyWorldSnapshot = useCallback((state: StepResult | null, conn?: ConnectionStatus) => {
    if (state) setWorldState(state);
    if (conn) setConnection(conn);
  }, []);

  return {
    stages,
    currentStageId,
    worldState,
    connection,
    wsOpen,
    runState,
    stepMode,
    stepDelayMs,
    activeBlockId,
    logs,
    diagnostics,
    pseudocode,
    settings,
    chatMessages,
    chatLoading,
    runProgram,
    stepNext,
    pause,
    resume,
    stop,
    resetStage,
    updateDelayMs,
    clearLogs,
    analyzeWorkspace,
    sendChat,
    refreshSettings,
    applyWorldSnapshot,
  };
}
