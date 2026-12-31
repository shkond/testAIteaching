package com.teaching.mcblockly;

import com.teaching.mcblockly.model.BlockInfo;
import com.teaching.mcblockly.model.Direction;
import com.teaching.mcblockly.model.StagePreset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DirectionAndStageTest {

    @Test
    void testDirectionRotationsAndVectors() {
        assertEquals(Direction.EAST, Direction.NORTH.turnRight());
        assertEquals(Direction.SOUTH, Direction.EAST.turnRight());
        assertEquals(Direction.WEST, Direction.SOUTH.turnRight());
        assertEquals(Direction.NORTH, Direction.WEST.turnRight());

        assertEquals(Direction.WEST, Direction.NORTH.turnLeft());
        assertEquals(Direction.SOUTH, Direction.WEST.turnLeft());
        assertEquals(Direction.EAST, Direction.SOUTH.turnLeft());
        assertEquals(Direction.NORTH, Direction.EAST.turnLeft());

        assertEquals(0, Direction.NORTH.dx());
        assertEquals(-1, Direction.NORTH.dz());
        assertEquals(1, Direction.EAST.dx());
        assertEquals(0, Direction.EAST.dz());
        assertEquals("北", Direction.NORTH.labelJa());
    }

    @Test
    void testBlockMetadata() {
        BlockInfo air = BlockInfo.fromMaterialName("AIR");
        assertFalse(air.solid);
        assertFalse(air.hazard);

        BlockInfo water = BlockInfo.fromMaterialName("WATER");
        assertFalse(water.solid);
        assertTrue(water.hazard);

        BlockInfo stone = BlockInfo.fromMaterialName("STONE");
        assertTrue(stone.solid);
        assertFalse(stone.hazard);
        assertEquals("石", stone.label);
    }

    @Test
    void testStagePresetsMatchCanonicalSpec() {
        assertEquals(4, StagePreset.all().size());

        StagePreset s1 = StagePreset.getOrDefault("stage1_basic");
        assertEquals(1, s1.getStartX());
        assertEquals(6, s1.getStartZ());
        assertEquals(Direction.NORTH, s1.getStartFacing());
        assertEquals("GOLD_BLOCK", s1.getFloor()[3][4]);
        assertEquals("STONE", s1.getBody()[5][2]);
        assertEquals("AIR", s1.getBody()[3][1]);

        StagePreset s2 = StagePreset.getOrDefault("stage2_obstacle");
        assertEquals(1, s2.getStartX());
        assertEquals(4, s2.getStartZ());
        assertEquals(Direction.EAST, s2.getStartFacing());
        assertEquals("STONE", s2.getBody()[3][4]);
        assertEquals("STONE", s2.getBody()[4][4]);
        assertEquals("STONE", s2.getBody()[5][4]);
        assertEquals("GOLD_BLOCK", s2.getFloor()[4][7]);

        StagePreset s3 = StagePreset.getOrDefault("stage3_bridge");
        for (int z = 0; z < StagePreset.GRID_SIZE; z++) {
            assertEquals("WATER", s3.getFloor()[z][3]);
            assertEquals("WATER", s3.getFloor()[z][4]);
        }
        assertEquals("GOLD_BLOCK", s3.getFloor()[4][6]);

        StagePreset s4 = StagePreset.getOrDefault("stage4_sandbox");
        assertEquals(4, s4.getStartX());
        assertEquals(4, s4.getStartZ());
        assertEquals("GOLD_BLOCK", s4.getFloor()[1][4]);
    }
}
