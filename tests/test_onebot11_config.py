import pytest

from chatbridge.impl.onebot11.config import OneBot11Config


def test_default_configuration_validates():
	OneBot11Config.get_default().validate()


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
