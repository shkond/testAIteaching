import * as Blockly from 'blockly';
import * as Ja from 'blockly/msg/ja';

let initialized = false;

export const STUDIO_BLOCKLY_THEME = Blockly.Theme.defineTheme('craftdebug_studio', {
  name: 'craftdebug_studio',
  base: Blockly.Themes.Classic,
  fontStyle: {
    family: '"Noto Sans JP", "Plus Jakarta Sans", sans-serif',
    weight: '600',
    size: 12,
  },
  componentStyles: {
    workspaceBackgroundColour: '#f9f7f1',
    toolboxBackgroundColour: '#f2efe7',
    toolboxForegroundColour: '#1d242b',
    flyoutBackgroundColour: '#ffffff',
    flyoutForegroundColour: '#1d242b',
    flyoutOpacity: 0.96,
    scrollbarColour: '#c6bfb0',
    insertionMarkerColour: '#267d47',
    insertionMarkerOpacity: 0.45,
    scrollbarOpacity: 0.7,
    cursorColour: '#1f5fd1',
  },
});

const BLOCK_DEFINITIONS = [
  {
    type: 'mc_on_start',
    message0: '🚩 スタートしたとき',
    nextStatement: null,
    colour: '#d97706',
    tooltip: '実行ボタンを押したときに、ここにつながったブロックから順番に動きます。',
    hat: 'cap',
  },
  {
    type: 'mc_move_forward',
    message0: '⬆ 前に1マス進む',
    previousStatement: null,
    nextStatement: null,
    colour: '#267d47',
    tooltip: '今向いている方向へ1マス進みます。',
  },
  {
    type: 'mc_move_back',
    message0: '⬇ 後ろに1マス進む',
    previousStatement: null,
    nextStatement: null,
    colour: '#267d47',
    tooltip: '今向いている方向の反対へ1マス下がります。',
  },
  {
    type: 'mc_turn_right',
    message0: '↻ 右を向く',
    previousStatement: null,
    nextStatement: null,
    colour: '#267d47',
    tooltip: 'その場で右に90度回ります。',
  },
  {
    type: 'mc_turn_left',
    message0: '↺ 左を向く',
    previousStatement: null,
    nextStatement: null,
    colour: '#267d47',
    tooltip: 'その場で左に90度回ります。',
  },
  {
    type: 'mc_place_block',
    message0: '🧱 %1 に %2 を置く',
    args0: [
      {
        type: 'field_dropdown',
        name: 'TARGET',
        options: [
          ['前の足元', 'front_floor'],
          ['前', 'front'],
          ['足元', 'down'],
        ],
      },
      {
        type: 'field_dropdown',
        name: 'MATERIAL',
        options: [
          ['オークの板材', 'OAK_PLANKS'],
          ['石', 'STONE'],
          ['石レンガ', 'STONE_BRICKS'],
          ['ガラス', 'GLASS'],
          ['グロウストーン', 'GLOWSTONE'],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    colour: '#b45309',
    tooltip: '指定した場所へブロックを置きます。水の上に橋をかけるときは「前の足元」を選びます。',
  },
  {
    type: 'mc_break_block',
    message0: '⛏ 前のブロックを壊す',
    previousStatement: null,
    nextStatement: null,
    colour: '#b45309',
    tooltip: '目の前にあるブロック（岩盤以外）を壊します。',
  },
  {
    type: 'mc_inspect_log',
    message0: '🔍 %1 のブロックを調べる（実況）',
    args0: [
      {
        type: 'field_dropdown',
        name: 'DIRECTION',
        options: [
          ['前', 'front'],
          ['前の足元', 'front_floor'],
          ['左', 'left'],
          ['右', 'right'],
          ['足元', 'down'],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    colour: '#1f5fd1',
    tooltip: '動かずに周囲のブロックを調べて実況ログへ出力します。',
  },
  {
    type: 'mc_has_block',
    message0: '%1 にブロックがある',
    args0: [
      {
        type: 'field_dropdown',
        name: 'DIRECTION',
        options: [
          ['前', 'front'],
          ['前の足元', 'front_floor'],
          ['左', 'left'],
          ['右', 'right'],
          ['足元', 'down'],
        ],
      },
    ],
    output: 'Boolean',
    colour: '#1f5fd1',
    tooltip: '指定した方向にブロックがあるかどうかを調べます（はい / いいえ）。',
  },
  {
    type: 'mc_block_is',
    message0: '%1 が %2 である',
    args0: [
      {
        type: 'field_dropdown',
        name: 'DIRECTION',
        options: [
          ['前の足元', 'front_floor'],
          ['前', 'front'],
          ['左', 'left'],
          ['右', 'right'],
          ['足元', 'down'],
        ],
      },
      {
        type: 'field_dropdown',
        name: 'MATERIAL',
        options: [
          ['水', 'WATER'],
          ['石', 'STONE'],
          ['金ブロック（ゴール）', 'GOLD_BLOCK'],
          ['草ブロック', 'GRASS_BLOCK'],
          ['オークの板材', 'OAK_PLANKS'],
          ['空気', 'AIR'],
          ['溶岩', 'LAVA'],
        ],
      },
    ],
    output: 'Boolean',
    colour: '#1f5fd1',
    tooltip: '指定した場所が特定のブロックかどうかを調べます。',
  },
  {
    type: 'mc_is_on_goal',
    message0: 'ゴール（金ブロック）の上にいる',
    output: 'Boolean',
    colour: '#1f5fd1',
    tooltip: 'エージェントが金ブロックの上に到達したかどうかを調べます。',
  },
  {
    type: 'mc_repeat_times',
    message0: '🔁 %1 回くり返す',
    args0: [
      {
        type: 'field_number',
        name: 'TIMES',
        value: 3,
        min: 1,
        max: 50,
        precision: 1,
      },
    ],
    message1: '%1',
    args1: [{ type: 'input_statement', name: 'DO' }],
    previousStatement: null,
    nextStatement: null,
    colour: '#0f766e',
    tooltip: '中のブロックを指定した回数だけくり返し実行します。',
  },
  {
    type: 'mc_if_do',
    message0: '❓ もし %1 なら',
    args0: [{ type: 'input_value', name: 'COND', check: 'Boolean' }],
    message1: '%1',
    args1: [{ type: 'input_statement', name: 'DO' }],
    previousStatement: null,
    nextStatement: null,
    colour: '#0f766e',
    tooltip: '条件が TRUE（はい）のときだけ中のブロックを実行します。',
  },
  {
    type: 'mc_if_else',
    message0: '❓ もし %1 なら',
    args0: [{ type: 'input_value', name: 'COND', check: 'Boolean' }],
    message1: '%1',
    args1: [{ type: 'input_statement', name: 'DO' }],
    message2: 'でなければ',
    message3: '%1',
    args3: [{ type: 'input_statement', name: 'ELSE' }],
    previousStatement: null,
    nextStatement: null,
    colour: '#0f766e',
    tooltip: '条件がはいなら上段、いいえなら下段のブロックを実行します。',
  },
  {
    type: 'mc_repeat_until',
    message0: '🔄 %1 までくり返す',
    args0: [{ type: 'input_value', name: 'COND', check: 'Boolean' }],
    message1: '%1',
    args1: [{ type: 'input_statement', name: 'DO' }],
    previousStatement: null,
    nextStatement: null,
    colour: '#0f766e',
    tooltip: '条件が TRUE（はい）になるまで中のブロックをくり返します（安全のため最大100ステップ）。',
  },
  {
    type: 'mc_wait',
    message0: '⏱ %1 秒まつ',
    args0: [
      {
        type: 'field_number',
        name: 'SECONDS',
        value: 0.5,
        min: 0.1,
        max: 5,
        precision: 0.1,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    colour: '#0f766e',
    tooltip: '指定した秒数だけ待機します。',
  },
  {
    type: 'mc_not',
    message0: '%1 ではない',
    args0: [{ type: 'input_value', name: 'BOOL', check: 'Boolean' }],
    output: 'Boolean',
    colour: '#475569',
    tooltip: 'はい・いいえを反転します。',
  },
  {
    type: 'mc_and_or',
    message0: '%1 %2 %3',
    args0: [
      { type: 'input_value', name: 'A', check: 'Boolean' },
      {
        type: 'field_dropdown',
        name: 'OP',
        options: [
          ['かつ', 'AND'],
          ['または', 'OR'],
        ],
      },
      { type: 'input_value', name: 'B', check: 'Boolean' },
    ],
    inputsInline: true,
    output: 'Boolean',
    colour: '#475569',
    tooltip: '2つの条件を組み合わせます。',
  },
];

export function initBlockly(): void {
  if (initialized) {
    return;
  }
  Blockly.setLocale(Ja as unknown as Record<string, string>);
  Blockly.defineBlocksWithJsonArray(BLOCK_DEFINITIONS);
  initialized = true;
}
