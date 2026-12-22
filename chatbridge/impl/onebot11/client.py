from __future__ import annotations

from collections import OrderedDict
from typing import Any

from chatbridge.core.client import ChatBridgeClient
from chatbridge.core.network.protocol import ChatPayload, CommandPayload, CustomPayload
from chatbridge.impl.cqhttp.copywritings import CQHelpMessage, StatsHelpMessage
from chatbridge.impl.onebot11.config import OneBot11Config
from chatbridge.impl.onebot11.messages import group_ids, message_event_id, message_to_text, sender_name
from chatbridge.impl.onebot11.server import OneBot11Server
from chatbridge.impl.tis.protocol import OnlineQueryResult, StatsQueryResult


class OneBot11ChatBridgeClient(ChatBridgeClient):
	def __init__(self, config: OneBot11Config, server: OneBot11Server):
		super().__init__(config.aes_key, config.client_info, server_address=config.server_address)
		self.config = config
		self.server = server
		self._seen_message_ids: OrderedDict[str, None] = OrderedDict()

	def _reply(self, group_id: int, text: str) -> None:
		self.server.send_group_message(group_id, text)

	def _remember_message(self, event: dict[str, Any]) -> bool:
		identity = message_event_id(event)
		if identity is None:
			return True
		if identity in self._seen_message_ids:
			return False
		self._seen_message_ids[identity] = None
		while len(self._seen_message_ids) > 2048:
			self._seen_message_ids.popitem(last=False)
		return True

	def process_event(self, event: dict[str, Any]) -> None:
		if event.get('post_type') != 'message' or event.get('message_type') != 'group':
			return
		event_groups = group_ids(event)
		target_groups = event_groups.intersection(self.config.react_group_ids)
		if not target_groups:
			return
		if event.get('self_id') is not None and event.get('user_id') == event.get('self_id'):
			return
		if not self._remember_message(event):
			return

		text = message_to_text(
			event.get('message', event.get('raw_message', '')),
			image_view=self.config.image_view,
		)
		if not text:
			return
		sender = sender_name(event)
		is_command = text in ('!!help', '!!ping', '!!online', '!!stats') or text.startswith(
			('!!online ', '!!stats ')
		)

		for group_id in sorted(target_groups):
			if text == '!!help':
				self._reply(group_id, CQHelpMessage)
			elif text == '!!ping':
				self._reply(group_id, 'pong!!')
			elif text == '!!online' or text.startswith('!!online '):
				self._query_online(group_id, text)
			elif text == '!!stats' or text.startswith('!!stats '):
				self._query_stats(group_id, text)

		if is_command:
			return
		if self.config.qq_to_mc_forward_all:
			payload = text
		else:
			prefix = self.config.mc_message_prefix + ' '
			if not text.startswith(prefix):
				return
			payload = text[len(prefix):].strip()
		if payload:
			self.broadcast_chat(payload, author=sender)

	def _query_online(self, group_id: int, text: str) -> None:
		if not self.config.client_to_query_online:
			self._reply(group_id, '!!online 指令未启用')
			return
		if not self.is_online():
			self._reply(group_id, 'ChatBridge 客户端离线')
			return
		args = text.split()
		target = args[1] if len(args) > 1 else self.config.client_to_query_online
		self.send_command(target, '!!online', {'group_id': group_id})

	def _query_stats(self, group_id: int, text: str) -> None:
		if not self.config.client_to_query_stats:
			self._reply(group_id, '!!stats 指令未启用')
			return
		args = text.split()
		if len(args) < 4:
			self._reply(group_id, StatsHelpMessage)
			return
		if not self.is_online():
			self._reply(group_id, 'ChatBridge 客户端离线')
			return
		self.send_command(self.config.client_to_query_stats, text, {'group_id': group_id})

	def on_chat(self, sender: str, payload: ChatPayload) -> None:
		if self.config.mc_to_qq_forward_all:
			message = payload.message
		else:
			prefix = self.config.qq_message_prefix + ' '
			if not payload.message.startswith(prefix):
				return
			message = payload.message[len(prefix):].strip()
		if not message:
			return
		rendered = '<{}> {}'.format(payload.author, message) if payload.author else message
		text = '[{}] {}'.format(sender, rendered)
		for group_id in self.config.react_group_ids:
			try:
				self._reply(group_id, text)
			except Exception:
				self.logger.exception('Failed to send Minecraft chat to QQ group {}'.format(group_id))

	def on_command(self, sender: str, payload: CommandPayload) -> None:
		if not payload.responded:
			return
		group_id = payload.params.get('group_id')
		if group_id is None:
			return
		try:
			group_id = int(group_id)
		except (TypeError, ValueError):
			return

		if payload.command.startswith('!!stats '):
			result = StatsQueryResult.deserialize(payload.result)
			if result.success:
				messages = ['====== {} ======'.format(result.stats_name)]
				messages.extend(result.data)
				messages.append('总数：{}'.format(result.total))
				self._reply(group_id, '\n'.join(messages))
			elif result.error_code == 1:
				self._reply(group_id, '统计信息未找到')
			elif result.error_code == 2:
				self._reply(group_id, 'StatsHelper 插件未加载')
		elif payload.command == '!!online':
			result = OnlineQueryResult.deserialize(payload.result)
			self._reply(group_id, '====== 玩家列表 ======\n{}'.format('\n'.join(result.data)))

	def on_custom(self, sender: str, payload: CustomPayload) -> None:
		action = payload.data.get('onebot11.action') or payload.data.get('cqhttp_client.action')
		if action != 'send_text':
			return
		text = payload.data.get('text')
		group_id = payload.data.get('group_id')
		if text is None or group_id is None:
			return
		try:
			self._reply(int(group_id), str(text))
		except (TypeError, ValueError):
			self.logger.warning('Invalid group_id in OneBot custom payload')
		except Exception:
			self.logger.exception('Failed to send OneBot custom message')
