import asyncio
import json

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from chatbridge.common.logger import ChatBridgeLogger
from chatbridge.impl.onebot11.config import OneBot11Config
from chatbridge.impl.onebot11.server import OneBot11Server


def make_server(events, token='secret-token'):
	config = OneBot11Config.get_default()
	config.listen_host = '127.0.0.1'
	config.listen_port = 0
	config.path = '/onebot/v11/ws/'
	config.access_token = token
	config.api_timeout = 2
	return OneBot11Server(config, events.append, ChatBridgeLogger('OneBot11Test'))


@pytest.mark.asyncio
async def test_reverse_websocket_receives_event_and_handles_api_response():
	events = []
	server = make_server(events)
	server.start()
	url = 'ws://127.0.0.1:{}{}'.format(server.bound_port, server.config.path)
	try:
		async with connect(url, additional_headers={'Authorization': 'Bearer secret-token'}) as websocket:
			event = {
				'post_type': 'message',
				'message_type': 'group',
				'group_id': 123,
				'message_id': 7,
				'message': [{'type': 'text', 'data': {'text': 'hello'}}],
			}
			await websocket.send(json.dumps(event))
			for _ in range(50):
				if events:
					break
				await asyncio.sleep(0.02)
			assert events == [event]

			send_task = asyncio.create_task(asyncio.to_thread(server.send_group_message, 123, 'reply'))
			request = json.loads(await asyncio.wait_for(websocket.recv(), timeout=2))
			assert request['action'] == 'send_group_msg'
			assert request['params'] == {
				'group_id': 123,
				'message': [{'type': 'text', 'data': {'text': 'reply'}}],
			}
			await websocket.send(json.dumps({
				'status': 'ok',
				'retcode': 0,
				'data': {'message_id': 8},
				'echo': request['echo'],
			}))
			await asyncio.wait_for(send_task, timeout=2)
	finally:
		server.stop()


@pytest.mark.asyncio
async def test_invalid_access_token_is_rejected():
	events = []
	server = make_server(events)
	server.start()
	url = 'ws://127.0.0.1:{}{}'.format(server.bound_port, server.config.path)
	try:
		with pytest.raises(InvalidStatus) as error:
			async with connect(url, additional_headers={'Authorization': 'Bearer wrong'}):
				pass
		assert error.value.response.status_code == 401
	finally:
		server.stop()
