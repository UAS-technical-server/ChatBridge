from chatbridge.core.network.protocol import ChatPayload
from chatbridge.impl.onebot11.client import OneBot11ChatBridgeClient
from chatbridge.impl.onebot11.config import OneBot11Config


class FakeServer:
	def __init__(self):
		self.messages = []

	def send_group_message(self, group_id, text):
		self.messages.append((group_id, text))


class RecordingClient(OneBot11ChatBridgeClient):
	def __init__(self, config, server):
		super().__init__(config, server)
		self.broadcasts = []
		self.commands = []

	def broadcast_chat(self, message, author=''):
		self.broadcasts.append((author, message))

	def send_command(self, target, command, params=None):
		self.commands.append((target, command, params))

	def get_logging_file_name(self):
		return None

	def is_online(self):
		return True


def make_client(mc_to_qq=True, qq_to_mc=True):
	config = OneBot11Config.get_default()
	config.name = 'onebot-test'
	config.password = 'test'
	config.react_group_ids = [123]
	config.mc_to_qq_forward_all = mc_to_qq
	config.qq_to_mc_forward_all = qq_to_mc
	config.client_to_query_online = 'survival'
	config.client_to_query_stats = 'stats'
	server = FakeServer()
	return RecordingClient(config, server), server


def group_message(text, *, message_id=1, user_id=42):
	return {
		'post_type': 'message',
		'message_type': 'group',
		'self_id': 99,
		'user_id': user_id,
		'group_id': 123,
		'message_id': message_id,
		'message': [{'type': 'text', 'data': {'text': text}}],
		'sender': {'card': 'Alice', 'nickname': 'alice'},
	}


def test_forward_all_messages_broadcasts_with_sender_name():
	client, server = make_client()
	client.process_event(group_message('hello Minecraft'))
	assert client.broadcasts == [('Alice', 'hello Minecraft')]
	assert server.messages == []


def test_self_and_duplicate_messages_are_ignored():
	client, _ = make_client()
	client.process_event(group_message('self', user_id=99))
	client.process_event(group_message('once', message_id=2))
	client.process_event(group_message('once', message_id=2))
	assert client.broadcasts == [('Alice', 'once')]


def test_qq_to_mc_command_mode_requires_prefix():
	client, _ = make_client(mc_to_qq=False, qq_to_mc=False)
	client.process_event(group_message('ignored'))
	client.process_event(group_message('!!mc accepted', message_id=2))
	assert client.broadcasts == [('Alice', 'accepted')]


def test_direction_modes_are_independent():
	client, server = make_client(mc_to_qq=True, qq_to_mc=False)
	client.process_event(group_message('not forwarded'))
	client.on_chat('gtnh-main', ChatPayload(author='Steve', message='active MC chat'))
	assert client.broadcasts == []
	assert server.messages == [(123, '[gtnh-main] <Steve> active MC chat')]

	client, server = make_client(mc_to_qq=False, qq_to_mc=True)
	client.process_event(group_message('active QQ chat'))
	client.on_chat('gtnh-main', ChatPayload(author='Steve', message='not forwarded'))
	client.on_chat('gtnh-main', ChatPayload(author='Steve', message='!!qq passive MC chat'))
	assert client.broadcasts == [('Alice', 'active QQ chat')]
	assert server.messages == [(123, '[gtnh-main] <Steve> passive MC chat')]


def test_command_prefixes_are_configurable():
	client, server = make_client(mc_to_qq=False, qq_to_mc=False)
	client.config.mc_message_prefix = '!!gb'
	client.config.qq_message_prefix = '!!mcc'
	client.process_event(group_message('!!mc old prefix'))
	client.process_event(group_message('!!gb new prefix', message_id=2))
	client.on_chat('gtnh-main', ChatPayload(author='', message='!!qq old prefix'))
	client.on_chat('gtnh-main', ChatPayload(author='', message='!!mcc new prefix'))
	assert client.broadcasts == [('Alice', 'new prefix')]
	assert server.messages == [(123, '[gtnh-main] new prefix')]


def test_commands_are_not_broadcast_and_online_query_is_sent():
	client, _ = make_client()
	client.process_event(group_message('!!online'))
	assert client.broadcasts == []
	assert client.commands == [('survival', '!!online', {'group_id': 123})]


def test_minecraft_chat_is_sent_to_each_group():
	client, server = make_client()
	client.config.react_group_ids = [123, 456]
	client.on_chat('gtnh-main', ChatPayload(author='Steve', message='hello'))
	assert server.messages == [
		(123, '[gtnh-main] <Steve> hello'),
		(456, '[gtnh-main] <Steve> hello'),
	]


def test_passive_minecraft_chat_strips_command_from_author_line():
	client, server = make_client(mc_to_qq=False, qq_to_mc=False)
	client.on_chat('gtnh-main', ChatPayload(author='Steve', message='ignored'))
	client.on_chat('gtnh-main', ChatPayload(author='Steve', message='!!qq hello QQ'))
	assert server.messages == [(123, '[gtnh-main] <Steve> hello QQ')]
