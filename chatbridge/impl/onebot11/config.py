from typing import List

from chatbridge.core.config import ClientConfig


class OneBot11Config(ClientConfig):
	listen_host: str = '127.0.0.1'
	listen_port: int = 30002
	path: str = '/onebot/v11/ws/'
	access_token: str = ''
	react_group_ids: List[int] = []
	mc_to_qq_forward_all: bool = False
	qq_to_mc_forward_all: bool = False
	mc_message_prefix: str = '!!mc'
	qq_message_prefix: str = '!!qq'
	image_view: bool = False
	max_message_length: int = 500
	max_message_bytes: int = 1024 * 1024
	api_timeout: float = 10.0
	client_to_query_stats: str = ''
	client_to_query_online: str = ''

	@classmethod
	def deserialize(cls, data: dict, **kwargs):
		data = dict(data)
		# The old single switch controlled both directions and is intentionally not migrated:
		# upgraded configurations start with the original command-driven behavior.
		data.pop('forward_all_messages', None)
		data.setdefault('mc_to_qq_forward_all', False)
		data.setdefault('qq_to_mc_forward_all', False)
		return super().deserialize(data, **kwargs)

	def validate(self) -> None:
		if not 1 <= self.listen_port <= 65535:
			raise ValueError('listen_port must be between 1 and 65535')
		if not self.path.startswith('/') or '?' in self.path:
			raise ValueError('path must be an absolute WebSocket path without a query string')
		if any(group_id <= 0 for group_id in self.react_group_ids):
			raise ValueError('react_group_ids must contain positive QQ group IDs')
		if not 1 <= self.max_message_length <= 4000:
			raise ValueError('max_message_length must be between 1 and 4000')
		if not 4096 <= self.max_message_bytes <= 16 * 1024 * 1024:
			raise ValueError('max_message_bytes must be between 4096 and 16777216')
		if not 0.1 <= self.api_timeout <= 120:
			raise ValueError('api_timeout must be between 0.1 and 120 seconds')
		if not self.mc_message_prefix:
			raise ValueError('mc_message_prefix cannot be empty')
		if not self.qq_message_prefix:
			raise ValueError('qq_message_prefix cannot be empty')
		if any(character in self.access_token for character in '\r\n'):
			raise ValueError('access_token must be a single line')
