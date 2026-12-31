package com.teaching.mcblockly.ws;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.teaching.mcblockly.model.BridgeProtocol.CommandRequest;
import com.teaching.mcblockly.model.BridgeProtocol.CommandResponse;
import com.teaching.mcblockly.world.CommandHandler;
import org.java_websocket.WebSocket;
import org.java_websocket.handshake.ClientHandshake;
import org.java_websocket.server.WebSocketServer;

import java.net.InetSocketAddress;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.logging.Logger;

/**
 * Embedded JSON WebSocket server forwarding commands to CommandHandler on a worker thread pool.
 */
public class BridgeWebSocketServer extends WebSocketServer {
    private final CommandHandler handler;
    private final Logger logger;
    private final Gson gson = new GsonBuilder().serializeNulls().create();
    private final ExecutorService executor = Executors.newCachedThreadPool();

    public BridgeWebSocketServer(InetSocketAddress address, CommandHandler handler, Logger logger) {
        super(address);
        this.handler = handler;
        this.logger = logger;
        setReuseAddr(true);
    }

    @Override
    public void onOpen(WebSocket conn, ClientHandshake handshake) {
        if (logger != null) {
            logger.info("WebSocket client connected: " + conn.getRemoteSocketAddress());
        }
    }

    @Override
    public void onClose(WebSocket conn, int code, String reason, boolean remote) {
        if (logger != null) {
            logger.info("WebSocket client disconnected: " + conn.getRemoteSocketAddress() + " (" + reason + ")");
        }
    }

    @Override
    public void onMessage(WebSocket conn, String message) {
        executor.submit(() -> {
            CommandRequest request = null;
            try {
                request = gson.fromJson(message, CommandRequest.class);
                CommandResponse response = handler.handle(request);
                if (conn.isOpen()) {
                    conn.send(gson.toJson(response));
                }
            } catch (Exception ex) {
                CommandResponse error = new CommandResponse();
                error.request_id = request != null ? request.request_id : null;
                error.ok = false;
                error.action = request != null ? request.action : "unknown";
                error.outcome = "error";
                error.message = "JSONコマンド処理に失敗しました: " + ex.getMessage();
                error.error = ex.getMessage();
                if (conn.isOpen()) {
                    conn.send(gson.toJson(error));
                }
            }
        });
    }

    @Override
    public void onError(WebSocket conn, Exception ex) {
        if (logger != null) {
            logger.warning("WebSocket server error: " + ex.getMessage());
        }
    }

    @Override
    public void onStart() {
        if (logger != null) {
            logger.info("McBlocklyBridge WebSocket listening on " + getAddress().getHostString() + ":" + getPort());
        }
    }

    public void shutdown() throws InterruptedException {
        executor.shutdownNow();
        stop(1000);
    }
}
