package com.teaching.mcblockly.model;

import java.util.HashMap;
import java.util.Map;

/**
 * JSON DTOs exchanged over the WebSocket bridge between FastAPI and PaperMC.
 */
public final class BridgeProtocol {
    private BridgeProtocol() {
    }

    public static class CommandRequest {
        public String request_id;
        public String action;
        public Map<String, Object> params = new HashMap<>();

        public String getStringParam(String key, String fallback) {
            if (params == null || !params.containsKey(key) || params.get(key) == null) {
                return fallback;
            }
            return String.valueOf(params.get(key));
        }
    }

    public static class AgentDto {
        public int x;
        public int y;
        public int z;
        public String facing;
        public String facing_label;

        public AgentDto() {
        }

        public AgentDto(int x, int y, int z, Direction dir) {
            this.x = x;
            this.y = y;
            this.z = z;
            this.facing = dir.name();
            this.facing_label = dir.labelJa();
        }
    }

    public static class GoalDto {
        public int x;
        public int y;
        public int z;

        public GoalDto() {
        }

        public GoalDto(int x, int y, int z) {
            this.x = x;
            this.y = y;
            this.z = z;
        }
    }

    public static class SurroundingsDto {
        public BlockInfo front;
        public BlockInfo front_floor;
        public BlockInfo left;
        public BlockInfo right;
        public BlockInfo back;
        public BlockInfo down;
        public BlockInfo up;
    }

    public static class GridDto {
        public int width = StagePreset.GRID_SIZE;
        public int height = StagePreset.GRID_SIZE;
        public String[][] floor;
        public String[][] body;
    }

    public static class CommandResponse {
        public String request_id;
        public boolean ok;
        public String action;
        public String outcome;
        public String message;
        public String stage_id;
        public String stage_name;
        public AgentDto agent;
        public GoalDto goal;
        public boolean goal_reached;
        public SurroundingsDto surroundings;
        public GridDto grid;
        public String error;
    }
}
