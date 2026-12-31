package com.teaching.mcblockly.world;

import com.teaching.mcblockly.model.BlockInfo;
import com.teaching.mcblockly.model.BridgeProtocol.AgentDto;
import com.teaching.mcblockly.model.BridgeProtocol.CommandRequest;
import com.teaching.mcblockly.model.BridgeProtocol.CommandResponse;
import com.teaching.mcblockly.model.BridgeProtocol.GoalDto;
import com.teaching.mcblockly.model.BridgeProtocol.GridDto;
import com.teaching.mcblockly.model.BridgeProtocol.SurroundingsDto;
import com.teaching.mcblockly.model.Direction;
import com.teaching.mcblockly.model.StagePreset;
import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Entity;
import org.bukkit.inventory.EntityEquipment;
import org.bukkit.inventory.ItemStack;
import org.bukkit.plugin.java.JavaPlugin;

import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

/**
 * Executes Blockly commands safely on PaperMC's main server thread and manages the visible ArmorStand agent.
 */
public class PaperAgentController implements CommandHandler {
    private final JavaPlugin plugin;
    private final String worldName;
    private final int originX;
    private final int originY;
    private final int originZ;

    private StagePreset currentStage;
    private int agentX;
    private int agentY;
    private int agentZ;
    private Direction facing;
    private UUID agentEntityId;

    public PaperAgentController(
            JavaPlugin plugin,
            String worldName,
            int originX,
            int originY,
            int originZ,
            String defaultStageId
    ) {
        this.plugin = plugin;
        this.worldName = worldName;
        this.originX = originX;
        this.originY = originY;
        this.originZ = originZ;
        this.currentStage = StagePreset.getOrDefault(defaultStageId);
        this.agentX = currentStage.getStartX();
        this.agentY = currentStage.getStartY();
        this.agentZ = currentStage.getStartZ();
        this.facing = currentStage.getStartFacing();
    }

    public void initializeOnMainThread() {
        resetStageInternal(currentStage.getId());
    }

    public void cleanupOnDisable() {
        World world = getWorld();
        if (world != null && agentEntityId != null) {
            Entity existing = Bukkit.getEntity(agentEntityId);
            if (existing != null) {
                existing.remove();
            }
        }
        agentEntityId = null;
    }

    public String getStatusSummary() {
        return String.format(
                "ステージ=%s 位置=(%d, %d, %d) 向き=%s ゴール到達=%s",
                currentStage.getId(), agentX, agentY, agentZ, facing.labelJa(), isGoalReached()
        );
    }

    public Location getStageSpawnWorldLocation() {
        World world = getWorld();
        return new Location(
                world,
                originX + currentStage.getStartX() + 0.5,
                originY + currentStage.getStartY() + 1.0,
                originZ + currentStage.getStartZ() + 4.5,
                180f,
                20f
        );
    }

    @Override
    public CommandResponse handle(CommandRequest request) {
        if (request == null || request.action == null || request.action.isBlank()) {
            return errorResponse(request != null ? request.request_id : null, "unknown", "actionが指定されていません");
        }
        Future<CommandResponse> future = Bukkit.getScheduler().callSyncMethod(
                plugin,
                () -> executeSync(request)
        );
        try {
            return future.get(5, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return errorResponse(request.request_id, request.action, "コマンド実行が中断されました");
        } catch (ExecutionException e) {
            Throwable cause = e.getCause() != null ? e.getCause() : e;
            return errorResponse(request.request_id, request.action, "サーバー実行エラー: " + cause.getMessage());
        } catch (TimeoutException e) {
            return errorResponse(request.request_id, request.action, "PaperMCメインスレッドの応答がタイムアウトしました");
        }
    }

    private CommandResponse executeSync(CommandRequest request) {
        String action = request.action.trim().toLowerCase();
        return switch (action) {
            case "reset_stage" -> {
                String stageId = request.getStringParam("stage_id", currentStage.getId());
                String message = resetStageInternal(stageId);
                yield buildResponse(request.request_id, action, "reset", message);
            }
            case "move_forward" -> moveByStep(request.request_id, action, 1);
            case "move_back" -> moveByStep(request.request_id, action, -1);
            case "turn_right" -> {
                facing = facing.turnRight();
                syncAgentEntity();
                playEffect(Particle.HAPPY_VILLAGER, Sound.BLOCK_NOTE_BLOCK_HAT);
                yield buildResponse(
                        request.request_id,
                        action,
                        "turned",
                        "右を向きました（現在: " + facing.labelJa() + "）"
                );
            }
            case "turn_left" -> {
                facing = facing.turnLeft();
                syncAgentEntity();
                playEffect(Particle.HAPPY_VILLAGER, Sound.BLOCK_NOTE_BLOCK_HAT);
                yield buildResponse(
                        request.request_id,
                        action,
                        "turned",
                        "左を向きました（現在: " + facing.labelJa() + "）"
                );
            }
            case "place_block" -> placeBlock(request);
            case "break_block" -> breakBlock(request);
            case "inspect" -> buildResponse(
                    request.request_id,
                    action,
                    "inspected",
                    "周囲のブロックを確認しました"
            );
            case "get_state" -> buildResponse(
                    request.request_id,
                    action,
                    "state",
                    "現在の状態を取得しました"
            );
            default -> errorResponse(request.request_id, action, "未対応のアクション: " + action);
        };
    }

    private String resetStageInternal(String stageId) {
        this.currentStage = StagePreset.getOrDefault(stageId);
        World world = getWorld();
        if (world != null) {
            // Clear boundary border around the 9x9 arena and build stone brick frame
            for (int z = -1; z <= StagePreset.GRID_SIZE; z++) {
                for (int x = -1; x <= StagePreset.GRID_SIZE; x++) {
                    boolean isBorder = x == -1 || x == StagePreset.GRID_SIZE || z == -1 || z == StagePreset.GRID_SIZE;
                    if (isBorder) {
                        setBlock(world, x, StagePreset.FLOOR_Y, z, Material.BEDROCK);
                        setBlock(world, x, StagePreset.BODY_Y, z, Material.STONE_BRICKS);
                        setBlock(world, x, StagePreset.BODY_Y + 1, z, Material.AIR);
                    } else {
                        Material floorMat = parseMaterial(currentStage.getFloor()[z][x], Material.GRASS_BLOCK);
                        Material bodyMat = parseMaterial(currentStage.getBody()[z][x], Material.AIR);
                        setBlock(world, x, StagePreset.FLOOR_Y - 1, z, Material.DIRT);
                        setBlock(world, x, StagePreset.FLOOR_Y, z, floorMat);
                        setBlock(world, x, StagePreset.BODY_Y, z, bodyMat);
                        setBlock(world, x, StagePreset.BODY_Y + 1, z, Material.AIR);
                        setBlock(world, x, StagePreset.BODY_Y + 2, z, Material.AIR);
                    }
                }
            }
        }
        this.agentX = currentStage.getStartX();
        this.agentY = currentStage.getStartY();
        this.agentZ = currentStage.getStartZ();
        this.facing = currentStage.getStartFacing();
        syncAgentEntity();
        playEffect(Particle.HAPPY_VILLAGER, Sound.BLOCK_BEACON_ACTIVATE);
        return "ステージ「" + currentStage.getName() + "」を初期化しました";
    }

    private CommandResponse moveByStep(String requestId, String action, int multiplier) {
        int nx = agentX + facing.dx() * multiplier;
        int nz = agentZ + facing.dz() * multiplier;
        String stepLabel = multiplier > 0 ? "前" : "後ろ";

        if (!inBounds(nx, nz)) {
            playEffect(Particle.SMOKE, Sound.BLOCK_NOTE_BLOCK_BASS);
            return buildResponse(
                    requestId, action, "blocked_boundary",
                    "ステージの端（岩盤の境界）のため" + stepLabel + "へ進めませんでした"
            );
        }

        BlockInfo body = getBlockInfo(nx, StagePreset.BODY_Y, nz);
        if (body.solid) {
            playEffect(Particle.SMOKE, Sound.BLOCK_NOTE_BLOCK_BASS);
            return buildResponse(
                    requestId, action, "blocked_wall",
                    stepLabel + "に「" + body.label + "」がありぶつかりました"
            );
        }

        BlockInfo floor = getBlockInfo(nx, StagePreset.FLOOR_Y, nz);
        if (floor.hazard || "AIR".equals(floor.material)) {
            playEffect(Particle.SMOKE, Sound.BLOCK_NOTE_BLOCK_BASS);
            return buildResponse(
                    requestId, action, "blocked_hazard",
                    stepLabel + "の足元が「" + floor.label + "」のため危険で進めませんでした"
            );
        }

        this.agentX = nx;
        this.agentZ = nz;
        syncAgentEntity();

        if (isGoalReached()) {
            playEffect(Particle.TOTEM_OF_UNDYING, Sound.UI_TOAST_CHALLENGE_COMPLETE);
            return buildResponse(
                    requestId, action, "moved",
                    stepLabel + "へ1マス進みました！ゴール（金ブロック）に到達しました！"
            );
        }

        playEffect(Particle.HAPPY_VILLAGER, Sound.ENTITY_EXPERIENCE_ORB_PICKUP);
        return buildResponse(
                requestId, action, "moved",
                stepLabel + "へ1マス進みました（現在: " + agentX + ", " + agentY + ", " + agentZ + "）"
        );
    }

    private CommandResponse placeBlock(CommandRequest request) {
        String target = request.getStringParam("target", "front_floor").trim().toLowerCase();
        String materialName = request.getStringParam("material", "OAK_PLANKS").trim().toUpperCase();
        Material material = parseMaterial(materialName, Material.OAK_PLANKS);

        int tx = agentX;
        int ty = StagePreset.FLOOR_Y;
        int tz = agentZ;
        String targetLabel = "足元";
        switch (target) {
            case "front_floor" -> {
                tx = agentX + facing.dx();
                ty = StagePreset.FLOOR_Y;
                tz = agentZ + facing.dz();
                targetLabel = "前の足元";
            }
            case "front" -> {
                tx = agentX + facing.dx();
                ty = StagePreset.BODY_Y;
                tz = agentZ + facing.dz();
                targetLabel = "前";
            }
            case "down" -> {
                tx = agentX;
                ty = StagePreset.FLOOR_Y;
                tz = agentZ;
                targetLabel = "足元";
            }
            default -> {
                return buildResponse(request.request_id, "place_block", "blocked_invalid", "未対応の設置先: " + target);
            }
        }

        if (!inBounds(tx, tz)) {
            return buildResponse(request.request_id, "place_block", "blocked_boundary", "ステージ外にはブロックを置けません");
        }

        BlockInfo existing = getBlockInfo(tx, ty, tz);
        if ("GOLD_BLOCK".equals(existing.material) || "BEDROCK".equals(existing.material)) {
            return buildResponse(
                    request.request_id, "place_block", "blocked_protected",
                    "「" + existing.label + "」は上書きできません"
            );
        }

        World world = getWorld();
        if (world != null) {
            setBlock(world, tx, ty, tz, material);
        }
        BlockInfo placed = BlockInfo.fromMaterialName(material.name());
        playEffect(Particle.HAPPY_VILLAGER, Sound.BLOCK_WOOD_PLACE);
        return buildResponse(
                request.request_id, "place_block", "placed",
                targetLabel + "に「" + placed.label + "」を置きました"
        );
    }

    private CommandResponse breakBlock(CommandRequest request) {
        int tx = agentX + facing.dx();
        int tz = agentZ + facing.dz();
        if (!inBounds(tx, tz)) {
            return buildResponse(request.request_id, "break_block", "blocked_boundary", "ステージ外のブロックは壊せません");
        }

        BlockInfo existing = getBlockInfo(tx, StagePreset.BODY_Y, tz);
        if ("AIR".equals(existing.material)) {
            return buildResponse(request.request_id, "break_block", "nothing_to_break", "前に壊せるブロックがありません");
        }
        if ("BEDROCK".equals(existing.material)) {
            return buildResponse(request.request_id, "break_block", "blocked_protected", "岩盤は壊せません");
        }

        World world = getWorld();
        if (world != null) {
            setBlock(world, tx, StagePreset.BODY_Y, tz, Material.AIR);
        }
        playEffect(Particle.SMOKE, Sound.BLOCK_STONE_BREAK);
        return buildResponse(
                request.request_id, "break_block", "broken",
                "前の「" + existing.label + "」を壊しました"
        );
    }

    private void syncAgentEntity() {
        World world = getWorld();
        if (world == null) {
            return;
        }
        Location targetLoc = new Location(
                world,
                originX + agentX + 0.5,
                originY + agentY,
                originZ + agentZ + 0.5,
                facing.yaw(),
                0f
        );

        ArmorStand stand = null;
        if (agentEntityId != null) {
            Entity existing = Bukkit.getEntity(agentEntityId);
            if (existing instanceof ArmorStand as && existing.isValid()) {
                stand = as;
            }
        }
        if (stand == null) {
            stand = world.spawn(targetLoc, ArmorStand.class, as -> {
                as.customName(Component.text("🤖 エージェント"));
                as.setCustomNameVisible(true);
                as.setGravity(false);
                as.setInvulnerable(true);
                as.setGlowing(true);
                as.setArms(true);
                as.setBasePlate(false);
                EntityEquipment eq = as.getEquipment();
                if (eq != null) {
                    eq.setHelmet(new ItemStack(Material.GOLD_BLOCK));
                }
            });
            agentEntityId = stand.getUniqueId();
        } else {
            stand.teleport(targetLoc);
        }
    }

    private void playEffect(Particle particle, Sound sound) {
        World world = getWorld();
        if (world == null) {
            return;
        }
        Location loc = new Location(world, originX + agentX + 0.5, originY + agentY + 1.1, originZ + agentZ + 0.5);
        world.spawnParticle(particle, loc, 10, 0.25, 0.25, 0.25, 0.02);
        world.playSound(loc, sound, 0.8f, 1.0f);
    }

    private BlockInfo getBlockInfo(int relX, int relY, int relZ) {
        if (!inBounds(relX, relZ)) {
            return BlockInfo.boundary();
        }
        World world = getWorld();
        if (world == null) {
            return BlockInfo.fromMaterialName("AIR");
        }
        Block block = world.getBlockAt(originX + relX, originY + relY, originZ + relZ);
        return BlockInfo.fromMaterialName(block.getType().name());
    }

    private void setBlock(World world, int relX, int relY, int relZ, Material material) {
        Block block = world.getBlockAt(originX + relX, originY + relY, originZ + relZ);
        block.setType(material, false);
    }

    private boolean inBounds(int x, int z) {
        return x >= 0 && x < StagePreset.GRID_SIZE && z >= 0 && z < StagePreset.GRID_SIZE;
    }

    private boolean isGoalReached() {
        return "GOLD_BLOCK".equals(getBlockInfo(agentX, StagePreset.FLOOR_Y, agentZ).material);
    }

    private SurroundingsDto buildSurroundings() {
        Direction left = facing.turnLeft();
        Direction right = facing.turnRight();
        Direction back = facing.opposite();

        SurroundingsDto dto = new SurroundingsDto();
        dto.front = getBlockInfo(agentX + facing.dx(), StagePreset.BODY_Y, agentZ + facing.dz());
        dto.front_floor = getBlockInfo(agentX + facing.dx(), StagePreset.FLOOR_Y, agentZ + facing.dz());
        dto.left = getBlockInfo(agentX + left.dx(), StagePreset.BODY_Y, agentZ + left.dz());
        dto.right = getBlockInfo(agentX + right.dx(), StagePreset.BODY_Y, agentZ + right.dz());
        dto.back = getBlockInfo(agentX + back.dx(), StagePreset.BODY_Y, agentZ + back.dz());
        dto.down = getBlockInfo(agentX, StagePreset.FLOOR_Y, agentZ);
        dto.up = getBlockInfo(agentX, StagePreset.BODY_Y + 1, agentZ);
        return dto;
    }

    private GridDto buildGrid() {
        GridDto grid = new GridDto();
        grid.floor = new String[StagePreset.GRID_SIZE][StagePreset.GRID_SIZE];
        grid.body = new String[StagePreset.GRID_SIZE][StagePreset.GRID_SIZE];
        for (int z = 0; z < StagePreset.GRID_SIZE; z++) {
            for (int x = 0; x < StagePreset.GRID_SIZE; x++) {
                grid.floor[z][x] = getBlockInfo(x, StagePreset.FLOOR_Y, z).material;
                grid.body[z][x] = getBlockInfo(x, StagePreset.BODY_Y, z).material;
            }
        }
        return grid;
    }

    private CommandResponse buildResponse(String requestId, String action, String outcome, String message) {
        CommandResponse resp = new CommandResponse();
        resp.request_id = requestId;
        resp.ok = true;
        resp.action = action;
        resp.outcome = outcome;
        resp.message = message;
        resp.stage_id = currentStage.getId();
        resp.stage_name = currentStage.getName();
        resp.agent = new AgentDto(agentX, agentY, agentZ, facing);
        resp.goal = new GoalDto(currentStage.getGoalX(), currentStage.getGoalY(), currentStage.getGoalZ());
        resp.goal_reached = isGoalReached();
        resp.surroundings = buildSurroundings();
        resp.grid = buildGrid();
        return resp;
    }

    private CommandResponse errorResponse(String requestId, String action, String errorMessage) {
        CommandResponse resp = new CommandResponse();
        resp.request_id = requestId;
        resp.ok = false;
        resp.action = action;
        resp.outcome = "error";
        resp.message = errorMessage;
        resp.error = errorMessage;
        resp.stage_id = currentStage.getId();
        resp.stage_name = currentStage.getName();
        return resp;
    }

    private World getWorld() {
        World world = Bukkit.getWorld(worldName);
        if (world == null && !Bukkit.getWorlds().isEmpty()) {
            return Bukkit.getWorlds().get(0);
        }
        return world;
    }

    private Material parseMaterial(String name, Material fallback) {
        Material mat = Material.matchMaterial(name);
        return mat != null ? mat : fallback;
    }
}
