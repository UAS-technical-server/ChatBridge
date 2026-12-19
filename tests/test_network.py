import struct

import pytest

from chatbridge.core.network.net_util import MAX_PACKET_SIZE, EmptyContent, receive_data


class FakeSocket:
	def __init__(self, data, *, max_chunk=None):
		self.data = bytearray(data)
		self.max_chunk = max_chunk

	def settimeout(self, _timeout):
		pass

	def recv(self, size):
		if not self.data:
			return b''
		if self.max_chunk is not None:
			size = min(size, self.max_chunk)
		chunk = bytes(self.data[:size])
		del self.data[:size]
		return chunk


def test_receive_data_reads_partial_header():
	payload = b'hello'
	framed = struct.pack('I', len(payload)) + payload
	cryptor = type('Cryptor', (), {'decrypt': staticmethod(lambda value: value.decode())})()
	sock = FakeSocket(framed, max_chunk=2)
	assert receive_data(sock, cryptor, timeout=1) == 'hello'


def test_receive_data_rejects_oversized_frame_before_body_read():
	sock = FakeSocket(struct.pack('I', MAX_PACKET_SIZE + 1))
	cryptor = type('Cryptor', (), {'decrypt': staticmethod(lambda value: value.decode())})()
	with pytest.raises(ValueError, match='exceeds maximum'):
		receive_data(sock, cryptor, timeout=1)


def test_receive_data_detects_closed_connection():
	sock = FakeSocket(b'')
	cryptor = type('Cryptor', (), {'decrypt': staticmethod(lambda value: value.decode())})()
	with pytest.raises(EmptyContent):
		receive_data(sock, cryptor, timeout=1)
