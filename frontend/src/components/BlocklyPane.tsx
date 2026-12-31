import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from 'react';
import * as Blockly from 'blockly';
import { ChevronDown, ChevronUp, Code2, Trash2 } from 'lucide-react';
import { workspaceToAST } from '../blockly/astSerializer';
import { initBlockly, STUDIO_BLOCKLY_THEME } from '../blockly/blocks';
import { SAMPLE_PROGRAMS } from '../blockly/samplePrograms';
import { CRAFTDEBUG_TOOLBOX } from '../blockly/toolbox';
import type { ProgramAST, RunState, StageSummary } from '../types';

export interface BlocklyPaneHandle {
  getAST: () => ProgramAST;
  loadWorkspaceJson: (json: Record<string, unknown>, targetStageId?: string) => void;
  focusBlock: (blockId: string) => void;
}

interface BlocklyPaneProps {
  stage: StageSummary | undefined;
  stageId: string;
  runState: RunState;
  activeBlockId: string | null;
  pseudocode: string;
  onWorkspaceChange: (ast: ProgramAST) => void;
  onLoadSample: (sampleId: string) => void;
}

const RUN_LABELS: Record<RunState, string> = {
  idle: '待機中',
  running: '実行中',
  paused: '一時停止',
  completed: '完了',
  stopped: '停止',
  error: 'エラー停止',
};

export const BlocklyPane = forwardRef<BlocklyPaneHandle, BlocklyPaneProps>(
  function BlocklyPane(
    {
      stage,
      stageId,
      runState,
      activeBlockId,
      pseudocode,
      onWorkspaceChange,
      onLoadSample,
    },
    ref,
  ) {
    const containerRef = useRef<HTMLDivElement | null>(null);
    const workspaceRef = useRef<Blockly.WorkspaceSvg | null>(null);
    const stageIdRef = useRef(stageId);
    const onChangeRef = useRef(onWorkspaceChange);

    const [sampleSelect, setSampleSelect] = useState('stage1_solution');
    const [drawerOpen, setDrawerOpen] = useState(false);
    const [drawerTab, setDrawerTab] = useState<'pseudo' | 'json'>('pseudo');
    const [astJsonPreview, setAstJsonPreview] = useState('');

    useEffect(() => {
      stageIdRef.current = stageId;
    }, [stageId]);

    useEffect(() => {
      onChangeRef.current = onWorkspaceChange;
    }, [onWorkspaceChange]);

    useImperativeHandle(ref, () => ({
      getAST: () => {
        if (!workspaceRef.current) {
          return {
            stage_id: stageIdRef.current,
            entry_blocks: [],
            orphan_trees: [],
            total_blocks: 0,
            has_start_block: false,
          };
        }
        return workspaceToAST(workspaceRef.current, stageIdRef.current);
      },
      loadWorkspaceJson: (json: Record<string, unknown>, targetStageId?: string) => {
        const ws = workspaceRef.current;
        if (!ws) return;
        const effectiveStageId = targetStageId ?? stageIdRef.current;
        stageIdRef.current = effectiveStageId;
        ws.clear();
        Blockly.serialization.workspaces.load(json, ws);
        ws.scrollCenter();
        const ast = workspaceToAST(ws, effectiveStageId);
        setAstJsonPreview(JSON.stringify(ast, null, 2));
        onChangeRef.current(ast);
      },
      focusBlock: (blockId: string) => {
        const ws = workspaceRef.current;
        if (!ws) return;
        const block = ws.getBlockById(blockId);
        if (!block) return;
        ws.highlightBlock(blockId);
        ws.centerOnBlock(blockId);
      },
    }));

    useEffect(() => {
      initBlockly();
      const container = containerRef.current;
      if (!container) return;

      const ws = Blockly.inject(container, {
        toolbox: CRAFTDEBUG_TOOLBOX,
        theme: STUDIO_BLOCKLY_THEME,
        grid: {
          spacing: 22,
          length: 2,
          colour: '#ddd7c9',
          snap: true,
        },
        zoom: {
          controls: true,
          wheel: false,
          startScale: 0.92,
          maxScale: 1.5,
          minScale: 0.55,
          scaleSpeed: 1.1,
        },
        trashcan: true,
        move: {
          scrollbars: true,
          drag: true,
          wheel: true,
        },
      });
      workspaceRef.current = ws;

      // Load Stage 1 solution as welcoming starter workspace
      const initialSample = SAMPLE_PROGRAMS[0];
      if (initialSample) {
        Blockly.serialization.workspaces.load(initialSample.workspace, ws);
      }

      const emitAst = () => {
        if (!workspaceRef.current) return;
        const ast = workspaceToAST(workspaceRef.current, stageIdRef.current);
        setAstJsonPreview(JSON.stringify(ast, null, 2));
        onChangeRef.current(ast);
      };

      emitAst();

      const changeListener = (event: Blockly.Events.Abstract) => {
        if (event.isUiEvent) return;
        emitAst();
      };
      ws.addChangeListener(changeListener);

      const resizeObserver = new ResizeObserver(() => {
        Blockly.svgResize(ws);
      });
      resizeObserver.observe(container);

      return () => {
        resizeObserver.disconnect();
        ws.removeChangeListener(changeListener);
        ws.dispose();
        workspaceRef.current = null;
      };
    }, []);

    // Sync real-time execution highlight from FastAPI WebSocket
    useEffect(() => {
      const ws = workspaceRef.current;
      if (!ws) return;
      ws.highlightBlock(activeBlockId);
      if (activeBlockId) {
        const block = ws.getBlockById(activeBlockId);
        if (block) {
          ws.centerOnBlock(activeBlockId);
        }
      }
    }, [activeBlockId]);

    const handleClear = () => {
      const ws = workspaceRef.current;
      if (!ws) return;
      ws.clear();
      const startBlock = ws.newBlock('mc_on_start');
      startBlock.initSvg();
      startBlock.render();
      startBlock.moveBy(36, 30);
      const ast = workspaceToAST(ws, stageIdRef.current);
      setAstJsonPreview(JSON.stringify(ast, null, 2));
      onChangeRef.current(ast);
    };

    return (
      <section className="pane" aria-label="ブロックエディタ">
        <div className="pane-header">
          <div className="pane-title">
            <Code2 size={15} />
            ブロックエディタ
          </div>
          <div className="pane-toolbar">
            <select
              id="sample-select"
              className="control-select"
              style={{ height: 28, fontSize: 11.5, maxWidth: 235 }}
              aria-label="サンプルプログラム選択"
              value={sampleSelect}
              onChange={(e) => {
                const val = e.target.value;
                setSampleSelect(val);
                onLoadSample(val);
              }}
            >
              {SAMPLE_PROGRAMS.map((sp) => (
                <option key={sp.id} value={sp.id}>
                  サンプル: {sp.label}
                </option>
              ))}
            </select>
            <button
              id="btn-clear-workspace"
              type="button"
              className="btn btn-ghost"
              onClick={handleClear}
              title="ワークスペースを空にしてスタートブロックだけ残します"
            >
              <Trash2 size={13} />
              クリア
            </button>
          </div>
        </div>

        <div className="blockly-stage-banner">
          <span>
            <strong>目標:</strong>{' '}
            {stage?.description ?? '前に進んで右を向き、金のゴールブロックを目指しましょう。'}
          </span>
          <span id="run-state-pill" className={`run-pill ${runState}`}>
            {RUN_LABELS[runState]}
          </span>
        </div>

        <div className="blockly-container" ref={containerRef} />

        <div className="ast-drawer">
          <button
            type="button"
            className="ast-drawer-toggle"
            onClick={() => setDrawerOpen((v) => !v)}
          >
            <span>AST / 日本語擬似コード インスペクター</span>
            {drawerOpen ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
          </button>
          {drawerOpen && (
            <div className="ast-drawer-body">
              <div className="ast-tabs">
                <button
                  type="button"
                  className={`ast-tab ${drawerTab === 'pseudo' ? 'active' : ''}`}
                  onClick={() => setDrawerTab('pseudo')}
                >
                  日本語擬似コード
                </button>
                <button
                  type="button"
                  className={`ast-tab ${drawerTab === 'json' ? 'active' : ''}`}
                  onClick={() => setDrawerTab('json')}
                >
                  AST JSON
                </button>
              </div>
              <pre className="ast-pre">
                {drawerTab === 'pseudo'
                  ? pseudocode || '（解析待機中...）'
                  : astJsonPreview || '{}'}
              </pre>
            </div>
          )}
        </div>
      </section>
    );
  },
);
