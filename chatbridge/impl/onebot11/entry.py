from __future__ import annotations

from typing import Optional

from chatbridge.common.logger import ChatBridgeLogger
from chatbridge.impl import utils
from chatbridge.impl.onebot11.client import OneBot11ChatBridgeClient
from chatbridge.impl.onebot11.config import OneBot11Config
from chatbridge.impl.onebot11.server import OneBot11Server

ConfigFile = 'ChatBridge_onebot11.json'

chat_client: Optional[OneBot11ChatBridgeClient] = None
onebot_server: Optional[OneBot11Server] = None


def main() -> None:
	global chat_client, onebot_server
	config = utils.load_config(ConfigFile, OneBot11Config)
	config.validate()

	logger = ChatBridgeLogger('OneBot11')
	onebot_server = OneBot11Server(config, lambda event: chat_client.process_event(event), logger)
	chat_client = OneBot11ChatBridgeClient(config, onebot_server)

	onebot_server.start()
	utils.start_guardian(chat_client)
	print('Starting OneBot v11 bot')
	try:
		utils.wait_until_terminate()
	finally:
		if onebot_server is not None:
			onebot_server.stop()
		if chat_client is not None:
			chat_client.stop()
	print('Bye~')
