package com.teaching.mcblockly.world;

import com.teaching.mcblockly.model.BridgeProtocol.CommandRequest;
import com.teaching.mcblockly.model.BridgeProtocol.CommandResponse;

public interface CommandHandler {
    CommandResponse handle(CommandRequest request);
}
