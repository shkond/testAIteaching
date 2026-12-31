import type { Direction, StepResult } from '../types';

interface StageMiniMapProps {
  worldState: StepResult | null;
}

const FACING_ROTATION: Record<Direction, number> = {
  NORTH: 0,
  EAST: 90,
  SOUTH: 180,
  WEST: 270,
};

export function StageMiniMap({ worldState }: StageMiniMapProps) {
  if (!worldState) {
    return (
      <div className="minimap-section">
        <div className="log-empty">ステージデータを読み込み中です...</div>
      </div>
    );
  }

  const { grid, agent, goal, surroundings, goal_reached } = worldState;

  return (
    <div className="minimap-section">
      <div className="minimap-layout">
        <div className="minimap-grid" role="grid" aria-label="ステージ9x9ミニマップ">
          {grid.floor.map((row, z) =>
            row.map((floorMat, x) => {
              const bodyMat = grid.body[z]?.[x] ?? 'AIR';
              const isAgent = agent.x === x && agent.z === z;
              const isGoal = goal.x === x && goal.z === z;
              const title = `(${x}, ${z}) 床:${floorMat}${bodyMat !== 'AIR' ? ` / 壁:${bodyMat}` : ''}${isGoal ? ' [ゴール]' : ''}`;

              return (
                <div
                  key={`${x}-${z}`}
                  className={`tile tile-floor-${floorMat}`}
                  title={title}
                >
                  {bodyMat !== 'AIR' && (
                    <div className={`tile-wall tile-wall-${bodyMat}`} />
                  )}
                  {isGoal && !isAgent && (
                    <span className="tile-goal-mark" aria-label="ゴール">
                      ★
                    </span>
                  )}
                  {isAgent && (
                    <div
                      className="agent-marker"
                      style={{ transform: `rotate(${FACING_ROTATION[agent.facing]}deg)` }}
                      aria-label={`エージェント (${agent.facing_label}向き)`}
                    >
                      <div className="agent-arrow" />
                    </div>
                  )}
                </div>
              );
            }),
          )}
        </div>

        <div className="minimap-meta">
          <div className="agent-coords">
            <span className="coord-chip">
              位置 ({agent.x}, {agent.y}, {agent.z})
            </span>
            <span className="coord-chip">向き: {agent.facing_label}</span>
          </div>

          {goal_reached && (
            <div className="goal-banner">🏆 ゴール（金ブロック）に到達しました！</div>
          )}

          <div className="sensor-grid">
            <div
              className={`sensor-chip ${surroundings.front.solid ? 'solid' : ''}`}
              title="正面の目の高さ（y=1）"
            >
              <span className="s-label">正面</span>
              <span className="s-val">{surroundings.front.label}</span>
            </div>
            <div
              className={`sensor-chip ${surroundings.front_floor.hazard ? 'hazard' : ''}`}
              title="1マス前の足元（y=0）"
            >
              <span className="s-label">前の床</span>
              <span className="s-val">{surroundings.front_floor.label}</span>
            </div>
            <div className={`sensor-chip ${surroundings.left.solid ? 'solid' : ''}`}>
              <span className="s-label">左</span>
              <span className="s-val">{surroundings.left.label}</span>
            </div>
            <div className={`sensor-chip ${surroundings.right.solid ? 'solid' : ''}`}>
              <span className="s-label">右</span>
              <span className="s-val">{surroundings.right.label}</span>
            </div>
          </div>

          <div className="minimap-legend">
            <span className="legend-item">
              <span className="legend-swatch" style={{ background: '#78b250' }} />草
            </span>
            <span className="legend-item">
              <span className="legend-swatch" style={{ background: '#7c848c' }} />壁(石)
            </span>
            <span className="legend-item">
              <span className="legend-swatch" style={{ background: '#3d8ad4' }} />水
            </span>
            <span className="legend-item">
              <span className="legend-swatch" style={{ background: '#b8884f' }} />板材
            </span>
            <span className="legend-item">
              <span className="legend-swatch" style={{ background: '#eab308' }} />ゴール
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
