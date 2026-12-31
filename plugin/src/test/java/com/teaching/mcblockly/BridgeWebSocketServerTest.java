package com.teaching.mcblockly;

import com.google.gson.Gson;
import com.teaching.mcblockly.model.BridgeProtocol.AgentDto;
import com.teaching.mcblockly.model.BridgeProtocol.CommandRequest;
import com.teaching.mcblockly.model.BridgeProtocol.CommandResponse;
import com.teaching.mcblockly.model.Direction;
import com.teaching.mcblockly.ws.BridgeWebSocketServer;
import org.java_websocket.client.WebSocketClient;
import org.java_websocket.handshake.ServerHandshake;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.net.URI;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.logging.Logger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BridgeWebSocketServerTest {
    private final Gson gson = new Gson();

    @Test
    void testJsonRoundTripResetAndMove() throws Exception {
        BridgeWebSocketServer server = new BridgeWebSocketServer(
                new InetSocketAddress("127.0.0.1", 0),
                req -> {
                    CommandResponse resp = new CommandResponse();
                    resp.request_id = req.request_id;
                    resp.ok = true;
                    resp.action = req.action;
                    resp.stage_id = req.getStringParam("stage_id", "stage1_basic");
                    if ("reset_stage".equals(req.action)) {
                        resp.outcome = "reset";
                        resp.message = "初期化完了";
                        resp.agent = new AgentDto(1, 1, 6, Direction.NORTH);
                    } else {
                        resp.outcome = "moved";
                        resp.message = "前へ1マス進みました";
                        resp.agent = new AgentDto(1, 1, 5, Direction.NORTH);
                    }
                    return resp;
                },
                Logger.getLogger("BridgeWebSocketServerTest")
        );

        server.start();
        long deadline = System.currentTimeMillis() + 5000;
        while (server.getPort() <= 0 && System.currentTimeMillis() < deadline) {
            Thread.sleep(20);
        }
        int port = server.getPort();
        assertTrue(port > 0);

        CompletableFuture<String> resetReply = new CompletableFuture<>();
        CompletableFuture<String> moveReply = new CompletableFuture<>();

        WebSocketClient client = new WebSocketClient(new URI("ws://127.0.0.1:" + port)) {
            @Override
            public void onOpen(ServerHandshake handshakedata) {
            }

            @Override
            public void onMessage(String message) {
                if (!resetReply.isDone()) {
                    resetReply.complete(message);
                } else {
                    moveReply.complete(message);
                }
            }

            @Override
            public void onClose(int code, String reason, boolean remote) {
            }

            @Override
            public void onError(Exception ex) {
                resetReply.completeExceptionally(ex);
                moveReply.completeExceptionally(ex);
            }
        };

        try {
            assertTrue(client.connectBlocking(5, TimeUnit.SECONDS));

            CommandRequest resetReq = new CommandRequest();
            resetReq.request_id = "req-1";
            resetReq.action = "reset_stage";
            resetReq.params = Map.of("stage_id", "stage2_obstacle");
            client.send(gson.toJson(resetReq));

            CommandResponse r1 = gson.fromJson(resetReply.get(5, TimeUnit.SECONDS), CommandResponse.class);
            assertTrue(r1.ok);
            assertEquals("req-1", r1.request_id);
            assertEquals("reset", r1.outcome);
            assertEquals("stage2_obstacle", r1.stage_id);
            assertEquals(1, r1.agent.x);
            assertEquals(6, r1.agent.z);

            CommandRequest moveReq = new CommandRequest();
            moveReq.request_id = "req-2";
            moveReq.action = "move_forward";
            client.send(gson.toJson(moveReq));

            CommandResponse r2 = gson.fromJson(moveReply.get(5, TimeUnit.SECONDS), CommandResponse.class);
            assertTrue(r2.ok);
            assertEquals("req-2", r2.request_id);
            assertEquals("moved", r2.outcome);
            assertEquals(5, r2.agent.z);
        } finally {
            client.closeBlocking();
            server.shutdown();
        }
    }
}
