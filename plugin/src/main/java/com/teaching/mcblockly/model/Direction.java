package com.teaching.mcblockly.model;

/**
 * Canonical 4-way facing directions shared between PaperMC plugin, FastAPI backend, and Web UI.
 */
public enum Direction {
    NORTH(0, -1, 180f, "北"),
    EAST(1, 0, -90f, "東"),
    SOUTH(0, 1, 0f, "南"),
    WEST(-1, 0, 90f, "西");

    private final int dx;
    private final int dz;
    private final float yaw;
    private final String labelJa;

    Direction(int dx, int dz, float yaw, String labelJa) {
        this.dx = dx;
        this.dz = dz;
        this.yaw = yaw;
        this.labelJa = labelJa;
    }

    public int dx() {
        return dx;
    }

    public int dz() {
        return dz;
    }

    public float yaw() {
        return yaw;
    }

    public String labelJa() {
        return labelJa;
    }

    public Direction turnRight() {
        return switch (this) {
            case NORTH -> EAST;
            case EAST -> SOUTH;
            case SOUTH -> WEST;
            case WEST -> NORTH;
        };
    }

    public Direction turnLeft() {
        return switch (this) {
            case NORTH -> WEST;
            case WEST -> SOUTH;
            case SOUTH -> EAST;
            case EAST -> NORTH;
        };
    }

    public Direction opposite() {
        return turnRight().turnRight();
    }

    public static Direction fromName(String value) {
        if (value == null) {
            return NORTH;
        }
        return switch (value.trim().toUpperCase()) {
            case "EAST" -> EAST;
            case "SOUTH" -> SOUTH;
            case "WEST" -> WEST;
            default -> NORTH;
        };
    }
}
