export type Direction = 'NORTH' | 'EAST' | 'SOUTH' | 'WEST';

export interface BlockInfo {
  material: string;
  label: string;
  solid: boolean;
  hazard: boolean;
}

export interface AgentState {
  x: number;
  y: number;
  z: number;
  facing: Direction;
  facing_label: string;
}

export interface GoalPos {
  x: number;
  y: number;
  z: number;
}

export interface Surroundings {
  front: BlockInfo;
  front_floor: BlockInfo;
  left: BlockInfo;
  right: BlockInfo;
  back: BlockInfo;
  down: BlockInfo;
  up: BlockInfo;
}

export interface GridSnapshot {
  width: number;
  height: number;
  floor: string[][];
  body: string[][];
}

export interface StageSummary {
  id: string;
  name: string;
  description: string;
  start_x: number;
  start_y: number;
  start_z: number;
  start_facing: Direction;
  goal_x: number;
  goal_y: number;
  goal_z: number;
}

export interface StepResult {
  request_id?: string | null;
  ok: boolean;
  action: string;
  outcome: string;
  message: string;
  stage_id: string;
  stage_name: string;
  agent: AgentState;
  goal: GoalPos;
  goal_reached: boolean;
  surroundings: Surroundings;
  grid: GridSnapshot;
  error?: string | null;
}

export type LogCategory = 'action' | 'condition' | 'system' | 'warning' | 'error' | 'goal';

export interface ExecutionLogEntry {
  step: number;
  timestamp: string;
  block_id?: string | null;
  block_label: string;
  category: LogCategory;
  message: string;
  outcome?: string | null;
  condition_result?: boolean | null;
  details?: Record<string, unknown>;
}

export interface BlockNode {
  block_id: string;
  type: string;
  fields: Record<string, unknown>;
  inputs: Record<string, BlockNode>;
  body: BlockNode[];
  else_body: BlockNode[];
}

export interface ProgramAST {
  stage_id: string;
  entry_blocks: BlockNode[];
  orphan_trees: BlockNode[][];
  total_blocks: number;
  has_start_block: boolean;
}

export interface DiagnosticItem {
  code: string;
  severity: 'info' | 'warning' | 'error' | 'success';
  title: string;
  message: string;
  block_ids: string[];
}

export interface AnalyzeResponse {
  diagnostics: DiagnosticItem[];
  pseudocode: string;
  stats: Record<string, number>;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  source?: 'local_llm' | 'rule_fallback';
  model?: string;
  llm_error?: string | null;
}

export interface ConnectionStatus {
  mode: 'simulator' | 'papermc';
  connected: boolean;
  ws_url: string;
  error?: string | null;
}

export interface PublicSettings {
  minecraft_mode: 'simulator' | 'papermc';
  minecraft_ws_url: string;
  minecraft_timeout_sec: number;
  default_step_delay_ms: number;
  max_steps_per_run: number;
  llm_base_url: string;
  llm_api_key_set: boolean;
  llm_model: string;
  llm_timeout_sec: number;
}

export type RunState = 'idle' | 'running' | 'paused' | 'completed' | 'stopped' | 'error';
