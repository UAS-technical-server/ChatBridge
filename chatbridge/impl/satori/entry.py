from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any, Optional

from satori import At, Emoji, Event, EventType, Image, Message, Text
from satori.client import Account, App, WebsocketsInfo

from chatbridge.common.logger import ChatBridgeLogger
from chatbridge.core.client import ChatBridgeClient
from chatbridge.core.network.protocol import ChatPayload, CommandPayload, CustomPayload
from chatbridge.impl import utils
from chatbridge.impl.cqhttp.copywritings import CQHelpMessage, StatsHelpMessage
from chatbridge.impl.satori.config import SatoriConfig
from chatbridge.impl.tis.protocol import OnlineQueryResult, StatsQueryResult

ConfigFile = 'ChatBridge_satori.json'

chat_client: Optional['SatoriChatBridgeClient'] = None
satori_client: Optional['SatoriClient'] = None


def _elements_to_text(elements: Iterable[Any]) -> str:
	parts = []
	for element in elements:
		if isinstance(element, Text):
			parts.append(element.text)
		elif isinstance(element, At):
			parts.append('@{}'.format(element.name or element.id or '?'))
		elif isinstance(element, Emoji):
			parts.append('[表情:{}]'.format(element.name or element.id))
		elif isinstance(element, Image):
			parts.append('[图片:{}]'.format(element.title or element.src))
		elif isinstance(element, Message):
			parts.append(_elements_to_text(element.children))
		else:
			parts.append(str(element))
	return ''.join(parts).strip()


class SatoriClient:
	def __init__(self, config: SatoriConfig, logger: ChatBridgeLogger):
		self.config = config
		self.app = App(WebsocketsInfo(
			host=config.ws_address,
			port=config.ws_port,
			path=config.ws_path,
			token=config.satori_token or None,
		))
		self.logger = logger
		self._account: Optional[Account] = None
		self._loop: Optional[asyncio.AbstractEventLoop] = None
		self._queue: Optional[asyncio.Queue[Optional[str]]] = None
		self._register_hooks()

	def _register_hooks(self) -> None:
		@self.app.register_on(EventType.MESSAGE_CREATED)
		async def on_message(account: Account, event: Event):
			await self._handle_message(account, event)

	async def _handle_message(self, account: Account, event: Event) -> None:
		if not event.channel or not event.message or not event.user:
			return
		if event.channel.id != str(self.config.react_channel_id):
			return
		self._account = account
		if event.user.id == account.self_info.user.id:
			return

		sender = (
			getattr(event.member, 'nick', None)
			or getattr(event.member, 'name', None)
			or event.user.nick
			or event.user.name
			or event.user.id
		)
		text = _elements_to_text(event.message.message)
		if not text:
			return
		args = text.split()
		is_command = text in ('!!help', '!!ping', '!!online', '!!stats') or text.startswith(
			('!!online ', '!!stats ')
		)

		if text == '!!help':
			await account.send_message(event.channel.id, CQHelpMessage)
		elif text == '!!ping':
			await account.send_message(event.channel.id, 'pong!!')
		elif text == '!!online' or text.startswith('!!online '):
			await self._query_online(account, event.channel.id, args)
		elif text == '!!stats' or text.startswith('!!stats '):
			await self._query_stats(account, event.channel.id, text, args)

		if is_command:
			return
		if self.config.forward_all_messages:
			payload = text
		else:
			prefix = self.config.chatbridge_message_prefix + ' '
			if not text.startswith(prefix):
				return
			payload = text[len(prefix):].strip()
		if payload and chat_client is not None:
			chat_client.broadcast_chat(payload, author=str(sender))

	async def _query_online(self, account: Account, channel_id: str, args: list[str]) -> None:
		if not self.config.client_to_query_online:
			await account.send_message(channel_id, '!!online 指令未启用')
			return
		if chat_client is None or not chat_client.is_online():
			await account.send_message(channel_id, 'ChatBridge 客户端离线')
			return
		target = args[1] if len(args) > 1 else self.config.client_to_query_online
		chat_client.send_command(target, '!!online')

	async def _query_stats(self, account: Account, channel_id: str, text: str, args: list[str]) -> None:
		if not self.config.client_to_query_stats:
			await account.send_message(channel_id, '!!stats 指令未启用')
			return
		if len(args) < 4:
			await account.send_message(channel_id, StatsHelpMessage)
			return
		if chat_client is None or not chat_client.is_online():
			await account.send_message(channel_id, 'ChatBridge 客户端离线')
			return
		chat_client.send_command(self.config.client_to_query_stats, text)

	def submit_text(self, text: str) -> None:
		if self._loop is None or self._queue is None:
			self.logger.warning('Ignoring Satori message before the client is ready')
			return
		self._loop.call_soon_threadsafe(self._queue.put_nowait, text)

	async def _send_text(self, text: str) -> None:
		if self._account is None:
			raise RuntimeError('Satori account is not ready')
		lines = text.rstrip().splitlines(keepends=True)
		chunk = ''
		for index, line in enumerate(lines):
			chunk += line
			if index == len(lines) - 1 or len(chunk) + len(lines[index + 1]) > 500:
				await self._account.send_message(str(self.config.react_channel_id), chunk)
				chunk = ''

	async def _messenger_loop(self) -> None:
		assert self._queue is not None
		while True:
			text = await self._queue.get()
			if text is None:
				return
			try:
				await self._send_text(text)
			except Exception:
				self.logger.exception('Failed to send Satori message')

	async def run(self) -> None:
		self._loop = asyncio.get_running_loop()
		self._queue = asyncio.Queue()
		messenger = asyncio.create_task(self._messenger_loop())
		try:
			await self.app.run_async()
		finally:
			if self._queue is not None:
				self._queue.put_nowait(None)
			await messenger


class SatoriChatBridgeClient(ChatBridgeClient):
	def on_chat(self, sender: str, payload: ChatPayload) -> None:
		if satori_client is None or chat_client is None:
			return
		if satori_client.config.forward_all_messages:
			message = payload.message
		else:
			prefix = satori_client.config.chatbridge_message_prefix + ' '
			if not payload.message.startswith(prefix):
				return
			message = payload.message[len(prefix):].strip()
		if not message:
			return
		rendered = payload.formatted_str() if payload.author else message
		satori_client.submit_text('[{}] {}'.format(sender, rendered))

	def on_command(self, sender: str, payload: CommandPayload) -> None:
		if satori_client is None or not payload.responded:
			return
		if payload.command.startswith('!!stats '):
			result = StatsQueryResult.deserialize(payload.result)
			if result.success:
				messages = ['====== {} ======'.format(result.stats_name)]
				messages.extend(result.data)
				messages.append('总数：{}'.format(result.total))
				satori_client.submit_text('\n'.join(messages))
			elif result.error_code == 1:
				satori_client.submit_text('统计信息未找到')
			elif result.error_code == 2:
				satori_client.submit_text('StatsHelper 插件未加载')
		elif payload.command == '!!online':
			result = OnlineQueryResult.deserialize(payload.result)
			satori_client.submit_text('====== 玩家列表 ======\n{}'.format('\n'.join(result.data)))

	def on_custom(self, sender: str, payload: CustomPayload) -> None:
		action = payload.data.get('satori.action') or payload.data.get('cqhttp_client.action')
		if satori_client is None or action != 'send_text':
			return
		text = payload.data.get('text')
		if text is not None:
			satori_client.submit_text(str(text))


def main() -> None:
	global chat_client, satori_client
	config = utils.load_config(ConfigFile, SatoriConfig)
	if config.react_channel_id <= 0:
		raise ValueError('react_channel_id must be a positive channel ID')
	chat_client = SatoriChatBridgeClient.create(config)
	satori_client = SatoriClient(
		config,
		ChatBridgeLogger('Satori', file_handler=chat_client.logger.file_handler),
	)
	utils.start_guardian(chat_client)
	print('Starting Satori bot')
	try:
		asyncio.run(satori_client.run())
	finally:
		chat_client.stop()
	print('Bye~')


if __name__ == '__main__':
	main()
