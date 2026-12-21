from typing import Optional

from chatbridge.core.config import ClientConfig


class MCDRClientConfig(ClientConfig):
	enable: bool = True
	debug: bool = False
	client_to_query_online: Optional[str] = None
	display_chat: bool = True
	receive_commands: bool = True
	send_user_chat: bool = True
	send_player_events: bool = True
	send_server_events: bool = True
	send_death_events: bool = True
