export const CRAFTDEBUG_TOOLBOX = {
  kind: 'categoryToolbox',
  contents: [
    {
      kind: 'category',
      name: 'イベント',
      colour: '#d97706',
      contents: [{ kind: 'block', type: 'mc_on_start' }],
    },
    {
      kind: 'category',
      name: 'うごき',
      colour: '#267d47',
      contents: [
        { kind: 'block', type: 'mc_move_forward' },
        { kind: 'block', type: 'mc_move_back' },
        { kind: 'block', type: 'mc_turn_right' },
        { kind: 'block', type: 'mc_turn_left' },
      ],
    },
    {
      kind: 'category',
      name: 'ブロック',
      colour: '#b45309',
      contents: [
        { kind: 'block', type: 'mc_place_block' },
        { kind: 'block', type: 'mc_break_block' },
      ],
    },
    {
      kind: 'category',
      name: 'しらべる',
      colour: '#1f5fd1',
      contents: [
        { kind: 'block', type: 'mc_inspect_log' },
        { kind: 'block', type: 'mc_has_block' },
        { kind: 'block', type: 'mc_block_is' },
        { kind: 'block', type: 'mc_is_on_goal' },
      ],
    },
    {
      kind: 'category',
      name: 'せいぎょ',
      colour: '#0f766e',
      contents: [
        { kind: 'block', type: 'mc_repeat_times', fields: { TIMES: 3 } },
        { kind: 'block', type: 'mc_if_do' },
        { kind: 'block', type: 'mc_if_else' },
        { kind: 'block', type: 'mc_repeat_until' },
        { kind: 'block', type: 'mc_wait', fields: { SECONDS: 0.5 } },
      ],
    },
    {
      kind: 'category',
      name: '論理',
      colour: '#475569',
      contents: [
        { kind: 'block', type: 'mc_not' },
        { kind: 'block', type: 'mc_and_or' },
      ],
    },
  ],
};
