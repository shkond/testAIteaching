package com.teaching.mcblockly.model;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Canonical 9x9 stage presets matching backend/app/minecraft/stages.py exactly.
 */
public class StagePreset {
    public static final int GRID_SIZE = 9;
    public static final int FLOOR_Y = 0;
    public static final int BODY_Y = 1;

    private final String id;
    private final String name;
    private final String description;
    private final int startX;
    private final int startY;
    private final int startZ;
    private final Direction startFacing;
    private final int goalX;
    private final int goalY;
    private final int goalZ;
    private final String[][] floor;
    private final String[][] body;

    private static final Map<String, StagePreset> PRESETS = buildPresets();

    public StagePreset(
            String id,
            String name,
            String description,
            int startX,
            int startY,
            int startZ,
            Direction startFacing,
            int goalX,
            int goalY,
            int goalZ,
            String[][] floor,
            String[][] body
    ) {
        this.id = id;
        this.name = name;
        this.description = description;
        this.startX = startX;
        this.startY = startY;
        this.startZ = startZ;
        this.startFacing = startFacing;
        this.goalX = goalX;
        this.goalY = goalY;
        this.goalZ = goalZ;
        this.floor = floor;
        this.body = body;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getDescription() {
        return description;
    }

    public int getStartX() {
        return startX;
    }

    public int getStartY() {
        return startY;
    }

    public int getStartZ() {
        return startZ;
    }

    public Direction getStartFacing() {
        return startFacing;
    }

    public int getGoalX() {
        return goalX;
    }

    public int getGoalY() {
        return goalY;
    }

    public int getGoalZ() {
        return goalZ;
    }

    public String[][] getFloor() {
        return floor;
    }

    public String[][] getBody() {
        return body;
    }

    public static StagePreset getOrDefault(String stageId) {
        if (stageId != null && PRESETS.containsKey(stageId)) {
            return PRESETS.get(stageId);
        }
        return PRESETS.get("stage1_basic");
    }

    public static Map<String, StagePreset> all() {
        return PRESETS;
    }

    private static String[][] fillGrid(String material) {
        String[][] grid = new String[GRID_SIZE][GRID_SIZE];
        for (int z = 0; z < GRID_SIZE; z++) {
            for (int x = 0; x < GRID_SIZE; x++) {
                grid[z][x] = material;
            }
        }
        return grid;
    }

    private static Map<String, StagePreset> buildPresets() {
        Map<String, StagePreset> map = new LinkedHashMap<>();

        // Stage 1: Basic movement & L-turn
        String[][] s1Floor = fillGrid("GRASS_BLOCK");
        String[][] s1Body = fillGrid("AIR");
        s1Floor[3][4] = "GOLD_BLOCK";
        s1Body[0][0] = "STONE_BRICKS";
        s1Body[0][8] = "STONE_BRICKS";
        s1Body[8][0] = "STONE_BRICKS";
        s1Body[8][8] = "STONE_BRICKS";
        s1Body[4][2] = "STONE";
        s1Body[5][2] = "STONE";
        s1Body[6][2] = "STONE";
        map.put("stage1_basic", new StagePreset(
                "stage1_basic",
                "ステージ1: はじめての移動",
                "前に進んで右を向き、金のゴールブロックを目指しましょう。",
                1, 1, 6, Direction.NORTH,
                4, 0, 3,
                s1Floor, s1Body
        ));

        // Stage 2: Obstacle wall sensing & detour
        String[][] s2Floor = fillGrid("GRASS_BLOCK");
        String[][] s2Body = fillGrid("AIR");
        s2Floor[4][7] = "GOLD_BLOCK";
        s2Body[3][4] = "STONE";
        s2Body[4][4] = "STONE";
        s2Body[5][4] = "STONE";
        map.put("stage2_obstacle", new StagePreset(
                "stage2_obstacle",
                "ステージ2: 壁を調べてよけよう",
                "正面の石の壁を「前にブロックがあるか調べる」で検知してよけましょう。",
                1, 1, 4, Direction.EAST,
                7, 0, 4,
                s2Floor, s2Body
        ));

        // Stage 3: Water river bridging
        String[][] s3Floor = fillGrid("GRASS_BLOCK");
        String[][] s3Body = fillGrid("AIR");
        for (int z = 0; z < GRID_SIZE; z++) {
            s3Floor[z][3] = "WATER";
            s3Floor[z][4] = "WATER";
        }
        s3Floor[4][6] = "GOLD_BLOCK";
        map.put("stage3_bridge", new StagePreset(
                "stage3_bridge",
                "ステージ3: 水をこえて橋をかけよう",
                "前の足元を調べて水のときにブロックを置き、橋を作って進みましょう。",
                1, 1, 4, Direction.EAST,
                6, 0, 4,
                s3Floor, s3Body
        ));

        // Stage 4: Sandbox
        String[][] s4Floor = fillGrid("GRASS_BLOCK");
        String[][] s4Body = fillGrid("AIR");
        s4Floor[1][4] = "GOLD_BLOCK";
        map.put("stage4_sandbox", new StagePreset(
                "stage4_sandbox",
                "フリーステージ: 自由実験",
                "ブロックを置いたり壊したりしながら自由にプログラムを試せます。",
                4, 1, 4, Direction.NORTH,
                4, 0, 1,
                s4Floor, s4Body
        ));

        return map;
    }
}
