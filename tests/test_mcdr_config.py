from chatbridge.impl.mcdr.config import MCDRClientConfig


def test_mcdr_config_keeps_existing_event_behavior_by_default():
	config = MCDRClientConfig.get_default()

	assert config.display_chat is True
	assert config.receive_commands is True
	assert config.send_user_chat is True
	assert config.send_player_events is True
	assert config.send_server_events is True
	assert config.send_death_events is True


def test_mcdr_config_can_disconnect_proxy_chat_display():
	config = MCDRClientConfig.get_default()
	config.display_chat = False
	config.receive_commands = False
	config.send_user_chat = False
	config.send_death_events = False

	data = config.serialize()

	assert data['display_chat'] is False
	assert data['receive_commands'] is False
	assert data['send_user_chat'] is False
	assert data['send_player_events'] is True
