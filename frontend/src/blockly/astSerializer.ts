import * as Blockly from 'blockly';
import type { BlockNode, ProgramAST } from '../types';

function serializeBlockNode(block: Blockly.Block): BlockNode {
  const fields: Record<string, unknown> = {};
  const inputs: Record<string, BlockNode> = {};
  let body: BlockNode[] = [];
  let elseBody: BlockNode[] = [];

  for (const input of block.inputList) {
    for (const field of input.fieldRow) {
      if (field.name) {
        fields[field.name] = field.getValue();
      }
    }
    const targetBlock = input.connection?.targetBlock();
    if (!targetBlock) {
      continue;
    }
    if (input.name === 'DO') {
      body = serializeChain(targetBlock);
    } else if (input.name === 'ELSE') {
      elseBody = serializeChain(targetBlock);
    } else {
      inputs[input.name] = serializeBlockNode(targetBlock);
    }
  }

  return {
    block_id: block.id,
    type: block.type,
    fields,
    inputs,
    body,
    else_body: elseBody,
  };
}

function serializeChain(first: Blockly.Block | null): BlockNode[] {
  const list: BlockNode[] = [];
  let cursor: Blockly.Block | null = first;
  while (cursor) {
    list.push(serializeBlockNode(cursor));
    cursor = cursor.getNextBlock();
  }
  return list;
}

export function workspaceToAST(
  workspace: Blockly.WorkspaceSvg,
  stageId: string,
): ProgramAST {
  const topBlocks = workspace.getTopBlocks(true);
  const startBlocks = topBlocks.filter((b) => b.type === 'mc_on_start');
  const totalBlocks = workspace.getAllBlocks(false).length;

  let entryBlocks: BlockNode[] = [];
  const orphanTrees: BlockNode[][] = [];

  if (startBlocks.length > 0) {
    const mainStart = startBlocks[0];
    entryBlocks = serializeChain(mainStart.getNextBlock());
    for (const block of topBlocks) {
      if (block.id !== mainStart.id) {
        orphanTrees.push(serializeChain(block));
      }
    }
    return {
      stage_id: stageId,
      entry_blocks: entryBlocks,
      orphan_trees: orphanTrees,
      total_blocks: totalBlocks,
      has_start_block: true,
    };
  }

  for (const block of topBlocks) {
    orphanTrees.push(serializeChain(block));
  }

  return {
    stage_id: stageId,
    entry_blocks: [],
    orphan_trees: orphanTrees,
    total_blocks: totalBlocks,
    has_start_block: false,
  };
}
