export interface SampleProgram {
  id: string;
  label: string;
  stageId: string;
  description: string;
  workspace: Record<string, unknown>;
}

interface BlockJson {
  type: string;
  id?: string;
  x?: number;
  y?: number;
  fields?: Record<string, unknown>;
  inputs?: Record<string, { block: BlockJson }>;
  next?: { block: BlockJson };
}

function chain(blocks: BlockJson[]): { block: BlockJson } | undefined {
  if (blocks.length === 0) return undefined;
  const copy = blocks.map((b) => ({ ...b }));
  for (let i = 0; i < copy.length - 1; i++) {
    copy[i].next = { block: copy[i + 1] };
  }
  return { block: copy[0] };
}

function wrapStart(body: BlockJson[]): Record<string, unknown> {
  return {
    blocks: {
      languageVersion: 0,
      blocks: [
        {
          type: 'mc_on_start',
          id: 'start_main',
          x: 36,
          y: 30,
          next: chain(body),
        },
      ],
    },
  };
}

export const SAMPLE_PROGRAMS: SampleProgram[] = [
  {
    id: 'stage1_solution',
    label: 'ステージ1: はじめての移動（L字ゴール）',
    stageId: 'stage1_basic',
    description: '3回進んで右を向き、さらに3回進んでゴールします。',
    workspace: wrapStart([
      {
        type: 'mc_repeat_times',
        id: 's1_rep1',
        fields: { TIMES: 3 },
        inputs: {
          DO: chain([{ type: 'mc_move_forward', id: 's1_fwd1' }])!,
        },
      },
      { type: 'mc_turn_right', id: 's1_turn_r' },
      {
        type: 'mc_repeat_times',
        id: 's1_rep2',
        fields: { TIMES: 3 },
        inputs: {
          DO: chain([{ type: 'mc_move_forward', id: 's1_fwd2' }])!,
        },
      },
    ]),
  },
  {
    id: 'stage2_sensor_solution',
    label: 'ステージ2: 壁を調べてよける（条件分岐）',
    stageId: 'stage2_obstacle',
    description: '「前にブロックがある」で石の壁を検知して、北側から迂回してゴールします。',
    workspace: wrapStart([
      {
        type: 'mc_repeat_times',
        id: 's2_rep_approach',
        fields: { TIMES: 2 },
        inputs: {
          DO: chain([{ type: 'mc_move_forward', id: 's2_fwd_approach' }])!,
        },
      },
      {
        type: 'mc_if_do',
        id: 's2_if_wall',
        inputs: {
          COND: {
            block: {
              type: 'mc_has_block',
              id: 's2_check_front',
              fields: { DIRECTION: 'front' },
            },
          },
          DO: chain([
            { type: 'mc_turn_left', id: 's2_tl_1' },
            { type: 'mc_move_forward', id: 's2_up_1' },
            { type: 'mc_move_forward', id: 's2_up_2' },
            { type: 'mc_turn_right', id: 's2_tr_1' },
            { type: 'mc_move_forward', id: 's2_over_1' },
            { type: 'mc_move_forward', id: 's2_over_2' },
            { type: 'mc_turn_right', id: 's2_tr_2' },
            { type: 'mc_move_forward', id: 's2_dn_1' },
            { type: 'mc_move_forward', id: 's2_dn_2' },
            { type: 'mc_turn_left', id: 's2_tl_2' },
          ])!,
        },
      },
      {
        type: 'mc_repeat_times',
        id: 's2_rep_finish',
        fields: { TIMES: 2 },
        inputs: {
          DO: chain([{ type: 'mc_move_forward', id: 's2_fwd_finish' }])!,
        },
      },
    ]),
  },
  {
    id: 'stage2_buggy_demo',
    label: 'ステージ2: デバッグ練習（壁にぶつかる例）',
    stageId: 'stage2_obstacle',
    description: '調べずにまっすぐ進んでしまい、壁にぶつかる原因を実況ログで確かめる例です。',
    workspace: wrapStart([
      { type: 'mc_move_forward', id: 'bug_f1' },
      { type: 'mc_move_forward', id: 'bug_f2' },
      { type: 'mc_move_forward', id: 'bug_f3' },
      { type: 'mc_move_forward', id: 'bug_f4' },
    ]),
  },
  {
    id: 'stage3_bridge_solution',
    label: 'ステージ3: 水に橋をかけて渡る',
    stageId: 'stage3_bridge',
    description: 'ゴールに着くまで前の足元を調べ、水なら板材を置いて進みます。',
    workspace: wrapStart([
      {
        type: 'mc_repeat_until',
        id: 's3_until_goal',
        inputs: {
          COND: {
            block: { type: 'mc_is_on_goal', id: 's3_goal_check' },
          },
          DO: chain([
            {
              type: 'mc_if_do',
              id: 's3_if_water',
              inputs: {
                COND: {
                  block: {
                    type: 'mc_block_is',
                    id: 's3_is_water',
                    fields: { DIRECTION: 'front_floor', MATERIAL: 'WATER' },
                  },
                },
                DO: chain([
                  {
                    type: 'mc_place_block',
                    id: 's3_place_plank',
                    fields: { TARGET: 'front_floor', MATERIAL: 'OAK_PLANKS' },
                  },
                ])!,
              },
            },
            { type: 'mc_move_forward', id: 's3_step_fwd' },
          ])!,
        },
      },
    ]),
  },
];
