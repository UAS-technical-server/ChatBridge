from __future__ import annotations

import asyncio
import hmac
import json
import threading
import uuid
from collections.abc import Callable
from http import HTTPStatus
from typing import Any, Optional
from urllib.parse import parse_qs, urlsplit

from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Request, Response

from chatbridge.common.logger import ChatBridgeLogger
from chatbridge.impl.onebot11.config import OneBot11Config
from chatbridge.impl.onebot11.messages import split_text, text_to_segments


class OneBot11Server:
	def __init__(
		self,
		config: OneBot11Config,
		on_event: Callable[[dict[str, Any]], None],
		logger: ChatBridgeLogger,
	):
		self.config = config
		self.on_event = on_event
		self.logger = logger
		self._thread: Optional[threading.Thread] = None
		self._loop: Optional[asyncio.AbstractEventLoop] = None
		self._server: Optional[Server] = None
		self._shutdown_event: Optional[asyncio.Event] = None
		self._ready = threading.Event()
		self._startup_error: Optional[BaseException] = None
		self._connections: set[ServerConnection] = set()
		self._pending: dict[str, asyncio.Future[dict[str, Any]]] = {}
		self._bound_port: Optional[int] = None

	@property
	def bound_port(self) -> int:
		if self._bound_port is None:
			raise RuntimeError('OneBot server has not started')
		return self._bound_port

	def start(self) -> None:
		if self._thread is not None:
			raise RuntimeError('OneBot server has already started')
		self._thread = threading.Thread(
			target=self._run,
			name='ChatBridge-OneBot11-Server',
			daemon=True,
		)
		self._thread.start()
		if not self._ready.wait(15):
			raise TimeoutError('OneBot server did not start within 15 seconds')
		if self._startup_error is not None:
			raise RuntimeError('OneBot server failed to start') from self._startup_error

	def stop(self) -> None:
		if self._loop is not None and self._shutdown_event is not None:
			self._loop.call_soon_threadsafe(self._shutdown_event.set)
		if self._thread is not None:
			self._thread.join(timeout=15)
			if self._thread.is_alive():
				raise TimeoutError('OneBot server did not stop within 15 seconds')
		self._thread = None

	def _run(self) -> None:
		try:
			asyncio.run(self._main())
		except BaseException as error:
			self._startup_error = error
			self._ready.set()

	async def _main(self) -> None:
		self._loop = asyncio.get_running_loop()
		self._shutdown_event = asyncio.Event()
		try:
			async with serve(
				self._handle_connection,
				self.config.listen_host,
				self.config.listen_port,
				process_request=self._process_request,
				max_size=self.config.max_message_bytes,
				compression=None,
			) as server:
				self._server = server
				sockets = server.sockets
				if sockets:
					self._bound_port = int(sockets[0].getsockname()[1])
				self.logger.info(
					'OneBot v11 listening on ws://{}:{}{}'.format(
						self.config.listen_host,
						self.bound_port,
						self.config.path,
					)
				)
				self._ready.set()
				await self._shutdown_event.wait()
		finally:
			self._server = None
			for future in self._pending.values():
				if not future.done():
					future.set_exception(ConnectionError('OneBot server stopped'))
			self._pending.clear()

	def _process_request(self, connection: ServerConnection, request: Request) -> Optional[Response]:
		url = urlsplit(request.path)
		if url.path.rstrip('/') != self.config.path.rstrip('/'):
			return connection.respond(HTTPStatus.NOT_FOUND, 'unknown WebSocket path\n')

		expected_token = self.config.access_token
		if expected_token:
			authorization = request.headers.get('Authorization', '')
			supplied_token = ''
			if authorization.lower().startswith('bearer '):
				supplied_token = authorization[7:]
			elif authorization.lower().startswith('token '):
				supplied_token = authorization[6:]
			elif authorization and ' ' not in authorization:
				supplied_token = authorization
			if not supplied_token:
				supplied_token = parse_qs(url.query).get('access_token', [''])[0]
			if not hmac.compare_digest(supplied_token, expected_token):
				self.logger.warning(
					'Rejected OneBot connection from {}: invalid access token'.format(
						connection.remote_address,
					)
				)
				return connection.respond(HTTPStatus.UNAUTHORIZED, 'invalid access token\n')
		return None

	async def _handle_connection(self, connection: ServerConnection) -> None:
		self._connections.add(connection)
		self.logger.info('OneBot reverse WebSocket connected: {}'.format(connection.remote_address))
		try:
			async for raw_message in connection:
				try:
					payload = json.loads(raw_message)
				except (TypeError, ValueError):
					self.logger.warning('Ignoring malformed OneBot JSON payload')
					continue
				if not isinstance(payload, dict):
					self.logger.warning('Ignoring non-object OneBot payload')
					continue

				echo = payload.get('echo')
				if echo is not None:
					future = self._pending.get(str(echo))
					if future is not None and not future.done():
						future.set_result(payload)
					continue

				try:
					await asyncio.to_thread(self.on_event, payload)
				except Exception:
					self.logger.exception('Error processing OneBot event')
		except ConnectionClosed:
			pass
		finally:
			self._connections.discard(connection)
			self.logger.info('OneBot reverse WebSocket disconnected: {}'.format(connection.remote_address))

	async def _call_api(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
		if not self._connections:
			raise ConnectionError('No OneBot reverse WebSocket is connected')
		connection = next(iter(self._connections))
		echo = uuid.uuid4().hex
		future = asyncio.get_running_loop().create_future()
		self._pending[echo] = future
		request = {'action': action, 'params': params, 'echo': echo}
		try:
			await connection.send(json.dumps(request, ensure_ascii=False))
			response = await asyncio.wait_for(future, timeout=self.config.api_timeout)
		finally:
			self._pending.pop(echo, None)
		try:
			retcode = int(response.get('retcode', 0))
		except (TypeError, ValueError):
			retcode = -1
		if response.get('status') == 'failed' or retcode != 0:
			raise RuntimeError('OneBot API {} failed: {}'.format(action, response))
		return response

	async def _send_group_message(self, group_id: int, text: str) -> None:
		for chunk in split_text(text, self.config.max_message_length):
			await self._call_api(
				'send_group_msg',
				{'group_id': group_id, 'message': text_to_segments(chunk)},
			)

	def send_group_message(self, group_id: int, text: str) -> None:
		if self._loop is None:
			raise RuntimeError('OneBot server is not running')
		future = asyncio.run_coroutine_threadsafe(
			self._send_group_message(group_id, text),
			self._loop,
		)
		future.result(timeout=self.config.api_timeout + 5)
