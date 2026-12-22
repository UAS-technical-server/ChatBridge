import json

import pytest

from chatbridge.impl import utils
from chatbridge.impl.onebot11.config import OneBot11Config


def test_default_configuration_validates():
	config = OneBot11Config.get_default()
	config.validate()
	assert config.mc_to_qq_forward_all is False
	assert config.qq_to_mc_forward_all is False


def test_legacy_single_direction_switch_migrates_to_command_mode():
	data = OneBot11Config.get_default().serialize()
	data.pop('mc_to_qq_forward_all')
	data.pop('qq_to_mc_forward_all')
	data['forward_all_messages'] = True
	config = OneBot11Config.deserialize(data)
	assert config.mc_to_qq_forward_all is False
	assert config.qq_to_mc_forward_all is False
	assert not hasattr(config, 'forward_all_messages')


def test_legacy_config_file_is_rewritten_with_independent_switches(tmp_path):
	legacy = OneBot11Config.get_default().serialize()
	legacy.pop('mc_to_qq_forward_all')
	legacy.pop('qq_to_mc_forward_all')
	legacy['forward_all_messages'] = True
	path = tmp_path / 'ChatBridge_onebot11.json'
	path.write_text(json.dumps(legacy), encoding='utf8')

	config = utils.load_config(str(path), OneBot11Config)

	assert config.mc_to_qq_forward_all is False
	assert config.qq_to_mc_forward_all is False
	rewritten = json.loads(path.read_text(encoding='utf8'))
	assert rewritten['mc_to_qq_forward_all'] is False
	assert rewritten['qq_to_mc_forward_all'] is False
	assert 'forward_all_messages' not in rewritten


@pytest.mark.parametrize(
	'field,value,message',
	[
		('listen_port', 0, 'listen_port'),
		('path', 'onebot', 'path'),
		('max_message_length', 0, 'max_message_length'),
		('max_message_bytes', 100, 'max_message_bytes'),
		('api_timeout', 0, 'api_timeout'),
	],
)
def test_invalid_configuration_is_rejected(field, value, message):
	config = OneBot11Config.get_default()
	setattr(config, field, value)
	with pytest.raises(ValueError, match=message):
		config.validate()
