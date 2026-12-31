package com.teaching.mcblockly.model;

/**
 * Serializable metadata describing a block material in the debugging arena.
 */
public class BlockInfo {
    public String material;
    public String label;
    public boolean solid;
    public boolean hazard;

    public BlockInfo() {
    }

    public BlockInfo(String material, String label, boolean solid, boolean hazard) {
        this.material = material;
        this.label = label;
        this.solid = solid;
        this.hazard = hazard;
    }

    public static BlockInfo fromMaterialName(String rawName) {
        String name = rawName == null ? "AIR" : rawName.trim().toUpperCase();
        return switch (name) {
            case "AIR", "CAVE_AIR", "VOID_AIR" -> new BlockInfo("AIR", "空気", false, false);
            case "GRASS_BLOCK" -> new BlockInfo("GRASS_BLOCK", "草ブロック", true, false);
            case "STONE" -> new BlockInfo("STONE", "石", true, false);
            case "STONE_BRICKS" -> new BlockInfo("STONE_BRICKS", "石レンガ", true, false);
            case "OAK_PLANKS" -> new BlockInfo("OAK_PLANKS", "オークの板材", true, false);
            case "GLASS" -> new BlockInfo("GLASS", "ガラス", true, false);
            case "GOLD_BLOCK" -> new BlockInfo("GOLD_BLOCK", "金ブロック（ゴール）", true, false);
            case "GLOWSTONE" -> new BlockInfo("GLOWSTONE", "グロウストーン", true, false);
            case "WATER" -> new BlockInfo("WATER", "水", false, true);
            case "LAVA" -> new BlockInfo("LAVA", "溶岩", false, true);
            case "BEDROCK" -> new BlockInfo("BEDROCK", "岩盤（境界）", true, false);
            default -> new BlockInfo(name, name, true, false);
        };
    }

    public static BlockInfo boundary() {
        return fromMaterialName("BEDROCK");
    }
}
