package com.teaching.mcblockly;

import com.teaching.mcblockly.world.PaperAgentController;
import com.teaching.mcblockly.ws.BridgeWebSocketServer;
import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

import java.net.InetSocketAddress;

/**
 * Main PaperMC plugin entrypoint for Blockly/FastAPI debugging bridge.
 */
public class McBlocklyPlugin extends JavaPlugin implements CommandExecutor {
    private PaperAgentController controller;
    private BridgeWebSocketServer wsServer;

    @Override
    public void onEnable() {
        saveDefaultConfig();

        String host = getConfig().getString("websocket.host", "127.0.0.1");
        int port = getConfig().getInt("websocket.port", 8765);
        String worldName = getConfig().getString("world.name", "world");
        int originX = getConfig().getInt("stage.origin_x", 0);
        int originY = getConfig().getInt("stage.origin_y", 64);
        int originZ = getConfig().getInt("stage.origin_z", 0);
        String defaultStageId = getConfig().getString("stage.default_id", "stage1_basic");

        controller = new PaperAgentController(this, worldName, originX, originY, originZ, defaultStageId);
        // Build the initial stage on the next server tick once worlds are ready
        Bukkit.getScheduler().runTask(this, () -> controller.initializeOnMainThread());

        wsServer = new BridgeWebSocketServer(new InetSocketAddress(host, port), controller, getLogger());
        wsServer.start();

        if (getCommand("mcdebug") != null) {
            getCommand("mcdebug").setExecutor(this);
        }
        getLogger().info("McBlocklyBridge enabled (ws://" + host + ":" + port + ")");
    }

    @Override
    public void onDisable() {
        if (wsServer != null) {
            try {
                wsServer.shutdown();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            wsServer = null;
        }
        if (controller != null) {
            controller.cleanupOnDisable();
            controller = null;
        }
        getLogger().info("McBlocklyBridge disabled.");
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (args.length == 0 || "status".equalsIgnoreCase(args[0])) {
            sender.sendMessage("§a[McBlocklyBridge] §f" + controller.getStatusSummary());
            return true;
        }
        if ("reset".equalsIgnoreCase(args[0])) {
            String stageId = args.length >= 2 ? args[1] : "stage1_basic";
            com.teaching.mcblockly.model.BridgeProtocol.CommandRequest req =
                    new com.teaching.mcblockly.model.BridgeProtocol.CommandRequest();
            req.request_id = "cmd-reset";
            req.action = "reset_stage";
            req.params.put("stage_id", stageId);
            Bukkit.getScheduler().runTaskAsynchronously(this, () -> {
                var resp = controller.handle(req);
                Bukkit.getScheduler().runTask(this, () ->
                        sender.sendMessage("§a[McBlocklyBridge] §f" + resp.message)
                );
            });
            return true;
        }
        if ("tp".equalsIgnoreCase(args[0]) && sender instanceof Player player) {
            player.teleport(controller.getStageSpawnWorldLocation());
            sender.sendMessage("§a[McBlocklyBridge] §fステージの観察地点へ移動しました。");
            return true;
        }
        sender.sendMessage("§e使い方: /mcdebug <reset [stage_id] | status | tp>");
        return true;
    }
}
